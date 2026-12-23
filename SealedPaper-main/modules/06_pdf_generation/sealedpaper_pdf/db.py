from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings


@lru_cache
def _factory() -> sessionmaker:
    return sessionmaker(create_engine(get_settings().database_url, pool_pre_ping=True),
                        expire_on_commit=False)


def get_session():
    """FastAPI dependency. Override it to share the host application's session."""
    with _factory()() as session:
        yield session
