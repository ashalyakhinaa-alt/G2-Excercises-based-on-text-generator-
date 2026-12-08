"""Настройки API и справочные константы.

Все пути по умолчанию совпадают с путями в app.py (корень проекта), а при
необходимости переопределяются переменными окружения:

    DB_PATH                  путь к SQLite-файлу истории   (по умолчанию history.db)
    AUTH_CONFIG_PATH         путь к config.yaml            (по умолчанию config.yaml)
    CEFR_PATH                путь к CSV с текстами         (по умолчанию cefr_leveled_texts.csv)
    API_SECRET_KEY           секрет для подписи JWT        (по умолчанию cookie.key из config.yaml)
    API_TOKEN_EXPIRE_MINUTES срок жизни токена в минутах   (по умолчанию 1440 = 24 часа)
    API_CORS_ORIGINS         разрешённые Origin через запятую (по умолчанию "*")
"""
import os
from pathlib import Path

API_VERSION = "1.0.0"

# Корень проекта — папка, в которой лежит каталог api/ (там же app.py и generator.py).
BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "history.db"))
CONFIG_PATH = Path(os.getenv("AUTH_CONFIG_PATH", BASE_DIR / "config.yaml"))
CEFR_PATH = Path(os.getenv("CEFR_PATH", BASE_DIR / "cefr_leveled_texts.csv"))

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("API_TOKEN_EXPIRE_MINUTES", str(60 * 24)))
CORS_ORIGINS = [o.strip() for o in os.getenv("API_CORS_ORIGINS", "*").split(",") if o.strip()]

HISTORY_MAX_PAGE_SIZE = 100
HISTORY_TEXT_PREVIEW_CHARS = 200

# --- Справочники (те же, что в app.py) ---------------------------------------

TYPE_NAMES = {
    1: "Фактические вопросы (без вариантов ответа)",
    2: "Тест с вариантами ответа (один правильный)",
    3: "Соединить термин с определением",
    4: "Заполнить пропуски",
    5: "Верно / Неверно / Не сказано в тексте",
    6: "Тест с множественным выбором (несколько правильных)",
}

TYPE_HINTS = {
    1: "Введите ответ в каждое поле, чтобы проверить.",
    2: "Выберите ответ на каждый вопрос, чтобы проверить.",
    3: "Соедините все термины с определениями, чтобы проверить.",
    4: "Введите ответ в каждое поле, чтобы проверить.",
    5: "Выберите ответ на каждый вопрос, чтобы проверить.",
    6: "Выберите все правильные варианты на каждый вопрос, чтобы проверить.",
}

# Как устроены поля упражнения каждого типа (по generator.to_contract).
TYPE_STRUCTURES = {
    1: "question: str; options: [] (всегда пустой список); answer: str. Автоматически не "
       "проверяется: ответ можно сформулировать по-разному, сравнивает сам пользователь.",
    2: "question: str; options: list[str] (ровно 4 варианта); answer: str (один из options).",
    3: "Список из ОДНОГО элемента: question = \"Match each term with its definition.\"; "
       "options = {terms: list[str], definitions: list[str]} (определения перемешаны); "
       "answer = {термин: определение, ...}.",
    4: "question: str (ровно один пропуск, обозначен символом «□»); options: list[str] — банк слов "
       "в начальной форме, например \"to knock\" (один и тот же список у всех заданий); "
       "answer: str — слово в той форме, которую нужно вписать, например \"knocking\".",
    5: "question: str (утверждение); options: всегда [\"True\", \"False\", \"Not Stated\"]; answer: str — один из них.",
    6: "Тип есть в интерфейсе Streamlit и в проверке ответов, но generator.py его пока не "
       "поддерживает: генерация вернёт 422.",
}

LEVEL_NAMES = {
    "A1": "начальный",
    "A2": "элементарный",
    "B1": "средний",
    "B2": "выше среднего",
    "C1": "продвинутый",
    "C2": "профессиональный",
}
