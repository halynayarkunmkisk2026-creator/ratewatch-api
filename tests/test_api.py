from datetime import timedelta

from app import nbu
from app.database import SessionLocal
from app.models import RateSnapshot, utcnow
from app.ratelimit import SlidingWindowLimiter
from tests.conftest import ADMIN


def make_user_key(client, name="user"):
    r = client.post("/api/keys", json={"name": name}, headers=ADMIN)
    assert r.status_code == 201
    return r.json()


def test_service_endpoints_public(client):
    assert client.get("/health").json() == {"status": "ok"}
    v = client.get("/version").json()
    assert v["version"] == "1.0.0" and v["git_hash"]


def test_missing_and_wrong_key_401(client):
    assert client.get("/api/rates").status_code == 401
    assert client.get("/api/rates", headers={"X-API-Key": "wrong"}).status_code == 401


def test_user_key_cannot_manage_keys_403(client):
    user = make_user_key(client)
    r = client.get("/api/keys", headers={"X-API-Key": user["api_key"]})
    assert r.status_code == 403


def test_key_is_stored_hashed_and_revocable(client):
    user = make_user_key(client)
    assert "api_key" not in client.get("/api/keys", headers=ADMIN).json()[0]
    h = {"X-API-Key": user["api_key"]}
    assert client.get("/api/watchlist", headers=h).status_code == 200
    assert client.delete(f"/api/keys/{user['id']}", headers=ADMIN).status_code == 204
    assert client.get("/api/watchlist", headers=h).status_code == 401


def test_rates_and_convert(client, nbu_ok):
    r = client.get("/api/rates", headers=ADMIN).json()
    assert r["count"] == 2 and r["stale"] is False
    c = client.get("/api/rates/convert", params={"from": "USD", "to": "UAH", "amount": 10}, headers=ADMIN).json()
    assert c["result"] == 450.0
    c = client.get("/api/rates/convert", params={"from": "EUR", "to": "USD", "amount": 9}, headers=ADMIN).json()
    assert c["result"] == 10.0
    assert client.get("/api/rates/XXX", headers=ADMIN).status_code == 404


def test_history_and_stats(client, nbu_ok):
    h = client.get("/api/rates/USD/history", params={"days": 3}, headers=ADMIN).json()
    assert len(h["points"]) >= 3
    s = client.get("/api/rates/USD/stats", params={"days": 3}, headers=ADMIN).json()
    assert s["min"] == s["max"] == 45.0 and s["change_percent"] == 0.0


def test_watchlist_crud_and_ownership(client, nbu_ok):
    a, b = make_user_key(client, "a"), make_user_key(client, "b")
    ha, hb = {"X-API-Key": a["api_key"]}, {"X-API-Key": b["api_key"]}
    created = client.post("/api/watchlist", json={"currency": "usd", "direction": "above", "threshold": 44}, headers=ha)
    assert created.status_code == 201 and created.json()["currency"] == "USD"
    item_id = created.json()["id"]
    # чужий запис недоступний
    assert client.get(f"/api/watchlist/{item_id}", headers=hb).status_code == 404
    assert client.delete(f"/api/watchlist/{item_id}", headers=hb).status_code == 404
    # оновлення
    up = client.put(f"/api/watchlist/{item_id}", json={"threshold": 46}, headers=ha).json()
    assert up["threshold"] == 46
    alerts = client.get("/api/alerts", headers=ha).json()
    assert alerts[0]["triggered"] is False  # курс 45 не вище 46
    client.put(f"/api/watchlist/{item_id}", json={"threshold": 40}, headers=ha)
    assert client.get("/api/alerts", headers=ha).json()[0]["triggered"] is True
    assert client.delete(f"/api/watchlist/{item_id}", headers=ha).status_code == 204
    assert client.get("/api/watchlist", headers=ha).json() == []


def test_validation_422(client):
    r = client.post("/api/watchlist", json={"currency": "US", "direction": "up", "threshold": -1}, headers=ADMIN)
    assert r.status_code == 422


def test_stale_fallback(client, monkeypatch):
    # кеш застарів, НБУ недоступний: віддаємо збережене з stale=true
    with SessionLocal() as db:
        db.query(RateSnapshot).delete()
        from datetime import date
        db.add(RateSnapshot(currency="USD", name="Долар", rate=44.0, rate_date=date(2026, 12, 1),
                            fetched_at=utcnow() - timedelta(days=1)))
        db.commit()

    async def down(params):
        raise nbu.NbuUnavailable("down")

    monkeypatch.setattr(nbu, "_request", down)
    r = client.get("/api/rates", headers=ADMIN)
    assert r.status_code == 200 and r.json()["stale"] is True


def test_nbu_down_without_cache_503(client, nbu_down):
    with SessionLocal() as db:
        db.query(RateSnapshot).delete()
        db.commit()
    assert client.get("/api/rates", headers=ADMIN).status_code == 503


def test_rate_limit_429(client):
    codes = [client.get("/api/usage", headers=ADMIN).status_code for _ in range(32)]
    assert codes[:30] == [200] * 30 and codes[30] == 429
    r = client.get("/api/usage", headers=ADMIN)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1


def test_request_log_records_key(client):
    client.get("/api/watchlist", headers=ADMIN)
    log = client.get("/api/usage", headers=ADMIN).json()
    assert log["recent"][0]["path"] == "/api/usage" or any(x["path"] == "/api/watchlist" for x in log["recent"])
    assert log["key_prefix"] == "rw_test_"


def test_limiter_unit():
    lim = SlidingWindowLimiter(limit=2, window=60)
    assert lim.check("k")[0] and lim.check("k")[0]
    assert lim.check("k")[0] is False
    assert lim.check("other")[0]
