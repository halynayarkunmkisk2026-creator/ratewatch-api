import hashlib
import os
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .config import settings
from .database import Base, SessionLocal, engine
from .models import ApiKey, RequestLog
from .ratelimit import SlidingWindowLimiter
from .routers import keys, rates, usage, watchlist
from .security import hash_key

BASE_DIR = Path(__file__).resolve().parent
limiter = SlidingWindowLimiter(limit=settings.rate_limit_per_minute)


def detect_git_hash() -> str:
    """Хеш коміту визначається автоматично: GIT_COMMIT з середовища або `git rev-parse`."""
    if os.environ.get("GIT_COMMIT"):
        return os.environ["GIT_COMMIT"]
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=BASE_DIR, capture_output=True, text=True, timeout=3, check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


GIT_HASH = detect_git_hash()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    # Початковий ключ адміністратора береться зі змінної ADMIN_API_KEY
    if settings.admin_api_key:
        with SessionLocal() as db:
            h = hash_key(settings.admin_api_key)
            if db.scalar(select(ApiKey).where(ApiKey.key_hash == h)) is None:
                db.add(ApiKey(name="Адміністратор", role="admin", key_hash=h, prefix=settings.admin_api_key[:8]))
                db.commit()
    yield


app = FastAPI(
    title="RateWatch API",
    version=settings.app_version,
    description="REST API для спостереження за офіційними курсами валют НБУ зі списками порогових сповіщень.",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def limit_and_log(request: Request, call_next):
    """Для шляхів /api: обмеження частоти (429) та запис у журнал."""
    if not request.url.path.startswith("/api"):
        return await call_next(request)

    request.state.key_id = None
    request.state.key_prefix = None
    raw = request.headers.get("x-api-key")
    bucket = hashlib.sha256(raw.encode()).hexdigest() if raw else "ip:" + (request.client.host if request.client else "?")

    allowed, retry_after = limiter.check(bucket)
    if allowed:
        response = await call_next(request)
    else:
        response = JSONResponse(
            {"detail": f"Перевищено ліміт {settings.rate_limit_per_minute} запитів на хвилину"},
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )

    with SessionLocal() as db:
        db.add(
            RequestLog(
                key_id=request.state.key_id,
                key_prefix=request.state.key_prefix,
                method=request.method,
                path=request.url.path,
                status=response.status_code,
            )
        )
        db.commit()
    return response


# Службові маршрути: публічні, без ключа
@app.get("/health", tags=["Службові"], summary="Чи працює сервіс")
def health():
    return {"status": "ok"}


@app.get("/version", tags=["Службові"], summary="Версія застосунку та git-хеш")
def version():
    return {"version": settings.app_version, "git_hash": GIT_HASH}


app.include_router(keys.router)
app.include_router(rates.router)
app.include_router(watchlist.router)
app.include_router(usage.router)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")
