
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


class TestNextQuestion(unittest.TestCase):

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
            description="Quiz for testing next question"
        )
        self.db.add(self.quiz)
        self.db.commit()
        self.db.refresh(self.quiz)

        # Создаём первый вопрос
        self.first_question = QuestionDB(
            quiz_id=self.quiz.id,
            text="What is 2 + 2?",
            position=1,
            duration_seconds=30
        )

        # Создаём второй вопрос
        self.second_question = QuestionDB(
            quiz_id=self.quiz.id,
            text="What is 3 + 3?",
            position=2,
            duration_seconds=20
        )

        self.db.add_all([
            self.first_question,
            self.second_question
        ])
        self.db.commit()

        self.db.refresh(self.first_question)
        self.db.refresh(self.second_question)

        # Создаём варианты первого вопроса
        first_options = [
            AnswerOptionDB(
                question_id=self.first_question.id,
                text="4",
                position=1,
                is_correct=True
            ),
            AnswerOptionDB(
                question_id=self.first_question.id,
                text="5",
                position=2,
                is_correct=False
            )
        ]

        # Создаём варианты второго вопроса
        self.second_options = [
            AnswerOptionDB(
                question_id=self.second_question.id,
                text="6",
                position=1,
                is_correct=True
            ),
            AnswerOptionDB(
                question_id=self.second_question.id,
                text="7",
                position=2,
                is_correct=False
            )
        ]

        self.db.add_all(first_options + self.second_options)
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

    # Тест 1: успешный переход к следующему вопросу
    def test_successful_next_question(self):
        self.game.start_game(self.db, "TEST01")

        result = self.game.next_question(self.db, "TEST01")

        self.db.refresh(self.room)

        self.assertEqual(self.room.status, "active")
        self.assertEqual(
            self.room.current_question_id,
            self.second_question.id
        )

        self.assertEqual(result["status"], "active")
        self.assertEqual(
            result["question"]["question_id"],
            self.second_question.id
        )

        self.assertIsNotNone(self.room.question_started_at)
        self.assertIsNotNone(self.room.question_ends_at)

        # Правильные ответы не должны отправляться участникам
        for option in result["question"]["options"]:
            self.assertNotIn("is_correct", option)

    # Тест 2: переход в неактивной игре
    def test_next_question_when_game_not_active(self):
        with self.assertRaisesRegex(
            ValueError,
            "GAME_NOT_ACTIVE"
        ):
            self.game.next_question(self.db, "TEST01")

    # Тест 3: у комнаты не назначена викторина
    def test_quiz_not_found(self):
        self.room.status = "active"
        self.room.quiz_id = None
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "QUIZ_NOT_FOUND"
        ):
            self.game.next_question(self.db, "TEST01")

    # Тест 4: у комнаты нет текущего вопроса
    def test_current_question_not_found(self):
        self.room.status = "active"
        self.room.current_question_id = None
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "CURRENT_QUESTION_NOT_FOUND"
        ):
            self.game.next_question(self.db, "TEST01")

    # Тест 5: текущий вопрос не существует
    def test_current_question_does_not_exist(self):
        self.room.status = "active"
        self.room.current_question_id = 999999
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "CURRENT_QUESTION_NOT_FOUND"
        ):
            self.game.next_question(self.db, "TEST01")

    # Тест 6: завершение игры после последнего вопроса
    def test_game_finishes_after_last_question(self):
        self.game.start_game(self.db, "TEST01")

        # Переходим со второго вопроса на следующий.
        # Следующего вопроса уже нет.
        self.game.next_question(self.db, "TEST01")

        result = self.game.next_question(self.db, "TEST01")

        self.db.refresh(self.room)

        self.assertEqual(self.room.status, "finished")
        self.assertIsNotNone(self.room.finished_at)
        self.assertIsNotNone(self.room.question_ends_at)

        self.assertEqual(result["status"], "finished")
        self.assertEqual(result["message"], "GAME_FINISHED")

    # Тест 7: следующий вопрос имеет некорректные варианты
    def test_invalid_options_in_next_question(self):
        self.game.start_game(self.db, "TEST01")

        # Убираем правильный ответ у второго вопроса
        for option in self.second_options:
            option.is_correct = False

        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "INVALID_CORRECT_OPTIONS"
        ):
            self.game.next_question(self.db, "TEST01")

        # После ошибки текущим должен остаться первый вопрос
        self.db.refresh(self.room)

        self.assertEqual(
            self.room.current_question_id,
            self.first_question.id
        )


if __name__ == "__main__":
    unittest.main()
