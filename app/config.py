"""Настройки приложения. Секреты читаются из файла .env (см. .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
if ADMIN_PASSWORD in ("admin123", "change-me"):
    print("ВНИМАНИЕ: в .env стоит пароль по умолчанию. Смените ADMIN_PASSWORD перед публикацией!")

_db_url = os.getenv("DATABASE_URL", "sqlite:///./data/footarena.db")
_db_path = Path(_db_url.replace("sqlite:///", "", 1))
DB_PATH = _db_path if _db_path.is_absolute() else (BASE_DIR / _db_path).resolve()

ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
TZ_NAME = os.getenv("TZ_NAME", "Asia/Almaty")
SEED_DEMO = os.getenv("SEED_DEMO", "true").lower() == "true"

STATIC_DIR = BASE_DIR / "static"

# ---- Правила работы арены ----
OPEN_WEEKDAY = 8                # пн–пт открытие 08:00
OPEN_WEEKEND = 9                # сб–вс открытие 09:00
CLOSE_HOUR = 24                 # закрытие в 00:00
LAST_START_BEFORE_CLOSE = 3     # последняя бронь начинается за 3 часа до закрытия
LAST_START = CLOSE_HOUR - LAST_START_BEFORE_CLOSE   # 21:00
DURATIONS = [1, 1.5, 2, 3]      # допустимая длительность, часов
MAX_DAYS_AHEAD = 90
