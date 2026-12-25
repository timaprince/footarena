"""SQLite: схема, тестовые данные и все запросы к базе."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

from . import config, logic

# ---------------------------------------------------------------------------
# Схема базы данных
#   fields   — игровые площадки (PK: id)
#   bookings — брони (PK: id, FK: field_id -> fields.id), связь «одно поле — много броней»
#   messages — сообщения из формы контактов (PK: id)
# Время хранится строками «ЧЧ:ММ», дата — «ГГГГ-ММ-ДД».
# ---------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS fields (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    type        TEXT NOT NULL CHECK (type IN ('futsal', 'grass')),
    size        TEXT NOT NULL,
    price       INTEGER NOT NULL CHECK (price > 0),
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS bookings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    field_id      TEXT NOT NULL REFERENCES fields(id),
    customer_name TEXT NOT NULL,
    phone         TEXT NOT NULL,
    date          TEXT NOT NULL,
    start_time    TEXT NOT NULL,
    end_time      TEXT NOT NULL,
    hours         REAL NOT NULL,
    players       INTEGER NOT NULL CHECK (players BETWEEN 1 AND 30),
    total         INTEGER NOT NULL,
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_bookings_field_date ON bookings (field_id, date);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

FIELDS_SEED = [
    ("futsal-small", "Футзал малый", "futsal", "20×40 м", 8000, "Компактный зал для игры 5×5, раздевалка и душ."),
    ("futsal-large", "Футзал большой", "futsal", "25×50 м", 14000, "Большой зал для матчей и турниров, трибуна на 40 мест."),
    ("grass-small", "Газонное поле малое", "grass", "40×60 м", 10000, "Газон 7×7 с освещением для вечерней игры."),
    ("grass-large", "Газонное поле большое", "grass", "60×100 м", 18000, "Полноразмерное поле 11×11 с трибунами и раздевалками."),
]

# (на сколько дней вперёд, поле, имя, телефон, начало, часов, игроков)
BOOKINGS_SEED = [
    (1, "futsal-small", "Алия Сатпаева", "+7 (701) 111-22-33", "18:00", 1, 10),
    (1, "futsal-small", "Ержан Касымов", "+7 (702) 222-33-44", "19:00", 2, 10),
    (1, "grass-small", "Дамир Оспанов", "+7 (705) 333-44-55", "20:00", 1.5, 14),
    (2, "grass-large", "Команда «Восток»", "+7 (707) 444-55-66", "19:00", 2, 22),
    (2, "futsal-large", "Мадина Ахметова", "+7 (708) 555-66-77", "18:00", 1, 12),
    (2, "futsal-small", "Нурлан Ким", "+7 (747) 666-77-88", "21:00", 3, 8),
]


@contextmanager
def connection():
    conn = sqlite3.connect(config.DB_PATH, isolation_level=None, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def init_db() -> None:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connection() as conn:
        conn.executescript(SCHEMA)
        first_run = conn.execute("SELECT COUNT(*) FROM fields").fetchone()[0] == 0
        # Поля — справочник: при каждом запуске добавляем недостающие,
        # поэтому даже старая пустая база сама «лечится».
        conn.executemany("INSERT OR IGNORE INTO fields VALUES (?, ?, ?, ?, ?, ?)", FIELDS_SEED)
        # Тестовые брони и сообщение — только при первом запуске и если SEED_DEMO=true
        if first_run and config.SEED_DEMO:
            _seed_demo(conn)


def _seed_demo(conn) -> None:
    today = datetime.strptime(logic.now_local()["date"], "%Y-%m-%d")
    prices = {f[0]: f[4] for f in FIELDS_SEED}
    for days, field, name, phone, start, hours, players in BOOKINGS_SEED:
        start_min = logic.to_min(start)
        end_min = start_min + round(hours * 60)
        conn.execute(
            "INSERT INTO bookings (field_id, customer_name, phone, date, start_time, end_time, hours, players, total, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (field, name, phone, (today + timedelta(days=days)).strftime("%Y-%m-%d"),
             start, logic.from_min(end_min), hours, players, int(prices[field] * hours), _now_iso()),
        )
    conn.execute(
        "INSERT INTO messages (name, phone, message, created_at) VALUES (?, ?, ?, ?)",
        ("Асель", "+7 (700) 777-88-99", "Здравствуйте! Есть ли абонементы для детской секции?", _now_iso()),
    )


# ---------------------------- Поля ----------------------------
def list_fields(conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM fields ORDER BY price")]


def get_field(conn, field_id: str):
    row = conn.execute("SELECT * FROM fields WHERE id = ?", (field_id,)).fetchone()
    return dict(row) if row else None


# ---------------------------- Брони ----------------------------
class SlotTaken(Exception):
    """Это время уже занято."""


def _booking(row) -> dict:
    return {
        "id": row["id"], "no": row["id"], "name": row["customer_name"], "phone": row["phone"],
        "field": row["field_id"], "date": row["date"], "start": row["start_time"], "end": row["end_time"],
        "hours": row["hours"], "players": row["players"], "total": row["total"], "createdAt": row["created_at"],
    }


def create_booking(conn, *, name, phone, field, date, time, duration, players) -> dict:
    field_row = get_field(conn, field)
    start, end = logic.validate_booking(name, phone, field_row is not None, date, time, duration, players)

    conn.execute("BEGIN IMMEDIATE")  # блокируем запись, пока проверяем занятость и сохраняем
    try:
        rows = conn.execute(
            "SELECT start_time, end_time FROM bookings WHERE field_id = ? AND date = ?", (field, date)
        ).fetchall()
        for row in rows:
            if logic.overlaps(start, end, logic.to_min(row["start_time"]), logic.to_min(row["end_time"], True)):
                raise SlotTaken()
        cur = conn.execute(
            "INSERT INTO bookings (field_id, customer_name, phone, date, start_time, end_time, hours, players, total, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (field, name.strip(), phone, date, time, logic.from_min(end), duration, players,
             int(field_row["price"] * duration), _now_iso()),
        )
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    return get_booking(conn, cur.lastrowid)


def list_bookings(conn, field=None, date=None) -> list[dict]:
    sql, args = "SELECT * FROM bookings WHERE 1=1", []
    if field:
        sql += " AND field_id = ?"; args.append(field)
    if date:
        sql += " AND date = ?"; args.append(date)
    sql += " ORDER BY date, start_time"
    return [_booking(r) for r in conn.execute(sql, args)]


def get_booking(conn, booking_id: int):
    row = conn.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)).fetchone()
    return _booking(row) if row else None


def delete_booking(conn, booking_id: int) -> bool:
    return conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,)).rowcount > 0


def busy_slots(conn) -> list[dict]:
    """Публичный список занятого времени (без имён и телефонов)."""
    today = logic.now_local()["date"]
    rows = conn.execute(
        "SELECT field_id, date, start_time, end_time FROM bookings WHERE date >= ? ORDER BY date, start_time", (today,)
    )
    return [{"field": r["field_id"], "date": r["date"], "start": r["start_time"], "end": r["end_time"]} for r in rows]


# ---------------------------- Сообщения ----------------------------
def create_message(conn, name, phone, message) -> dict:
    name, message = logic.validate_message(name, phone, message)
    cur = conn.execute(
        "INSERT INTO messages (name, phone, message, created_at) VALUES (?, ?, ?, ?)", (name, phone, message, _now_iso())
    )
    return {"id": cur.lastrowid, "name": name, "phone": phone, "message": message}


def list_messages(conn) -> list[dict]:
    return [
        {"id": r["id"], "name": r["name"], "phone": r["phone"], "message": r["message"], "createdAt": r["created_at"]}
        for r in conn.execute("SELECT * FROM messages ORDER BY id DESC")
    ]


def delete_message(conn, message_id: int) -> bool:
    return conn.execute("DELETE FROM messages WHERE id = ?", (message_id,)).rowcount > 0
