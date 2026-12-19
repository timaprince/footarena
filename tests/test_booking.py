"""Тесты правил бронирования и базы данных. Запуск:  python -m unittest discover tests -v"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(tempfile.mkdtemp()) / "test.db")
os.environ["SEED_DEMO"] = "true"

from app import database, logic  # noqa: E402


def day(offset: int) -> str:
    return (datetime.strptime(logic.now_local()["date"], "%Y-%m-%d") + timedelta(days=offset)).strftime("%Y-%m-%d")


def book(conn, **kw):
    data = dict(name="Иван", phone="+7 (700) 123-45-67", field="grass-small",
                date=day(5), time="18:00", duration=1, players=10)
    data.update(kw)
    return database.create_booking(conn, **data)


class BookingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        database.init_db()

    def test_seed_data(self):
        with database.connection() as conn:
            total = (len(database.list_fields(conn)) + len(database.list_bookings(conn))
                     + len(database.list_messages(conn)))
        self.assertGreaterEqual(total, 10)

    def test_last_start_is_21(self):
        with database.connection() as conn:
            with self.assertRaises(logic.BookingError):
                book(conn, field="futsal-large", date=day(6), time="22:00")
            ok = book(conn, field="futsal-large", date=day(6), time="21:00", duration=3)
        self.assertEqual((ok["start"], ok["end"]), ("21:00", "00:00"))

    def test_cannot_end_after_midnight(self):
        with database.connection() as conn:
            with self.assertRaises(logic.BookingError):
                book(conn, field="futsal-large", date=day(7), time="21:00", duration=3.5)

    def test_no_past_dates(self):
        with database.connection() as conn:
            with self.assertRaises(logic.BookingError):
                book(conn, date=day(-1))

    def test_busy_slot_rejected_and_neighbour_allowed(self):
        with database.connection() as conn:
            book(conn, date=day(8), time="18:00", duration=2)           # 18:00–20:00
            for time, dur in (("18:00", 1), ("19:00", 1), ("17:00", 2)):
                with self.assertRaises(database.SlotTaken):
                    book(conn, date=day(8), time=time, duration=dur)
            book(conn, date=day(8), time="20:00")                       # вплотную — можно
            book(conn, date=day(8), time="18:00", field="grass-large")  # другое поле — можно

    def test_midnight_booking_blocks_overlap(self):
        with database.connection() as conn:
            book(conn, field="grass-large", date=day(9), time="21:00", duration=3)  # до 00:00
            with self.assertRaises(database.SlotTaken):
                book(conn, field="grass-large", date=day(9), time="20:00", duration=2)

    def test_delete_frees_slot(self):
        with database.connection() as conn:
            first = book(conn, date=day(10), time="12:00")
            with self.assertRaises(database.SlotTaken):
                book(conn, date=day(10), time="12:00")
            self.assertTrue(database.delete_booking(conn, first["id"]))
            self.assertIsNone(database.get_booking(conn, first["id"]))
            book(conn, date=day(10), time="12:00")                      # снова свободно

    def test_unknown_field_and_bad_input(self):
        with database.connection() as conn:
            for bad in (dict(field="nope"), dict(name="A"), dict(phone="123"), dict(players=0), dict(duration=5)):
                with self.assertRaises(logic.BookingError):
                    book(conn, **bad)

    def test_busy_list_has_no_personal_data(self):
        with database.connection() as conn:
            slots = database.busy_slots(conn)
        self.assertTrue(slots)
        self.assertEqual(set(slots[0]), {"field", "date", "start", "end"})


if __name__ == "__main__":
    unittest.main()
