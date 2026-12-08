"""Авторизация: общие учётные записи со Streamlit (config.yaml) + JWT для API.

* Пароли хранятся в config.yaml как bcrypt-хэши (так их кладёт streamlit_authenticator),
  поэтому один и тот же логин/пароль работает и на сайте, и в API.
* После входа API выдаёт JWT. Подпись — API_SECRET_KEY или, если не задан,
  cookie.key из config.yaml. В токен добавляется claim typ="api_access", поэтому
  cookie-токен Streamlit не подходит как токен API и наоборот.
* Авторизация, как и в приложении, НЕОБЯЗАТЕЛЬНА: генерировать упражнения можно
  анонимно; вход нужен для истории (и сохранения генераций в неё).
"""
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
import yaml
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from yaml.loader import SafeLoader

from . import config

TOKEN_TYPE_CLAIM = "api_access"

# Защита от гонки между несколькими запросами регистрации в одном процессе.
_config_lock = threading.Lock()

# Пользователь не найден → всё равно делаем bcrypt-проверку, чтобы по времени ответа
# нельзя было отличить «нет такого логина» от «неверный пароль».
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt())

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="auth/token",
    auto_error=False,  # решаем сами: на публичных эндпоинтах токен необязателен
    description="Получите токен в `POST /auth/token` и передавайте как `Bearer`.",
)


class UserExistsError(Exception):
    """Логин или email уже заняты."""


# ------------------------------------------------------------------ config.yaml

def load_auth_config() -> dict:
    with open(config.CONFIG_PATH, encoding="utf-8") as f:
        return yaml.load(f, Loader=SafeLoader) or {}


def _write_auth_config(cfg: dict) -> None:
    """Атомарная запись: пишем во временный файл и заменяем исходный целиком.

    Streamlit перечитывает config.yaml при каждом перезапуске скрипта, так что
    новые пользователи появляются на сайте сразу.
    """
    tmp = config.CONFIG_PATH.with_name(config.CONFIG_PATH.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        yaml.dump(cfg, f, default_flow_style=False, allow_unicode=True)
    os.replace(tmp, config.CONFIG_PATH)


def _users(cfg: dict) -> dict:
    return (cfg.get("credentials") or {}).get("usernames") or {}


def find_user(username: str, cfg: Optional[dict] = None):
    """Возвращает (ключ, запись) или None. Сначала точное совпадение, затем без учёта регистра."""
    users = _users(cfg if cfg is not None else load_auth_config())
    if username in users:
        return username, users[username]
    lowered = username.lower()
    for key, record in users.items():
        if key.lower() == lowered:
            return key, record
    return None


def display_name(username: str, record: dict) -> str:
    """Имя для показа: first_name + last_name (новые версии stauth) или name (старые)."""
    full = f"{record.get('first_name', '')} {record.get('last_name', '')}".strip()
    return full or record.get("name") or username


def public_user(username: str, record: dict) -> dict:
    return {"username": username, "name": display_name(username, record), "email": record.get("email")}


# ----------------------------------------------------------------------- пароли

def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Проверяет логин/пароль. Возвращает public-представление пользователя или None."""
    found = find_user(username)
    stored_hash = (found[1].get("password") if found else None) or ""
    hash_bytes = stored_hash.encode("utf-8") if stored_hash else _DUMMY_HASH
    try:
        ok = bcrypt.checkpw(password.encode("utf-8"), hash_bytes)
    except ValueError:  # повреждённый хэш в config.yaml
        ok = False
    if not (found and ok):
        return None
    return public_user(*found)


def register_user(username: str, password: str, email: str, first_name: str, last_name: str) -> dict:
    """Добавляет пользователя в config.yaml в формате streamlit_authenticator."""
    with _config_lock:
        cfg = load_auth_config()
        if find_user(username, cfg):
            raise UserExistsError("Пользователь с таким логином уже существует.")
        wanted = email.strip().lower()
        if any((rec.get("email") or "").strip().lower() == wanted for rec in _users(cfg).values()):
            raise UserExistsError("Пользователь с таким email уже существует.")

        record = {
            "email": email.strip(),
            "first_name": first_name.strip(),
            "last_name": last_name.strip(),
            "name": f"{first_name} {last_name}".strip(),  # для старых версий stauth
            "password": bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8"),
            "failed_login_attempts": 0,
            "logged_in": False,
        }
        cfg.setdefault("credentials", {}).setdefault("usernames", {})[username] = record
        _write_auth_config(cfg)
        return public_user(username, record)


# -------------------------------------------------------------------------- JWT

def _secret_key() -> str:
    key = os.getenv("API_SECRET_KEY")
    if not key:
        try:
            key = load_auth_config()["cookie"]["key"]
        except (OSError, KeyError, TypeError):
            key = None
    if not key:
        raise RuntimeError(
            "Не задан секрет для JWT: укажите API_SECRET_KEY или cookie.key в config.yaml."
        )
    return str(key)


def create_access_token(username: str):
    """Возвращает (токен, срок жизни в секундах)."""
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": username, "typ": TOKEN_TYPE_CLAIM, "iat": now, "exp": now + lifetime}
    token = jwt.encode(payload, _secret_key(), algorithm=config.JWT_ALGORITHM)
    return token, int(lifetime.total_seconds())


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def _username_from_token(token: str) -> str:
    try:
        payload = jwt.decode(
            token, _secret_key(), algorithms=[config.JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Токен просрочен. Войдите заново.")
    except jwt.PyJWTError:
        raise _unauthorized("Недействительный токен.")
    if payload.get("typ") != TOKEN_TYPE_CLAIM:
        raise _unauthorized("Недействительный токен.")
    username = payload["sub"]
    if not find_user(username):  # пользователя могли удалить из config.yaml
        raise _unauthorized("Пользователь не найден.")
    return username


# ------------------------------------------------------------------ зависимости

def get_optional_username(token: Optional[str] = Depends(oauth2_scheme)) -> Optional[str]:
    """Для публичных эндпоинтов: None без токена; 401, если токен передан, но плохой."""
    if not token:
        return None
    return _username_from_token(token)


def get_current_username(token: Optional[str] = Depends(oauth2_scheme)) -> str:
    """Для защищённых эндпоинтов: 401, если токена нет или он недействителен."""
    if not token:
        raise _unauthorized("Требуется авторизация.")
    return _username_from_token(token)
