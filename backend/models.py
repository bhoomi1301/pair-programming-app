from datetime import datetime, timezone
from typing import Optional, Any, Dict
from sqlalchemy import Column, String, Text, DateTime, func, event
from sqlalchemy.orm import Mapped, mapped_column, declarative_base, Session
from sqlalchemy.ext.declarative import declared_attr
from .database import Base

class TimestampMixin:
    """Mixin that adds created_at and updated_at timestamps to models."""
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
        comment="When the record was created"
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        index=True,
        comment="When the record was last updated"
    )
    
@declared_attr
def __tablename__(cls) -> str:
    """Generate table name automatically.
    
    Converts CamelCase class name to snake_case table name.
    """
    return ''.join(['_'+i.lower() if i.isupper() else i for i in cls.__name__]).lstrip('_')

def to_dict(self) -> Dict[str, Any]:
    """Convert model instance to dictionary."""
    return {
        column.name: getattr(self, column.name)
        if not isinstance(getattr(self, column.name), datetime)
        else getattr(self, column.name).isoformat()
        for column in self.__table__.columns
    }

class Room(TimestampMixin, Base):
    """
    Room model representing a collaborative editing session.
    
    Attributes:
        id: Unique identifier (UUID) for the room
        code: The current code content in the room
        created_at: When the room was created
        updated_at: When the room was last updated
    """
    
    id: Mapped[str] = mapped_column(
        String(36),  # UUID length
        primary_key=True,
        index=True,
        comment="Unique identifier for the room"
    )
    
    code: Mapped[str] = mapped_column(
        Text,
        default="",
        nullable=False,
        comment="The current code content of the room"
    )
    
    def __repr__(self) -> str:
        return f"<Room(id={self.id}, updated_at={self.updated_at.isoformat()})>"
    
    def to_dict(self) -> dict:
        """Convert the model to a dictionary for JSON serialization."""
        return {
            'id': self.id,
            'code': self.code,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
