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
    with eng.begin() as conn:
        cfg.attributes["connection"] = conn
        tables = set(inspect(conn).get_table_names())
        if "organizations" in tables and "alembic_version" not in tables:
            command.stamp(cfg, BASELINE)
        command.upgrade(cfg, "head")


if __name__ == "__main__":
    upgrade()
    print("Database is at the newest schema.")
