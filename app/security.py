import hashlib
import secrets

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .models import ApiKey


# Оголошення схеми безпеки: у Swagger з'являється кнопка Authorize для X-API-Key
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="API-ключ")


def hash_key(raw_key: str) -> str:
    """SHA-256 від ключа. Ключі мають високу ентропію, тому соль не потрібна."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_key() -> str:
    return "rw_" + secrets.token_urlsafe(32)


def get_current_key(
    request: Request,
    x_api_key: str = Security(api_key_header),
    db: Session = Depends(get_db),
) -> ApiKey:
    """Автентифікація: без ключа, з невідомим або відкликаним ключем відповідь 401."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Потрібен заголовок X-API-Key")
    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(x_api_key)))
    if key is None or key.revoked:
        raise HTTPException(status_code=401, detail="Недійсний API-ключ")
    # Запам'ятовуємо, хто звертався: використає middleware для журналу
    request.state.key_id = key.id
    request.state.key_prefix = key.prefix
    return key


def require_admin(key: ApiKey = Depends(get_current_key)) -> ApiKey:
    """Авторизація: ключ розпізнано, але роль не admin, тому 403."""
    if key.role != "admin":
        raise HTTPException(status_code=403, detail="Потрібні права адміністратора")
    return key
