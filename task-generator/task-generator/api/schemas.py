"""Pydantic-схемы запросов и ответов.

Из описаний (description) и примеров (examples) автоматически строится
документация в Swagger UI (/docs) и ReDoc (/redoc). Требуется Pydantic v2.
"""
from datetime import datetime
from enum import Enum
from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import HISTORY_MAX_PAGE_SIZE, TYPE_NAMES

EXAMPLE_TEXT = (
    "Honey bees live in large colonies that can contain up to sixty thousand individuals. "
    "Each colony has a single queen, thousands of female workers and, in summer, a few hundred "
    "male drones. The queen lays up to two thousand eggs a day, while the workers clean the hive, "
    "feed the young, build wax combs and collect nectar and pollen from flowers. When a worker "
    "finds a good source of food, she returns to the hive and performs a special waggle dance "
    "that tells her sisters the direction and the distance of the flowers. In winter the bees "
    "stay inside the hive, cluster around the queen and keep her warm by shivering their wing muscles."
)

# Ответ в упражнении / ответ пользователя: строка, список строк или словарь «термин → определение».
AnswerValue = Union[str, list[str], dict[str, str]]


# ----------------------------------------------------------------- общие модели

class CEFRLevel(str, Enum):
    """Уровень сложности текста по шкале CEFR."""
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"


class ErrorResponse(BaseModel):
    """Единый формат ошибок (4xx/5xx), кроме 422 от автоматической валидации."""
    detail: str = Field(..., description="Человекочитаемое описание ошибки.",
                        examples=["Текст слишком короткий: 120 символов, нужно минимум 300."])


COMMON_RESPONSES = {
    401: {"model": ErrorResponse, "description": "Нет токена, он просрочен или недействителен."},
}


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"] = Field(
        ..., description="`ok` — всё работает; `degraded` — недоступна база или датасет.")
    version: str = Field(..., description="Версия API.", examples=["1.0.0"])
    database: bool = Field(..., description="Доступна ли SQLite-база истории.")
    dataset: bool = Field(..., description="Найден ли файл cefr_leveled_texts.csv "
                                           "(без него недоступен выбор случайного текста).")
    generator_key: bool = Field(..., description="Найден ли ключ GigaChat (key.txt, переменная "
                                                 "GIGACHAT_AUTH_KEY или секреты Streamlit). "
                                                 "Без него генерация невозможна.")


# ------------------------------------------------------------------ справочники

class LevelInfo(BaseModel):
    code: CEFRLevel = Field(..., description="Код уровня CEFR.")
    name: str = Field(..., description="Название уровня по-русски.", examples=["средний"])
    texts_available: Optional[int] = Field(
        None, description="Сколько текстов этого уровня есть в датасете "
                          "(null, если датасет не найден).")


class ExerciseTypeInfo(BaseModel):
    id: int = Field(..., ge=1, le=6, description="Номер типа упражнения (1–6).")
    name: str = Field(..., description="Название типа.", examples=["Заполнить пропуски"])
    hint: str = Field(..., description="Что нужно сделать, чтобы проверить ответы.")
    structure: str = Field(..., description="Какие поля содержит упражнение этого типа "
                                            "и как устроен ответ.")
    auto_graded: bool = Field(..., description="Проверяется ли тип автоматически "
                                               "через `POST /exercises/check`.")
    generation_available: bool = Field(
        ..., description="Умеет ли `generator.py` создавать этот тип. Сейчас `false` у типа 6.")
    exercises_per_request: Optional[int] = Field(
        None, description="Сколько заданий генератор создаёт за один вызов (null, если тип не поддерживается).")


class LimitsInfo(BaseModel):
    min_text_chars: int = Field(..., description="Минимальная длина текста (символов, после strip).")
    max_text_chars: int = Field(..., description="Максимальная длина текста (символов, после strip).")
    max_exercise_types_per_request: int = Field(..., description="Сколько типов можно запросить за раз.")
    history_max_page_size: int = Field(..., description="Максимальный limit в `GET /history`.")
    text_language: str = Field("en", description="Язык текста, который принимает генератор.")


# ------------------------------------------------------------------------ тексты

class RandomTextResponse(BaseModel):
    level: CEFRLevel
    text: str = Field(..., description="Случайный текст из датасета (уже очищен от артефактов).")
    length: int = Field(..., description="Длина текста в символах.")


class TextValidationRequest(BaseModel):
    text: str = Field(..., description="Текст для проверки.", examples=[EXAMPLE_TEXT])


class TextValidationResponse(BaseModel):
    valid: bool = Field(..., description="Подходит ли текст для генерации.")
    length: int = Field(..., description="Длина текста в символах (после strip).")
    is_english: Optional[bool] = Field(
        None, description="Результат определения языка. null — язык не проверялся, "
                          "потому что текст не прошёл проверку длины.")
    reason: Optional[str] = Field(None, description="Почему текст не подошёл (null, если valid=true).")


class TextStatsResponse(BaseModel):
    total: int = Field(..., description="Всего подходящих текстов в датасете.")
    by_level: dict[str, int] = Field(..., description="Число текстов по уровням CEFR.",
                                     examples=[{"A1": 120, "A2": 340, "B1": 410}])


# -------------------------------------------------------------------- упражнения

class MatchingOptions(BaseModel):
    """Содержимое `options` у упражнения типа 3."""
    terms: list[str] = Field(..., description="Термины (левая колонка).")
    definitions: list[str] = Field(..., description="Определения (правая колонка, перемешаны).")


class Exercise(BaseModel):
    """Одно упражнение. Набор полей зависит от типа — см. `GET /meta/exercise-types`.

    Лишние поля, которые может добавить генератор, не отбрасываются.
    """
    model_config = ConfigDict(
        extra="allow",
        json_schema_extra={
            "examples": [{
                "question": "How many eggs can the queen lay a day?",
                "options": ["Up to two hundred", "Up to two thousand", "Up to twenty", "Up to twenty thousand"],
                "answer": "Up to two thousand",
            }]
        },
    )
    question: Optional[str] = Field(
        None, description="Текст вопроса или утверждения. У типа 3 — всегда "
                          "«Match each term with its definition.». У типа 4 пропуск обозначен символом «□».")
    options: Optional[Union[MatchingOptions, list[str]]] = Field(
        None, description="Варианты: список строк (типы 2, 4, 5, 6) или объект "
                          "`{terms, definitions}` (тип 3). У типа 1 — пустой список.")
    answer: AnswerValue = Field(
        ..., description="Правильный ответ: строка (типы 1, 2, 4, 5), список строк (тип 6) "
                         "или словарь `{термин: определение}` (тип 3).")


class GenerateRequest(BaseModel):
    text: str = Field(
        ..., min_length=1,
        description="Английский текст, по которому строятся упражнения. Длина проверяется "
                    "по границам из `GET /meta/limits`.",
        examples=[EXAMPLE_TEXT])
    types: list[int] = Field(
        default_factory=lambda: [2], min_length=1, max_length=len(TYPE_NAMES),
        description="Номера типов упражнений, можно несколько. Дубликаты убираются. "
                    "Генератор сейчас умеет типы 1–5; тип 6 вернёт 422 (см. `GET /meta/exercise-types`). "
                    "По умолчанию `[2]` (как в интерфейсе Streamlit).",
        examples=[[2, 4]])

    @field_validator("types")
    @classmethod
    def _validate_types(cls, value: list[int]) -> list[int]:
        unknown = [t for t in value if t not in TYPE_NAMES]
        if unknown:
            raise ValueError(f"Неизвестные типы упражнений: {unknown}. Допустимо: 1–{len(TYPE_NAMES)}.")
        return list(dict.fromkeys(value))  # убрать дубликаты, сохранив порядок


class GenerateResponse(BaseModel):
    results: dict[int, list[Exercise]] = Field(
        ..., description="Упражнения по типам. В JSON ключи — строки: `\"2\"`, `\"4\"`.")
    saved_to_history: bool = Field(
        ..., description="Сохранена ли генерация в историю (только для авторизованных).")
    history_id: Optional[int] = Field(
        None, description="id записи в `GET /history/{id}` (null для анонимных запросов).")


class CheckRequest(BaseModel):
    exercise_type: int = Field(..., ge=1, le=6, description="Тип проверяемых упражнений.")
    exercises: list[Exercise] = Field(
        ..., min_length=1,
        description="Упражнения ровно в том виде, как вернул `/exercises/generate` "
                    "(вместе с правильными ответами — сервер ничего не хранит между запросами).")
    answers: list[Optional[AnswerValue]] = Field(
        ...,
        description="Ответы пользователя **в том же порядке** и в том же количестве, что `exercises`. "
                    "`null` или пустое значение — вопрос без ответа. Формат: строка (типы 1, 2, 4, 5), "
                    "список выбранных вариантов (тип 6), словарь `{термин: определение}` "
                    "в единственном элементе (тип 3).",
        examples=[["Up to two thousand"]])


class CheckItem(BaseModel):
    index: int = Field(..., description="Номер упражнения в запросе (с нуля).")
    status: Literal["correct", "incorrect", "unanswered", "self_check"] = Field(
        ..., description="`correct` — верно; `incorrect` — неверно; `unanswered` — нет ответа; "
                         "`self_check` — тип 1, оценивает сам пользователь.")
    user_answer: Optional[AnswerValue] = Field(None, description="Ответ пользователя как он пришёл.")
    correct_answer: AnswerValue = Field(..., description="Правильный ответ.")
    missing: Optional[list[str]] = Field(None, description="Тип 6: правильные варианты, которые не выбраны.")
    extra: Optional[list[str]] = Field(None, description="Тип 6: лишние выбранные варианты.")
    pairs: Optional[dict[str, bool]] = Field(
        None, description="Тип 3: для каждого термина — верно ли выбрано определение.")


class CheckResponse(BaseModel):
    exercise_type: int
    total: int = Field(..., description="Сколько единиц проверено: вопросов; для типа 3 — пар; "
                                        "для типа 1 всегда 0.")
    correct: int = Field(..., description="Сколько из них верно («Правильных ответов: N из M»).")
    items: list[CheckItem]


# ---------------------------------------------------------------- авторизация

_USERNAME_PATTERN = r"^[A-Za-z0-9_.\-]{3,32}$"
_EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterRequest(BaseModel):
    username: str = Field(..., pattern=_USERNAME_PATTERN,
                          description="Логин: 3–32 символа, латинские буквы, цифры, `_`, `.`, `-`.",
                          examples=["anna_k"])
    password: str = Field(..., min_length=8, max_length=72,
                          description="Пароль, 8–72 символа (ограничение алгоритма bcrypt — 72 байта).",
                          examples=["correct-horse-battery"])
    email: str = Field(..., pattern=_EMAIL_PATTERN, max_length=254, examples=["anna@example.com"])
    first_name: str = Field(..., min_length=1, max_length=64, examples=["Anna"])
    last_name: str = Field("", max_length=64, examples=["Karenina"])

    @field_validator("password")
    @classmethod
    def _bcrypt_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Пароль длиннее 72 байт (кириллица занимает по 2 байта на символ).")
        return value


class LoginRequest(BaseModel):
    username: str = Field(..., examples=["anna_k"])
    password: str = Field(..., examples=["correct-horse-battery"])


class UserPublic(BaseModel):
    username: str = Field(..., description="Логин (ключ в config.yaml).")
    name: str = Field(..., description="Отображаемое имя.")
    email: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str = Field(..., description="JWT. Передавайте в заголовке `Authorization: Bearer <токен>`.")
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(..., description="Через сколько секунд токен перестанет действовать.")
    user: UserPublic


# ----------------------------------------------------------------------- история

class HistoryItem(BaseModel):
    id: int
    created_at: datetime = Field(..., description="Время генерации (UTC).")
    exercise_types: list[int] = Field(..., description="Какие типы упражнений были сгенерированы.")
    text_preview: str = Field(..., description="Начало исходного текста.")
    text_length: int = Field(..., description="Полная длина исходного текста.")


class HistoryPage(BaseModel):
    total: int = Field(..., description="Всего записей у пользователя.")
    limit: int = Field(..., ge=1, le=HISTORY_MAX_PAGE_SIZE)
    offset: int = Field(..., ge=0)
    items: list[HistoryItem]


class HistoryDetail(BaseModel):
    id: int
    created_at: datetime
    exercise_types: list[int]
    text: str = Field(..., description="Полный исходный текст.")
    results: dict[int, list[Exercise]] = Field(..., description="Сохранённые упражнения по типам.")
