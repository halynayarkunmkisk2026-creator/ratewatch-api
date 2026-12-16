import os
import tempfile

# Тестова БД і ключ виставляються до імпорту застосунку
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["ADMIN_API_KEY"] = "rw_test_admin_key"
os.environ["RATE_LIMIT_PER_MINUTE"] = "30"

import pytest
from fastapi.testclient import TestClient

from app import nbu
from app.main import app, limiter

ADMIN = {"X-API-Key": "rw_test_admin_key"}


def fake_nbu_rows(date_str="15.12.2026"):
    return [
        {"r030": 840, "txt": "Долар США", "rate": 45.0, "cc": "USD", "exchangedate": date_str},
        {"r030": 978, "txt": "Євро", "rate": 50.0, "cc": "EUR", "exchangedate": date_str},
    ]


@pytest.fixture()
def nbu_ok(monkeypatch):
    async def fake(params):
        rows = fake_nbu_rows()
        if "valcode" in params:
            rows = [r for r in rows if r["cc"] == params["valcode"].upper()]
            d = params["date"]
            for r in rows:
                r = dict(r)
            return [{**r, "exchangedate": f"{d[6:8]}.{d[4:6]}.{d[0:4]}"} for r in rows]
        return fake_nbu_rows()

    monkeypatch.setattr(nbu, "_request", fake)


@pytest.fixture()
def nbu_down(monkeypatch):
    async def fake(params):
        raise nbu.NbuUnavailable("down")

    monkeypatch.setattr(nbu, "_request", fake)


@pytest.fixture()
def client():
    limiter.reset()
    with TestClient(app) as c:
        yield c
