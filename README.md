# FootArena — бронирование футзала и газонных полей (лабораторная работа 3)

Бэкенд на **Python + FastAPI**, база данных **SQLite**, сайт (HTML/CSS/JS) раздаётся этим же сервером.

## Запуск в VS Code (Windows)
1. Установите Python 3.11+ с python.org (галочка **Add Python to PATH**).
2. VS Code → Файл → Открыть папку → выберите папку `footarena`.
   Расширения: Python, Pylance, Thunder Client, SQLite Viewer (VS Code предложит сам).
3. Терминал → Создать терминал (Ctrl+`) и по очереди:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
   (Если `activate` ругается на политику — выполните один раз
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.)
4. Откройте в браузере:
   - сайт — http://localhost:8000
   - админка — http://localhost:8000/admin (пароль из файла `.env`, по умолчанию `admin123`)
   - документация и проверка API — http://localhost:8000/docs

Можно запускать и по F5 (настроено в `.vscode/launch.json`).
Тесты: `python -m unittest discover tests -v`

## Как закрыты требования
| Требование | Где |
|---|---|
| Бэкенд-стек Python | FastAPI — `app/main.py` |
| Схема БД (таблицы, первичные ключи, типы, связи) | `app/database.py`, константа `SCHEMA`: `fields`, `bookings` (FK `field_id` → `fields.id`), `messages` |
| Тестовые данные (5–10 записей) | при первом запуске: 4 поля + 6 броней + 1 сообщение = 11 записей (`SEED_DEMO` в `.env`) |
| REST API: GET список, GET по ID, POST, DELETE | таблица ниже |
| Настройки и секреты в `.env` | `.env`, шаблон `.env.example`, чтение в `app/config.py` |
| CORS | `CORSMiddleware` в `app/main.py`, разрешённые адреса — `ALLOWED_ORIGINS` в `.env` |

## Эндпоинты
| Метод | Адрес | Доступ | Что делает |
|---|---|---|---|
| GET | `/api/fields` | все | список полей |
| GET | `/api/fields/{id}` | все | поле по ID |
| GET | `/api/busy` | все | занятое время (без данных клиентов) |
| POST | `/api/bookings` | все | создать бронь |
| GET | `/api/bookings` | админ | список броней (`?field=&date=`) |
| GET | `/api/bookings/{id}` | админ | бронь по ID |
| DELETE | `/api/bookings/{id}` | админ | отменить бронь |
| POST | `/api/messages` | все | сообщение из формы контактов |
| GET / DELETE | `/api/messages`, `/api/messages/{id}` | админ | сообщения |
| POST | `/api/admin/login`, `/api/admin/logout` | — | вход и выход |

Чтобы вызывать «админские» эндпоинты в `/docs` или Thunder Client, сначала выполните `POST /api/admin/login`
с телом `{"password": "admin123"}` — браузер сохранит cookie.

## Правила бронирования
- Арена открыта до 00:00; открытие: пн–пт 08:00, сб–вс 09:00.
- Последняя бронь начинается в 21:00 (за 3 часа до закрытия); бронь не может закончиться после 00:00.
- Занятое время выбрать нельзя (проверяется в форме и на сервере), прошлое — тоже.
- Админ удаляет бронь в `/admin` — время сразу освобождается.
- Правила и часы — в `app/config.py`.

## Публикация
Render.com → Web Service: Build `pip install -r requirements.txt`,
Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
В Environment задайте `ADMIN_PASSWORD`, `ALLOWED_ORIGINS` (адрес вашего сайта) и `DATABASE_URL=sqlite:////var/data/footarena.db`,
подключив Persistent Disk к `/var/data` — иначе файл базы стирается при перезапуске.
