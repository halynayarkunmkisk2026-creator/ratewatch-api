from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ApiKey(Base):
    """API-ключ. У базі зберігається лише SHA-256 хеш, а не сам ключ."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(10), default="user")  # admin | user
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    prefix: Mapped[str] = mapped_column(String(8))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    watch_items: Mapped[list["WatchItem"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class WatchItem(Base):
    """Елемент списку спостереження: сповістити, коли курс перетне поріг."""

    __tablename__ = "watch_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    key_id: Mapped[int] = mapped_column(ForeignKey("api_keys.id", ondelete="CASCADE"), index=True)
    currency: Mapped[str] = mapped_column(String(3))
    direction: Mapped[str] = mapped_column(String(5))  # above | below
    threshold: Mapped[float] = mapped_column(Float)
    note: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    owner: Mapped[ApiKey] = relationship(back_populates="watch_items")


class RateSnapshot(Base):
    """Кеш курсу НБУ: одна валюта на одну дату."""

    __tablename__ = "rate_snapshots"
    __table_args__ = (UniqueConstraint("currency", "rate_date", name="uq_currency_date"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), index=True)
    name: Mapped[str] = mapped_column(String(100))
    rate: Mapped[float] = mapped_column(Float)
    rate_date: Mapped[date] = mapped_column(Date, index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RequestLog(Base):
    """Журнал звернень до API: хто, коли і до якого ендпоінта."""

    __tablename__ = "request_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    key_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    key_prefix: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(String(200))
    status: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
