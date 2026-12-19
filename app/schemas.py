"""Модели запросов (pydantic): проверяют типы данных, правила проверяются в logic.py."""
from pydantic import BaseModel


class BookingIn(BaseModel):
    name: str
    phone: str
    field: str
    date: str          # ГГГГ-ММ-ДД
    time: str          # ЧЧ:00
    duration: float    # 1, 1.5, 2 или 3 часа
    players: int


class MessageIn(BaseModel):
    name: str
    phone: str
    message: str


class LoginIn(BaseModel):
    password: str
