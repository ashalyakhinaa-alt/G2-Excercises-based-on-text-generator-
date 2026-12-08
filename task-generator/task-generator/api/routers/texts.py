"""Тексты: случайный текст из датасета и предварительная проверка своего текста."""
from fastapi import APIRouter, HTTPException, Query

from .. import services
from ..schemas import (
    CEFRLevel, ErrorResponse, RandomTextResponse, TextStatsResponse,
    TextValidationRequest, TextValidationResponse,
)

router = APIRouter(prefix="/texts", tags=["Тексты"])

_DATASET_MISSING = {503: {"model": ErrorResponse, "description": "Файл cefr_leveled_texts.csv не найден."}}


def _require_dataset() -> None:
    if not services.dataset_available():
        raise HTTPException(status_code=503, detail="Файл cefr_leveled_texts.csv не найден, выбор текста недоступен.")


@router.get(
    "/random",
    response_model=RandomTextResponse,
    summary="Случайный текст заданного уровня",
    operation_id="get_random_text",
    responses={
        404: {"model": ErrorResponse, "description": "На выбранном уровне нет подходящих текстов."},
        **_DATASET_MISSING,
    },
)
def random_text(
    level: CEFRLevel = Query(
        CEFRLevel.B1,
        description="Уровень CEFR. По умолчанию B1 — как в интерфейсе Streamlit.",
    ),
):
    """Аналог кнопки **«🎲 Выбрать случайный текст»**.

    Берёт случайный текст выбранного уровня из датасета. Тексты уже очищены
    (убраны BOM, `_`, токены `-LRB-`/`-RRB-`) и отфильтрованы по допустимой длине,
    поэтому результат можно сразу отправлять в `POST /exercises/generate`.
    Каждый вызов возвращает новый случайный текст.
    """
    _require_dataset()
    text = services.pick_random_text(level.value)
    if text is None:
        raise HTTPException(status_code=404, detail=f"Для уровня {level.value} нет подходящих текстов.")
    return RandomTextResponse(level=level, text=text, length=len(text))


@router.get(
    "/stats",
    response_model=TextStatsResponse,
    summary="Статистика датасета",
    operation_id="get_text_stats",
    responses=_DATASET_MISSING,
)
def text_stats():
    """Сколько подходящих текстов лежит в датасете — всего и по каждому уровню."""
    _require_dataset()
    by_level = services.level_counts()
    return TextStatsResponse(total=sum(by_level.values()), by_level=by_level)


@router.post(
    "/validate",
    response_model=TextValidationResponse,
    summary="Проверить текст",
    operation_id="validate_text",
)
def validate_text(payload: TextValidationRequest):
    """Проверяет свой текст **без обращения к модели** (быстро и бесплатно).

    Те же правила, что и на странице: длина в допустимых границах и язык — английский.
    Всегда отвечает 200; результат — в поле `valid`, причина отказа — в `reason`.
    Удобно проверять текст перед дорогим `POST /exercises/generate`.
    """
    return TextValidationResponse(**services.check_text(payload.text))
