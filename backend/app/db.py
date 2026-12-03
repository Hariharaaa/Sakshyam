"""Database engine and session. Supabase Postgres (production) or SQLite (offline dev and tests)."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _tables(names):
    return [Base.metadata.tables[n] for n in names]


def init_db() -> None:
    """Create the backend's own tables. Trust tables are created locally only in `local` mode (stand-in
    runner) or `mirror` mode (read-only copy synced from the teammate's Supabase). In `direct` mode their
    schema belongs to sakshyam_trust and is never touched."""
    from .models import BACKEND_TABLES, LOCAL_TABLES, TRUST_TABLES

    if settings.trust_mode == "mirror":
        # the local copy is disposable (refilled by trust_sync); rebuild it so schema changes upstream apply
        Base.metadata.drop_all(engine, tables=_tables(TRUST_TABLES))
    names = list(BACKEND_TABLES) + list(LOCAL_TABLES) + ([] if settings.trust_mode == "direct" else list(TRUST_TABLES))
    Base.metadata.create_all(engine, tables=_tables(names))
    _migrate_sqlite()


def _migrate_sqlite() -> None:
    """SQLite cannot relax a NOT NULL column in place. If the local `articles` table predates the change
    that made `title` optional (headlines are cleared after export), rebuild it and keep every row."""
    if not settings.database_url.startswith("sqlite"):
        return
    from sqlalchemy import text

    with engine.begin() as conn:
        cols = conn.execute(text("PRAGMA table_info(articles)")).mappings().all()
        if cols and not any(c["name"] == "title_key" for c in cols):  # column added after first release
            conn.execute(text("ALTER TABLE articles ADD COLUMN title_key VARCHAR(64)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_articles_title_key ON articles (title_key)"))
            cols = conn.execute(text("PRAGMA table_info(articles)")).mappings().all()
        title = next((c for c in cols if c["name"] == "title"), None)
        if not title or not title["notnull"]:
            return
        names = ", ".join(c["name"] for c in cols)
        conn.execute(text("ALTER TABLE articles RENAME TO articles_old"))
        for ix in conn.execute(text("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='articles_old' "
                                    "AND sql IS NOT NULL")).scalars().all():
            conn.execute(text(f'DROP INDEX "{ix}"'))
        Base.metadata.tables["articles"].create(conn)
        conn.execute(text(f"INSERT INTO articles ({names}) SELECT {names} FROM articles_old"))
        conn.execute(text("DROP TABLE articles_old"))


def drop_backend_tables(include_trust: bool = False) -> None:
    """Reset helper for seeding. Refuses to drop trust tables when the trust pipeline owns them."""
    from .models import BACKEND_TABLES, TRUST_TABLES

    if include_trust and settings.trust_mode == "direct":
        raise RuntimeError("refusing to drop trust-owned tables (reports, events, event_sources, alerts)")
    names = list(BACKEND_TABLES) + (list(TRUST_TABLES) if include_trust else [])
    Base.metadata.drop_all(engine, tables=_tables(names))
