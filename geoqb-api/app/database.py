"""Database configuration and session management."""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator

from app.config import get_settings

settings = get_settings()

# Create SQLAlchemy engine. Parameter values (e-mail addresses, password hashes,
# uploaded points) stay out of the SQL log that DEBUG turns on, and out of error
# messages, which can end up in a layer's error_message.
engine_kwargs = {"pool_pre_ping": True, "echo": settings.DEBUG, "hide_parameters": True}
if settings.DATABASE_URL.startswith("sqlite"):
    # SQLite (used in tests) has no connection pool to size.
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
    engine_kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW

engine = create_engine(settings.DATABASE_URL, **engine_kwargs)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create base class for models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency function to get database session.

    Usage:
        @app.get("/items/")
        def read_items(db: Session = Depends(get_db)):
            return db.query(Item).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database by creating all tables."""
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
