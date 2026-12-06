from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..time_utils import utc_now
from ..models import RoomDB, PlayerDB, QuestionDB, AnswerOptionDB, AnswerDB


def submit_answer(
    db: Session,
    room_code: str,
    player_id: int,
    question_id: int,
    option_id: int,
) -> dict:
    """
    Принимает ответ игрока. Проверяет всё: время, игрока, вопрос, вариант, дубликаты.
    """
    # 1. Находим комнату
    room = db.query(RoomDB).filter(RoomDB.code == room_code.upper()).first()
    if room is None:
        raise ValueError("ROOM_NOT_FOUND")

    # 2. Проверяем, что игра запущена
    if room.status != "active":
        raise ValueError("GAME_NOT_ACTIVE")

    # 3. Проверяем, что вопрос является текущим
    if room.current_question_id != question_id:
        raise ValueError("QUESTION_NOT_CURRENT")

    # 4. Проверяем наличие времени окончания вопроса
    if room.question_ends_at is None:
        raise ValueError("QUESTION_END_TIME_NOT_SET")

    # 5. Проверяем, что время на ответ не закончилось
    now = utc_now()
    if now >= room.question_ends_at:
        raise ValueError("QUESTION_TIME_EXPIRED")

    # 6. Проверяем существование игрока в комнате
    player = db.query(PlayerDB).filter(
        PlayerDB.id == player_id,
        PlayerDB.room_id == room.id,
    ).first()
    if player is None:
        raise ValueError("PLAYER_NOT_FOUND")

    # 7. Проверяем существование вопроса
    question = db.query(QuestionDB).filter(
        QuestionDB.id == question_id,
        QuestionDB.quiz_id == room.quiz_id,
    ).first()
    if question is None:
        raise ValueError("QUESTION_NOT_FOUND")

    # 8. Проверяем, что выбранный вариант относится к вопросу
    option = db.query(AnswerOptionDB).filter(
        AnswerOptionDB.id == option_id,
        AnswerOptionDB.question_id == question.id,
    ).first()
    if option is None:
        raise ValueError("OPTION_NOT_FOUND")

    # 9. Проверяем, не отвечал ли игрок раньше
    existing_answer = db.query(AnswerDB).filter(
        AnswerDB.player_id == player_id,
        AnswerDB.question_id == question_id,
    ).first()
    if existing_answer is not None:
        raise ValueError("ANSWER_ALREADY_SUBMITTED")

    # 10. Сохраняем ответ
    answer = AnswerDB(
        player_id=player_id,
        question_id=question_id,
        option_id=option_id,
        is_correct=option.is_correct,
        submitted_at=now,
    )
    db.add(answer)

    try:
        db.commit()
        db.refresh(answer)
    except IntegrityError:
        db.rollback()
        raise ValueError("ANSWER_ALREADY_SUBMITTED")

    return {
        "message": "ANSWER_SUBMITTED",
        "question_id": question_id,
        "is_correct": option.is_correct,
    }


def has_player_answered(db: Session, player_id: int, question_id: int) -> bool:
    """
    Проверяет, давал ли игрок ответ на этот вопрос.
    Нужно для переподключения — чтобы фронт сразу заблокировал кнопки.
    """
    return (
        db.query(AnswerDB)
        .filter(
            AnswerDB.player_id == player_id,
            AnswerDB.question_id == question_id,
        )
        .first()
        is not None
    )