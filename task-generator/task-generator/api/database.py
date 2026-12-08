"""Работа с SQLite: та же база и та же таблица, что использует Streamlit-приложение.

Благодаря этому задания, сгенерированные через API, видны в сайдбаре
«📜 Моя история» в Streamlit, и наоборот.

Формат строки в generation_history (совпадает с app.py):
    username       — ключ пользователя в config.yaml
    created_at     — UTC, 'YYYY-MM-DD HH:MM:SS' (CURRENT_TIMESTAMP)
    text_content   — исходный текст
    exercise_type  — строка с типами через запятую, напр. '2,4,6'
    result_json    — JSON {"2": [...], "4": [...]} (старые записи — просто список
                     упражнений одного типа)

Каждая функция открывает собственное соединение: так безопасно работать из
пула потоков, в котором FastAPI выполняет синхронные (def) эндпоинты.
"""
import json
import sqlite3
from contextlib import contextmanager
from typing import Optional

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS generation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    text_content TEXT,
    exercise_type TEXT,
    result_json TEXT
)
"""


@contextmanager
def get_connection():
    """Соединение с коммитом при успехе, откатом при ошибке и обязательным закрытием."""
    # timeout: если Streamlit в этот момент пишет в базу, ждём освобождения блокировки.
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Создаёт таблицу, если её ещё нет (идемпотентно, как init_db() в app.py)."""
    with get_connection() as conn:
        conn.execute(SCHEMA)


def ping() -> bool:
    """Проверка доступности базы для /health."""
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
        return True
    except sqlite3.Error:
        return False


def parse_types(exercise_type: str) -> list:
    """'2,4,6' -> [2, 4, 6]."""
    return [int(x) for x in str(exercise_type).split(",") if x.strip()]


def parse_results(raw: str, exercise_type: str) -> dict:
    """Разбирает result_json в {тип: [упражнения]}; понимает и старый формат (список)."""
    data = json.loads(raw)
    if isinstance(data, list):
        return {int(str(exercise_type).split(",")[0]): data}
    return {int(k): v for k, v in data.items()}


def insert_generation(username: str, text: str, types: list, results: dict) -> int:
    """Сохраняет генерацию и возвращает id новой записи."""
    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO generation_history
               (username, text_content, exercise_type, result_json)
               VALUES (?, ?, ?, ?)""",
            (
                username,
                text,
                ",".join(map(str, types)),
                json.dumps({str(k): v for k, v in results.items()}, ensure_ascii=False),
            ),
        )
        return cur.lastrowid


def list_generations(username: str, limit: int, offset: int):
    """Страница истории пользователя (новые сверху) и общее число записей."""
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM generation_history WHERE username = ?", (username,)
        ).fetchone()[0]
        rows = conn.execute(
            """SELECT id, created_at, exercise_type, text_content
               FROM generation_history
               WHERE username = ?
               ORDER BY created_at DESC, id DESC
               LIMIT ? OFFSET ?""",
            (username, limit, offset),
        ).fetchall()
    return rows, total


def get_generation(username: str, history_id: int) -> Optional[sqlite3.Row]:
    """Одна запись; чужие записи не отдаются (фильтр по username)."""
    with get_connection() as conn:
        return conn.execute(
            """SELECT id, created_at, exercise_type, text_content, result_json
               FROM generation_history
               WHERE id = ? AND username = ?""",
            (history_id, username),
        ).fetchone()


def delete_generation(username: str, history_id: int) -> bool:
    """Удаляет запись пользователя; False, если такой записи нет."""
    with get_connection() as conn:
        cur = conn.execute(
            "DELETE FROM generation_history WHERE id = ? AND username = ?",
            (history_id, username),
        )
        return cur.rowcount > 0
