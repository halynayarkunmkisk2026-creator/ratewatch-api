from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import nbu
from ..database import get_db
from ..models import ApiKey, WatchItem
from ..schemas import AlertOut, WatchCreate, WatchOut, WatchUpdate
from ..security import get_current_key

router = APIRouter(prefix="/api", tags=["Список спостереження"])


def _own(db: Session, key: ApiKey, item_id: int) -> WatchItem:
    """Чужі записи недоступні: відповідаємо 404, а не 403, щоб не розкривати їх існування."""
    item = db.get(WatchItem, item_id)
    if item is None or item.key_id != key.id:
        raise HTTPException(status_code=404, detail="Запис не знайдено")
    return item


@router.post("/watchlist", response_model=WatchOut, status_code=201, summary="Додати валюту до списку")
def create_item(body: WatchCreate, key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)):
    item = WatchItem(key_id=key.id, **body.model_dump())
    db.add(item)
    db.commit()
    return item


@router.get("/watchlist", response_model=list[WatchOut], summary="Мій список спостереження")
def list_items(key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)):
    return list(db.scalars(select(WatchItem).where(WatchItem.key_id == key.id).order_by(WatchItem.id)))


@router.get("/watchlist/{item_id}", response_model=WatchOut, summary="Один запис списку")
def get_item(item_id: int, key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)):
    return _own(db, key, item_id)


@router.put("/watchlist/{item_id}", response_model=WatchOut, summary="Змінити поріг або примітку")
def update_item(
    item_id: int, body: WatchUpdate, key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)
):
    item = _own(db, key, item_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    return item


@router.delete("/watchlist/{item_id}", status_code=204, summary="Видалити запис")
def delete_item(item_id: int, key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)):
    db.delete(_own(db, key, item_id))
    db.commit()


@router.get("/alerts", response_model=list[AlertOut], summary="Спрацювання порогів за поточними курсами")
async def alerts(key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)):
    items = list(db.scalars(select(WatchItem).where(WatchItem.key_id == key.id).order_by(WatchItem.id)))
    if not items:
        return []
    rows, _ = await nbu.get_latest(db)
    table = {r.currency: r for r in rows}
    result = []
    for it in items:
        r = table.get(it.currency)
        triggered = bool(r) and (r.rate > it.threshold if it.direction == "above" else r.rate < it.threshold)
        result.append(
            AlertOut(item=it, current_rate=r.rate if r else None, rate_date=r.rate_date if r else None, triggered=triggered)
        )
    return result
