import asyncio
from datetime import datetime, timezone
from typing import Dict, Optional


class TimerManager:
    """
    Хранит время окончания вопроса в памяти (не в БД).
    Запускает фоновую задачу, которая срабатывает ровно в момент окончания.
    """

    def __init__(self):
        # Храним время окончания и правильный ответ для каждой комнаты
        self.room_timers: Dict[str, dict] = {}
        # Активные фоновые задачи таймеров
        self.active_tasks: Dict[str, asyncio.Task] = {}

    def set_timer(self, room_code: str, ends_at: datetime, correct_option_id: int):
        """
        Запускает (или перезапускает) таймер для комнаты.
        ends_at — время окончания вопроса (datetime с таймзоной).
        correct_option_id — ID правильного варианта ответа.
        """
        room_code = room_code.upper()

        # Сначала останавливаем старый таймер
        self.stop_timer(room_code)

        # Сохраняем данные
        self.room_timers[room_code] = {
            'ends_at': ends_at,
            'correct_option_id': correct_option_id
        }

        # Создаём фоновую задачу
        task = asyncio.create_task(self._wait_and_notify(room_code, ends_at, correct_option_id))
        self.active_tasks[room_code] = task

    def stop_timer(self, room_code: str):
        """Останавливает таймер для комнаты."""
        room_code = room_code.upper()
        task = self.active_tasks.pop(room_code, None)
        if task:
            task.cancel()
        self.room_timers.pop(room_code, None)

    def get_remaining_seconds(self, room_code: str) -> int:
        """Возвращает оставшиеся секунды (для переподключения)."""
        room_code = room_code.upper()
        timer_data = self.room_timers.get(room_code)
        if not timer_data:
            return 0

        ends_at = timer_data['ends_at']
        now = datetime.now(timezone.utc)
        remaining = (ends_at - now).total_seconds()
        return max(0, int(remaining))

    async def _wait_and_notify(self, room_code: str, ends_at: datetime, correct_option_id: int):
        """
        Ждёт до момента окончания вопроса, потом рассылает TIME_UP с правильным ответом.
        """
        try:
            now = datetime.now(timezone.utc)
            sleep_time = (ends_at - now).total_seconds()
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)

            # Время вышло — убираем из активных
            self.room_timers.pop(room_code, None)

            # Late import (модуль connections уже загружен к этому моменту)
            from .connections import manager
            await manager.broadcast(room_code, {
                "event": "TIME_UP",
                "room_code": room_code,
                "correct_option_id": correct_option_id  # <-- НОВОЕ
            })
        except asyncio.CancelledError:
            # Таймер отменён (например, перешли к следующему вопросу)
            pass


# Один общий менеджер таймеров
timer_manager = TimerManager()