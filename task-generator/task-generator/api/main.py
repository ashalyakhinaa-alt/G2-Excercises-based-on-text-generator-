"""Точка входа FastAPI.

Запуск из корня проекта (там, где лежат app.py и generator.py):

    python -m uvicorn api.main:app --reload --port 8000

Streamlit при этом можно держать запущенным параллельно (он на порту 8501):
у них общие история (history.db), пользователи (config.yaml) и датасет.
"""
import logging
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, database, services
from .routers import auth, exercises, history, meta, texts

logger = logging.getLogger("api")

DESCRIPTION = """
REST API для проекта **«Генератор упражнений по тексту»**: то же, что делает сайт на
Streamlit, но для программ — мобильных приложений, ботов, других сервисов и скриптов.

## Что умеет

* 🎲 **Тексты** — случайный текст из датасета CEFR по уровню (A1–C2) и проверка собственного текста.
* 📝 **Упражнения** — генерация (GigaChat) по английскому тексту; типы 1–5, можно запросить несколько сразу.
* ✅ **Проверка ответов** — автоматический подсчёт «N из M» для типов 2–6.
* 🔐 **Авторизация (необязательная)** — регистрация и вход; аккаунты общие со Streamlit-сайтом.
* 📜 **История** — генерации вошедшего пользователя; та же база, что и «Моя история» на сайте.

## Типы упражнений

| № | Название |
|---|---|
| 1 | Фактические вопросы (без вариантов ответа) |
| 2 | Тест с вариантами ответа (один правильный) |
| 3 | Соединить термин с определением |
| 4 | Заполнить пропуски |
| 5 | Верно / Неверно / Не сказано в тексте |
| 6 | Тест с множественным выбором — *в интерфейсе есть, но генератор его пока не создаёт* |

Подробная структура каждого типа — в `GET /meta/exercise-types`.

## Быстрый старт

```bash
# 1. случайный текст уровня B1
curl "http://localhost:8000/texts/random?level=B1"

# 2. упражнения типов 2 и 4 (анонимно, без сохранения)
curl -X POST http://localhost:8000/exercises/generate \\
     -H "Content-Type: application/json" \\
     -d '{"text": "<английский текст>", "types": [2, 4]}'

# 3. вход и генерация с сохранением в историю
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \\
     -H "Content-Type: application/json" \\
     -d '{"username": "anna_k", "password": "..."}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl http://localhost:8000/history -H "Authorization: Bearer $TOKEN"
```

## Авторизация

Необязательна, как и на сайте: генерировать упражнения можно анонимно. Токен нужен для
истории и для сохранения в неё. Получите JWT в `POST /auth/login` и передавайте его в
заголовке `Authorization: Bearer <токен>`. В Swagger UI нажмите **Authorize** вверху страницы.

## Ошибки

Все ошибки приходят в виде `{"detail": "..."}`. Основные коды: `401` — нужна авторизация,
`404` — не найдено, `409` — конфликт при регистрации, `422` — неверные данные запроса
(в этом случае `detail` — список проблемных полей), `502`/`504` — сбой или таймаут GigaChat, `503` — недоступен
ресурс (база или датасет). В каждом ответе есть заголовки `X-Request-ID` и `X-Process-Time-ms`.
"""

TAGS_METADATA = [
    {"name": "Упражнения", "description": "Главная функциональность: генерация упражнений по тексту и проверка ответов."},
    {"name": "Тексты", "description": "Случайные тексты из датасета CEFR и предварительная проверка собственного текста."},
    {"name": "Авторизация", "description": "Регистрация и вход. Аккаунты общие со Streamlit-сайтом (`config.yaml`)."},
    {"name": "История", "description": "Сохранённые генерации вошедшего пользователя. Требуют токен."},
    {"name": "Справочники", "description": "Типы упражнений, уровни CEFR и ограничения."},
    {"name": "Служебные", "description": "Проверка работоспособности."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Старт: создаём таблицу истории и прогреваем датасет, чтобы первый запрос не тормозил."""
    database.init_db()
    if services.dataset_available():
        try:
            services.load_texts()
        except Exception:
            logger.exception("Не удалось прогреть датасет — он будет загружен при первом обращении")
    else:
        logger.warning("Файл %s не найден: /texts/random будет отвечать 503", config.CEFR_PATH)
    yield


app = FastAPI(
    title="Генератор упражнений по тексту — API",
    description=DESCRIPTION,
    version=config.API_VERSION,
    openapi_tags=TAGS_METADATA,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=False,  # авторизация через Bearer-токен, а не cookie
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Process-Time-ms"],
)


@app.middleware("http")
async def add_request_headers(request: Request, call_next):
    """Каждому ответу добавляет X-Request-ID (берёт из запроса или создаёт) и время обработки."""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-ms"] = f"{(time.perf_counter() - started) * 1000:.1f}"
    return response


@app.exception_handler(sqlite3.Error)
async def sqlite_error_handler(request: Request, exc: sqlite3.Error):
    logger.exception("Ошибка SQLite")
    return JSONResponse(status_code=503, content={"detail": "База данных временно недоступна."})


app.include_router(meta.router)
app.include_router(texts.router)
app.include_router(exercises.router)
app.include_router(auth.router)
app.include_router(history.router)
