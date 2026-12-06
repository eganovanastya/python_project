from typing import List, Dict
from sqlalchemy.exc import IntegrityError
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..database import SessionLocal
from ..models import RoomDB, PlayerDB
from ..game.engine import game_manager
from ..game.answers import has_player_answered
from .timers import timer_manager

router = APIRouter()


class ConnectionManager:
    """Управляет активными WebSocket-подключениями по комнатам."""

    def __init__(self):
        # room_code -> список WebSocket-соединений
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, room_code: str):
        """Принимает новое подключение."""
        await websocket.accept()
        if room_code not in self.active_connections:
            self.active_connections[room_code] = []
        self.active_connections[room_code].append(websocket)

    def disconnect(self, websocket: WebSocket, room_code: str):
        """Удаляет подключение из списка."""
        if room_code in self.active_connections:
            if websocket in self.active_connections[room_code]:
                self.active_connections[room_code].remove(websocket)
            # Если в комнате больше никого нет — удаляем запись
            if not self.active_connections[room_code]:
                del self.active_connections[room_code]

    async def broadcast(self, room_code: str, message: dict):
        """Рассылает сообщение всем в комнате."""
        connections = list(self.active_connections.get(room_code, []))
        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception:
                # Если соединение мертво — удаляем его
                self.disconnect(connection, room_code)

    async def broadcast_players(self, room_code: str):
        """Рассылает обновлённый список игроков всей комнате."""
        db = SessionLocal()
        try:
            room = db.query(RoomDB).filter(RoomDB.code == room_code).first()
            if room is None:
                return

            players = (
                db.query(PlayerDB)
                .filter(
                    PlayerDB.room_id == room.id,
                    PlayerDB.is_connected.is_(True),
                )
                .order_by(PlayerDB.id)
                .all()
            )
            players_list = [player.name for player in players]
        finally:
            db.close()

        await self.broadcast(room_code, {
            "event": "UPDATE_PLAYERS",
            "players": players_list,
        })


# Один общий менеджер подключений
manager = ConnectionManager()


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------

@router.websocket("/ws/{room_code}/{username}")
async def websocket_endpoint(websocket: WebSocket, room_code: str, username: str):
    """
    Обработка WebSocket-подключения игрока или организатора.
    """
    room_code = room_code.strip().upper()
    username = username.strip()

    # 1. Проверяем имя
    if not username or len(username) > 50:
        await websocket.close(code=4006)
        return

    db = SessionLocal()
    player_id = None
    reconnect_state = None

    try:
        # 2. Проверяем комнату
        room = db.query(RoomDB).filter(RoomDB.code == room_code).first()
        if room is None:
            await websocket.close(code=4004)
            return

        # 3. Ищем игрока с таким именем
        room_players = db.query(PlayerDB).filter(PlayerDB.room_id == room.id).all()
        existing_player = next(
            (p for p in room_players if p.name.casefold() == username.casefold()),
            None,
        )

        # 4. Обрабатываем в зависимости от статуса комнаты
        if room.status == "waiting":
            # В лобби можно создать нового игрока или восстановить отключившегося
            if existing_player:
                if existing_player.is_connected:
                    # Игрок уже подключён — дубликат
                    await websocket.close(code=4005)
                    return
                existing_player.is_connected = True
                player_id = existing_player.id
            else:
                new_player = PlayerDB(name=username, room_id=room.id, is_connected=True)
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
            # Во время игры — только переподключение существующего игрока
            if existing_player is None:
                await websocket.close(code=4007)
                return
            if existing_player.is_connected:
                await websocket.close(code=4005)
                return
            existing_player.is_connected = True
            player_id = existing_player.id

            # Получаем текущее состояние игры для переподключившегося
            current_question = game_manager.get_current_question(db, room)
            remaining = timer_manager.get_remaining_seconds(room_code)
            already_answered = has_player_answered(db, player_id, current_question["question_id"])

            reconnect_state = {
                "event": "GAME_STATE",
                "status": room.status,
                "question": current_question,
                "remaining_seconds": remaining,
                "has_answered": already_answered,  # чтобы фронт сразу заблокировал кнопки
            }

        else:
            # Игра завершена — подключаться нельзя
            await websocket.close(code=4007)
            return

        db.commit()
    finally:
        db.close()

    # 5. Устанавливаем WebSocket-соединение
    await manager.connect(websocket, room_code)

    if player_id is not None:
        await websocket.send_json({
            "event": "PLAYER_ID",
            "player_id": player_id
        })

    try:
        # 6. Обновляем список игроков
        await manager.broadcast_players(room_code)

        # 7. Если игрок вернулся во время игры — отправляем текущее состояние
        if reconnect_state is not None:
            await websocket.send_json(reconnect_state)

        # 8. Держим соединение открытым
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        pass
    finally:
        # 9. Удаляем соединение
        manager.disconnect(websocket, room_code)

        # 10. Обновляем статус игрока в БД
        db = SessionLocal()
        try:
            player = db.query(PlayerDB).filter(PlayerDB.id == player_id).first()
            if player:
                player.is_connected = False
                db.commit()
        finally:
            db.close()

        # 11. Обновляем список игроков
        await manager.broadcast_players(room_code)