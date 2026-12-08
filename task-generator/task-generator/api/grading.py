"""Автоматическая проверка ответов — те же правила, что в render_type1..6 из app.py.

Модуль не зависит ни от FastAPI, ни от Pydantic: принимает и возвращает обычные
dict/list, поэтому его легко тестировать отдельно.

Правила:
    1  фактические вопросы — НЕ проверяются автоматически (status="self_check")
    2  один правильный — точное совпадение строки с answer
    3  соединить пары  — каждая пара «термин → определение» проверяется отдельно
    4  пропуски        — без учёта регистра и пробелов по краям
    5  True/False/NS   — точное совпадение строки с answer
    6  мн. выбор       — множество выбранных == множество правильных
"""
from typing import Any


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) == 0
    return False


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def _grade_single(exercise_type: int, index: int, exercise: dict, user_answer: Any) -> dict:
    correct_answer = exercise["answer"]
    item = {
        "index": index,
        "status": "unanswered",
        "user_answer": user_answer,
        "correct_answer": correct_answer,
        "missing": None,
        "extra": None,
        "pairs": None,
    }

    if exercise_type == 1:
        item["status"] = "self_check"
        return item

    if _is_empty(user_answer):
        return item  # unanswered

    if exercise_type in (2, 5):
        ok = user_answer == correct_answer
    elif exercise_type == 4:
        ok = str(user_answer).strip().lower() == str(correct_answer).strip().lower()
    elif exercise_type == 6:
        correct_set = set(_as_list(correct_answer))
        selected_set = set(_as_list(user_answer))
        ok = selected_set == correct_set
        if not ok:
            item["missing"] = sorted(correct_set - selected_set)
            item["extra"] = sorted(selected_set - correct_set)
    else:
        raise ValueError(f"Неизвестный тип упражнения: {exercise_type}")

    item["status"] = "correct" if ok else "incorrect"
    return item


def _grade_matching(exercise: dict, connections: Any) -> dict:
    """Тип 3: connections — словарь {термин: выбранное определение}."""
    correct_pairs = exercise["answer"]
    connections = connections if isinstance(connections, dict) else {}
    pairs = {
        term: connections.get(term) == definition
        for term, definition in correct_pairs.items()
    }
    if not connections:
        status = "unanswered"
    elif all(pairs.values()):
        status = "correct"
    else:
        status = "incorrect"
    return {
        "index": 0,
        "status": status,
        "user_answer": connections or None,
        "correct_answer": correct_pairs,
        "missing": None,
        "extra": None,
        "pairs": pairs,
    }


def grade_exercises(exercise_type: int, exercises: list, answers: list) -> dict:
    """Проверяет ответы к набору упражнений одного типа.

    exercises — список упражнений как их вернул /exercises/generate;
    answers   — ответы пользователя ровно в том же порядке (None = нет ответа).
    Для типа 3 в обоих списках ровно один элемент, а ответ — словарь соединений.

    Возвращает {"exercise_type", "total", "correct", "items"}, где total — число
    проверяемых единиц (вопросов; для типа 3 — пар; для типа 1 — 0).
    """
    if len(answers) != len(exercises):
        raise ValueError(
            f"Число ответов ({len(answers)}) не совпадает с числом упражнений ({len(exercises)})."
        )
    if exercise_type == 3 and len(exercises) != 1:
        raise ValueError("Для типа 3 должно быть ровно одно упражнение (набор пар).")
    if exercise_type not in (1, 2, 3, 4, 5, 6):
        raise ValueError(f"Неизвестный тип упражнения: {exercise_type}")

    if exercise_type == 3:
        items = [_grade_matching(exercises[0], answers[0])]
        pairs = items[0]["pairs"]
        return {
            "exercise_type": 3,
            "total": len(pairs),
            "correct": sum(1 for ok in pairs.values() if ok),
            "items": items,
        }

    items = [
        _grade_single(exercise_type, i, ex, ans)
        for i, (ex, ans) in enumerate(zip(exercises, answers))
    ]
    gradable = exercise_type != 1
    return {
        "exercise_type": exercise_type,
        "total": len(items) if gradable else 0,
        "correct": sum(1 for it in items if it["status"] == "correct"),
        "items": items,
    }
