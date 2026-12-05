from fastapi import HTTPException

# Словарь: какой текст ошибки = какой HTTP-код вернуть браузеру
# 404 = "не найдено", 400 = "плохой запрос"
# Всё, чего тут нет, автоматически получит 400
ERROR_STATUS_MAP = {
    "ROOM_NOT_FOUND": 404,             # комната не найдена
    "PLAYER_NOT_FOUND": 404,           # игрок не найден
    "QUESTION_NOT_FOUND": 404,         # вопрос не найден
    "OPTION_NOT_FOUND": 404,           # вариант ответа не найден
    "QUIZ_NOT_FOUND": 404,             # викторина не найдена
    "QUESTIONS_NOT_FOUND": 404,        # в викторине нет вопросов
    "CURRENT_QUESTION_NOT_FOUND": 404, # текущий вопрос не найден
}


def handle_game_error(error: ValueError):
    """
    Одна функция на все ошибки из game.py.
    Берёт текст ошибки, смотрит в словарь выше и возвращает нужный HTTP-код.
    """
    code = str(error)                          # например, "ROOM_NOT_FOUND"
    status = ERROR_STATUS_MAP.get(code, 400)   # если нет в словаре — берём 400
    raise HTTPException(status_code=status, detail=code)