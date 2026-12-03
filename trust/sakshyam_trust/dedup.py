"""Stage 4: merge reports about the same incident into events, count independent origins, set evidence labels.

Two reports are one event only when ALL hold: similar text, same crime type, incident dates within 48 h,
places within 2 km (or the same police station / locality when coordinates are not available yet).
"""
import hashlib
import math
import re
from datetime import date, datetime

from . import CFG
from .privacy import find_names, scrub

D = CFG["dedup"]
OFFICIAL = {"official_press_note", "official_statistics"}
LABEL_ORDER = ["Unverified", "Reported", "Corroborated", "Officially confirmed"]
_model = None


def embed(texts: list[str]) -> list[list[float]]:
    """Batch-time only (needs the `embed` extra). Vectors are stored, so the deployed API never loads the model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(D["embedding_model"])
    return _model.encode(texts, normalize_embeddings=True).tolist()


def embed_text(note: dict) -> str:
    """Name-scrubbed original wording. Embedding the note (not our summary) is what tells a syndicated copy
    from an independent write-up. Used in memory only; the text itself is never stored."""
    text = f"{note.get('title', '')}. {note['text']}"
    return scrub(text, find_names(text))


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)


def _day(r: dict) -> date:
    return date.fromisoformat(r["incident_date"]) if r.get("incident_date") else \
        datetime.fromisoformat(r["published_at"]).date()


def _norm(s: str | None) -> str | None:
    """"near Begumpet", "Begumpet PS" and "Begumpet Police Station" are the same place."""
    s = re.sub(r"^(?:near|at|in)\s+|\s+(?:ps|police station)$|,.*$", "", " ".join(s.lower().split())) if s else None
    return s or None


def same_place(a: dict, b: dict) -> bool:
    if None not in (a.get("lat"), a.get("lng"), b.get("lat"), b.get("lng")):
        la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
        h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
        return 2 * 6371 * math.asin(math.sqrt(h)) <= D["max_km_apart"]
    # ponytail: name match until Guru's geocoder fills lat/lng.
    pa, pb = _norm(a.get("police_station_text")), _norm(b.get("police_station_text"))
    if pa and pb:
        return pa == pb
    la, lb = _norm(a.get("location_text")), _norm(b.get("location_text"))
    if la or lb:
        return la == lb
    # Neither names a place below area level (common in headlines): same area is the best we can say.
    ca, cb = a.get("district_or_commissionerate"), b.get("district_or_commissionerate")
    return bool(ca and ca == cb)


def _clusters(n: int, linked) -> list[list[int]]:
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    # ponytail: O(n^2) pair scan; fine for a few thousand reports, block by week + area if it grows.
    for i in range(n):
        for j in range(i + 1, n):
            if linked(i, j):
                parent[find(i)] = find(j)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def same_event(a: dict, b: dict, va: list[float], vb: list[float]) -> bool:
    return (a["crime_type"] == b["crime_type"]
            and abs((_day(a) - _day(b)).days) * 24 <= D["max_hours_apart"]
            and same_place(a, b)
            and cosine(va, vb) >= D["similarity"])


def origins(reports: list[dict], vecs: list[list[float]]) -> list[str]:
    """One origin per publisher; near-identical copies across publishers (syndication) also collapse to one."""
    groups = _clusters(len(reports), lambda i, j: reports[i]["publisher"] == reports[j]["publisher"]
                       or cosine(vecs[i], vecs[j]) >= D["syndication_similarity"])
    return sorted(min(reports[i]["publisher"] for i in g) for g in groups)


def evidence_label(reports: list[dict], n_origins: int) -> str:
    denied = [r for r in reports if r["denial"]]
    if any(r["source_type"] in OFFICIAL for r in denied):
        return "Debunked"
    if any(r["source_type"] in OFFICIAL or r["attribution"] == "police_statement" for r in reports) and not denied:
        label = "Officially confirmed"
    elif n_origins >= 2:
        label = "Corroborated"
    elif all(r["hedging"] or r["attribution"] == "social_media" for r in reports):
        label = "Unverified"
    else:
        label = "Reported"
    if denied:  # a non-official denial downgrades one step
        label = LABEL_ORDER[max(0, LABEL_ORDER.index(label) - 1)]
    return label


_DOMAIN = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+")


def outlet_key(name: str) -> str:
    """"Siasat", "siasat.com" and "www.siasat.com" are one outlet; so are "Times of India" and
    "timesofindia.indiatimes.com". Different outlets of one group ("thehindubusinessline.com") stay apart."""
    s = name.lower().strip().removeprefix("www.")
    return re.sub(r"[^a-z0-9]", "", s.split(".")[0] if _DOMAIN.fullmatch(s) else s)


def _one_name_per_outlet(reports: list[dict]) -> None:
    """Rewrite publisher so one outlet never counts as two independent origins. Prefers the non-domain name."""
    names: dict[str, set] = {}
    for r in reports:
        names.setdefault(outlet_key(r["publisher"]), set()).add(r["publisher"])
    pick = {n: min(group, key=lambda s: (bool(_DOMAIN.fullmatch(s.lower())), s))
            for group in names.values() for n in group}
    for r in reports:
        r["publisher"] = pick[r["publisher"]]


def build_events(reports: list[dict], vecs: list[list[float]]) -> list[dict]:
    _one_name_per_outlet(reports)  # in place, so stored reports carry the same name as events and Passports
    events = []
    for g in _clusters(len(reports), lambda i, j: same_event(reports[i], reports[j], vecs[i], vecs[j])):
        rs = sorted((reports[i] for i in g), key=lambda r: (r["source_type"] not in OFFICIAL, r["published_at"]))
        orgs = origins(rs, [vecs[i] for i in g])
        label = evidence_label(rs, len(orgs))
        enforcement = sum(r["kind"] == "enforcement" for r in rs) * 2 > len(rs)
        lead = rs[0]
        reasons = []
        if any(r["source_type"] in OFFICIAL for r in rs):
            reasons.append("Official press note")
        reasons.append(f"{len(orgs)} independent origin{'s' * (len(orgs) != 1)}")
        if any(r["hedging"] for r in rs):
            reasons.append("Hedging words in a source")
        if any(r["denial"] for r in rs):
            reasons.append("Denial or correction published")
        events.append({
            "event_id": "evt_" + hashlib.sha1(",".join(sorted(r["report_id"] for r in rs)).encode()).hexdigest()[:12],
            "crime_type": lead["crime_type"],
            "kind": "enforcement" if enforcement else "incident",
            "summary": lead["summary"],
            "incident_date": min(_day(r) for r in rs).isoformat(),
            "location_name": lead.get("location_text"),
            "police_station": lead.get("police_station_text"),
            "commissionerate": lead.get("district_or_commissionerate"),
            "lat": lead.get("lat"), "lng": lead.get("lng"),          # filled by Guru's geocoder
            "geo_precision": lead.get("geo_precision"), "h3_cell": lead.get("h3_cell"),
            "point_basis": lead.get("point_basis"),
            # One supported police area among the merged reports, or "Unclear" if none or they disagree.
            **({"police_area": found.pop() if len(found := {r.get("police_area", "Unclear") for r in rs}
                                                  - {"Unclear"}) == 1 else "Unclear"}
               if any("police_area" in r for r in rs) else {}),
            "evidence_label": label,
            "independent_origins": len(orgs),
            "origin_publishers": orgs,
            "report_count": len(rs),
            "kind_mix": {"incident": int(not enforcement), "enforcement": int(enforcement)},
            "trust_reasons": reasons,
            "has_denial": any(r["denial"] for r in rs),
            "latest_published_at": max(r["published_at"] for r in rs),
            "report_ids": [r["report_id"] for r in rs],
            "sources": [{"outlet": r["publisher"], "url": r.get("url"), "published_at": r["published_at"],
                         "source_type": r["source_type"]} for r in rs],
            "data_label": lead.get("data_label", "replayed_official"),
        })
    return sorted(events, key=lambda e: e["incident_date"])
