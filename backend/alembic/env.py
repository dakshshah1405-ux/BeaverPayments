"""Alembic environment: uses the app's engine settings and models."""
from alembic import context
from sqlalchemy import engine_from_config, pool

from app import config, models  # noqa: F401  (registers the models on Base.metadata)
from app.db import Base

target_metadata = Base.metadata
URL = context.config.attributes.get("url") or config.DATABASE_URL
SQLITE = URL.startswith("sqlite")


def run_migrations_offline() -> None:
    context.configure(url=URL, target_metadata=target_metadata, literal_binds=True, render_as_batch=SQLITE)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    conn = context.config.attributes.get("connection")
    if conn is not None:   # called from app startup with an open connection
        _run(conn)
        return
    from app.migrate import sqlite_fk_paused
    engine = engine_from_config({"sqlalchemy.url": URL}, prefix="sqlalchemy.", poolclass=pool.NullPool)
    with engine.connect() as c:
        with sqlite_fk_paused(c):
            _run(c)
            c.commit()


def _run(conn) -> None:
    # render_as_batch: SQLite can't ALTER most columns, so Alembic copies the table instead.
    context.configure(connection=conn, target_metadata=target_metadata, render_as_batch=SQLITE)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
