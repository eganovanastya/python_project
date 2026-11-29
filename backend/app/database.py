from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base


# Путь к базе данных SQLite
SQLALCHEMY_DATABASE_URL = "sqlite:///./quiz.db"


# Создаём подключение к базе данных
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)


# Создаём фабрику сессий
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


# Общая основа для моделей таблиц
Base = declarative_base()


# Функция для получения доступа к базе данных
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()