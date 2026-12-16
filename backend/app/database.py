"""SQLAlchemy database engine, session factory, and initialization."""

from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATA_DIR, DB_PATH, UPLOADS_DIR


class Base(DeclarativeBase):
    pass


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


ensure_data_dirs()

SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    ensure_data_dirs()
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    # Lightweight SQLite migration for existing DBs created before market_context_json
    with engine.connect() as conn:
        cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(analyses)")).fetchall()
        }
        if cols and "market_context_json" not in cols:
            conn.execute(
                text("ALTER TABLE analyses ADD COLUMN market_context_json TEXT")
            )
            conn.commit()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
