"""Клієнт зовнішнього API НБУ з кешем у БД.

Якщо НБУ недоступний, сервіс віддає останні збережені дані з позначкою
stale=true. Якщо збережених даних немає, повертається 503.
"""
import asyncio
from datetime import date, datetime, timedelta, timezone

import httpx
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .models import RateSnapshot, utcnow


class NbuUnavailable(Exception):
    pass


async def _request(params: dict) -> list:
    try:
        async with httpx.AsyncClient(timeout=settings.nbu_timeout_seconds) as client:
            resp = await client.get(settings.nbu_base_url, params={"json": "", **params})
            resp.raise_for_status()
            return resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise NbuUnavailable(str(exc)) from exc


def _store(db: Session, items: list) -> None:
    """Зберігає (оновлює) курси в кеші."""
    for it in items:
        if not it.get("cc") or it.get("rate") is None:
            continue
        rate_date = datetime.strptime(it["exchangedate"], "%d.%m.%Y").date()
        row = db.scalar(
            select(RateSnapshot).where(
                RateSnapshot.currency == it["cc"], RateSnapshot.rate_date == rate_date
            )
        )
        if row is None:
            row = RateSnapshot(currency=it["cc"], rate_date=rate_date)
            db.add(row)
        row.name = it["txt"]
        row.rate = float(it["rate"])
        row.fetched_at = utcnow()
    db.commit()


def _latest_cached(db: Session) -> list[RateSnapshot]:
    """Останні збережені курси: найновіша дата для кожної валюти."""
    newest = (
        select(RateSnapshot.currency, func.max(RateSnapshot.rate_date).label("d"))
        .group_by(RateSnapshot.currency)
        .subquery()
    )
    q = select(RateSnapshot).join(
        newest, (RateSnapshot.currency == newest.c.currency) & (RateSnapshot.rate_date == newest.c.d)
    )
    return list(db.scalars(q.order_by(RateSnapshot.currency)))


def _cache_is_fresh(rows: list[RateSnapshot]) -> bool:
    if not rows:
        return False
    newest_fetch = max(r.fetched_at for r in rows)
    return utcnow() - newest_fetch < timedelta(seconds=settings.nbu_cache_ttl_seconds)


async def get_latest(db: Session) -> tuple[list[RateSnapshot], bool]:
    """Поточні курси. Повертає (курси, stale)."""
    cached = _latest_cached(db)
    if _cache_is_fresh(cached):
        return cached, False
    try:
        _store(db, await _request({}))
        return _latest_cached(db), False
    except NbuUnavailable:
        if cached:
            return cached, True
        raise HTTPException(status_code=503, detail="Зовнішній сервіс НБУ недоступний і кешу немає")


async def get_history(db: Session, code: str, days: int) -> tuple[list[RateSnapshot], bool]:
    """Курс валюти за останні `days` днів. Відсутні дні докачуються з НБУ."""
    code = code.upper()
    today = date.today()
    wanted = [today - timedelta(days=i) for i in range(days)]
    have = {
        r.rate_date
        for r in db.scalars(
            select(RateSnapshot).where(RateSnapshot.currency == code, RateSnapshot.rate_date >= wanted[-1])
        )
    }
    missing = [d for d in wanted if d not in have]
    stale = False
    if missing:
        sem = asyncio.Semaphore(5)

        async def one(d: date):
            async with sem:
                return await _request({"valcode": code, "date": d.strftime("%Y%m%d")})

        results = await asyncio.gather(*(one(d) for d in missing), return_exceptions=True)
        for res in results:
            if isinstance(res, NbuUnavailable):
                stale = True
            elif isinstance(res, list):
                _store(db, res)
    rows = list(
        db.scalars(
            select(RateSnapshot)
            .where(RateSnapshot.currency == code, RateSnapshot.rate_date >= wanted[-1])
            .order_by(RateSnapshot.rate_date)
        )
    )
    if not rows:
        if stale:
            raise HTTPException(status_code=503, detail="Зовнішній сервіс НБУ недоступний і кешу немає")
        raise HTTPException(status_code=404, detail=f"Валюту {code} не знайдено")
    return rows, stale
