"""Бизнес-логика, не привязанная к HTTP: тексты, проверка текста, запуск генератора.

Логика загрузки и очистки датасета повторяет load_texts() из app.py, только
вместо st.cache_data используется functools.lru_cache (Streamlit в API не нужен).
"""
import logging
import re
from functools import lru_cache
from typing import Optional

import pandas as pd
from langdetect import DetectorFactory, LangDetectException, detect

# Ваш модуль генерации — тот же, что использует app.py.
from generator import COUNTS, MAX_TEXT_CHARS, MIN_TEXT_CHARS, PROMPTS, generate_exercises

from . import config

logger = logging.getLogger("api.services")

# langdetect по умолчанию недетерминирован (на коротких текстах ответ может
# «плавать» от запуска к запуску). Фиксируем seed, чтобы API отвечал стабильно.
DetectorFactory.seed = 0


# Типы, которые generator.py умеет генерировать (сейчас 1–5; тип 6 в нём не реализован).
SUPPORTED_TYPES = sorted(PROMPTS)


def exercises_count(exercise_type: int):
    """Сколько заданий генератор делает в этом типе (None, если тип не поддерживается)."""
    return COUNTS.get(exercise_type)


def generator_configured() -> bool:
    """Есть ли ключ GigaChat (Streamlit secrets / GIGACHAT_AUTH_KEY / key.txt). Модель не вызывает."""
    try:
        from generator import load_auth_key
        return bool(load_auth_key())
    except Exception:
        return False


def dataset_available() -> bool:
    return config.CEFR_PATH.exists()


@lru_cache(maxsize=1)
def load_texts() -> pd.DataFrame:
    """Читает CSV один раз и чистит (как в app.py). Колонки: text, label (уровень CEFR)."""
    df = pd.read_csv(config.CEFR_PATH)
    df = df.dropna(subset=["text", "label"]).drop_duplicates("text")
    df["text"] = (
        df["text"]
        .str.replace("\ufeff", "", regex=False)
        .str.replace("_", " ", regex=False)
        .str.replace(r"-LRB-\s*", "(", regex=True)
        .str.replace(r"\s*-RRB-", ")", regex=True)
        .str.strip()
    )
    df = df[df["text"].str.len().between(1, MAX_TEXT_CHARS)]
    df = df[df["text"].str.len() >= MIN_TEXT_CHARS]
    return df


def level_counts() -> dict:
    """Сколько подходящих текстов есть на каждом уровне CEFR."""
    df = load_texts()
    counts = df["label"].value_counts().to_dict()
    return {lvl: int(counts.get(lvl, 0)) for lvl in config.LEVEL_NAMES}


def pick_random_text(level: str) -> Optional[str]:
    """Случайный текст уровня level или None, если на этом уровне текстов нет."""
    df = load_texts()
    subset = df[df["label"] == level]
    if subset.empty:
        return None
    return subset.sample(1)["text"].iloc[0]


def is_english(text: str) -> bool:
    try:
        return detect(text) == "en"
    except LangDetectException:
        return False


def check_text(text: str) -> dict:
    """Те же проверки, что на странице Streamlit: длина, затем язык.

    Возвращает {"valid", "length", "is_english", "reason"}.
    """
    length = len(text.strip())
    result = {"valid": False, "length": length, "is_english": None, "reason": None}

    if length == 0:
        result["reason"] = "Текст пустой."
    elif length < MIN_TEXT_CHARS:
        result["reason"] = f"Текст слишком короткий: {length} символов, нужно минимум {MIN_TEXT_CHARS}."
    elif length > MAX_TEXT_CHARS:
        result["reason"] = f"Текст слишком длинный: {length} символов, максимум {MAX_TEXT_CHARS}."
    else:
        result["is_english"] = is_english(text)
        if result["is_english"]:
            result["valid"] = True
        else:
            result["reason"] = "Текст должен быть на английском языке."
    return result


def generate(text: str, exercise_type: int) -> list:
    """Один вызов вашего generate_exercises(text, type) -> {"exercises": [...]}.

    Блокирующий (обращение к модели может занять до минуты), поэтому эндпоинты
    объявлены как обычные def — FastAPI запускает их в пуле потоков.
    """
    return generate_exercises(text, exercise_type)["exercises"]
