import secrets
import string

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import RoomDB


router = APIRouter()


# Генерация уникального кода комнаты
def generate_room_code(db: Session, length=6):
    characters = string.ascii_uppercase + string.digits

    for _ in range(10):
        code = ''.join(
            secrets.choice(characters)
            for _ in range(length)
        )

        existing_room = db.query(RoomDB).filter(
            RoomDB.code == code
        ).first()

        if existing_room is None:
            return code

    raise HTTPException(
        status_code=503,
        detail="Не удалось сгенерировать код комнаты"
    )


# Создание новой комнаты
@router.post("/api/rooms")
def create_room(db: Session = Depends(get_db)):

    room_code = generate_room_code(db)

    new_room = RoomDB(
        code=room_code,
        status="waiting"
    )

    db.add(new_room)
    db.commit()
    db.refresh(new_room)

    return {
        "room_code": new_room.code,
        "status": new_room.status
    }