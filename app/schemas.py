from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class KeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Мобільний застосунок"])
    role: Literal["admin", "user"] = "user"


class KeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    role: str
    prefix: str
    revoked: bool
    created_at: datetime


class KeyCreated(KeyOut):
    api_key: str = Field(description="Повний ключ. Показується лише один раз")


class WatchBase(BaseModel):
    currency: str = Field(min_length=3, max_length=3, examples=["USD"])
    direction: Literal["above", "below"] = Field(description="above: курс вище порогу; below: нижче")
    threshold: float = Field(gt=0, examples=[45.5])
    note: Optional[str] = Field(default=None, max_length=200)

    @field_validator("currency")
    @classmethod
    def upper(cls, v: str) -> str:
        v = v.upper()
        if not v.isalpha():
            raise ValueError("Код валюти має складатися з літер")
        return v


class WatchCreate(WatchBase):
    pass


class WatchUpdate(BaseModel):
    direction: Optional[Literal["above", "below"]] = None
    threshold: Optional[float] = Field(default=None, gt=0)
    note: Optional[str] = Field(default=None, max_length=200)


class WatchOut(WatchBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class RateOut(BaseModel):
    currency: str
    name: str
    rate: float
    rate_date: date


class RatesResponse(BaseModel):
    source: str = "НБУ (bank.gov.ua)"
    stale: bool = Field(description="true, якщо НБУ недоступний і віддано збережені дані")
    count: int
    rates: list[RateOut]


class AlertOut(BaseModel):
    item: WatchOut
    current_rate: Optional[float]
    rate_date: Optional[date]
    triggered: bool
