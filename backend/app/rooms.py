import secrets
import string

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import RoomDB
from .game import game_manager
from .schemas import SubmitAnswerRequest
from .websocket_manager import (
    manager,
    start_room_timer,
    stop_room_timer
)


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

# Запуск игры
@router.post("/api/rooms/{room_code}/start")
async def start_room(
    room_code: str,
    db: Session = Depends(get_db)
):
    try:
        # Запускаем игру и получаем первый вопрос
        result = game_manager.start_game(db, room_code)

    except ValueError as error:
        error_code = str(error)

        if error_code == "ROOM_NOT_FOUND":
            raise HTTPException(status_code=404, detail=error_code)

        raise HTTPException(status_code=400, detail=error_code)

    # Отправляем первый вопрос всем участникам комнаты
    await manager.broadcast(
        room_code.strip().upper(),
        {
            "event": "GAME_STARTED",
            **result
        }
    )

    # Запускаем таймер первого вопроса
    await start_room_timer(room_code)

    return result


# Переход к следующему вопросу
@router.post("/api/rooms/{room_code}/next")
async def next_room_question(
    room_code: str,
    db: Session = Depends(get_db)
):
    try:
        # Переключаем вопрос
        result = game_manager.next_question(db, room_code)

    except ValueError as error:
        error_code = str(error)

        if error_code == "ROOM_NOT_FOUND":
            raise HTTPException(status_code=404, detail=error_code)

        raise HTTPException(status_code=400, detail=error_code)

    # Если вопросы закончились — отправляем событие завершения
    if result["status"] == "finished":

        # Останавливаем таймер комнаты
        await stop_room_timer(room_code)

        await manager.broadcast(
            room_code.strip().upper(),
            {
                "event": "GAME_FINISHED",
                **result
            }
        )

    else:
        await manager.broadcast(
            room_code.strip().upper(),
            {
                "event": "NEXT_QUESTION",
                **result
            }
        )
        # Запускаем таймер нового вопроса
        await start_room_timer(room_code)

    return result

# Отправка ответа игроком
@router.post("/api/rooms/{room_code}/answers")
def submit_player_answer(
    room_code: str,
    answer_data: SubmitAnswerRequest,
    db: Session = Depends(get_db)
):
    try:
        result = game_manager.submit_answer(
            db=db,
            room_code=room_code,
            player_id=answer_data.player_id,
            question_id=answer_data.question_id,
            option_id=answer_data.option_id
        )

        return result

    except ValueError as error:
        error_code = str(error)

        if error_code == "ROOM_NOT_FOUND":
            raise HTTPException(status_code=404, detail=error_code)

        if error_code in [
            "PLAYER_NOT_FOUND",
            "QUESTION_NOT_FOUND",
            "OPTION_NOT_FOUND"
        ]:
            raise HTTPException(status_code=404, detail=error_code)

        raise HTTPException(status_code=400, detail=error_code)