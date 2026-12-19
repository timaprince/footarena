"""FootArena — REST API (FastAPI) и раздача сайта.

Запуск:  uvicorn app.main:app --reload
Документация API (Swagger): http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import auth, config, database, logic
from .schemas import BookingIn, LoginIn, MessageIn


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()   # создаёт таблицы и (при SEED_DEMO=true) тестовые данные
    yield


app = FastAPI(title="FootArena API", version="1.0", lifespan=lifespan)

# ---- CORS: какие сайты могут обращаться к API из браузера (список в .env) ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


# ---- Ошибки отдаём в виде {"error": "текст"} — так их показывает сайт ----
@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"error": "Проверьте правильность заполнения полей"}, status_code=400)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def require_admin(request: Request) -> None:
    if not auth.is_admin(request.cookies.get(auth.COOKIE)):
        raise HTTPException(status_code=401, detail="Нужен вход")


# =========================== Публичные эндпоинты ===========================
@app.get("/api/config", tags=["Сайт"])
def get_config():
    """Часы работы и правила — по ним сайт строит список свободного времени."""
    return {
        "open": {"weekday": config.OPEN_WEEKDAY, "weekend": config.OPEN_WEEKEND},
        "close": config.CLOSE_HOUR,
        "lastStart": config.LAST_START,
        "durations": config.DURATIONS,
        "maxDaysAhead": config.MAX_DAYS_AHEAD,
        "now": logic.now_local(),
    }


@app.get("/api/fields", tags=["Поля"])
def get_fields():
    """GET: список всех площадок."""
    with database.connection() as conn:
        return database.list_fields(conn)


@app.get("/api/fields/{field_id}", tags=["Поля"])
def get_field(field_id: str):
    """GET: одна площадка по ID."""
    with database.connection() as conn:
        field = database.get_field(conn, field_id)
    if field is None:
        raise HTTPException(status_code=404, detail="Поле не найдено")
    return field


@app.get("/api/busy", tags=["Брони"])
def get_busy():
    """Занятое время (публично, без имён и телефонов клиентов)."""
    with database.connection() as conn:
        return {"now": logic.now_local(), "busy": database.busy_slots(conn)}


@app.post("/api/bookings", status_code=201, tags=["Брони"])
def create_booking(data: BookingIn, request: Request):
    """POST: создать бронь. Занятое время и время вне графика отклоняются."""
    if auth.too_many("book:" + client_ip(request), 10, 3600):
        raise HTTPException(status_code=429, detail="Слишком много заявок, попробуйте позже")
    with database.connection() as conn:
        try:
            return database.create_booking(
                conn, name=data.name, phone=data.phone, field=data.field,
                date=data.date, time=data.time, duration=data.duration, players=data.players,
            )
        except logic.BookingError as error:
            raise HTTPException(status_code=400, detail=str(error))
        except database.SlotTaken:
            raise HTTPException(status_code=409, detail="Это время уже занято. Выберите другое.")


@app.post("/api/messages", status_code=201, tags=["Сообщения"])
def create_message(data: MessageIn, request: Request):
    """POST: сообщение из формы контактов."""
    if auth.too_many("msg:" + client_ip(request), 5, 3600):
        raise HTTPException(status_code=429, detail="Слишком много сообщений")
    with database.connection() as conn:
        try:
            database.create_message(conn, data.name, data.phone, data.message)
        except logic.BookingError as error:
            raise HTTPException(status_code=400, detail=str(error))
    return {"ok": True}


# =========================== Вход администратора ===========================
@app.post("/api/admin/login", tags=["Администратор"])
def login(data: LoginIn, request: Request, response: Response):
    """Вход по паролю из .env. После входа в cookie сохраняется подписанный токен."""
    if auth.too_many("login:" + client_ip(request), 8, 900):
        raise HTTPException(status_code=429, detail="Слишком много попыток, подождите 15 минут")
    if not auth.password_ok(data.password):
        raise HTTPException(status_code=401, detail="Неверный пароль")
    response.set_cookie(
        auth.COOKIE, auth.make_token(), max_age=auth.MAX_AGE, httponly=True, samesite="strict",
        secure=request.headers.get("x-forwarded-proto") == "https",
    )
    return {"ok": True}


@app.post("/api/admin/logout", tags=["Администратор"])
def logout(response: Response):
    response.delete_cookie(auth.COOKIE)
    return {"ok": True}


# ====================== Эндпоинты администратора (нужен вход) ======================
@app.get("/api/bookings", tags=["Брони"], dependencies=[Depends(require_admin)])
def list_bookings(field: str | None = None, date: str | None = None):
    """GET: список всех броней (с данными клиентов). Фильтры: ?field=...&date=ГГГГ-ММ-ДД"""
    with database.connection() as conn:
        return database.list_bookings(conn, field, date)


@app.get("/api/bookings/{booking_id}", tags=["Брони"], dependencies=[Depends(require_admin)])
def get_booking(booking_id: int):
    """GET: одна бронь по ID."""
    with database.connection() as conn:
        booking = database.get_booking(conn, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail="Бронь не найдена")
    return booking


@app.delete("/api/bookings/{booking_id}", tags=["Брони"], dependencies=[Depends(require_admin)])
def delete_booking(booking_id: int):
    """DELETE: отменить бронь (время сразу становится свободным)."""
    with database.connection() as conn:
        if not database.delete_booking(conn, booking_id):
            raise HTTPException(status_code=404, detail="Бронь не найдена")
    return {"ok": True}


@app.get("/api/messages", tags=["Сообщения"], dependencies=[Depends(require_admin)])
def list_messages():
    with database.connection() as conn:
        return database.list_messages(conn)


@app.delete("/api/messages/{message_id}", tags=["Сообщения"], dependencies=[Depends(require_admin)])
def delete_message(message_id: int):
    with database.connection() as conn:
        if not database.delete_message(conn, message_id):
            raise HTTPException(status_code=404, detail="Сообщение не найдено")
    return {"ok": True}


# =========================== Сайт (статические файлы) ===========================
@app.get("/admin", include_in_schema=False)
def admin_page():
    return FileResponse(config.STATIC_DIR / "admin.html")


app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="site")
