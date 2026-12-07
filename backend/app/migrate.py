"""Bring the database up to the newest schema without losing data.

    python -m app.migrate

Runs on API startup too. A database made before migrations existed (by create_all in the
class version) already matches revision 0001, so it is marked as 0001 and then upgraded."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from . import config
from .db import engine

BASELINE = "0001"


def alembic_config() -> Config:
    backend = Path(__file__).resolve().parent.parent
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "alembic"))
    cfg.attributes["url"] = config.DATABASE_URL
    return cfg


def upgrade(eng=engine) -> None:
    cfg = alembic_config()
    with eng.connect() as conn:
        with sqlite_fk_paused(conn):
            with conn.begin():
                cfg.attributes["connection"] = conn
                tables = set(inspect(conn).get_table_names())
                if "organizations" in tables and "alembic_version" not in tables:
                    command.stamp(cfg, BASELINE)
                command.upgrade(cfg, "head")


class sqlite_fk_paused:
    """SQLite changes a column by copying the table, which foreign-key checks would block. Pause the
    checks while migrating (they can only be switched outside a transaction), then confirm nothing
    points at a missing row."""

    def __init__(self, conn):
        self.conn, self.on = conn, conn.dialect.name == "sqlite"

    def __enter__(self):
        if self.on:
            self.conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
            self.conn.commit()

    def __exit__(self, exc_type, *_):
        if not self.on:
            return
        self.conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        self.conn.commit()
        if exc_type is None:
            bad = self.conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if bad:
                raise RuntimeError(f"Migration left broken references: {bad[:5]}")


if __name__ == "__main__":
    upgrade()
    print("Database is at the newest schema.")
