
import unittest
import tempfile
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import RoomDB, QuizDB
from backend.app.game import GameManager


class TestFinishGame(unittest.TestCase):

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

    def test_successful_finish_game(self):
        self.room.status = "active"
        self.db.commit()

        result = self.game.finish_game(self.db, "TEST01")

        self.db.refresh(self.room)

        self.assertEqual(self.room.status, "finished")
        self.assertIsNotNone(self.room.finished_at)
        self.assertIsNotNone(self.room.question_ends_at)

        self.assertEqual(result["status"], "finished")
        self.assertEqual(result["message"], "GAME_FINISHED")

    def test_finish_game_when_not_active(self):
        with self.assertRaisesRegex(
            ValueError,
            "GAME_NOT_ACTIVE"
        ):
            self.game.finish_game(self.db, "TEST01")

    def test_finish_game_room_not_found(self):
        with self.assertRaisesRegex(
            ValueError,
            "ROOM_NOT_FOUND"
        ):
            self.game.finish_game(self.db, "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
