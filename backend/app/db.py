"""Job and dataset state. SQLite in development, Postgres via DATABASE_URL (SQLAlchemy Core).
Worker processes open their own engine from the same URL."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Engine,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    event,
    insert,
    select,
    update,
)

meta = MetaData()

datasets = Table(
    "datasets",
    meta,
    Column("id", String(40), primary_key=True),
    Column("name", String(200), nullable=False),
    Column("path", Text, nullable=False),
    Column("rows", Integer, nullable=False),
    Column("columns", JSON, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

experiments = Table(
    "experiments",
    meta,
    Column("id", String(40), primary_key=True),
    Column("status", String(20), nullable=False),  # queued|running|cancelling|cancelled|done|failed
    Column("request", JSON, nullable=False),
    Column("done", Integer, nullable=False, default=0),
    Column("total", Integer, nullable=False, default=0),
    Column("error", Text),
    Column("estimate_s", Integer),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

TERMINAL = ("cancelled", "done", "failed")


def now() -> datetime:
    return datetime.now(UTC)


_engines: dict[str, Engine] = {}


def engine(url: str) -> Engine:
    """One engine per URL per process. SQLite gets WAL + a busy timeout so the API and worker
    processes can read while another writes."""
    if url not in _engines:
        sqlite = url.startswith("sqlite")
        eng = create_engine(
            url, future=True, **({"connect_args": {"check_same_thread": False, "timeout": 30}} if sqlite else {})
        )
        if sqlite:

            @event.listens_for(eng, "connect")
            def _pragmas(conn: Any, _: Any) -> None:
                cur = conn.cursor()
                cur.execute("PRAGMA journal_mode=WAL")
                cur.execute("PRAGMA busy_timeout=30000")
                cur.close()

        meta.create_all(eng)
        _engines[url] = eng
    return _engines[url]


def dispose(url: str) -> None:
    eng = _engines.pop(url, None)
    if eng is not None:
        eng.dispose()


def _utc(row: dict[str, Any]) -> dict[str, Any]:
    """SQLite drops tzinfo; every stored time is UTC, so re-attach it (browsers need the 'Z')."""
    for k in ("created_at", "updated_at"):
        v = row.get(k)
        if isinstance(v, datetime) and v.tzinfo is None:
            row[k] = v.replace(tzinfo=UTC)
    return row


def add_dataset(url: str, row: dict[str, Any]) -> None:
    with engine(url).begin() as c:
        c.execute(insert(datasets).values(**row, created_at=now()))


def get_dataset(url: str, ds_id: str) -> dict[str, Any] | None:
    with engine(url).connect() as c:
        r = c.execute(select(datasets).where(datasets.c.id == ds_id)).mappings().first()
    return dict(r) if r else None


def add_experiment(url: str, exp_id: str, request: dict[str, Any], total: int, estimate_s: int) -> None:
    t = now()
    with engine(url).begin() as c:
        c.execute(
            insert(experiments).values(
                id=exp_id,
                status="queued",
                request=json.loads(json.dumps(request)),
                done=0,
                total=total,
                estimate_s=estimate_s,
                created_at=t,
                updated_at=t,
            )
        )


def get_experiment(url: str, exp_id: str) -> dict[str, Any] | None:
    with engine(url).connect() as c:
        r = c.execute(select(experiments).where(experiments.c.id == exp_id)).mappings().first()
    return _utc(dict(r)) if r else None


def list_experiments(url: str, limit: int = 50) -> list[dict[str, Any]]:
    with engine(url).connect() as c:
        q = select(experiments).order_by(experiments.c.created_at.desc()).limit(limit)
        return [_utc(dict(r)) for r in c.execute(q).mappings()]


def set_experiment(url: str, exp_id: str, only_if: tuple[str, ...] | None = None, **values: Any) -> bool:
    """Update a job; with `only_if`, only when its status is one of those (atomic compare-and-set)."""
    q = update(experiments).where(experiments.c.id == exp_id)
    if only_if:
        q = q.where(experiments.c.status.in_(only_if))
    with engine(url).begin() as c:
        return c.execute(q.values(**values, updated_at=now())).rowcount > 0


def count_active(url: str) -> int:
    with engine(url).connect() as c:
        q = select(experiments.c.id).where(experiments.c.status.in_(("queued", "running", "cancelling")))
        return len(c.execute(q).all())


def fail_interrupted(url: str) -> int:
    """At start-up, jobs left 'running' by a crashed or stopped server can never finish.
    ponytail: assumes ONE API instance owns the job table (docker-compose runs one). With several
    replicas, record an owner/boot id per row and fail only this instance's rows."""
    with engine(url).begin() as c:
        q = update(experiments).where(experiments.c.status.in_(("queued", "running", "cancelling")))
        return c.execute(
            q.values(status="failed", error="Server restarted before the run finished.", updated_at=now())
        ).rowcount
