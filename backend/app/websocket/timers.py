import asyncio
from datetime import datetime, timezone
from typing import Dict


class TimerManager:
    """
    Хранит время окончания вопроса в памяти (не в БД).
    Запускает фоновую задачу, которая срабатывает ровно в момент окончания.
    """

    def __init__(self):
        # Время окончания вопроса для каждой комнаты
        self.room_ends_at: Dict[str, datetime] = {}
        # Активные фоновые задачи таймеров
        self.active_tasks: Dict[str, asyncio.Task] = {}

    def set_timer(self, room_code: str, ends_at: datetime):
        """
        Запускает (или перезапускает) таймер для комнаты.
        ends_at — время окончания вопроса (datetime с таймзоной).
        """
        room_code = room_code.upper()
        self.room_ends_at[room_code] = ends_at

        # Отменяем старый таймер, если был
        self.stop_timer(room_code)

        # Создаём фоновую задачу, которая "уснёт" до момента окончания
        task = asyncio.create_task(self._wait_and_notify(room_code, ends_at))
        self.active_tasks[room_code] = task

    def stop_timer(self, room_code: str):
        """Останавливает таймер для комнаты."""
        room_code = room_code.upper()
        task = self.active_tasks.pop(room_code, None)
        if task:
            task.cancel()
        self.room_ends_at.pop(room_code, None)

    def get_remaining_seconds(self, room_code: str) -> int:
        """Возвращает оставшиеся секунды (для переподключения)."""
        room_code = room_code.upper()
        ends_at = self.room_ends_at.get(room_code)
        if not ends_at:
            return 0

        now = datetime.now(timezone.utc)
        remaining = (ends_at - now).total_seconds()
        return max(0, int(remaining))

    async def _wait_and_notify(self, room_code: str, ends_at: datetime):
        """
        Ждёт до момента окончания вопроса, потом рассылает TIME_UP.
        Использует late import, чтобы избежать циклического импорта.
        """
        try:
            now = datetime.now(timezone.utc)
            sleep_time = (ends_at - now).total_seconds()
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)

            # Время вышло — убираем из активных
            self.room_ends_at.pop(room_code, None)

            # Late import (модуль connections уже загружен к этому моменту)
            from .connections import manager
            await manager.broadcast(room_code, {
                "event": "TIME_UP",
                "room_code": room_code,
            })
        except asyncio.CancelledError:
            # Таймер отменён (например, перешли к следующему вопросу)
            pass


# Один общий менеджер таймеров
timer_manager = TimerManager()