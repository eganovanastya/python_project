from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from . import models
from .api.rooms import router as rooms_router
from .websocket.connections import router as websocket_router


# Создание таблиц базы данных
Base.metadata.create_all(bind=engine)


# Создание приложения
app = FastAPI(title="Quiz App Backend")


# Настройка доступа Frontend к Backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# Подключаем маршруты комнат
app.include_router(rooms_router)

# Подключаем WebSocket
app.include_router(websocket_router)


# Проверка работы сервера
@app.get("/")
def root():
    return {"message": "Сервер работает!"}
