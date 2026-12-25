def test_repeated_bad_logins_are_throttled(client):
    body = {"email": "nobody@flowcraft.local", "password": "wrong"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=body).status_code == 401
    blocked = client.post("/api/auth/login", json=body)
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_demo_users_are_not_created_on_startup_by_default(client):
    # The fixture seeds explicitly; startup alone must not create accounts.
    from flowcraft.config import get_settings

    assert get_settings().seed_demo_data is False
