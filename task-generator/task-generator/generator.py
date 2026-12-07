import json
import os
import random
import re
import time
import uuid
import warnings
import requests

# ---------------------------------------------------------------------------
# НАСТРОЙКИ
# ---------------------------------------------------------------------------

# Файл с ключом (лежит рядом с generator.py). НЕ загружать на GitHub!
KEY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "key.txt")

MODEL = "GigaChat-2"

# Проверка сертификата. Пока False, как в вашем блокноте.
# Когда установите сертификаты Минцифры, поменяйте на True.
VERIFY_SSL = False
if not VERIFY_SSL:
    warnings.filterwarnings("ignore", message="Unverified HTTPS request")

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
CHAT_URL = "https://api.giga.chat/v1/chat/completions"
SCOPE = "GIGACHAT_API_PERS"

# Сколько заданий в каждом типе (задаём мы, пользователь это не выбирает)
COUNTS = {1: 5, 2: 5, 3: 5, 4: 5, 5: 7}
MAX_TEXT_CHARS = 13000    # слишком длинные тексты не принимаем
MIN_TEXT_CHARS = 200     # слишком короткие тоже
MAX_ATTEMPTS = 3          # сколько раз пробуем, если модель ответила не по форме


# ---------------------------------------------------------------------------
# ПРОМПТЫ (из вашего блокнота; число заданий подставляется вместо {count})
# ---------------------------------------------------------------------------

PROMPTS = {
    1: """
Ты преподаватель английского языка уровня C2.
Создай ровно {count} фактических вопросов по предоставленному тексту.
Вопросы должны проверять понимание фактов, прямо содержащихся в тексте.
Не добавляй варианты ответов.
Для каждого вопроса укажи правильный ответ.
Вопросы и ответы должны быть на английском языке.

Верни только валидный JSON следующей структуры:
{
  "type": 1,
  "questions": [
    {"question": "Question?", "answer": "Answer"}
  ]
}
""",

    2: """
Ты преподаватель английского языка уровня C2.
Создай ровно {count} вопросов с выбором одного правильного ответа.
Для каждого вопроса создай ровно 4 варианта ответа.
Только один вариант должен быть правильным.
Неправильные варианты должны быть правдоподобными.
Вопросы, варианты и ответы должны быть на английском языке.

Верни только валидный JSON следующей структуры:
{
  "type": 2,
  "questions": [
    {
      "question": "Question?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "answer": "Option A"
    }
  ]
}
""",

    3: """
Ты преподаватель английского языка уровня C2.
Выбери ровно {count} важных терминов или понятий из текста.
Для каждого термина составь точное определение на английском языке.
Определения должны соответствовать содержанию текста.
Термины и определения не должны дублировать друг друга.

Верни только валидный JSON следующей структуры:
{
  "type": 3,
  "pairs": [
    {"term": "Term", "definition": "Definition"}
  ]
}
""",

    4: """
Ты преподаватель английского языка уровня C2.
Создай упражнение на заполнение ровно {count} пропусков
в предложениях, основанных на предоставленном тексте.

Правила:
1. В каждом предложении должен быть ровно ОДИН пропуск,
   обозначенный символом □.
2. Пропуск это ровно ОДНО слово. Существительное, прилагательное, глагол или наречие. Словосочетания, фразовые глаголы
   (например, "pull off"), устойчивые выражения и названия из нескольких
   слов в пропуск НЕ ставь.
3. Пропуск заменяет слово целиком, в той форме, в которой оно стоит
   в предложении. К символу □ нельзя приписывать окончания или буквы
   (неправильно: "□ing", правильно: "□"). Слова, стоящие рядом с пропуском,
   в ответ не входят: не включай их в "sentence_answer".
4. Не ставь в пропуск имена собственные (имена людей, названия городов,
   стран, организаций, наград, фильмов и т.п.) и числа.
5. Не копируй предложения из текста слово в слово: перефразируй их
   (измени структуру предложения или подбери синонимы), сохраняя смысл
   и факты текста.
6. Пропущенные слова должны быть разными.
7. Не используй символ подчёркивания "_" ни в предложениях, ни в ответах.
8. В поле "sentence_answer" укажи пропущенное слово в начальной
   (словарной) форме: существительные в единственном числе,
   прилагательные и наречия в базовой форме, глаголы в форме
   "to + инфинитив" (например, "to knock").
9. В поле "pos" укажи часть речи этого слова в данном предложении:
   "noun", "verb", "adjective" или "adverb". Слова других частей речи
   в пропуск не ставь.
Не изменяй смысл исходного текста.

Верни только валидный JSON следующей структуры:
{
  "type": 4,
  "questions": [
    {
      "sentence": "Someone was □ on his door.",
      "sentence_answer": "knocking",
      "pos": "verb"
    }
  ]
}
""",

    5: """
Ты преподаватель английского языка уровня C2.
Создай ровно {count} утверждений по предоставленному тексту.
Каждое утверждение должно относиться ровно к одной категории:
True, False или Not Stated.

True — утверждение прямо подтверждается текстом.
False — утверждение противоречит информации в тексте.
Not Stated — в тексте недостаточно информации,
чтобы подтвердить или опровергнуть утверждение.

Распредели категории между вопросами.
Не используй утверждения, которые можно оценить неоднозначно.
Для каждого утверждения укажи правильную категорию.
Cведения извне текста или придуманную информацию можно добавлять ТОЛЬКО для утверждения с ответом Not Stated.
Среди утверждений должно быть как минимум два каждого вида: True, False, Not Stated.

Верни только валидный JSON следующей структуры:
{
  "type": 5,
  "questions": [
    {
      "statement": "The reef is located near Australia.",
      "answer": "True"
    }
  ]
}
"""
}

# Какие поля обязательны у каждого элемента списка, и как называется сам список
STRUCTURE = {
    1: ("questions", ["question", "answer"]),
    2: ("questions", ["question", "options", "answer"]),
    3: ("pairs", ["term", "definition"]),
    4: ("questions", ["sentence", "sentence_answer", "pos"]),
    5: ("questions", ["statement", "answer"]),
}


# ---------------------------------------------------------------------------
# КЛЮЧ И ТОКЕН
# ---------------------------------------------------------------------------

def load_auth_key():
    """Находит ключ авторизации: секреты Streamlit -> переменная окружения -> key.txt."""
    # 1. Секреты Streamlit (работают только внутри сайта на Streamlit)
    try:
        import streamlit as st
        if "GIGACHAT_AUTH_KEY" in st.secrets:
            return str(st.secrets["GIGACHAT_AUTH_KEY"]).strip()
    except Exception:
        pass

    # 2. Переменная окружения
    key = os.environ.get("GIGACHAT_AUTH_KEY")
    if key:
        return key.strip()

    # 3. Файл key.txt
    if os.path.exists(KEY_PATH):
        with open(KEY_PATH, "r", encoding="utf-8") as f:
            return f.read().strip()

    raise RuntimeError(
        "Не найден ключ GigaChat. Положите его в файл key.txt рядом с generator.py "
        "или задайте GIGACHAT_AUTH_KEY."
    )


# Токен живёт ~30 минут, поэтому запоминаем его и берём новый только когда нужно
_token_cache = {"token": None, "expires_at": 0.0}


def get_token():
    """Возвращает действующий токен доступа (получает новый, если старый истёк)."""
    if _token_cache["token"] and time.time() < _token_cache["expires_at"]:
        return _token_cache["token"]

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
        "RqUID": str(uuid.uuid4()),
        "Authorization": f"Basic {load_auth_key()}",
    }
    response = requests.post(
        OAUTH_URL, headers=headers, data=f"scope={SCOPE}",
        verify=VERIFY_SSL, timeout=30,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Не удалось получить токен: {response.status_code} {response.text}")

    data = response.json()
    _token_cache["token"] = data["access_token"]
    # expires_at приходит в миллисекундах; оставляем запас в минуту
    expires_ms = data.get("expires_at")
    if expires_ms:
        _token_cache["expires_at"] = expires_ms / 1000 - 60
    else:
        _token_cache["expires_at"] = time.time() + 25 * 60
    return _token_cache["token"]


# ---------------------------------------------------------------------------
# ЗАПРОС К GIGACHAT
# ---------------------------------------------------------------------------

def ask_gigachat(system_prompt, user_text):
    """Отправляет запрос к GigaChat и возвращает текст ответа модели."""
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},  # что модель должна делать
            {"role": "user", "content": user_text},        # текст, с которым она работает
        ],
        "stream": False,
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {get_token()}",
    }
    response = requests.post(
        CHAT_URL, headers=headers, data=json.dumps(payload),
        verify=VERIFY_SSL, timeout=120,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Ошибка запроса: {response.status_code} {response.text}")
    return response.json()["choices"][0]["message"]["content"]


# ---------------------------------------------------------------------------
# РАЗБОР И ПРОВЕРКА ОТВЕТА
# ---------------------------------------------------------------------------

def _clean_json(raw):
    """Убирает ```json ... ``` вокруг ответа, если модель их добавила."""
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return raw.strip()


def _check_structure(exercise, exercise_type, source_text=None):
    """Проверяет, что в ответе есть нужный список и нужные поля. Иначе ValueError."""
    if not isinstance(exercise, dict):
        raise ValueError("Ответ модели не является JSON-объектом.")
    if exercise.get("type") != exercise_type:
        raise ValueError("Модель вернула неправильный тип упражнения.")

    list_name, fields = STRUCTURE[exercise_type]
    items = exercise.get(list_name)
    if not isinstance(items, list) or not items:
        raise ValueError(f"В ответе нет списка «{list_name}» или он пустой.")

    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Элемент {i} имеет неправильный вид.")
        for field in fields:
            if field not in item or item[field] in (None, "", []):
                raise ValueError(f"В элементе {i} нет поля «{field}».")

    if exercise_type == 2:
        for i, item in enumerate(items, 1):
            if len(item["options"]) != 4:
                raise ValueError(f"В вопросе {i} не 4 варианта ответа.")
            if item["answer"] not in item["options"]:
                raise ValueError(f"В вопросе {i} правильного ответа нет среди вариантов.")

    if exercise_type == 3:
        terms = [item["term"] for item in items]
        definitions = [item["definition"] for item in items]
        if len(set(terms)) != len(terms) or len(set(definitions)) != len(definitions):
            raise ValueError("Термины или определения повторяются.")

    if exercise_type == 4:
        normalized_source = None
        if source_text is not None:
            normalized_source = " ".join(source_text.replace("_", " ").lower().split())

        for i, item in enumerate(items, 1):
            sentence = item["sentence"]
            form = item["sentence_answer"].strip()

            if sentence.count("□") != 1:
                raise ValueError(f"В предложении {i} должен быть ровно один пропуск □.")
            if re.search(r"[A-Za-z]□|□[A-Za-z]", sentence):
                raise ValueError(f"В предложении {i} к пропуску приписаны буквы или окончание.")
            if "_" in sentence or "_" in form:
                raise ValueError(f"В задании {i} есть символ подчёркивания.")
            if len(form.split()) != 1:
                raise ValueError(f"В задании {i} пропуск должен быть ровно одним словом.")
            if item["pos"] not in ("noun", "verb", "adjective", "adverb"):
                raise ValueError(f"В задании {i} неподходящая часть речи.")

    if exercise_type == 5:
        for i, item in enumerate(items, 1):
            if item["answer"] not in ("True", "False", "Not Stated"):
                raise ValueError(f"В утверждении {i} ответ не True/False/Not Stated.")


def _check_input(text, exercise_type):
    if exercise_type not in PROMPTS:
        raise ValueError("Тип упражнения должен быть от 1 до 5.")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Текст пустой.")
    length = len(text.strip())
    if length < MIN_TEXT_CHARS:
        raise ValueError(f"Текст слишком короткий (минимум {MIN_TEXT_CHARS} символов).")
    if length > MAX_TEXT_CHARS:
        raise ValueError(f"Текст слишком длинный (максимум {MAX_TEXT_CHARS} символов).")
    return COUNTS[exercise_type]


# ---------------------------------------------------------------------------
# ГЛАВНЫЕ ФУНКЦИИ
# ---------------------------------------------------------------------------

def generate_exercise(text, exercise_type):
    """
    Генерирует упражнение выбранного типа и возвращает «сырой» ответ модели
    (как в блокноте). Если ответ не по форме, пробует ещё раз (до MAX_ATTEMPTS).
    """
    count = _check_input(text, exercise_type)
    prompt = PROMPTS[exercise_type].replace("{count}", str(count))
    list_name = STRUCTURE[exercise_type][0]

    last_error = None
    exercise = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = ask_gigachat(prompt, text)
        try:
            exercise = json.loads(_clean_json(raw))
            _check_structure(exercise, exercise_type)
        except (json.JSONDecodeError, ValueError) as e:
            last_error = e
            exercise = None
            continue

        items = exercise[list_name]
        if len(items) == count:
            return exercise
        if len(items) > count:               # модель выдала лишнее: обрезаем
            exercise[list_name] = items[:count]
            return exercise
        # заданий меньше, чем просили: пробуем ещё раз; на последней попытке берём что есть
        last_error = ValueError(f"Модель вернула {len(items)} из {count} заданий.")
        if attempt == MAX_ATTEMPTS:
            return exercise

    raise ValueError(f"Не удалось получить корректное упражнение: {last_error}")

def to_base_form(word, pos):
    """
    Начальная форма слова с помощью лемматизатора (библиотека simplemma).
    Глаголы возвращаются в виде «to + инфинитив», остальные слова в словарной форме.
    """
    from simplemma import lemmatize          # импорт здесь, чтобы остальные типы работали и без неё

    lemma = lemmatize(word.strip().lower(), lang="en")
    return f"to {lemma}" if pos == "verb" else lemma

def to_contract(exercise):
    """Переводит ответ модели в формат контракта: список {question, options, answer}."""
    t = exercise["type"]
    result = []

    if t == 1:
        for q in exercise["questions"]:
            result.append({"question": q["question"], "options": [], "answer": q["answer"]})

    elif t == 2:
        for q in exercise["questions"]:
            result.append({"question": q["question"], "options": q["options"],
                           "answer": q["answer"]})

    elif t == 3:
        terms = [p["term"] for p in exercise["pairs"]]
        definitions = [p["definition"] for p in exercise["pairs"]]
        shuffled = definitions[:]
        for _ in range(10):                  # перемешиваем так, чтобы порядок не совпал с терминами
            random.shuffle(shuffled)
            if shuffled != definitions or len(shuffled) < 2:
                break
        result.append({
            "question": "Match each term with its definition.",
            "options": {"terms": terms, "definitions": shuffled},
            "answer": {p["term"]: p["definition"] for p in exercise["pairs"]},
        })

    elif t == 4:
        # «Банк слов»: начальные формы слов (их даёт лемматизатор) вперемешку.
        words = [to_base_form(q["sentence_answer"], q["pos"]) for q in exercise["questions"]]
        bank = words[:]
        for _ in range(10):                  # перемешиваем так, чтобы порядок не совпал с предложениями
            random.shuffle(bank)
            if bank != words or len(bank) < 2:
                break
        for q in exercise["questions"]:
            result.append({"question": q["sentence"], "options": bank,
                           "answer": q["sentence_answer"].strip()})

    elif t == 5:
        for q in exercise["questions"]:
            result.append({"question": q["statement"],
                           "options": ["True", "False", "Not Stated"],
                           "answer": q["answer"]})

    return result

def generate_exercises(text, exercise_type):
    exercise = generate_exercise(text, exercise_type)
    return {"exercises": to_contract(exercise)}


# Проверка

if __name__ == "__main__":
    sample_text = (
        "The Great Barrier Reef is the world's largest coral reef system. "
        "It lies off the coast of Queensland, Australia, and stretches "
        "for over 2,300 kilometres. The reef is home to thousands of "
        "species of fish, molluscs and corals, and it can even be seen "
        "from space."
    )
    result = generate_exercises(sample_text, exercise_type=3)
    print(json.dumps(result, ensure_ascii=False, indent=2))
