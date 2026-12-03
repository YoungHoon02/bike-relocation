from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


def make_engine(url: str, **kwargs) -> Engine:
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=3600, **kwargs)

    @event.listens_for(engine, "connect")
    def _set_time_zone(dbapi_conn, _record):
        with dbapi_conn.cursor() as cur:
            cur.execute("SET time_zone = '+09:00'")

    return engine


@lru_cache
def app_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(make_engine(get_settings().app_db_url), expire_on_commit=False)


@lru_cache
def raw_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(make_engine(get_settings().raw_db_url), expire_on_commit=False)


def get_app_db() -> Iterator[Session]:
    with app_sessionmaker()() as db:
        yield db


def get_raw_db() -> Iterator[Session]:
    with raw_sessionmaker()() as db:
        yield db
