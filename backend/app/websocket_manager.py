from typing import List, Dict
from sqlalchemy.exc import IntegrityError
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .database import SessionLocal
from .models import RoomDB, PlayerDB
from .game import game_manager
import asyncio


router = APIRouter()


class ConnectionManager:

    def __init__(self):
        # Здесь храним только активные WebSocket-соединения
        self.active_connections: Dict[str, List[WebSocket]] = {}

    # Подключение пользователя
    async def connect(self, websocket: WebSocket, room_code: str):
        await websocket.accept()

        if room_code not in self.active_connections:
            self.active_connections[room_code] = []

        self.active_connections[room_code].append(websocket)

    # Отключение пользователя
    def disconnect(self, websocket: WebSocket, room_code: str):

        if room_code in self.active_connections:

            if websocket in self.active_connections[room_code]:
                self.active_connections[room_code].remove(websocket)

            # Удаляем комнату из памяти, если в ней больше нет соединений
            if not self.active_connections[room_code]:
                del self.active_connections[room_code]


    # Отправка любого сообщения всем участникам комнаты
    async def broadcast(self, room_code: str, message: dict):

        # Получаем подключения конкретной комнаты
        connections = list(
            self.active_connections.get(room_code, [])
        )

        # Отправляем сообщение каждому подключённому пользователю
        for connection in connections:
            try:
                await connection.send_json(message)

            except Exception:
                # Если соединение больше не работает, удаляем его
                self.disconnect(connection, room_code)

    # Отправка списка подключённых игроков всей комнате
    async def broadcast_players(self, room_code: str):

        db = SessionLocal()

        try:
            room = db.query(RoomDB).filter(
                RoomDB.code == room_code
            ).first()

            if room is None:
                return

            players = db.query(PlayerDB).filter(
                PlayerDB.room_id == room.id,
                PlayerDB.is_connected.is_(True)
            ).order_by(PlayerDB.id).all()

            players_list = [player.name for player in players]

        finally:
            db.close()

        await self.broadcast(
            room_code,
            {
                "event": "UPDATE_PLAYERS",
                "players": players_list
            }
        )


# Создаём общий менеджер
manager = ConnectionManager()
# Здесь храним активные таймеры комнат
timer_tasks: Dict[str, asyncio.Task] = {}


# Фоновый отсчёт времени вопроса
async def _run_room_timer(room_code: str):

    try:
        while True:

            db = SessionLocal()

            try:
                # Получаем оставшееся время из игровой логики
                remaining = game_manager.get_remaining_seconds(
                    db,
                    room_code
                )

            except ValueError:
                # Например, если комната больше не существует
                break

            finally:
                db.close()

            # Отправляем оставшееся время всем игрокам
            await manager.broadcast(
                room_code,
                {
                    "event": "TIMER_UPDATE",
                    "remaining_seconds": remaining
                }
            )

            # Если время закончилось — прекращаем отсчёт
            if remaining <= 0:
                break

            # Ждём одну секунду перед следующим обновлением
            await asyncio.sleep(1)

    finally:
        # Удаляем задачу, только если это всё ещё текущий таймер
        if timer_tasks.get(room_code) is asyncio.current_task():
            del timer_tasks[room_code]


# Остановка таймера комнаты
async def stop_room_timer(room_code: str):

    room_code = room_code.strip().upper()

    task = timer_tasks.get(room_code)

    if task is not None:
        task.cancel()

        try:
            await task

        except asyncio.CancelledError:
            pass


# Запуск или перезапуск таймера комнаты
async def start_room_timer(room_code: str):

    room_code = room_code.strip().upper()

    # Сначала останавливаем предыдущий таймер
    await stop_room_timer(room_code)

    # Создаём новую фоновую задачу
    task = asyncio.create_task(
        _run_room_timer(room_code)
    )

    timer_tasks[room_code] = task

# WebSocket-подключение
@router.websocket("/ws/{room_code}/{username}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_code: str,
    username: str
):

    room_code = room_code.strip().upper()
    username = username.strip()

    # 1. Проверяем корректность имени
    if not username or len(username) > 50:
        await websocket.close(code=4006)
        return

    db = SessionLocal()
    player_id = None
    reconnect_state = None

    try:
        # 2. Проверяем существование комнаты
        room = db.query(RoomDB).filter(
            RoomDB.code == room_code
        ).first()

        if room is None:
            await websocket.close(code=4004)
            return

        # 3. Ищем игрока с таким именем в комнате
        room_players = db.query(PlayerDB).filter(
            PlayerDB.room_id == room.id
        ).all()

        existing_player = next(
            (
                player for player in room_players
                if player.name.casefold() == username.casefold()
            ),
            None
        )

        # 4. Проверяем статус комнаты

        if room.status == "waiting":

            # В комнате ожидания можно создать нового игрока
            # или восстановить отключившегося

            if existing_player:

                if existing_player.is_connected:
                    await websocket.close(code=4005)
                    return

                existing_player.is_connected = True
                player_id = existing_player.id

            else:

                new_player = PlayerDB(
                    name=username,
                    room_id=room.id,
                    is_connected=True
                )

                db.add(new_player)

                try:
                    db.commit()
                    db.refresh(new_player)

                except IntegrityError:
                    db.rollback()
                    await websocket.close(code=4005)
                    return

                player_id = new_player.id

        elif room.status == "active":

            # Во время игры разрешаем только переподключение
            # уже существующего отключившегося игрока

            if existing_player is None:
                await websocket.close(code=4007)
                return

            if existing_player.is_connected:
                await websocket.close(code=4005)
                return

            existing_player.is_connected = True
            player_id = existing_player.id

            # Получаем состояние текущей игры
            current_question = game_manager.get_current_question(
                db,
                room
            )

            remaining = game_manager.get_remaining_seconds(
                db,
                room_code
            )

            reconnect_state = {
                "event": "GAME_STATE",
                "status": room.status,
                "question": current_question,
                "remaining_seconds": remaining
            }

        else:
            # В завершённую игру подключаться нельзя
            await websocket.close(code=4007)
            return

        db.commit()

    finally:
        db.close()

    # 5. Устанавливаем WebSocket-соединение
    await manager.connect(websocket, room_code)

    try:

        # 6. Обновляем список подключённых игроков
        await manager.broadcast_players(room_code)

        # 7. Если игрок вернулся во время игры,
        # отправляем ему текущее состояние
        if reconnect_state is not None:
            await websocket.send_json(reconnect_state)

        # 8. Поддерживаем соединение открытым
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    finally:

        # 9. Удаляем WebSocket-соединение
        manager.disconnect(websocket, room_code)

        # 10. Обновляем статус игрока в базе данных
        db = SessionLocal()

        try:
            player = db.query(PlayerDB).filter(
                PlayerDB.id == player_id
            ).first()

            if player:
                player.is_connected = False
                db.commit()

        finally:
            db.close()

        # 11. Отправляем обновлённый список игроков
        await manager.broadcast_players(room_code)