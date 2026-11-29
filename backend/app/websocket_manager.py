from typing import List, Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .database import SessionLocal
from .models import RoomDB, PlayerDB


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

        connections = list(self.active_connections.get(room_code, []))

        for connection in connections:
            try:
                await connection.send_json({
                    "event": "UPDATE_PLAYERS",
                    "players": players_list
                })
            except Exception:
                self.disconnect(connection, room_code)


# Создаём общий менеджер
manager = ConnectionManager()


# WebSocket-подключение
@router.websocket("/ws/{room_code}/{username}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_code: str,
    username: str
):

    room_code = room_code.strip().upper()
    username = username.strip()

    # Проверяем корректность имени
    if not username or len(username) > 50:
        await websocket.close(code=4006)
        return

    db = SessionLocal()
    player_id = None

    try:
        # 1. Проверяем существование комнаты
        room = db.query(RoomDB).filter(
            RoomDB.code == room_code
        ).first()

        if room is None:
            await websocket.close(code=4004)
            return

        # 2. Разрешаем вход только в комнату ожидания
        if room.status != "waiting":
            await websocket.close(code=4007)
            return

        # 3. Ищем игрока с таким именем в этой комнате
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

        if existing_player:

            # Если такой игрок уже подключён — отклоняем вход
            if existing_player.is_connected:
                await websocket.close(code=4005)
                return

            # Если игрок отключился раньше — восстанавливаем подключение
            existing_player.is_connected = True
            player_id = existing_player.id

        else:
            # 4. Создаём нового игрока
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

        db.commit()

    finally:
        db.close()

    # 5. Устанавливаем WebSocket-соединение
    await manager.connect(websocket, room_code)

    try:
        # Обновляем список игроков
        await manager.broadcast_players(room_code)

        # Поддерживаем соединение открытым
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass

    finally:
        # 6. Удаляем активное WebSocket-соединение
        manager.disconnect(websocket, room_code)

        # 7. Меняем статус игрока в SQLite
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

        # 8. Отправляем обновлённый список оставшимся игрокам
        await manager.broadcast_players(room_code)
