"""Connection configuration and initial schema setup."""
from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import inspect
from fastapi import HTTPException
from alembic.migration import MigrationContext
from app.config import get_settings


@lru_cache(maxsize=1)
def engine():
    url = get_settings().database_url
    if url.startswith('postgres://'):
        url = 'postgresql+psycopg://' + url[len('postgres://'):]
    elif url.startswith('postgresql://'):
        url = 'postgresql+psycopg://' + url[len('postgresql://'):]
    return create_engine(url, connect_args={'check_same_thread': False} if url.startswith('sqlite') else {}, pool_pre_ping=True)


def create_schema():
    """Fail closed when the operator has not initialized the database."""
    if not inspect(engine()).has_table('alembic_version'):
        raise HTTPException(status_code=503, detail='Project storage is not initialized. Run database migrations.')
    with engine().connect() as connection:
        if MigrationContext.configure(connection).get_current_revision() != '0003_scopetwin':
            raise HTTPException(status_code=503, detail='Project storage schema is out of date. Run database migrations.')


def session_factory():
    return sessionmaker(bind=engine(), expire_on_commit=False)
