import unittest
import tempfile
from pathlib import Path
from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.database import Base
from backend.app.models import RoomDB
from backend.app.game import GameManager
from backend.app.time_utils import utc_now


class TestRemainingSeconds(unittest.TestCase):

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

        self.room = RoomDB(
            code="TEST01",
            status="active",
            question_ends_at=utc_now() + timedelta(seconds=30)
        )

        self.db.add(self.room)
        self.db.commit()
        self.db.refresh(self.room)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_remaining_time(self):
        remaining = self.game.get_remaining_seconds(
            self.db, "TEST01"
        )

        self.assertGreater(remaining, 0)
        self.assertLessEqual(remaining, 30)

    def test_expired_time(self):
        self.room.question_ends_at = (
            utc_now() - timedelta(seconds=5)
        )
        self.db.commit()

        remaining = self.game.get_remaining_seconds(
            self.db, "TEST01"
        )

        self.assertEqual(remaining, 0)

    def test_inactive_game(self):
        self.room.status = "finished"
        self.db.commit()

        remaining = self.game.get_remaining_seconds(
            self.db, "TEST01"
        )

        self.assertEqual(remaining, 0)

    def test_missing_end_time(self):
        self.room.question_ends_at = None
        self.db.commit()

        remaining = self.game.get_remaining_seconds(
            self.db, "TEST01"
        )

        self.assertEqual(remaining, 0)


if __name__ == "__main__":
    unittest.main()