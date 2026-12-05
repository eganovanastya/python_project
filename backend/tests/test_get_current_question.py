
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


class TestGetCurrentQuestion(unittest.TestCase):

    def setUp(self):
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

        self.quiz = QuizDB(
            title="Test Quiz",
            description="Test description"
        )
        self.db.add(self.quiz)
        self.db.commit()
        self.db.refresh(self.quiz)

        self.question = QuestionDB(
            quiz_id=self.quiz.id,
            text="What is 2 + 2?",
            position=1,
            duration_seconds=30
        )
        self.db.add(self.question)
        self.db.commit()
        self.db.refresh(self.question)

        options = [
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

        self.db.add_all(options)
        self.db.commit()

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

    def test_successful_get_current_question(self):
        self.game.start_game(self.db, "TEST01")
        self.db.refresh(self.room)

        result = self.game.get_current_question(
            self.db,
            self.room
        )

        self.assertEqual(result["question_id"], self.question.id)
        self.assertEqual(result["text"], "What is 2 + 2?")
        self.assertEqual(result["number"], 1)
        self.assertEqual(result["duration_seconds"], 30)
        self.assertIsNotNone(result["ends_at"])

        self.assertEqual(len(result["options"]), 2)

        for option in result["options"]:
            self.assertIn("id", option)
            self.assertIn("text", option)
            self.assertNotIn("is_correct", option)

    def test_get_current_question_when_not_active(self):
        with self.assertRaisesRegex(
            ValueError,
            "GAME_NOT_ACTIVE"
        ):
            self.game.get_current_question(self.db, self.room)

    def test_get_current_question_without_quiz(self):
        self.room.status = "active"
        self.room.quiz_id = None
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "CURRENT_QUESTION_NOT_FOUND"
        ):
            self.game.get_current_question(self.db, self.room)

    def test_get_current_question_without_question(self):
        self.room.status = "active"
        self.room.current_question_id = None
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "CURRENT_QUESTION_NOT_FOUND"
        ):
            self.game.get_current_question(self.db, self.room)

    def test_get_current_question_not_found(self):
        self.room.status = "active"
        self.room.current_question_id = 999999
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "CURRENT_QUESTION_NOT_FOUND"
        ):
            self.game.get_current_question(self.db, self.room)

    def test_get_current_question_without_end_time(self):
        self.game.start_game(self.db, "TEST01")

        self.room.question_ends_at = None
        self.db.commit()

        with self.assertRaisesRegex(
            ValueError,
            "QUESTION_END_TIME_NOT_SET"
        ):
            self.game.get_current_question(self.db, self.room)


if __name__ == "__main__":
    unittest.main()
