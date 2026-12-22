"""
Database connection.

SQLAlchemy lets us work with database rows as Python objects instead of
writing SQL by hand. `engine` is the connection to the database file, and a
`Session` is one "conversation" with the database (usually one per request).
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config


class Base(DeclarativeBase):
    """Every table class in models.py inherits from this."""


def make_engine(url: str):
    if url.startswith("sqlite:///"):
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False lets FastAPI use the SQLite connection from worker threads.
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    # Hosting companies write "postgres://..." but SQLAlchemy also wants the driver's name.
    if url.startswith(("postgres://", "postgresql://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    # pool_pre_ping checks that an old connection still works before we use it.
    engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)

    if url.startswith("sqlite"):
        # SQLite ignores foreign keys unless we switch them on for every connection.
        @event.listens_for(engine, "connect")
        def _on_connect(dbapi_conn, _record):
            dbapi_conn.execute("PRAGMA foreign_keys = ON")

    return engine


engine = make_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def create_tables(bind=None):
    # Importing models registers all tables on Base before we create them.
    from . import models  # noqa: F401

    Base.metadata.create_all(bind or engine)


def get_db():
    """
    FastAPI "dependency": gives each request its own session and always
    closes it afterwards, even if the request fails.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
