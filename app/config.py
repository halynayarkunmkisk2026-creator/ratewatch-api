from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Налаштування читаються зі змінних середовища та файлу .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_version: str = "1.0.0"
    admin_api_key: str = ""
    database_url: str = "sqlite:///./ratewatch.db"
    rate_limit_per_minute: int = 60
    nbu_base_url: str = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange"
    nbu_cache_ttl_seconds: int = 300
    nbu_timeout_seconds: float = 8.0


settings = Settings()
