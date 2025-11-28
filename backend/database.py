import logging
from typing import Generator, Optional
from datetime import datetime
from sqlalchemy import create_engine, inspect, event, text, func
from sqlalchemy.orm import sessionmaker, Session, scoped_session, declarative_base
from sqlalchemy.exc import SQLAlchemyError, OperationalError
from sqlalchemy.pool import QueuePool
import time

from .config import settings

logger = logging.getLogger(__name__)

# -----------------------------
# Database Configuration
# -----------------------------
is_sqlite = settings.DATABASE_URI.startswith("sqlite")
connect_args = {}
if is_sqlite:
    connect_args.update({
        "check_same_thread": False,
        "timeout": 30,
        "isolation_level": "IMMEDIATE"
    })

engine = create_engine(
    settings.DATABASE_URI,
    poolclass=QueuePool,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    pool_pre_ping=True,
    connect_args=connect_args,
    future=True
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False,
    future=True
)

ScopedSession = scoped_session(SessionLocal)
Base = declarative_base()

def init_db():
    """Initialize database tables if they don't exist."""
    max_retries = 5
    retry_delay = 2
    for attempt in range(max_retries):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))  # Proper text()
                inspector = inspect(engine)
                existing_tables = inspector.get_table_names()
                if 'rooms' not in existing_tables:
                    logger.info("Creating database tables...")
                    Base.metadata.create_all(bind=engine)
                    logger.info("Database tables created successfully")
                else:
                    logger.debug("Database tables already exist")
            return
        except OperationalError as e:
            if "database is locked" in str(e).lower() and attempt < max_retries - 1:
                logger.warning(f"Database locked, retrying in {retry_delay}s (Attempt {attempt+1}/{max_retries})")
                time.sleep(retry_delay)
                retry_delay *= 2
                continue
            logger.error(f"Database operational error: {e}")
            raise
        except Exception as e:
            logger.error(f"Error initializing database: {e}", exc_info=True)
            raise
    raise RuntimeError("Failed to initialize database after multiple retries")

def get_db() -> Generator[Session, None, None]:
    db: Optional[Session] = None
    try:
        db = ScopedSession()
        yield db
        db.commit()
    except SQLAlchemyError as e:
        logger.error(f"Database error: {e}", exc_info=True)
        if db:
            db.rollback()
        raise
    except Exception as e:
        logger.error(f"Unexpected database error: {e}", exc_info=True)
        if db:
            db.rollback()
        raise
    finally:
        if db:
            db.close()

# -----------------------------
# Room Operations
# -----------------------------
def create_room_in_db(room_id: str) -> bool:
    from .models import Room
    with get_db() as db:
        try:
            if db.query(Room).filter(Room.id == room_id).first():
                logger.warning(f"Room {room_id} already exists")
                return False
            room = Room(id=room_id, code="")
            db.add(room)
            db.commit()
            logger.info(f"Created new room: {room_id}")
            return True
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Error creating room {room_id}: {e}")
            return False

def get_room_code(room_id: str) -> str:
    from .models import Room
    with get_db() as db:
        try:
            room = db.query(Room).filter(Room.id == room_id).first()
            return room.code if room else ""
        except SQLAlchemyError as e:
            logger.error(f"Error getting code for room {room_id}: {e}")
            return ""

def save_room_code(room_id: str, code: str) -> bool:
    from .models import Room
    with get_db() as db:
        try:
            room = db.query(Room).filter(Room.id == room_id).first()
            if not room:
                room = Room(id=room_id, code=code)
                db.add(room)
            else:
                room.code = code
                room.updated_at = func.now()
            db.commit()
            logger.debug(f"Saved code for room {room_id}")
            return True
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Error saving code for room {room_id}: {e}")
            return False

# -----------------------------
# Connection Pool Event Listeners
# -----------------------------
@event.listens_for(engine, 'checkout')
def receive_checkout(dbapi_connection, connection_record, connection_proxy):
    logger.debug("Connection checked out from pool")

@event.listens_for(engine, 'checkin')
def receive_checkin(dbapi_connection, connection_record):
    logger.debug("Connection returned to pool")
