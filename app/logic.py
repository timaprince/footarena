"""Правила бронирования. Здесь нет ни FastAPI, ни базы — только чистая логика."""
import re
from datetime import datetime, timedelta, timezone

from . import config

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo(config.TZ_NAME)
except Exception:  # нет базы часовых поясов (например, Windows без tzdata)
    TZ = timezone(timedelta(hours=5))


class BookingError(ValueError):
    """Ошибка в данных заявки (текст показывается пользователю)."""


def now_local() -> dict:
    now = datetime.now(TZ)
    return {"date": now.strftime("%Y-%m-%d"), "minutes": now.hour * 60 + now.minute}


def to_min(hhmm: str, is_end: bool = False) -> int:
    """'18:30' -> 1110. Конец брони '00:00' означает полночь, то есть 1440."""
    hours, minutes = (int(x) for x in hhmm.split(":"))
    total = hours * 60 + minutes
    return 1440 if is_end and total == 0 else total


def from_min(total: int) -> str:
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def parse_date(value: str):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def open_hour(date_str: str) -> int:
    day = parse_date(date_str)
    return config.OPEN_WEEKEND if day.weekday() >= 5 else config.OPEN_WEEKDAY


def overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def validate_booking(name, phone, field_known, date_str, time_str, duration, players):
    """Проверяет заявку. Возвращает (start_min, end_min) или бросает BookingError."""
    name = (name or "").strip()
    if not 2 <= len(name) <= 60:
        raise BookingError("Введите имя (2–60 символов)")
    if len(re.sub(r"\D", "", phone or "")) != 11:
        raise BookingError("Введите номер телефона полностью")
    if not field_known:
        raise BookingError("Выберите поле")
    if duration not in config.DURATIONS:
        raise BookingError("Неверная длительность")
    if not isinstance(players, int) or not 1 <= players <= 30:
        raise BookingError("Укажите от 1 до 30 игроков")

    day = parse_date(date_str)
    if day is None:
        raise BookingError("Выберите дату")
    if not re.fullmatch(r"\d{2}:00", time_str or ""):
        raise BookingError("Выберите время")

    now = now_local()
    diff = (day - parse_date(now["date"])).days
    if diff < 0:
        raise BookingError("Дата не может быть в прошлом")
    if diff > config.MAX_DAYS_AHEAD:
        raise BookingError(f"Бронь возможна не более чем на {config.MAX_DAYS_AHEAD} дней вперёд")

    start = to_min(time_str)
    end = start + round(duration * 60)
    first = open_hour(date_str)
    if start < first * 60 or start > config.LAST_START * 60:
        raise BookingError(f"Начало брони — с {first:02d}:00 до {config.LAST_START}:00")
    if end > config.CLOSE_HOUR * 60:
        raise BookingError("Бронь должна закончиться до закрытия (00:00)")
    if diff == 0 and start <= now["minutes"]:
        raise BookingError("Это время уже прошло")
    return start, end


def validate_message(name, phone, message):
    name, message = (name or "").strip(), (message or "").strip()
    if not 2 <= len(name) <= 60:
        raise BookingError("Введите имя (2–60 символов)")
    if len(re.sub(r"\D", "", phone or "")) != 11:
        raise BookingError("Введите номер телефона полностью")
    if not 5 <= len(message) <= 1000:
        raise BookingError("Сообщение: от 5 до 1000 символов")
    return name, message
