import unittest
import tempfile
from pathlib import Path
from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import (
    RoomDB,
    PlayerDB,
    QuizDB,
    QuestionDB,
    AnswerOptionDB,
    AnswerDB
)
from backend.app.game import GameManager
from backend.app.time_utils import utc_now


class TestSubmitAnswer(unittest.TestCase):

    def setUp(self):
        # Создаём отдельную временную базу данных
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.db"

        self.engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False}
        )

        Base.metadata.create_all(bind=self.engine)

        TestSession = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine
        )

        self.db = TestSession()
        self.game = GameManager()

        # Создаём тестовую викторину
        quiz = QuizDB(
            title="Test Quiz",
            description="Quiz for testing answers"
        )
        self.db.add(quiz)
        self.db.commit()
        self.db.refresh(quiz)

        # Создаём первый вопрос
        question = QuestionDB(
            quiz_id=quiz.id,
            text="What is 2 + 2?",
            position=1,
            duration_seconds=30
        )
        self.db.add(question)
        self.db.commit()
        self.db.refresh(question)

        # Создаём варианты первого вопроса
        correct_option = AnswerOptionDB(
            question_id=question.id,
            text="4",
            position=1,
            is_correct=True
        )

        wrong_option = AnswerOptionDB(
            question_id=question.id,
            text="5",
            position=2,
            is_correct=False
        )

        self.db.add_all([correct_option, wrong_option])
        self.db.commit()

        self.db.refresh(correct_option)
        self.db.refresh(wrong_option)

        # Создаём второй вопрос и его вариант
        second_question = QuestionDB(
            quiz_id=quiz.id,
            text="What is 3 + 3?",
            position=2,
            duration_seconds=30
        )
        self.db.add(second_question)
        self.db.commit()
        self.db.refresh(second_question)

        foreign_option = AnswerOptionDB(
            question_id=second_question.id,
            text="6",
            position=1,
            is_correct=True
        )
        self.db.add(foreign_option)
        self.db.commit()
        self.db.refresh(foreign_option)

        # Создаём комнату
        room = RoomDB(
            code="TEST01",
            quiz_id=quiz.id
        )
        self.db.add(room)
        self.db.commit()
        self.db.refresh(room)

        # Создаём двух игроков
        player1 = PlayerDB(
            name="Player 1",
            room_id=room.id
        )

        player2 = PlayerDB(
            name="Player 2",
            room_id=room.id
        )

        self.db.add_all([player1, player2])
        self.db.commit()

        self.db.refresh(player1)
        self.db.refresh(player2)

        # Запускаем игру
        self.game.start_game(self.db, "TEST01")

        self.db.refresh(room)

        self.room = room
        self.player1 = player1
        self.player2 = player2
        self.question = question
        self.correct_option = correct_option
        self.wrong_option = wrong_option
        self.foreign_option = foreign_option

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.temp_dir.cleanup()

    # Тест 1: успешная отправка ответа
    def test_successful_answer(self):
        result = self.game.submit_answer(
            self.db,
            "TEST01",
            self.player1.id,
            self.question.id,
            self.correct_option.id
        )

        self.assertEqual(result["message"], "ANSWER_SUBMITTED")

        answer = self.db.query(AnswerDB).filter(
            AnswerDB.player_id == self.player1.id
        ).first()

        self.assertIsNotNone(answer)
        self.assertTrue(answer.is_correct)

    # Тест 2: повторный ответ
    def test_duplicate_answer(self):
        self.game.submit_answer(
            self.db,
            "TEST01",
            self.player1.id,
            self.question.id,
            self.correct_option.id
        )

        with self.assertRaisesRegex(
            ValueError,
            "ANSWER_ALREADY_SUBMITTED"
        ):
            self.game.submit_answer(
                self.db,
                "TEST01",
                self.player1.id,
                self.question.id,
                self.wrong_option.id
            )

    # Тест 3: время ответа закончилось
    def test_expired_question(self):
        self.room.question_ends_at = (
            utc_now() - timedelta(seconds=1)
        )
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "QUESTION_TIME_EXPIRED"
        ):
            self.game.submit_answer(
                self.db,
                "TEST01",
                self.player1.id,
                self.question.id,
                self.correct_option.id
            )

    # Тест 4: вариант принадлежит другому вопросу
    def test_option_from_another_question(self):
        with self.assertRaisesRegex(
            ValueError,
            "OPTION_NOT_FOUND"
        ):
            self.game.submit_answer(
                self.db,
                "TEST01",
                self.player1.id,
                self.question.id,
                self.foreign_option.id
            )

    # Тест 5: игрок не существует
    def test_player_not_found(self):
        with self.assertRaisesRegex(
            ValueError,
            "PLAYER_NOT_FOUND"
        ):
            self.game.submit_answer(
                self.db,
                "TEST01",
                999999,
                self.question.id,
                self.correct_option.id
            )


if __name__ == "__main__":
    unittest.main()