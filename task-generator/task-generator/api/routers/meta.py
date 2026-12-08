"""Служебные и справочные эндпоинты (без авторизации)."""
from fastapi import APIRouter
from fastapi.responses import RedirectResponse

from .. import config, database, services
from ..schemas import (
    ExerciseTypeInfo, HealthResponse, LevelInfo, LimitsInfo,
)

router = APIRouter()


@router.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@router.get(
    "/health",
    tags=["Служебные"],
    response_model=HealthResponse,
    summary="Проверка работоспособности",
    operation_id="health",
)
def health():
    """Быстрая проверка для мониторинга и балансировщиков.

    Проверяет, что открывается SQLite-база, существует CSV с текстами и найден ключ GigaChat.
    Сама модель **не вызывается** (это медленно), поэтому её доступность тут не проверяется.
    Если что-то недоступно, возвращается `status: "degraded"` (HTTP всё равно 200).
    """
    db_ok = database.ping()
    dataset_ok = services.dataset_available()
    key_ok = services.generator_configured()
    return HealthResponse(
        status="ok" if (db_ok and dataset_ok and key_ok) else "degraded",
        version=config.API_VERSION,
        database=db_ok,
        dataset=dataset_ok,
        generator_key=key_ok,
    )


@router.get(
    "/meta/exercise-types",
    tags=["Справочники"],
    response_model=list[ExerciseTypeInfo],
    summary="Типы упражнений",
    operation_id="list_exercise_types",
)
def exercise_types():
    """Все 6 типов упражнений: номер, название, подсказка, структура полей и число заданий.

    Тип 6 описан для совместимости с интерфейсом, но `generator.py` его пока не создаёт
    (`generation_available: false`).

    Используйте номера из этого списка в поле `types` запроса `POST /exercises/generate`.
    """
    return [
        ExerciseTypeInfo(
            id=t,
            name=name,
            hint=config.TYPE_HINTS[t],
            structure=config.TYPE_STRUCTURES[t],
            auto_graded=(t != 1),
            generation_available=(t in services.SUPPORTED_TYPES),
            exercises_per_request=services.exercises_count(t),
        )
        for t, name in config.TYPE_NAMES.items()
    ]


@router.get(
    "/meta/levels",
    tags=["Справочники"],
    response_model=list[LevelInfo],
    summary="Уровни CEFR",
    operation_id="list_levels",
)
def levels():
    """Уровни сложности A1–C2 с русскими названиями и числом доступных текстов.

    `texts_available` равен `null`, если файл `cefr_leveled_texts.csv` не найден.
    """
    counts = services.level_counts() if services.dataset_available() else {}
    return [
        LevelInfo(code=code, name=name, texts_available=counts.get(code))
        for code, name in config.LEVEL_NAMES.items()
    ]


@router.get(
    "/meta/limits",
    tags=["Справочники"],
    response_model=LimitsInfo,
    summary="Ограничения",
    operation_id="get_limits",
)
def limits():
    """Допустимая длина текста и другие ограничения API."""
    return LimitsInfo(
        min_text_chars=services.MIN_TEXT_CHARS,
        max_text_chars=services.MAX_TEXT_CHARS,
        max_exercise_types_per_request=len(services.SUPPORTED_TYPES),
        history_max_page_size=config.HISTORY_MAX_PAGE_SIZE,
    )
