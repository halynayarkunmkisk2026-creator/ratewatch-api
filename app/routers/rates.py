from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import nbu
from ..database import get_db
from ..schemas import RateOut, RatesResponse
from ..security import get_current_key

router = APIRouter(prefix="/api/rates", tags=["Курси НБУ"], dependencies=[Depends(get_current_key)])


def _out(r) -> RateOut:
    return RateOut(currency=r.currency, name=r.name, rate=r.rate, rate_date=r.rate_date)


@router.get("", response_model=RatesResponse, summary="Поточні курси всіх валют")
async def all_rates(db: Session = Depends(get_db)):
    rows, stale = await nbu.get_latest(db)
    return RatesResponse(stale=stale, count=len(rows), rates=[_out(r) for r in rows])


@router.get("/convert", summary="Конвертація суми між валютами")
async def convert(
    from_: str = Query(alias="from", min_length=3, max_length=3, examples=["USD"]),
    to: str = Query(min_length=3, max_length=3, examples=["UAH"]),
    amount: float = Query(gt=0, examples=[100]),
    db: Session = Depends(get_db),
):
    rows, stale = await nbu.get_latest(db)
    table = {r.currency: r.rate for r in rows}
    table["UAH"] = 1.0
    src, dst = from_.upper(), to.upper()
    for code in (src, dst):
        if code not in table:
            raise HTTPException(status_code=404, detail=f"Валюту {code} не знайдено")
    result = amount * table[src] / table[dst]
    return {"from": src, "to": dst, "amount": amount, "result": round(result, 4), "stale": stale}


@router.get("/{code}", response_model=RateOut, summary="Курс однієї валюти")
async def one_rate(code: str, db: Session = Depends(get_db)):
    rows, _ = await nbu.get_latest(db)
    for r in rows:
        if r.currency == code.upper():
            return _out(r)
    raise HTTPException(status_code=404, detail=f"Валюту {code.upper()} не знайдено")


@router.get("/{code}/history", summary="Історія курсу за N днів")
async def history(code: str, days: int = Query(7, ge=1, le=60), db: Session = Depends(get_db)):
    rows, stale = await nbu.get_history(db, code, days)
    return {"currency": code.upper(), "days": days, "stale": stale, "points": [_out(r) for r in rows]}


@router.get("/{code}/stats", summary="Статистика курсу за N днів")
async def stats(code: str, days: int = Query(30, ge=2, le=60), db: Session = Depends(get_db)):
    rows, stale = await nbu.get_history(db, code, days)
    values = [r.rate for r in rows]
    first, last = values[0], values[-1]
    return {
        "currency": code.upper(),
        "days": days,
        "points": len(values),
        "min": min(values),
        "max": max(values),
        "avg": round(sum(values) / len(values), 4),
        "first": first,
        "last": last,
        "change_percent": round((last - first) / first * 100, 3),
        "stale": stale,
    }
