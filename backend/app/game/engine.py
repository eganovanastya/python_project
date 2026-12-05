from datetime import datetime, timedelta
from typing import List
from sqlalchemy.orm import Session

from ..models import RoomDB, QuizDB, QuestionDB, AnswerOptionDB
from ..time_utils import utc_now
from .questions import load_and_validate_options, prepare_question


class GameManager:
    """Основная логика игры: старт, следующий вопрос, завершение."""

    # -----------------------------------------------------------------------
    # Вспомогательные методы
    # -----------------------------------------------------------------------

    def _get_room(self, db: Session, room_code: str) -> RoomDB:
        """Находит комнату по коду."""
        room = db.query(RoomDB).filter(RoomDB.code == room_code.upper()).first()
        if room is None:
            raise ValueError("ROOM_NOT_FOUND")
        return room

    def _finish_room(self, db: Session, room: RoomDB) -> dict:
        """Завершает игру в комнате."""
        try:
            now = utc_now()
            room.status = "finished"
            room.finished_at = now
            room.question_ends_at = now
            db.commit()
            db.refresh(room)
        except Exception:
            db.rollback()
            raise

        return {
            "room_code": room.code,
            "status": room.status,
            "message": "GAME_FINISHED",
        }

    # -----------------------------------------------------------------------
    # Публичные методы
    # -----------------------------------------------------------------------

    def start_game(self, db: Session, room_code: str) -> dict:
        """Запускает игру в комнате."""
        try:
            room = self._get_room(db, room_code)

            if room.status != "waiting":
                raise ValueError("ROOM_NOT_WAITING")

            # Получаем викторину
            if room.quiz_id is None:
                quiz = db.query(QuizDB).order_by(QuizDB.id).first()
            else:
                quiz = db.query(QuizDB).filter(QuizDB.id == room.quiz_id).first()

            if quiz is None:
                raise ValueError("QUIZ_NOT_FOUND")

            # Находим первый вопрос
            question = (
                db.query(QuestionDB)
                .filter(QuestionDB.quiz_id == quiz.id)
                .order_by(QuestionDB.position)
                .first()
            )
            if question is None:
                raise ValueError("QUESTIONS_NOT_FOUND")

            # Проверяем варианты
            options = load_and_validate_options(db, question)

            # Рассчитываем время
            now = utc_now()
            question_ends_at = now + timedelta(seconds=question.duration_seconds)

            # Обновляем комнату
            room.quiz_id = quiz.id
            room.status = "active"
            room.current_question_id = question.id
            room.started_at = now
            room.question_started_at = now
            room.question_ends_at = question_ends_at
            db.commit()
            db.refresh(room)

        except Exception:
            db.rollback()
            raise

        return {
            "room_code": room.code,
            "status": room.status,
            "question": prepare_question(db, question, question_ends_at, options),
        }

    def next_question(self, db: Session, room_code: str) -> dict:
        """Переключает игру на следующий вопрос."""
        try:
            room = self._get_room(db, room_code)

            if room.status != "active":
                raise ValueError("GAME_NOT_ACTIVE")

            if room.quiz_id is None:
                raise ValueError("QUIZ_NOT_FOUND")

            if room.current_question_id is None:
                raise ValueError("CURRENT_QUESTION_NOT_FOUND")

            # Получаем текущий вопрос
            current_question = (
                db.query(QuestionDB)
                .filter(
                    QuestionDB.id == room.current_question_id,
                    QuestionDB.quiz_id == room.quiz_id,
                )
                .first()
            )
            if current_question is None:
                raise ValueError("CURRENT_QUESTION_NOT_FOUND")

            # Ищем следующий вопрос
            next_question = (
                db.query(QuestionDB)
                .filter(
                    QuestionDB.quiz_id == room.quiz_id,
                    QuestionDB.position > current_question.position,
                )
                .order_by(QuestionDB.position)
                .first()
            )

            # Если следующего вопроса нет — завершаем игру
            if next_question is None:
                return self._finish_room(db, room)

            # Проверяем новый вопрос
            options = load_and_validate_options(db, next_question)

            # Рассчитываем время
            now = utc_now()
            question_ends_at = now + timedelta(seconds=next_question.duration_seconds)

            # Обновляем комнату
            room.current_question_id = next_question.id
            room.question_started_at = now
            room.question_ends_at = question_ends_at
            db.commit()
            db.refresh(room)

        except Exception:
            db.rollback()
            raise

        return {
            "room_code": room.code,
            "status": room.status,
            "question": prepare_question(db, next_question, question_ends_at, options),
        }

    def finish_game(self, db: Session, room_code: str) -> dict:
        """Публичный метод для завершения игры."""
        room = self._get_room(db, room_code)
        if room.status != "active":
            raise ValueError("GAME_NOT_ACTIVE")
        return self._finish_room(db, room)

    def get_current_question(self, db: Session, room: RoomDB) -> dict:
        """Получает текущий вопрос комнаты (для переподключения)."""
        if room.status != "active":
            raise ValueError("GAME_NOT_ACTIVE")

        if room.quiz_id is None or room.current_question_id is None:
            raise ValueError("CURRENT_QUESTION_NOT_FOUND")

        question = (
            db.query(QuestionDB)
            .filter(
                QuestionDB.id == room.current_question_id,
                QuestionDB.quiz_id == room.quiz_id,
            )
            .first()
        )
        if question is None:
            raise ValueError("CURRENT_QUESTION_NOT_FOUND")

        if room.question_ends_at is None:
            raise ValueError("QUESTION_END_TIME_NOT_SET")

        options = load_and_validate_options(db, question)
        return prepare_question(db, question, room.question_ends_at, options)

    def get_remaining_seconds(self, db: Session, room_code: str) -> int:
        """Возвращает количество оставшихся секунд текущего вопроса."""
        room = self._get_room(db, room_code)

        if room.status != "active":
            return 0

        if room.question_ends_at is None:
            return 0

        remaining_time = room.question_ends_at - utc_now()
        remaining_seconds = int(remaining_time.total_seconds())
        return max(0, remaining_seconds)


# Один общий менеджер логики игры
game_manager = GameManager()