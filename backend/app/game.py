from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from .models import (
    RoomDB,
    QuizDB,
    QuestionDB,
    AnswerOptionDB,
    PlayerDB,
    AnswerDB
)
from sqlalchemy.exc import IntegrityError
from .time_utils import utc_now, utc_to_iso


class GameManager:

    # 1. ПОЛУЧЕНИЕ КОМНАТЫ

    def _get_room(self, db: Session, room_code: str) -> RoomDB:


        normalized_code = room_code.strip().upper()

        room = (
            db.query(RoomDB)
            .filter(RoomDB.code == normalized_code)
            .first()
        )

        if room is None:
            raise ValueError("ROOM_NOT_FOUND")

        return room


    # 2. ПРОВЕРКА ВОПРОСА И ВАРИАНТОВ ОТВЕТА

    def _load_and_validate_options(
        self,
        db: Session,
        question: QuestionDB
    ) -> List[AnswerOptionDB]:
        """
        Получает варианты ответа и проверяет корректность вопроса.

        У каждого вопроса должно быть:
        - не менее двух вариантов ответа;
        - ровно один правильный вариант;
        - положительное время на ответ.
        """

        if (
            question.duration_seconds is None
            or question.duration_seconds <= 0
        ):
            raise ValueError("INVALID_QUESTION_DURATION")

        options = (
            db.query(AnswerOptionDB)
            .filter(AnswerOptionDB.question_id == question.id)
            .order_by(AnswerOptionDB.position)
            .all()
        )

        correct_answers = sum(
            1 for option in options if option.is_correct
        )

        if len(options) < 2 or correct_answers != 1:
            raise ValueError("INVALID_CORRECT_OPTIONS")

        return options


    # 3. НАЧАЛО ИГРЫ

    def start_game(self, db: Session, room_code: str):
        """
        Запускает игру в комнате.

        Если комнате ещё не назначена викторина,
        выбирается первая викторина из БД.
        """

        try:
            room = self._get_room(db, room_code)

            if room.status != "waiting":
                raise ValueError("ROOM_NOT_WAITING")

            # Получаем викторину.
            # Если она уже назначена комнате — ищем её по ID.
            # Если ещё не назначена — выбираем первую из БД.

            if room.quiz_id is None:
                quiz = (
                    db.query(QuizDB)
                    .order_by(QuizDB.id)
                    .first()
                )
            else:
                quiz = (
                    db.query(QuizDB)
                    .filter(QuizDB.id == room.quiz_id)
                    .first()
                )

            if quiz is None:
                raise ValueError("QUIZ_NOT_FOUND")

            # Находим первый вопрос викторины.

            question = (
                db.query(QuestionDB)
                .filter(QuestionDB.quiz_id == quiz.id)
                .order_by(QuestionDB.position)
                .first()
            )

            if question is None:
                raise ValueError("QUESTIONS_NOT_FOUND")

            # Проверяем варианты ответа и длительность вопроса.

            options = self._load_and_validate_options(db, question)

            # Рассчитываем время начала и окончания вопроса.

            now = utc_now()

            question_ends_at = now + timedelta(
                seconds=question.duration_seconds
            )

            # Обновляем состояние комнаты.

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
            "question": self.prepare_question(
                db,
                question,
                question_ends_at,
                options
            )
        }



    # 4. ПЕРЕХОД К СЛЕДУЮЩЕМУ ВОПРОСУ

    def next_question(self, db: Session, room_code: str):
        """
        Переключает игру на следующий вопрос.

        Если вопросы закончились, завершает игру.
        """

        try:
            room = self._get_room(db, room_code)

            if room.status != "active":
                raise ValueError("GAME_NOT_ACTIVE")

            if room.quiz_id is None:
                raise ValueError("QUIZ_NOT_FOUND")

            if room.current_question_id is None:
                raise ValueError("CURRENT_QUESTION_NOT_FOUND")

            # Получаем текущий вопрос.
            # Дополнительно проверяем, что он относится
            # именно к викторине этой комнаты.

            current_question = (
                db.query(QuestionDB)
                .filter(
                    QuestionDB.id == room.current_question_id,
                    QuestionDB.quiz_id == room.quiz_id
                )
                .first()
            )

            if current_question is None:
                raise ValueError("CURRENT_QUESTION_NOT_FOUND")

            # Ищем следующий вопрос по его позиции.

            next_question = (
                db.query(QuestionDB)
                .filter(
                    QuestionDB.quiz_id == room.quiz_id,
                    QuestionDB.position > current_question.position
                )
                .order_by(QuestionDB.position)
                .first()
            )

            # Если следующего вопроса нет, заканчиваем игру.

            if next_question is None:
                return self._finish_room(db, room)

            # Проверяем новый вопрос.

            options = self._load_and_validate_options(
                db,
                next_question
            )

            # Рассчитываем время нового вопроса.

            now = utc_now()

            question_ends_at = now + timedelta(
                seconds=next_question.duration_seconds
            )

            # Обновляем комнату.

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
            "question": self.prepare_question(
                db,
                next_question,
                question_ends_at,
                options
            )
        }



    # 5. ЗАВЕРШЕНИЕ ИГРЫ

    def finish_game(self, db: Session, room_code: str):
        """
        Публичный метод для завершения игры по коду комнаты.
        """

        room = self._get_room(db, room_code)

        if room.status != "active":
            raise ValueError("GAME_NOT_ACTIVE")

        return self._finish_room(db, room)

    def _finish_room(self, db: Session, room: RoomDB):
        """
        Внутренний метод завершения игры.

        Принимает уже найденную комнату, поэтому не делает
        повторный запрос к БД.
        """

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
            "message": "GAME_FINISHED"
        }




    # 6. ПОЛУЧЕНИЕ ТЕКУЩЕГО ВОПРОСА

    def get_current_question(self, db: Session, room: RoomDB):
        """
        Получает текущий вопрос комнаты.
        """

        if room.status != "active":
            raise ValueError("GAME_NOT_ACTIVE")

        if room.quiz_id is None or room.current_question_id is None:
            raise ValueError("CURRENT_QUESTION_NOT_FOUND")

        question = (
            db.query(QuestionDB)
            .filter(
                QuestionDB.id == room.current_question_id,
                QuestionDB.quiz_id == room.quiz_id
            )
            .first()
        )

        if question is None:
            raise ValueError("CURRENT_QUESTION_NOT_FOUND")

        if room.question_ends_at is None:
            raise ValueError("QUESTION_END_TIME_NOT_SET")

        options = self._load_and_validate_options(db, question)

        return self.prepare_question(
            db,
            question,
            room.question_ends_at,
            options
        )

# ОБРАБОТКА ОТВЕТОВ ПОЛЬЗОВАТЕЛЯ

    def submit_answer(
        self,
        db: Session,
        room_code: str,
        player_id: int,
        question_id: int,
        option_id: int
    ):
        try:
            # 1. Находим комнату
            room = self._get_room(db, room_code)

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
                PlayerDB.room_id == room.id
            ).first()

            if player is None:
                raise ValueError("PLAYER_NOT_FOUND")

            # 7. Проверяем существование вопроса
            question = db.query(QuestionDB).filter(
                QuestionDB.id == question_id,
                QuestionDB.quiz_id == room.quiz_id
            ).first()

            if question is None:
                raise ValueError("QUESTION_NOT_FOUND")

            # 8. Проверяем, что выбранный вариант относится к вопросу
            option = db.query(AnswerOptionDB).filter(
                AnswerOptionDB.id == option_id,
                AnswerOptionDB.question_id == question.id
            ).first()

            if option is None:
                raise ValueError("OPTION_NOT_FOUND")

            # 9. Проверяем, не отвечал ли игрок раньше
            existing_answer = db.query(AnswerDB).filter(
                AnswerDB.player_id == player_id,
                AnswerDB.question_id == question_id
            ).first()

            if existing_answer is not None:
                raise ValueError("ANSWER_ALREADY_SUBMITTED")

            # 10. Сохраняем ответ
            answer = AnswerDB(
                player_id=player_id,
                question_id=question_id,
                option_id=option_id,
                is_correct=option.is_correct,
                submitted_at=now
            )

            db.add(answer)
            db.commit()
            db.refresh(answer)

        except IntegrityError:
            db.rollback()
            raise ValueError("ANSWER_ALREADY_SUBMITTED")

        except Exception:
            db.rollback()
            raise

        return {
            "message": "ANSWER_SUBMITTED",
            "question_id": question_id
        }


#ТАЙМЕР
    def get_remaining_seconds(self, db: Session, room_code: str) -> int:
        """
        Возвращает количество оставшихся секунд текущего вопроса.
        Если время вышло, возвращает 0.
        """

        room = self._get_room(db, room_code)

        if room.status != "active":
            return 0

        if room.question_ends_at is None:
            return 0

        remaining_time = room.question_ends_at - utc_now()

        remaining_seconds = int(remaining_time.total_seconds())

        return max(0, remaining_seconds)

    # 7. ПОДГОТОВКА ВОПРОСА ДЛЯ УЧАСТНИКОВ

    def prepare_question(
        self,
        db: Session,
        question: QuestionDB,
        ends_at: datetime,
        options: Optional[List[AnswerOptionDB]] = None
    ):
        """
        Подготавливает данные вопроса для отправки участникам.

        участникам не отправляется информация о том,
        какой вариант ответа правильный.
        """

        if options is None:
            options = self._load_and_validate_options(db, question)

        return {
            "question_id": question.id,
            "number": question.position,
            "text": question.text,
            "duration_seconds": question.duration_seconds,
            "ends_at": utc_to_iso(ends_at),

            "options": [
                {
                    "id": option.id,
                    "text": option.text
                }
                for option in options
            ]
        }


# Один общий менеджер логики игры.
# Состояние конкретных комнат в нём не хранится.

game_manager = GameManager()