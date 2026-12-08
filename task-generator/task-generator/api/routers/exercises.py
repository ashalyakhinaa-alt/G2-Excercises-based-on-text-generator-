"""Генерация упражнений и проверка ответов."""
import logging
from typing import Optional

import requests
from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from .. import database, grading, services
from ..schemas import (
    COMMON_RESPONSES, CheckRequest, CheckResponse, ErrorResponse,
    GenerateRequest, GenerateResponse,
)
from ..security import get_optional_username

logger = logging.getLogger("api.exercises")

router = APIRouter(prefix="/exercises", tags=["Упражнения"])


@router.post(
    "/generate",
    response_model=GenerateResponse,
    summary="Сгенерировать упражнения по тексту",
    operation_id="generate_exercises",
    responses={
        401: COMMON_RESPONSES[401],
        422: {"model": ErrorResponse, "description": "Текст не подходит (длина/язык) или тип не поддерживается генератором (6)."},
        502: {"model": ErrorResponse, "description": "GigaChat недоступен, не настроен ключ или модель не вернула корректный ответ."},
        504: {"model": ErrorResponse, "description": "GigaChat не ответил за отведённое время."},
    },
)
def generate(payload: GenerateRequest, username: Optional[str] = Depends(get_optional_username)):
    """Главный эндпоинт: принимает английский текст и список типов, возвращает упражнения.

    **Как это работает**

    1. Проверяется длина текста и язык (как на странице Streamlit).
    2. Для каждого запрошенного типа вызывается `generate_exercises(text, type)`.
    3. Если запрос **авторизован** (заголовок `Authorization: Bearer ...`), результат
       сохраняется в историю — ту же, что видна в сайдбаре Streamlit. Анонимные запросы
       работают так же, но ничего не сохраняют (`saved_to_history: false`).

    **Модель и объём.** Упражнения создаёт GigaChat (`generator.py`): по 5 заданий в типах 1–4
    и 7 в типе 5. Тип 6 в генераторе пока не реализован — такой запрос получит 422.

    **Время ответа.** Если модель отвечает не по форме, генератор повторяет запрос (до 3 попыток,
    таймаут каждой — 120 с). Типы выполняются последовательно: обычно это секунды на тип, но в худшем
    случае запрос может длиться минуты — выставьте клиентский таймаут с большим запасом.

    **Структура упражнений** зависит от типа — см. `GET /meta/exercise-types`.
    В ответе правильные ответы приходят сразу вместе с заданиями; скрывать их до
    нужного момента должен клиент (или используйте `POST /exercises/check`).
    """
    verdict = services.check_text(payload.text)
    if not verdict["valid"]:
        raise HTTPException(status_code=422, detail=verdict["reason"])

    unsupported = [t for t in payload.types if t not in services.SUPPORTED_TYPES]
    if unsupported:
        raise HTTPException(
            status_code=422,
            detail=f"Генератор пока не поддерживает типы {unsupported}. "
                   f"Доступны: {services.SUPPORTED_TYPES}.",
        )

    results = {}
    try:
        for exercise_type in payload.types:
            results[exercise_type] = services.generate(payload.text, exercise_type)
        # Заодно проверяем, что генератор вернул структуру, подходящую под схему.
        response = GenerateResponse(results=results, saved_to_history=False, history_id=None)
    except ValidationError:
        logger.exception("Генератор вернул упражнения неожиданной структуры")
        raise HTTPException(status_code=502, detail="Генератор вернул упражнения в неожиданном формате.")
    except requests.Timeout:
        logger.exception("GigaChat не ответил вовремя")
        raise HTTPException(status_code=504, detail="Модель не ответила вовремя. Попробуйте ещё раз.")
    except requests.RequestException:
        logger.exception("Нет связи с GigaChat")
        raise HTTPException(status_code=502, detail="Не удалось связаться с сервисом GigaChat.")
    except ValueError:
        # generator: после MAX_ATTEMPTS попыток модель так и не вернула корректный JSON.
        logger.exception("Модель вернула некорректное упражнение")
        raise HTTPException(status_code=502, detail="Модель не вернула корректное упражнение. Попробуйте ещё раз.")
    except Exception:
        # RuntimeError из generator: нет ключа, не получен токен, ответ API != 200.
        logger.exception("Ошибка генерации упражнений")
        raise HTTPException(status_code=502, detail="Сервис генерации недоступен или не настроен (проверьте ключ GigaChat).")

    if username:
        response.history_id = database.insert_generation(username, payload.text, payload.types, results)
        response.saved_to_history = True
    return response


@router.post(
    "/check",
    response_model=CheckResponse,
    summary="Проверить ответы пользователя",
    operation_id="check_answers",
    responses={422: {"model": ErrorResponse, "description": "Число ответов не совпадает с числом упражнений."}},
)
def check(payload: CheckRequest):
    """Автоматически проверяет ответы к упражнениям **одного типа**.

    Сервис ничего не хранит между запросами, поэтому вместе с ответами нужно прислать
    сами упражнения (с полем `answer`) — именно так, как их вернул `/exercises/generate`.

    | Тип | Формат ответа пользователя | Правило |
    |---|---|---|
    | 1 | строка | не проверяется (`self_check`), оценивает сам пользователь |
    | 2, 5 | строка — выбранный вариант | точное совпадение |
    | 3 | один элемент: `{термин: определение}` | каждая пара отдельно, см. `pairs` |
    | 4 | строка — вписанное слово | без учёта регистра и пробелов по краям |
    | 6 | список выбранных вариантов | множества должны совпасть; в ответе `missing` и `extra` |

    Счёт — `correct` из `total` — тот же, что показывает Streamlit («Правильных ответов: N из M»).
    """
    try:
        graded = grading.grade_exercises(
            payload.exercise_type,
            [ex.model_dump() for ex in payload.exercises],
            payload.answers,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return graded
