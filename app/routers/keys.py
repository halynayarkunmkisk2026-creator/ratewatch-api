from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ApiKey
from ..schemas import KeyCreate, KeyCreated, KeyOut
from ..security import generate_key, hash_key, require_admin

router = APIRouter(prefix="/api/keys", tags=["Ключі (admin)"], dependencies=[Depends(require_admin)])


@router.post("", response_model=KeyCreated, status_code=201, summary="Створити API-ключ")
def create_key(body: KeyCreate, db: Session = Depends(get_db)):
    raw = generate_key()
    key = ApiKey(name=body.name, role=body.role, key_hash=hash_key(raw), prefix=raw[:8])
    db.add(key)
    db.commit()
    return KeyCreated(**KeyOut.model_validate(key).model_dump(), api_key=raw)


@router.get("", response_model=list[KeyOut], summary="Перелік ключів")
def list_keys(db: Session = Depends(get_db)):
    return list(db.scalars(select(ApiKey).order_by(ApiKey.id)))


@router.delete("/{key_id}", status_code=204, summary="Відкликати ключ")
def revoke_key(key_id: int, db: Session = Depends(get_db)):
    key = db.get(ApiKey, key_id)
    if key is None:
        raise HTTPException(status_code=404, detail="Ключ не знайдено")
    key.revoked = True
    db.commit()
