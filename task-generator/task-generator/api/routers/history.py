"""История генераций — та же таблица, что и «📜 Моя история» в Streamlit."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from .. import config, database
from ..schemas import COMMON_RESPONSES, ErrorResponse, HistoryDetail, HistoryItem, HistoryPage
from ..security import get_current_username

router = APIRouter(prefix="/history", tags=["История"])

_NOT_FOUND = {404: {"model": ErrorResponse, "description": "Записи нет или она принадлежит другому пользователю."}}


@router.get(
    "",
    response_model=HistoryPage,
    summary="Список моих генераций",
    operation_id="list_history",
    responses=COMMON_RESPONSES,
)
def list_history(
    limit: int = Query(20, ge=1, le=config.HISTORY_MAX_PAGE_SIZE, description="Размер страницы."),
    offset: int = Query(0, ge=0, description="Сколько записей пропустить."),
    username: str = Depends(get_current_username),
):
    """Постраничный список генераций текущего пользователя, новые — первыми.

    В списке нет самих упражнений (только id, время, типы и начало текста), чтобы
    ответ был лёгким; полную запись отдаёт `GET /history/{history_id}`.
    В Streamlit сайдбар показывает первые 20 записей — это значения по умолчанию.
    """
    rows, total = database.list_generations(username, limit, offset)
    items = [
        HistoryItem(
            id=row["id"],
            created_at=row["created_at"],
            exercise_types=database.parse_types(row["exercise_type"]),
            text_preview=(row["text_content"] or "")[: config.HISTORY_TEXT_PREVIEW_CHARS],
            text_length=len(row["text_content"] or ""),
        )
        for row in rows
    ]
    return HistoryPage(total=total, limit=limit, offset=offset, items=items)


@router.get(
    "/{history_id}",
    response_model=HistoryDetail,
    summary="Одна запись истории целиком",
    operation_id="get_history_item",
    responses={**COMMON_RESPONSES, **_NOT_FOUND},
)
def get_history_item(history_id: int, username: str = Depends(get_current_username)):
    """Полная запись: исходный текст и все сохранённые упражнения по типам.

    Понимает и старый формат записей (где в `result_json` лежал просто список упражнений).
    Чужие записи недоступны — вернётся 404.
    """
    row = database.get_generation(username, history_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Запись не найдена.")
    return HistoryDetail(
        id=row["id"],
        created_at=row["created_at"],
        exercise_types=database.parse_types(row["exercise_type"]),
        text=row["text_content"] or "",
        results=database.parse_results(row["result_json"], row["exercise_type"]),
    )


@router.delete(
    "/{history_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удалить запись истории",
    operation_id="delete_history_item",
    responses={**COMMON_RESPONSES, **_NOT_FOUND},
)
def delete_history_item(history_id: int, username: str = Depends(get_current_username)):
    """Удаляет запись текущего пользователя. Успех — пустой ответ 204; необратимо."""
    if not database.delete_generation(username, history_id):
        raise HTTPException(status_code=404, detail="Запись не найдена.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
