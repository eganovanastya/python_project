from .time_utils import utc_now
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    UniqueConstraint,
    DateTime,
    Text
)

from .database import Base



# 1. ИГРОВАЯ КОМНАТА

class RoomDB(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True) #внутренний номер комнаты

    code = Column( #код комнаты
        String(6),
        unique=True,
        nullable=False,
        index=True
    )

    status = Column(
        String(20),
        default="waiting",
        nullable=False
    )

    # Какая викторина проводится в комнате
    quiz_id = Column(
        Integer,
        ForeignKey("quizzes.id"),
        nullable=True
    )

    # Текущий вопрос
    current_question_id = Column(
        Integer,
        ForeignKey("questions.id"),
        nullable=True
    )

    # Время начала и завершения игры
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)

    # Время текущего вопроса
    question_started_at = Column(DateTime, nullable=True)
    question_ends_at = Column(DateTime, nullable=True)


# 2. УЧАСТНИК

class PlayerDB(Base):
    __tablename__ = "players"

    __table_args__ = (
        UniqueConstraint(
            "room_id",
            "name",
            name="uq_player_room_name"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(50), nullable=False)

    room_id = Column(
        Integer,
        ForeignKey("rooms.id"),
        nullable=False
    )

    is_connected = Column(
        Boolean,
        default=True,
        nullable=False
    )


# 3. ВИКТОРИНА

class QuizDB(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True) #уникальный ID викторины

    title = Column( #название
        String(150),
        nullable=False
    )

    description = Column( #описание
        Text,
        nullable=True
    )


# 4. ВОПРОС

class QuestionDB(Base):
    __tablename__ = "questions"

    __table_args__ = (
        UniqueConstraint(
            "quiz_id",
            "position",
            name="uq_question_quiz_position"
        ),
    )

    id = Column(Integer, primary_key=True, index=True) #ID вопроса

    quiz_id = Column( #ID викторины, которой принадлежит вопрос
        Integer,
        ForeignKey("quizzes.id"),
        nullable=False
    )

    text = Column( #текст вопроса
        Text,
        nullable=False
    )

    # Порядок показа вопроса
    position = Column(
        Integer,
        nullable=False
    )

    # Время на ответ в секундах
    duration_seconds = Column(
        Integer,
        default=20,
        nullable=False
    )


# 5. ВАРИАНТ ОТВЕТА

class AnswerOptionDB(Base):
    __tablename__ = "answer_options"

    __table_args__ = (
        UniqueConstraint(
            "question_id",
            "position",
            name="uq_option_question_position"
        ),
    )

    id = Column(Integer, primary_key=True, index=True) #ID варианта отв

    question_id = Column( #ID вопроса, к которому относится вариант
        Integer,
        ForeignKey("questions.id"),
        nullable=False
    )

    text = Column( #текст
        String(255),
        nullable=False
    )

    # Порядок отображения варианта
    position = Column(
        Integer,
        nullable=False
    )

    # Является ли вариант правильным
    is_correct = Column(
        Boolean,
        default=False,
        nullable=False
    )


# 6. ОТВЕТ УЧАСТНИКА

class AnswerDB(Base):
    __tablename__ = "answers"

    __table_args__ = (
        UniqueConstraint( #сочетание участника и вопроса должно быть уникальным
            "player_id",
            "question_id",
            name="uq_answer_player_question"
        ),
    )

    id = Column(Integer, primary_key=True, index=True) #ID записи ответа

    player_id = Column( #кто ответил
        Integer,
        ForeignKey("players.id"),
        nullable=False
    )

    question_id = Column( #на какой вопрос ответил
        Integer,
        ForeignKey("questions.id"),
        nullable=False
    )

    option_id = Column( #какой вариант выбрал
        Integer,
        ForeignKey("answer_options.id"),
        nullable=False
    )

    # был ли отв правильным
    is_correct = Column(
        Boolean,
        nullable=False
    )

    # Время отправки ответа
    submitted_at = Column(
        DateTime,
        default=utc_now,
        nullable=False
    )
