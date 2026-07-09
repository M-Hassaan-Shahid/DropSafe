import pytest

from app.api import routes
from app.core.storage import LocalStorage
from app.core.store import Store


@pytest.fixture(autouse=True)
def isolated_backend(tmp_path, monkeypatch):
    """Every test gets a fresh SQLite DB and storage directory."""
    monkeypatch.setattr(routes, "_store", Store(tmp_path / "test.db"))
    fresh = LocalStorage(tmp_path / "files")
    monkeypatch.setattr(routes, "storage", fresh)
    # storage module-level singleton is also imported inside routes
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


def upload(client, data=b"x" * 1024, name="test.zip", **fields):
    form = {"expires_hours": "24", **{k: str(v) for k, v in fields.items()}}
    return client.post(
        "/api/upload",
        files={"file": (name, data, "application/octet-stream")},
        data=form,
    )
