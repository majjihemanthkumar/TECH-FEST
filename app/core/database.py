from datetime import datetime, timezone
from sqlalchemy import create_engine, event, DateTime, func
from sqlalchemy.orm import declarative_base, sessionmaker, Session, Mapped, mapped_column
from app.core.config import settings

# Configure engine with connection pooling and dialect-specific parameters
if settings.is_sqlite:
    engine = create_engine(
        settings.normalized_database_url,
        connect_args={"check_same_thread": False},
        echo=settings.DEBUG and settings.APP_ENV == "development"
    )

    # Enforce SQLite foreign key constraints
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

else:
    engine = create_engine(
        settings.normalized_database_url,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        echo=False
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


class TimestampMixin:
    """
    Universal Timestamp Mixin (ADR-06).
    Enforces timezone-aware UTC created_at and updated_at timestamps across all models.
    """
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        nullable=True,
        doc="Timestamp (UTC) when record was originally created."
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=True,
        doc="Timestamp (UTC) when record was last updated."
    )


def get_db():
    """Dependency that provides a database session per request."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
