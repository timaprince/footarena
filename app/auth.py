"""Вход администратора (подписанный cookie) и ограничение частоты запросов."""
import hashlib
import hmac
import time
from collections import defaultdict

from . import config

COOKIE = "fa_admin"
MAX_AGE = 12 * 3600
_SECRET = hashlib.sha256(("footarena|" + config.ADMIN_PASSWORD).encode()).digest()


def password_ok(password: str) -> bool:
    return hmac.compare_digest(
        hashlib.sha256(password.encode()).digest(),
        hashlib.sha256(config.ADMIN_PASSWORD.encode()).digest(),
    )


def make_token() -> str:
    expires = str(int(time.time()) + MAX_AGE)
    return expires + "." + hmac.new(_SECRET, expires.encode(), hashlib.sha256).hexdigest()


def is_admin(token) -> bool:
    if not token or "." not in token:
        return False
    expires, signature = token.split(".", 1)
    if not expires.isdigit() or int(expires) < time.time():
        return False
    good = hmac.new(_SECRET, expires.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, good)


_hits: dict = defaultdict(list)


def too_many(key: str, limit: int, window_seconds: int) -> bool:
    """True, если с этого ключа (IP + действие) слишком много запросов за период."""
    now = time.time()
    _hits[key] = [t for t in _hits[key] if now - t < window_seconds]
    _hits[key].append(now)
    return len(_hits[key]) > limit
