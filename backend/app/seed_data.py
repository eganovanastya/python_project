
# seed_data.py

from .database import SessionLocal, Base, engine
from .models import QuizDB, QuestionDB, AnswerOptionDB


# Тестовая викторина
QUIZ_DATA = {
    "title": "Общие знания",
    "description": "Тестовая викторина для проверки работы приложения",

    "questions": [
        {
            "text": "Столица Франции?",
            "duration": 20,
            "options": [
                {"text": "Париж", "correct": True},
                {"text": "Лондон", "correct": False},
                {"text": "Берлин", "correct": False},
                {"text": "Рим", "correct": False}
            ]
        },
        {
            "text": "Сколько будет 2 + 2?",
            "duration": 15,
            "options": [
                {"text": "3", "correct": False},
                {"text": "4", "correct": True},
                {"text": "5", "correct": False},
                {"text": "6", "correct": False}
            ]
        },
        {
            "text": "Какая планета называется Красной планетой?",
            "duration": 20,
            "options": [
                {"text": "Венера", "correct": False},
                {"text": "Марс", "correct": True},
                {"text": "Юпитер", "correct": False},
                {"text": "Сатурн", "correct": False}
            ]
        },
        {
            "text": "Какой язык используется во фреймворке FastAPI?",
            "duration": 25,
            "options": [
                {"text": "JavaScript", "correct": False},
                {"text": "Java", "correct": False},
                {"text": "Python", "correct": True},
                {"text": "C++", "correct": False}
            ]
        },
        {
            "text": "Сколько минут в одном часе?",
            "duration": 15,
            "options": [
                {"text": "30", "correct": False},
                {"text": "45", "correct": False},
                {"text": "60", "correct": True},
                {"text": "90", "correct": False}
            ]
        }
    ]
}


def create_test_quiz():

    db = SessionLocal()

    try:
        # Проверяем, существует ли уже такая викторина
        existing_quiz = db.query(QuizDB).filter(
            QuizDB.title == QUIZ_DATA["title"]
        ).first()

        if existing_quiz:
            print("Тестовая викторина уже существует.")
            return

        # Создаём викторину
        quiz = QuizDB(
            title=QUIZ_DATA["title"],
            description=QUIZ_DATA["description"]
        )

        db.add(quiz)
        db.flush()#нужна, чтобы SQLAlchemy отправила новую запись в
        # базу и получила её ID, но пока не завершала транзакцию.

        # Добавляем вопросы и варианты ответов
        for question_index, question_data in enumerate(
            QUIZ_DATA["questions"], start=1
        ):

            question = QuestionDB(
                quiz_id=quiz.id,
                text=question_data["text"],
                position=question_index,
                duration_seconds=question_data["duration"]
            )

            db.add(question)
            db.flush()

            # Создаём варианты ответа
            options = []

            for option_index, option_data in enumerate(
                question_data["options"], start=1
            ):

                option = AnswerOptionDB(
                    question_id=question.id,
                    text=option_data["text"],
                    position=option_index,
                    is_correct=option_data["correct"]
                )

                options.append(option)

            db.add_all(options)

        # Сохраняем все изменения
        db.commit()

        print("Тестовая викторина успешно создана!")
        print(f"ID викторины: {quiz.id}")
        print(f"Количество вопросов: {len(QUIZ_DATA['questions'])}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    create_test_quiz()
