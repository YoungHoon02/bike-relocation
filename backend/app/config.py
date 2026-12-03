from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_db_url: str
    raw_db_url: str
    frontend_origin: str = "http://localhost:5173"
    cookie_secure: bool = False
    upload_dir: Path = Path("storage/uploads")
    upload_max_bytes: int = 20 * 1024 * 1024
    session_hours: int = 8
    log_level: str = "INFO"

    @property
    def upload_path(self) -> Path:
        return self.upload_dir if self.upload_dir.is_absolute() else BASE_DIR / self.upload_dir


@lru_cache
def get_settings() -> Settings:
    return Settings()
