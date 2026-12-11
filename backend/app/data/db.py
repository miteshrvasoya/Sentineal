"""SQLAlchemy engine/session management."""
from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def init_engine(url: str | None = None) -> Engine:
    """(Re)initialise the global engine. Tests pass an in-memory/temp URL."""
    global _engine, _SessionLocal
    url = url or get_settings().database_url
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            from sqlalchemy.pool import StaticPool
            kwargs["poolclass"] = StaticPool
    if not url.startswith("sqlite"):
        kwargs["pool_pre_ping"] = True              # survive a restarted database container
    _engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(_engine, "connect")
        def _pragma(dbapi_conn, _):  # type: ignore[no-untyped-def]
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    _SessionLocal = sessionmaker(_engine, expire_on_commit=False)
    from app.data import models  # noqa: F401  (register tables)
    if url.startswith("sqlite"):
        Base.metadata.create_all(_engine)            # zero-setup local use and tests
        sqlite_upgrade(_engine)                      # a database file from an older version gets the new columns, keeping its data
    else:
        migrate(_engine)                             # a server database is managed by Alembic migrations
    return _engine


def sqlite_upgrade(engine: Engine) -> None:
    """Add columns that newer versions expect to tables an older SQLite file already has (create_all never alters tables).
    Never drops or rewrites data, except the one table whose primary key grew (broker_holdings), which is copied across."""
    from sqlalchemy import inspect, text
    insp = inspect(engine)
    have = set(insp.get_table_names())
    with engine.begin() as c:
        if "broker_holdings" in have and "member_id" not in {x["name"] for x in insp.get_columns("broker_holdings")}:
            c.execute(text("ALTER TABLE broker_holdings RENAME TO broker_holdings_old"))
            Base.metadata.tables["broker_holdings"].create(c)
            c.execute(text("INSERT INTO broker_holdings (member_id, source, symbol, exchange, isin, qty, avg_price, ltp, synced_at) "
                           "SELECT 1, source, symbol, exchange, isin, qty, avg_price, ltp, synced_at FROM broker_holdings_old"))
            c.execute(text("DROP TABLE broker_holdings_old"))
    insp = inspect(engine)
    with engine.begin() as c:
        for t in Base.metadata.sorted_tables:
            if t.name not in have:
                continue
            cols = {x["name"] for x in insp.get_columns(t.name)}
            for col in t.columns:
                if col.name in cols:
                    continue
                d = col.default.arg if col.default is not None and getattr(col.default, "is_scalar", False) else None
                if d is None:
                    d = None if col.nullable else (0 if col.type.python_type in (int, float) else "")
                lit = "NULL" if d is None else (repr(d) if isinstance(d, (int, float)) else "'" + str(d).replace("'", "''") + "'")
                c.execute(text(f'ALTER TABLE "{t.name}" ADD COLUMN "{col.name}" {col.type.compile(engine.dialect)}{"" if col.nullable else " NOT NULL"} DEFAULT {lit}'))


def migrate(engine: Engine) -> None:
    """Bring a server database (PostgreSQL) up to the latest schema. Safe to run on every start."""
    from pathlib import Path

    from alembic.config import Config

    from alembic import command

    backend = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "alembic"))
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")


def get_session() -> Iterator[Session]:
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    with _SessionLocal() as s:
        yield s
