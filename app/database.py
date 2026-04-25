from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def ensure_compatible_schema() -> None:
    if not settings.database_url.startswith("sqlite"):
        return

    with engine.connect() as conn:
        inspector = inspect(conn)
        if "security_events" in inspector.get_table_names():
            columns = {c["name"] for c in inspector.get_columns("security_events")}
            if "source_ip" not in columns:
                conn.execute(text("ALTER TABLE security_events ADD COLUMN source_ip VARCHAR(64)"))
                conn.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
