from app.core.security import hash_password, new_admin_token, new_id, verify_password


def test_roundtrip():
    stored = hash_password("hunter2")
    assert verify_password("hunter2", stored)
    assert not verify_password("hunter3", stored)


def test_unique_salts():
    assert hash_password("same") != hash_password("same")


def test_corrupt_hash_rejected():
    assert not verify_password("x", "not-a-valid-hash")
    assert not verify_password("x", "abc$zzz")


def test_ids_unique_and_urlsafe():
    ids = {new_id() for _ in range(200)}
    assert len(ids) == 200
    assert all(c.isalnum() or c in "-_" for i in ids for c in i)


def test_admin_token_longer_than_id():
    assert len(new_admin_token()) > len(new_id())
