import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="clubledger_test_"))
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{(_tmp / 'test.db').as_posix()}")
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")
os.environ["AI_ENABLED"] = "false"          # tests never call the real API

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth import make_token  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def env():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        info = seed(db)
    client = TestClient(app)

    def as_(role):
        return {"Authorization": f"Bearer {make_token(info['users'][role])}"}

    return client, info, as_
