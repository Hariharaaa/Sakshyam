"""Tables.

Two groups:
  TRUST tables  - reports, events, event_sources, alerts. Schema owned by the trust pipeline
                  (Harishram B, sakshyam_trust). Mapped here column-for-column so the API can read them.
                  On Supabase the backend NEVER creates, alters or writes these (TRUST_OWNS_TABLES=true).
                  Offline/tests (SQLite) the local runner writes them in the same shape.
  BACKEND tables - sources, articles, areas, official_stats, watch_zones, reviews, change_log.
                  Created and written by the backend.

No personal names are ever stored in any table.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# data_label vocabulary shared with the trust pipeline
MOCK, REPLAYED, REPLAYED_NEWS, LIVE = "MOCK", "replayed_official", "replayed_news", "live"
DATA_LABELS = {
    MOCK: "MOCK: made-up demo data",
    REPLAYED: "Replayed: official records, not live",
    REPLAYED_NEWS: "Replayed: past news, not live",
    LIVE: "Live: news-derived, not official",
    "mixed": "Mixed: live news and replayed official records",
}


class StrArray(TypeDecorator):
    """text[] on Postgres, JSON list on SQLite."""
    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        return dialect.type_descriptor(ARRAY(Text) if dialect.name == "postgresql" else JSON())


JSONType = JSON().with_variant(JSONB(), "postgresql")


# ============================================================ TRUST tables (schema owned by sakshyam_trust)
class Report(Base):
    """One extracted record, name-scrubbed. (The 384-dim `embedding` column exists on Supabase but is not
    mapped: the backend never reads or writes it.)"""
    __tablename__ = "reports"
    report_id: Mapped[str] = mapped_column(Text, primary_key=True)
    publisher: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    headline: Mapped[str | None] = mapped_column(Text, nullable=True)  # always empty now (names); show summary
    is_crime_event: Mapped[bool] = mapped_column(Boolean, default=True)
    crime_type: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    incident_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    location_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    police_station_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    district_or_commissionerate: Mapped[str | None] = mapped_column(Text, nullable=True)
    quantity: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    attribution: Mapped[str] = mapped_column(Text, default="unspecified")
    hedging: Mapped[bool] = mapped_column(Boolean, default=False)
    denial: Mapped[bool] = mapped_column(Boolean, default=False)
    method: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    extracted_by: Mapped[str] = mapped_column(Text, default="rules")
    validation_flags: Mapped[list] = mapped_column(StrArray, default=list)
    data_label: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Event(Base):
    """Merged incident. This is what goes on the map."""
    __tablename__ = "events"
    event_id: Mapped[str] = mapped_column(Text, primary_key=True, default=lambda: new_id("evt"))
    crime_type: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    incident_date: Mapped[date] = mapped_column(Date)
    location_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    police_station: Mapped[str | None] = mapped_column(Text, nullable=True)
    commissionerate: Mapped[str | None] = mapped_column(Text, nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    geo_precision: Mapped[str | None] = mapped_column(Text, nullable=True)
    h3_cell: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_label: Mapped[str] = mapped_column(Text)
    independent_origins: Mapped[int] = mapped_column(Integer, default=1)
    origin_publishers: Mapped[list] = mapped_column(StrArray, default=list)
    report_count: Mapped[int] = mapped_column(Integer, default=1)
    kind_mix: Mapped[dict] = mapped_column(JSONType, default=dict)  # {"incident": n, "enforcement": n}
    trust_reasons: Mapped[list] = mapped_column(StrArray, default=list)
    has_denial: Mapped[bool] = mapped_column(Boolean, default=False)
    latest_published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sources: Mapped[list] = mapped_column(JSONType, default=list)  # [{outlet, url, published_at, source_type}]
    data_label: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    @property
    def is_enforcement_only(self) -> bool:
        km = self.kind_mix or {}
        return bool(km.get("enforcement")) and not km.get("incident")


class EventSource(Base):
    __tablename__ = "event_sources"
    event_id: Mapped[str] = mapped_column(ForeignKey("events.event_id"), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.report_id"), primary_key=True)


class Alert(Base):
    """Passport output. passport_status: held | needs_review. Officer decisions are NOT stored here
    (the trust pipeline upserts this table); they live in `reviews`."""
    __tablename__ = "alerts"
    alert_id: Mapped[str] = mapped_column(Text, primary_key=True)
    area: Mapped[str] = mapped_column(Text)
    crime_type: Mapped[str] = mapped_column(Text)
    week_start: Mapped[date] = mapped_column(Date)
    observed: Mapped[int] = mapped_column(Integer)
    baseline: Mapped[float] = mapped_column(Float)
    p_value: Mapped[float] = mapped_column(Float)
    event_ids: Mapped[list] = mapped_column(StrArray, default=list)
    passport_status: Mapped[str] = mapped_column(Text)
    flags: Mapped[list] = mapped_column(StrArray, default=list)
    checks: Mapped[list] = mapped_column(JSONType, default=list)  # [{check, status, detail}]
    data_label: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Added by the trust pipeline (may be absent on older rows): inputs for a fresh Passport.
    history: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    as_of: Mapped[date | None] = mapped_column(Date, nullable=True)


TRUST_TABLES = ("reports", "events", "event_sources", "alerts")


# ============================================================ BACKEND tables
class Source(Base):
    """A feed we pull from. Several replaceable sources so no outlet is essential."""
    __tablename__ = "sources"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    kind: Mapped[str] = mapped_column(String(30))            # rss | google_news | gdelt | press_note
    url: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(30))     # news | official_press_note | official_statistics
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)


class Article(Base):
    """Our collected record (news article or dated press note) - the input to the trust pipeline.
    Exported as JSONL; title AND raw_text are deleted once the record has been exported/processed
    (headlines carry people's names). What stays: outlet, url, dates, labels, status."""
    __tablename__ = "articles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(String(100), unique=True, default=lambda: new_id("rec"))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    outlet: Mapped[str] = mapped_column(String(200))           # = "publisher" in the JSONL
    url: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)  # cleared with raw_text after export (names)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    source_type: Mapped[str] = mapped_column(String(30), default="news")
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # new | exported | extracted | not_crime | failed
    status: Mapped[str] = mapped_column(String(30), default="new")
    data_label: Mapped[str] = mapped_column(String(30), default=LIVE)  # MOCK | replayed_official | live
    commissionerate_hint: Mapped[str | None] = mapped_column(String(100), nullable=True)
    origin_key: Mapped[str | None] = mapped_column(String(200), nullable=True)  # local runner only
    report_id: Mapped[str | None] = mapped_column(String(100), nullable=True)   # local runner only
    exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # One-way fingerprint sha256(outlet | normalised headline): finds repeats after the headline itself has
    # been cleared, without keeping the headline. Local only (not sent to Supabase).
    title_key: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    @property
    def is_mock(self) -> bool:
        return self.data_label == MOCK


class Area(Base):
    """Commissionerates, police stations and localities (loaded from the gazetteer config)."""
    __tablename__ = "areas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(30))  # commissionerate | police_station | locality
    commissionerate: Mapped[str | None] = mapped_column(String(100), nullable=True)
    police_station: Mapped[str | None] = mapped_column(String(200), nullable=True)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    h3_cell: Mapped[str | None] = mapped_column(String(20), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class OfficialStat(Base):
    """Official figures, entered by hand with source and period. Never mixed with news-derived counts."""
    __tablename__ = "official_stats"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crime_type: Mapped[str] = mapped_column(String(40))
    area: Mapped[str] = mapped_column(String(100))  # commissionerate or "Telangana"
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    count: Mapped[int] = mapped_column(Integer)
    source_name: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class WatchZone(Base):
    """A followed zone. Only approved alerts are delivered to it."""
    __tablename__ = "watch_zones"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    area: Mapped[str] = mapped_column(String(200))  # police station or commissionerate name
    crime_types: Mapped[list] = mapped_column(JSON, default=lambda: ["narcotics"])
    view: Mapped[str] = mapped_column(String(10), default="public")  # police | public
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Review(Base):
    """Officer decisions. Kept OUT of `alerts` on purpose: the trust pipeline upserts `alerts` on every
    re-run, so a decision stored there would be overwritten. alert_id is a plain reference (no FK).
    Append-only."""
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(String(100), index=True)
    decision: Mapped[str] = mapped_column(String(10))  # approve | reject | hold
    reason: Mapped[str] = mapped_column(Text)
    reviewer: Mapped[str] = mapped_column(String(100))  # role label, not a personal name, in the prototype
    publish_public: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ChangeLog(Base):
    """Append-only, tamper-evident: each row stores the hash of the previous row."""
    __tablename__ = "change_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


BACKEND_TABLES = ("sources", "articles", "areas", "official_stats", "watch_zones", "reviews", "change_log")


# ============================================================ LOCAL-ONLY tables (passkey sign-in on this laptop)
class Passkey(Base):
    """A WebAuthn passkey (e.g. Windows Hello fingerprint) bound to a demo officer role. Public key only:
    the private key never leaves the laptop's authenticator."""
    __tablename__ = "passkeys"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    officer_id: Mapped[str] = mapped_column(String(40), index=True)
    credential_id: Mapped[str] = mapped_column(String(512), unique=True)  # base64url
    public_key: Mapped[str] = mapped_column(Text)                         # base64url COSE key
    sign_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthSession(Base):
    """A signed-in session created by a successful passkey check. Only a hash of the token is stored."""
    __tablename__ = "auth_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    officer_id: Mapped[str] = mapped_column(String(40))
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


LOCAL_TABLES = ("passkeys", "auth_sessions")
