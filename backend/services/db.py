import os
from typing import Generator
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Text, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session


DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "sqlite:///./test.db"  

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Room(Base):
    __tablename__ = "rooms"
    id = Column(String, primary_key=True, index=True)
    code = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

"""Database helpers for rooms."""

def create_room_in_db(room_id: str) -> bool:
    db = SessionLocal()
    try:
        existing = db.query(Room).filter(Room.id == room_id).first()
        if existing:
            return False

        room = Room(id=room_id, code="")
        db.add(room)
        db.commit()
        return True
    finally:
        db.close()

def get_room_code(room_id: str) -> str:
    db = SessionLocal()
    try:
        room = db.query(Room).filter(Room.id == room_id).first()
        return room.code if room else ""
    finally:
        db.close()
        
def save_room_code(room_id: str, code: str):
    db = SessionLocal()
    try:
        room = db.query(Room).filter(Room.id == room_id).first()
        if not room:
            room = Room(id=room_id, code=code)
            db.add(room)
        else:
            room.code = code
            room.updated_at = datetime.utcnow()
        db.commit()
    finally:
        db.close()
