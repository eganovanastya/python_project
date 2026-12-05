import asyncio
import secrets
import string
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import RoomDB, PlayerDB, AnswerDB
from ..game import game_manager
from ..schemas import SubmitAnswerRequest
from ..websocket.connections import manager
from ..websocket.timers import timer_manager
from .errors import handle_game_error

router = APIRouter()


# ---------------- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ----------------

def generate_room_code(db: Session, length: int = 6) -> str:
    """
    Генерирует случайный код комнаты (например, "A3F9K2").
    Пробует до 10 раз, чтобы код точно не повторялся.
    """
    characters = string.ascii_uppercase + string.digits

    for _ in range(10):
        code = "".join(secrets.choice(characters) for _ in range(length))
        if db.query(RoomDB).filter(RoomDB.code == code).first() is None:
            return code

    raise HTTPException(status_code=503, detail="Не удалось сгенерировать код комнаты")


def normalize_code(room_code: str) -> str:
    """
    Приводит код к единому виду: убирает пробелы по краям и делает всё заглавным.
    """
    return room_code.strip().upper()


# ---------------- РОУТЫ (эндпоинты) ----------------

@router.post("/api/rooms")
def create_room(db: Session = Depends(get_db)):
    """Создать новую комнату. Возвращает её код и статус "waiting"."""
    new_room = RoomDB(code=generate_room_code(db), status="waiting")
    db.add(new_room)
    db.commit()
    db.refresh(new_room)
    return {"room_code": new_room.code, "status": new_room.status}


@router.post("/api/rooms/{room_code}/start")
async def start_room(room_code: str, db: Session = Depends(get_db)):
    """Организатор нажимает "Старт" — запускаем игру и рассылаем первый вопрос."""
    room_code = normalize_code(room_code)
    try:
        result = game_manager.start_game(db, room_code)
    except ValueError as error:
        handle_game_error(error)

    # Запускаем таймер (берём ends_at из результата)
    ends_at = datetime.fromisoformat(result["question"]["ends_at"].replace("Z", "+00:00"))
    timer_manager.set_timer(room_code, ends_at)

    await manager.broadcast(room_code, {"event": "GAME_STARTED", **result})
    return result


@router.post("/api/rooms/{room_code}/next")
async def next_room_question(room_code: str, db: Session = Depends(get_db)):
    """Организатор нажимает "Следующий вопрос" — переключаемся или завершаем игру."""
    room_code = normalize_code(room_code)
    try:
        result = game_manager.next_question(db, room_code)
    except ValueError as error:
        handle_game_error(error)

    if result["status"] == "finished":
        timer_manager.stop_timer(room_code)
        await manager.broadcast(room_code, {"event": "GAME_FINISHED", **result})
    else:
        ends_at = datetime.fromisoformat(result["question"]["ends_at"].replace("Z", "+00:00"))
        timer_manager.set_timer(room_code, ends_at)
        await manager.broadcast(room_code, {"event": "NEXT_QUESTION", **result})

    return result


@router.post("/api/rooms/{room_code}/answers")
async def submit_player_answer(
    room_code: str,
    answer_data: SubmitAnswerRequest,
    db: Session = Depends(get_db),
):
    """
    Игрок выбирает вариант ответа — сохраняем его в базу.
    После успешного сохранения оповещаем комнату (нужно организатору).
    """
    room_code = normalize_code(room_code)

    try:
        # Сохраняем ответ в БД
        result = game_manager.submit_answer(
            db=db,
            room_code=room_code,
            player_id=answer_data.player_id,
            question_id=answer_data.question_id,
            option_id=answer_data.option_id,
        )

        # Узнаём имя игрока, чтобы отправить его организатору
        player = db.query(PlayerDB).filter(PlayerDB.id == answer_data.player_id).first()
        player_name = player.name if player else "Неизвестно"

        # Считаем, сколько всего людей уже ответило на этот вопрос
        total_answers = db.query(AnswerDB).filter(
            AnswerDB.question_id == answer_data.question_id
        ).count()

        # Оповещаем комнату (в основном нужно организатору)
        asyncio.create_task(manager.broadcast(room_code, {
            "event": "PLAYER_ANSWERED",
            "player_name": player_name,
            "total_answers": total_answers,
        }))

        return result

    except ValueError as error:
        # Например: "уже ответил", "время вышло", "такого варианта нет"
        handle_game_error(error)