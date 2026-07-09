import time

from app.api import routes
from tests.conftest import upload


def test_upload_download_roundtrip(client):
    resp = upload(client, data=b"payload-bytes", name="report final.pdf")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    fid = body["id"]

    info = client.get(f"/api/info/{fid}").json()
    assert info["name"] == "report final.pdf"
    assert info["password_protected"] is False

    dl = client.post(f"/api/download/{fid}")
    assert dl.status_code == 200
    assert dl.content == b"payload-bytes"
    assert "report%20final.pdf" in dl.headers["content-disposition"]


def test_download_limit_enforced(client):
    fid = upload(client, max_downloads=2).json()["id"]
    assert client.post(f"/api/download/{fid}").status_code == 200
    assert client.post(f"/api/download/{fid}").status_code == 200
    assert client.post(f"/api/download/{fid}").status_code == 410
    # info also reports it gone
    assert client.get(f"/api/info/{fid}").status_code == 410


def test_time_expiry(client, monkeypatch):
    fid = upload(client, expires_hours=1).json()["id"]
    assert client.post(f"/api/download/{fid}").status_code == 200

    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 2 * 3600)
    assert client.post(f"/api/download/{fid}").status_code == 410


def test_password_flow(client):
    fid = upload(client, password="s3cret").json()["id"]
    assert client.get(f"/api/info/{fid}").json()["password_protected"] is True

    assert client.post(f"/api/download/{fid}").status_code == 401
    assert client.post(f"/api/download/{fid}", data={"password": "wrong"}).status_code == 401
    ok = client.post(f"/api/download/{fid}", data={"password": "s3cret"})
    assert ok.status_code == 200


def test_status_page_logs_downloads(client):
    body = upload(client, max_downloads=5).json()
    fid, token = body["id"], body["status_url"].split("t=")[1]

    client.post(f"/api/download/{fid}")
    client.post(f"/api/download/{fid}")

    status = client.get(f"/api/status/{fid}?token={token}").json()
    assert status["download_count"] == 2
    assert len(status["downloads"]) == 2

    # Wrong token: 404, not 401 — don't confirm the file exists.
    assert client.get(f"/api/status/{fid}?token=nope").status_code == 404


def test_sender_delete_now(client):
    body = upload(client).json()
    fid, token = body["id"], body["status_url"].split("t=")[1]
    assert client.delete(f"/api/file/{fid}?token={token}").json()["deleted"]
    assert client.post(f"/api/download/{fid}").status_code == 410


def test_cleanup_purges_expired_bytes(client, monkeypatch):
    body = upload(client, expires_hours=1).json()
    fid = body["id"]
    meta = routes.get_store().get(fid)
    stored_path = routes.storage._path(meta.storage_ref)
    assert stored_path.exists()

    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 2 * 3600)
    purged = routes.cleanup_expired()
    assert purged >= 1
    assert not stored_path.exists()


def test_upload_validations(client):
    assert upload(client, expires_hours=0).status_code == 400
    assert upload(client, expires_hours=10_000).status_code == 400
    assert upload(client, max_downloads=0).status_code == 400
    assert upload(client, data=b"").status_code == 400


def test_size_cap(client, monkeypatch):
    monkeypatch.setattr(routes, "MAX_MB", 1)
    assert upload(client, data=b"x" * (2 * 1024 * 1024)).status_code == 413


def test_unknown_link_404(client):
    assert client.get("/api/info/doesnotexist1").status_code == 404


def test_qr_endpoint(client):
    fid = upload(client).json()["id"]
    resp = client.get(f"/api/qr/{fid}.png")
    assert resp.status_code == 200
    assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"
