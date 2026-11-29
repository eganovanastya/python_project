from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    UniqueConstraint
)

from .database import Base


# Таблица игровых комнат
class RoomDB(Base):
    __tablename__ = "rooms"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    code = Column(
        String(6),
        unique=True,
        nullable=False,
        index=True
    )

    status = Column(
        String(20),
        default="waiting",
        nullable=False
    )


# Таблица участников
class PlayerDB(Base):
    __tablename__ = "players"

    __table_args__ = (
        UniqueConstraint(
            "room_id",
            "name",
            name="uq_player_room_name"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    name = Column(
        String(50),
        nullable=False
    )

    room_id = Column(
        Integer,
        ForeignKey("rooms.id"),
        nullable=False
    )

    is_connected = Column(
        Boolean,
        default=True,
        nullable=False
    )