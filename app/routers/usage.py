from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ApiKey, RequestLog
from ..security import get_current_key

router = APIRouter(prefix="/api/usage", tags=["Журнал звернень"])


@router.get("", summary="Журнал моїх звернень та кількість за останню хвилину")
def my_usage(
    limit: int = Query(20, ge=1, le=200), key: ApiKey = Depends(get_current_key), db: Session = Depends(get_db)
):
    logs = db.scalars(
        select(RequestLog).where(RequestLog.key_id == key.id).order_by(RequestLog.id.desc()).limit(limit)
    )
    total = db.scalar(select(func.count()).select_from(RequestLog).where(RequestLog.key_id == key.id))
    return {
        "key_prefix": key.prefix,
        "total_requests": total,
        "recent": [
            {"time": l.created_at, "method": l.method, "path": l.path, "status": l.status} for l in logs
        ],
    }
