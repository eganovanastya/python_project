from datetime import datetime
from typing import List, Optional
from sqlalchemy.orm import Session

from ..models import QuestionDB, AnswerOptionDB
from ..time_utils import utc_to_iso


def load_and_validate_options(db: Session, question: QuestionDB) -> List[AnswerOptionDB]:
    """
    Получает варианты ответа и проверяет, что вопрос корректный.
    У каждого вопроса должно быть:
    - не менее двух вариантов ответа;
    - ровно один правильный вариант;
    - положительное время на ответ.
    """
    if question.duration_seconds is None or question.duration_seconds <= 0:
        raise ValueError("INVALID_QUESTION_DURATION")

    options = (
        db.query(AnswerOptionDB)
        .filter(AnswerOptionDB.question_id == question.id)
        .order_by(AnswerOptionDB.position)
        .all()
    )

    correct_answers = sum(1 for option in options if option.is_correct)

    if len(options) < 2 or correct_answers != 1:
        raise ValueError("INVALID_CORRECT_OPTIONS")

    return options


def prepare_question(
    db: Session,
    question: QuestionDB,
    ends_at: datetime,
    options: Optional[List[AnswerOptionDB]] = None,
) -> dict:
    """
    Подготавливает данные вопроса для отправки участникам.
    Участникам не отправляется информация о том, какой вариант правильный.
    """
    if options is None:
        options = load_and_validate_options(db, question)

    return {
        "question_id": question.id,
        "number": question.position,
        "text": question.text,
        "duration_seconds": question.duration_seconds,
        "ends_at": utc_to_iso(ends_at),
        "options": [
            {
                "id": option.id,
                "text": option.text,
            }
            for option in options
        ],
    }