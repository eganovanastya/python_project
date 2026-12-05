
import unittest
import tempfile
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import (
    RoomDB,
    QuizDB,
    QuestionDB,
    AnswerOptionDB
)
from backend.app.game import GameManager


class TestStartGame(unittest.TestCase):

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

        # Создаём викторину
        self.quiz = QuizDB(
            title="Test Quiz",
            description="Quiz for testing game start"
        )
        self.db.add(self.quiz)
        self.db.commit()
        self.db.refresh(self.quiz)

        # Создаём первый вопрос
        self.question = QuestionDB(
            quiz_id=self.quiz.id,
            text="What is 2 + 2?",
            position=1,
            duration_seconds=30
        )
        self.db.add(self.question)
        self.db.commit()
        self.db.refresh(self.question)

        # Создаём варианты ответа
        self.options = [
            AnswerOptionDB(
                question_id=self.question.id,
                text="4",
                position=1,
                is_correct=True
            ),
            AnswerOptionDB(
                question_id=self.question.id,
                text="5",
                position=2,
                is_correct=False
            )
        ]

        self.db.add_all(self.options)
        self.db.commit()

        # Создаём комнату
        self.room = RoomDB(
            code="TEST01",
            quiz_id=self.quiz.id
        )
        self.db.add(self.room)
        self.db.commit()
        self.db.refresh(self.room)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.temp_dir.cleanup()

    # Тест 1: успешный запуск игры
    def test_successful_start(self):
        result = self.game.start_game(self.db, "TEST01")

        self.db.refresh(self.room)

        self.assertEqual(self.room.status, "active")
        self.assertEqual(
            self.room.current_question_id,
            self.question.id
        )
        self.assertIsNotNone(self.room.started_at)
        self.assertIsNotNone(self.room.question_started_at)
        self.assertIsNotNone(self.room.question_ends_at)

        self.assertEqual(result["status"], "active")
        self.assertEqual(
            result["question"]["question_id"],
            self.question.id
        )

        # Правильный ответ не должен отправляться участникам
        for option in result["question"]["options"]:
            self.assertNotIn("is_correct", option)

    # Тест 2: повторный запуск игры
    def test_start_already_active_game(self):
        self.room.status = "active"
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "ROOM_NOT_WAITING"
        ):
            self.game.start_game(self.db, "TEST01")

    # Тест 3: викторина не найдена
    def test_quiz_not_found(self):
        self.room.quiz_id = 999999
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "QUIZ_NOT_FOUND"
        ):
            self.game.start_game(self.db, "TEST01")

    # Тест 4: у викторины нет вопросов
    def test_questions_not_found(self):
        empty_quiz = QuizDB(
            title="Empty Quiz",
            description="Quiz without questions"
        )
        self.db.add(empty_quiz)
        self.db.commit()
        self.db.refresh(empty_quiz)

        self.room.quiz_id = empty_quiz.id
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "QUESTIONS_NOT_FOUND"
        ):
            self.game.start_game(self.db, "TEST01")

    # Тест 5: неправильное количество правильных ответов
    def test_invalid_correct_options(self):
        for option in self.options:
            option.is_correct = False

        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "INVALID_CORRECT_OPTIONS"
        ):
            self.game.start_game(self.db, "TEST01")

    # Тест 6: некорректная длительность вопроса
    def test_invalid_question_duration(self):
        self.question.duration_seconds = 0
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "INVALID_QUESTION_DURATION"
        ):
            self.game.start_game(self.db, "TEST01")


if __name__ == "__main__":
    unittest.main()
