"""Stage 1: Collect. Owner: Harish Ram S.

- RSS feeds and Google News RSS searches every 15 minutes; GDELT for 6-12 months of history.
- Each source fails independently (retry next run, failure count recorded); no outlet is essential.
- Only headline + feed summary are stored (we do not scrape full article pages), which keeps us within
  site terms and robots.txt. raw_text is deleted after extraction.
- Sensitive-category articles are dropped HERE, before anything is stored.
"""
from __future__ import annotations

import html
import logging
import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import feedparser
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings, sources_config
from ..models import Article, Source, utcnow
from ..pipeline.privacy import is_sensitive_text

log = logging.getLogger("sakshyam.ingest")

_TAG = re.compile(r"<[^>]+>")
LIVE_WINDOW_DAYS = 14  # news older than this is labelled replayed_news ("past news, not live")
GOOGLE_NEWS_GAP_SECONDS = 4  # Google News rate-limits bursts
GDELT_GAP_SECONDS = 6  # GDELT asks for at most one request every 5 seconds
GDELT_RETRY_WAITS = (20, 45, 90)  # back off on HTTP 429


def _clean(s: str | None) -> str:
    s = html.unescape(_TAG.sub(" ", s or "")).replace("�", "'")  # broken curly quotes in some feeds
    return re.sub(r"\s+", " ", s).strip()


def canonical_outlet(name: str) -> str:
    """'Telangana Today - Hyderabad' (RSS) and 'Telangana Today' (Google News) are the same outlet."""
    aliases = sources_config().get("outlet_aliases", {})
    base = re.sub(r"\s+-\s+(Hyderabad|Telangana|Cyberabad|Warangal|City)$", "", (name or "").strip(), flags=re.I)
    return aliases.get(base, base)


def _norm_title(t: str) -> str:
    t = re.sub(r"^[A-Za-z ]{3,20}:\s+", "", t or "")  # drop "Hyderabad: " style prefixes
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def title_key(outlet: str, title: str) -> str:
    """One-way fingerprint of a headline for duplicate detection (the headline itself is not kept)."""
    import hashlib
    return hashlib.sha256(f"{canonical_outlet(outlet)}|{_norm_title(title)}".encode("utf-8")).hexdigest()


def news_label(published: datetime | None) -> str:
    from ..models import LIVE, REPLAYED_NEWS
    if published is None:
        return LIVE
    return LIVE if utcnow() - published <= timedelta(days=LIVE_WINDOW_DAYS) else REPLAYED_NEWS


def _http() -> httpx.Client:
    return httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": settings.user_agent})


def sync_sources(db: Session) -> None:
    """Make sure every source in config/sources.yaml has a row."""
    cfg = sources_config()
    wanted = [(s["name"], "rss", s["url"], s.get("source_type", "news")) for s in cfg.get("rss", [])]
    gn = cfg.get("google_news", {})
    for q in gn.get("queries", []):
        url = f"{gn['base']}?{urlencode({'q': q, **gn.get('params', {})})}"
        wanted.append((f"Google News: {q}", "google_news", url, "news"))
    for name, kind, url, stype in wanted:
        row = db.scalars(select(Source).where(Source.name == name)).first()
        if row is None:
            db.add(Source(name=name, kind=kind, url=url, source_type=stype))
        else:
            row.url, row.kind, row.source_type = url, kind, stype
    db.commit()


def _store(db: Session, src: Source | None, outlet: str, url: str, title: str, text: str,
           published: datetime | None, source_type: str, *, require_crime: bool = False,
           data_label: str | None = None) -> str:
    """Store one record. Returns new | duplicate | dropped_sensitive | not_crime | skipped."""
    if not url or not title:
        return "skipped"
    outlet = canonical_outlet(outlet) or outlet  # one name per outlet on every path into storage
    if is_sensitive_text(f"{title} {text}"):
        return "dropped_sensitive"  # never stored
    if require_crime:
        from ..pipeline.extract import keyword_prefilter
        if not keyword_prefilter(title, text):
            return "not_crime"  # data minimisation: non-crime news is never stored
    if db.scalars(select(Article.id).where(Article.url == url)).first():
        return "duplicate"
    if published is not None:
        # Same outlet + same headline within 3 days = the same article seen via two feeds (RSS and Google News).
        # Different outlets are kept: they are independent origins for the Passport.
        # Titles of exported rows are cleared, so compare one-way fingerprints instead of headlines.
        key = title_key(outlet, title)
        near = db.scalars(select(Article.title_key).where(
            Article.outlet == outlet[:200], Article.published_at.between(published - timedelta(days=3),
                                                                         published + timedelta(days=3)))).all()
        if key in near:
            return "duplicate"
    if text and _norm_title(text).startswith(_norm_title(title)) and len(_norm_title(text)) - len(_norm_title(title)) < 40:
        text = ""  # summary only repeats the headline (+ outlet name)
    a = Article(source_id=src.id if src else None, outlet=outlet[:200], url=url, title=title[:1000],
                raw_text=text[:8000], published_at=published, source_type=source_type,
                title_key=title_key(outlet, title))
    if data_label:
        a.data_label = data_label
    db.add(a)
    db.flush()
    return "new"


def _entry_time(e) -> datetime | None:
    t = e.get("published_parsed") or e.get("updated_parsed")
    return datetime(*t[:6], tzinfo=timezone.utc) if t else None


def fetch_feed(db: Session, src: Source) -> dict:
    counts = {"new": 0, "duplicate": 0, "dropped_sensitive": 0, "not_crime": 0, "skipped": 0}
    with _http() as client:
        resp = client.get(src.url)
        resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    if not feed.entries and (feed.bozo or "html" in resp.headers.get("content-type", "")):
        raise ValueError(f"not a feed (got {resp.headers.get('content-type', '?')}); URL may have moved")
    for e in feed.entries:
        title = _clean(e.get("title"))
        outlet = canonical_outlet(src.name)
        if src.kind == "google_news":
            # Google News titles look like "Headline - Outlet"; the outlet is the real origin.
            src_tag = e.get("source", {})
            outlet = canonical_outlet((src_tag.get("title") if isinstance(src_tag, dict) else None) or (
                title.rsplit(" - ", 1)[1] if " - " in title else "Google News"))
            if " - " in title:
                title = title.rsplit(" - ", 1)[0]
        text = _clean(e.get("summary") or e.get("description"))
        published = _entry_time(e)
        res = _store(db, src, outlet, e.get("link", ""), title, text, published, src.source_type,
                     require_crime=True, data_label=news_label(published))
        counts[res] += 1
    return counts


def ingest_all(db: Session) -> dict:
    """Fetch every active source. A failing source is recorded and skipped; the rest continue."""
    sync_sources(db)
    report = {}
    last_google = None
    for src in db.scalars(select(Source).where(Source.active.is_(True), Source.kind.in_(["rss", "google_news"]))).all():
        if src.kind == "google_news":  # Google News rate-limits bursts (HTTP 429): space the queries out
            if last_google is not None:
                time.sleep(max(0.0, GOOGLE_NEWS_GAP_SECONDS - (time.monotonic() - last_google)))
            last_google = time.monotonic()
        src.last_fetched_at = utcnow()
        try:
            counts = fetch_feed(db, src)
            src.last_ok_at, src.last_error, src.consecutive_failures = utcnow(), None, 0
            report[src.name] = counts
        except Exception as e:  # feed-failure fallback: record and move on
            src.last_error, src.consecutive_failures = f"{type(e).__name__}: {e}"[:500], src.consecutive_failures + 1
            report[src.name] = {"error": src.last_error}
            log.warning("source failed: %s (%s)", src.name, src.last_error)
        db.commit()
    return report


# ---------------------------------------------------------------- GDELT backfill
def gdelt_backfill(db: Session, months_back: int | None = None, chunk_days: int = 7) -> dict:
    """Pull history from the GDELT DOC 2.0 API in weekly chunks (max 250 articles per request).
    GDELT returns headline + URL only; extraction runs on the headline."""
    cfg = sources_config()["gdelt"]
    months_back = months_back or cfg.get("months_back", 6)
    src = db.scalars(select(Source).where(Source.name == "GDELT")).first()
    if src is None:
        src = Source(name="GDELT", kind="gdelt", url=cfg["url"], source_type="news")
        db.add(src)
        db.commit()
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=30 * months_back)
    totals = {"new": 0, "duplicate": 0, "dropped_sensitive": 0, "not_crime": 0, "skipped": 0, "chunks_failed": 0}
    with _http() as client:
        cur = start
        while cur < end:
            nxt = min(cur + timedelta(days=chunk_days), end)
            params = {"query": cfg["query"], "mode": "ArtList", "format": "json", "maxrecords": 250, "sort": "DateAsc",
                      "startdatetime": cur.strftime("%Y%m%d%H%M%S"), "enddatetime": nxt.strftime("%Y%m%d%H%M%S")}
            try:
                resp = client.get(cfg["url"], params=params)
                for wait in GDELT_RETRY_WAITS:  # rate-limited: wait and retry the same chunk
                    if resp.status_code != 429:
                        break
                    log.info("GDELT 429 on %s; retrying in %ss", cur.date(), wait)
                    time.sleep(wait)
                    resp = client.get(cfg["url"], params=params)
                resp.raise_for_status()
                data = resp.json() if resp.text.strip().startswith("{") else {}
                for a in data.get("articles", []):
                    seen = a.get("seendate")
                    pub = datetime.strptime(seen, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc) if seen else None
                    if a.get("language") and a["language"].lower() != "english":
                        totals["skipped"] += 1  # trust pipeline is English-only for now
                        continue
                    res = _store(db, src, canonical_outlet(a.get("domain") or "GDELT"), a.get("url", ""),
                                 _clean(a.get("title")), "", pub, "news", require_crime=True, data_label=news_label(pub))
                    totals[res] = totals.get(res, 0) + 1
                db.commit()
            except Exception as e:
                totals["chunks_failed"] += 1
                log.warning("GDELT chunk %s failed: %s", cur.date(), e)
            cur = nxt
            if cur < end:
                time.sleep(GDELT_GAP_SECONDS)  # GDELT asks for at most one request every 5 seconds
    src.last_fetched_at = utcnow()
    db.commit()
    return totals
