# time_utils.py

from datetime import datetime, timezone


def utc_now():
    """
    Возвращает текущее время сервера в UTC.
    Для SQLite возвращаем datetime без tzinfo,
    но договоримся, что оно всегда хранится в UTC.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


def utc_to_iso(value: datetime) -> str:
    """
    Преобразует дату в строку ISO 8601 с обозначением UTC.
    """
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)

    return value.isoformat().replace("+00:00", "Z")