# Для запуска сайта пишем в терминал python -m streamlit run app.py
#python -m pip install langdetect
import streamlit as st
import pandas as pd
import os
import streamlit.components.v1 as components
import html
import math
import json
import sqlite3
import streamlit_authenticator as stauth
import yaml
from yaml.loader import SafeLoader
from langdetect import detect, LangDetectException

from generator import generate_exercises, MAX_TEXT_CHARS, MIN_TEXT_CHARS

# 1. set_page_config — ПЕРВОЙ командой Streamlit
st.set_page_config(page_title="Генератор упражнений", page_icon="📝", layout="centered")

# --- Инициализация базы истории ---
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS generation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                text_content TEXT,
                exercise_type TEXT,
                result_json TEXT
            )
        """)
        conn.commit()

init_db()

# 2. Загрузка config и создание authenticator
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.yaml")

with open(CONFIG_PATH, encoding="utf-8") as file:
    config = yaml.load(file, Loader=SafeLoader)

authenticator = stauth.Authenticate(
    config["credentials"],
    config["cookie"]["name"],
    config["cookie"]["key"],
    config["cookie"]["expiry_days"],
)

# 3. Аутентификация — ОПЦИОНАЛЬНА
auth_status = st.session_state.get("authentication_status")

if auth_status:
    st.sidebar.success(f"Вы вошли как **{st.session_state.get('name')}**")
    authenticator.logout("Выйти", "sidebar")
else:
    with st.sidebar.expander("🔐 Вход / Регистрация (необязательно)"):
        tab_login, tab_register = st.tabs(["Вход", "Регистрация"])

        with tab_login:
            authenticator.login()

        with tab_register:
            try:
                email, username, name = authenticator.register_user(pre_authorized=None)
                if email:
                    st.success("Регистрация успешна! Теперь войдите на вкладке «Вход».")
                    with open(CONFIG_PATH, "w", encoding="utf-8") as file:
                        yaml.dump(config, file, default_flow_style=False, allow_unicode=True)
            except Exception as e:
                st.error(e)

# --- История в сайдбаре для вошедших ---
current_username = st.session_state.get("username")

if current_username:
    with st.sidebar.expander("📜 Моя история"):
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT id, created_at, exercise_type, text_content, result_json
                   FROM generation_history
                   WHERE username = ?
                   ORDER BY created_at DESC
                   LIMIT 20""",
                (current_username,)
            ).fetchall()

        if not rows:
            st.caption("Пока нет сохранённых заданий.")
        else:
            for row in rows:
                label = f"{row['created_at'][:16]} · Типы {row['exercise_type']}"
                if st.button(label, key=f"hist_{row['id']}"):
                    data = json.loads(row["result_json"])
                    if isinstance(data, list):
                        data = {int(row["exercise_type"]): data}
                    else:
                        data = {int(k): v for k, v in data.items()}

                    st.session_state["results"] = data
                    st.session_state["result_types"] = [
                        int(x) for x in str(row["exercise_type"]).split(",")
                    ]
                    st.session_state["gen_id"] = st.session_state.get("gen_id", 0) + 1
                    
                    for t in st.session_state["result_types"]:
                        st.session_state[f"show_answers_{t}"] = False
                        
                    st.rerun()

# НАСТРОЙКИ

TYPE_NAMES = {
    1: "Фактические вопросы (без вариантов ответа)",
    2: "Тест с вариантами ответа (один правильный)",
    3: "Соединить термин с определением",
    4: "Заполнить пропуски",
    5: "Верно / Неверно / Не сказано в тексте",
    6: "Тест с множественным выбором (несколько правильных)",
}

CEFR_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cefr_leveled_texts.csv")

LEVEL_NAMES = {
    "A1": "начальный",
    "A2": "элементарный",
    "B1": "средний",
    "B2": "выше среднего",
    "C1": "продвинутый",
    "C2": "профессиональный",
}


@st.cache_data
def load_texts():
    """Читает файл с текстами один раз и чистит его."""
    df = pd.read_csv(CEFR_PATH)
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

MATCHING_COMPONENT = components.declare_component(
    "matching_component",
    path=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "matching_component"
    )
)

# ОТОБРАЖЕНИЕ КАЖДОГО ТИПА УПРАЖНЕНИЙ

def render_type1(exercises, show_answers, gen_id):
    """Тип 1: вопрос и поле для ответа."""
    st.info(
    "Обратите внимание: правильный ответ может быть сформулирован "
    "по-разному. Сравните свой ответ с предложенным и самостоятельно "
    "оцените, правильно ли вы ответили."
    )
    for i, ex in enumerate(exercises):
        st.markdown(f"**{i + 1}.** {ex['question']}")
        st.text_input("Ваш ответ", key=f"{gen_id}_q{i}", label_visibility="collapsed")
        if show_answers:
            st.success(f"Ответ: {ex['answer']}")


def render_type2(exercises, show_answers, gen_id):
    """Тип 2: вопрос и 4 варианта ответа (один правильный)."""
    correct_count = 0

    for i, ex in enumerate(exercises):
        st.markdown(f"**{i + 1}.** {ex['question']}")

        selected = st.radio(
            "Выберите ответ",
            ex["options"],
            index=None,
            key=f"{gen_id}_q{i}",
            label_visibility="collapsed"
        )

        if show_answers:
            if selected == ex["answer"]:
                correct_count += 1
                st.success("Ответ верный ✓")
            else:
                st.error("Ответ неверный ✗")
                st.success(f"Правильный ответ: {ex['answer']}")

    if show_answers:
        st.divider()
        st.subheader(
            f"Правильных ответов: {correct_count} из {len(exercises)}"
        )


def render_type3(exercises, show_answers, gen_id):
    """Тип 3: соединить термины с определениями."""
    ex = exercises[0]

    terms = ex["options"]["terms"]
    definitions = ex["options"]["definitions"]

    st.info(
        "**Как выполнять задание.** Зажмите термин левой кнопкой мыши и проведите "
        "линию к подходящему определению. Вести линию точно в центр блока не нужно: "
        "достаточно поднести её близко, и блок её притянет. Чтобы изменить ответ, "
        "просто проведите линию заново.\n\n"
        "Кнопка «Проверить ответы» под заданием показывает, что вы соединили "
        "правильно (зелёным) и неправильно (красным). Кнопка «Показать правильные "
        "ответы» внизу страницы выводит верные пары."
    )

    state_key = f"matching_value_{gen_id}"

    initial_value = st.session_state.get(
        state_key,
        {"connections": {}, "checked": False}
    )

    # Ограничиваем высоту контейнера, чтобы компонент не растягивал страницу
    with st.container(height=450):
        value = MATCHING_COMPONENT(
            terms=terms,
            definitions=definitions,
            correct_pairs=ex["answer"],
            component_key=gen_id,
            initial_value=initial_value,
            key=f"matching_{gen_id}"
        )

    if value is not None:
        st.session_state[state_key] = value

    if show_answers:
        st.markdown("**Правильные пары:**")
        for term, definition in ex["answer"].items():
            st.success(f"**{term}** — {definition}")

BLANK = "\\_\\_\\_\\_\\_"

WORD_BANK_CSS = """
<style>
    body { margin: 0; font-family: sans-serif; }
    .bank {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        padding: 14px;
        border: 2px solid #c7cbd1;
        border-radius: 12px;
        background: #f1f2f4;
    }
    .word {
        position: relative;
        padding: 7px 16px;
        border: 1px solid #c7cbd1;
        border-radius: 8px;
        background: #ffffff;
        color: #30343b;
        font-size: 16px;
        cursor: pointer;
        user-select: none;
        transition: opacity .25s, color .25s;
    }
    .word::after {
        content: "";
        position: absolute;
        left: 10px;
        top: 50%;
        height: 2px;
        width: 0;
        background: #d94141;
        transition: width .25s ease;
    }
    .word.used { opacity: .55; color: #7b818b; }
    .word.used::after { width: calc(100% - 20px); }
</style>
"""

WORD_BANK_JS = """
<script>
    document.querySelectorAll(".word").forEach(function (word) {
        word.addEventListener("click", function () {
            word.classList.toggle("used");
        });
    });
</script>
"""


def word_bank(words):
    """Рамка со словами: нажатие вычёркивает слово, повторное нажатие снимает вычёркивание."""
    chips = "".join(f'<div class="word">{html.escape(w)}</div>' for w in words)
    page = WORD_BANK_CSS + f'<div class="bank">{chips}</div>' + WORD_BANK_JS

    total_width = sum(len(w) * 10 + 44 for w in words)
    rows = max(1, math.ceil(total_width / 560))
    components.html(page, height=34 + rows * 52, scrolling=False)


def render_type4(exercises, show_answers, gen_id):
    """Тип 4: заполнить пропуски словами из рамки (в начальной форме)."""
    st.info(
        "**Как выполнять задание.** Впишите в каждый пропуск подходящее слово из рамки "
        "в той форме, которая нужна по смыслу и грамматике предложения. Слова в рамке "
        "даны в начальной форме, а в пропуск нужно вписать слово "
        "так, как оно стоит в предложении, например: to knock → knocking. "
        "Нажмите на слово в рамке, чтобы вычеркнуть его, и нажмите ещё раз, чтобы снять "
        "вычёркивание: так удобно следить, какие слова уже использованы."
    )
    word_bank(exercises[0]["options"])

    correct_count = 0

    for i, ex in enumerate(exercises):
        st.markdown(f"**{i + 1}.** {ex['question'].replace('□', BLANK)}")
        typed = st.text_input("Ваш ответ", key=f"{gen_id}_q{i}", label_visibility="collapsed")

        if show_answers:
            if typed.strip().lower() == ex["answer"].strip().lower():
                correct_count += 1
                st.success("Ответ верный ✓")
            else:
                st.error("Ответ неверный ✗")
                st.success(f"Правильный ответ: {ex['answer']}")

    if show_answers:
        st.divider()
        st.subheader(
            f"Правильных ответов: {correct_count} из {len(exercises)}"
        )


def render_type5(exercises, show_answers, gen_id):
    """Тип 5: утверждение и три варианта: True / False / Not Stated."""
    correct_count = 0

    for i, ex in enumerate(exercises):
        st.markdown(f"**{i + 1}.** {ex['question']}")

        selected = st.radio(
            "Выберите ответ",
            ex["options"],
            index=None,
            horizontal=True,
            key=f"{gen_id}_q{i}",
            label_visibility="collapsed"
        )

        if show_answers:
            if selected == ex["answer"]:
                correct_count += 1
                st.success("Ответ верный ✓")
            else:
                st.error("Ответ неверный ✗")
                st.success(f"Правильный ответ: {ex['answer']}")

    if show_answers:
        st.divider()
        st.subheader(
            f"Правильных ответов: {correct_count} из {len(exercises)}"
        )

def checkbox_group(options, key_prefix):
    """Рисует список обычных чекбоксов (галочек) и возвращает список выбранных."""
    selected = []
    for i, opt in enumerate(options):
        if st.checkbox(opt, key=f"{key_prefix}_{i}"):
            selected.append(opt)
    return selected

def render_type6(exercises, show_answers, gen_id):
    """Тип 6: множественный выбор — несколько правильных вариантов."""
    correct_count = 0

    for i, ex in enumerate(exercises):
        st.markdown(f"**{i + 1}.** {ex['question']}")
        st.caption("Выберите все правильные варианты.")

        # Используем обычные чекбоксы вместо st.multiselect
        selected = checkbox_group(ex["options"], key_prefix=f"{gen_id}_q{i}")

        if show_answers:
            correct_set = set(ex["answer"]) if isinstance(ex["answer"], list) else {ex["answer"]}
            selected_set = set(selected)

            if selected_set == correct_set:
                correct_count += 1
                st.success("Ответ верный ✓")
            else:
                st.error("Ответ неверный ✗")
                missing = correct_set - selected_set
                extra = selected_set - correct_set
                if missing:
                    st.warning(f"Не выбрано: {', '.join(sorted(missing))}")
                if extra:
                    st.warning(f"Лишнее: {', '.join(sorted(extra))}")
                st.success(f"Правильные ответы: {', '.join(sorted(correct_set))}")

    if show_answers:
        st.divider()
        st.subheader(f"Правильных ответов: {correct_count} из {len(exercises)}")


RENDERERS = {
    1: render_type1,
    2: render_type2,
    3: render_type3,
    4: render_type4,
    5: render_type5,
    6: render_type6,
}


# СТРАНИЦА

HINTS = {
    1: "Введите ответ в каждое поле (после ввода нажмите Enter), чтобы проверить.",
    2: "Выберите ответ на каждый вопрос, чтобы проверить.",
    3: "Соедините все термины с определениями, чтобы проверить.",
    4: "Введите ответ в каждое поле (после ввода нажмите Enter), чтобы проверить.",
    5: "Выберите ответ на каждый вопрос, чтобы проверить.",
    6: "Выберите все правильные варианты на каждый вопрос, чтобы проверить.",
}

def all_answered(shown_type, result, gen_id):
    """True, если на задание уже есть ответы и можно показывать правильные."""
    if shown_type in (1, 4):
        return all(
            (st.session_state.get(f"{gen_id}_q{i}") or "").strip() != ""
            for i in range(len(result))
        )
    if shown_type in (2, 5):
        return all(
            st.session_state.get(f"{gen_id}_q{i}") is not None
            for i in range(len(result))
        )
    if shown_type == 6:
        # Проверяем, что хотя бы один чекбокс в каждом вопросе нажат
        for i, ex in enumerate(result):
            if not any(st.session_state.get(f"{gen_id}_q{i}_{j}", False) for j in range(len(ex["options"]))):
                return False
        return True
    if shown_type == 3:
        value = st.session_state.get(f"matching_value_{gen_id}")
        terms = result[0]["options"]["terms"]
        return bool(value) and len(value.get("connections", {})) == len(terms)
    return True

def pick_random_text():
    """Кнопка «Выбрать случайный текст»: берёт случайный текст выбранного уровня."""
    df = load_texts()
    subset = df[df["label"] == st.session_state["level"]]
    if subset.empty:
        st.session_state["text"] = ""
    else:
        st.session_state["text"] = subset.sample(1)["text"].iloc[0]


def is_english(text):
    """Проверяет, написан ли текст на английском языке."""
    try:
        lang = detect(text)
        return lang == 'en'
    except LangDetectException:
        return False


st.title("📝 Генератор упражнений по тексту")
st.write("Вставьте английский текст, выберите типы упражнений и нажмите «Сгенерировать».")

if os.path.exists(CEFR_PATH):
    st.selectbox(
        "Уровень сложности текста",
        options=list(LEVEL_NAMES),
        index=2,
        format_func=lambda lvl: f"{lvl}: {LEVEL_NAMES[lvl]}",
        key="level",
    )
    st.button("🎲 Выбрать случайный текст", on_click=pick_random_text)
else:
    st.warning("Файл cefr_leveled_texts.csv не найден в папке проекта, выбор текста недоступен.")

text = st.text_area("Текст", key="text", height=220,
                    placeholder="Paste an English text here or choose a random one above...")

text_length = len(text.strip())
if text_length == 0:
    text_ok = False
    st.caption(f"Допустимая длина текста: от {MIN_TEXT_CHARS} до {MAX_TEXT_CHARS} символов.")
elif text_length < MIN_TEXT_CHARS:
    text_ok = False
    st.error(f"Текст слишком короткий: {text_length} символов, нужно минимум {MIN_TEXT_CHARS}.")
elif text_length > MAX_TEXT_CHARS:
    text_ok = False
    st.error(f"Текст слишком длинный: {text_length} символов, максимум {MAX_TEXT_CHARS}.")
else:
    # Проверка на английский язык
    if not is_english(text):
        text_ok = False
        st.error("Ошибка: Текст должен быть на английском языке. Пожалуйста, вставьте английский текст.")
    else:
        text_ok = True
        st.caption(f"Длина текста: {text_length} символов.")


# --- Множественный выбор типов (в виде чекбоксов) ---
st.write("**Типы упражнений (можно выбрать несколько):**")
exercise_types = []

# Проходимся по всем возможным типам и создаем для каждого чекбокс
for t, name in TYPE_NAMES.items():
    is_default = (t == 2)
    if st.checkbox(f"{t}. {name}", value=is_default, key=f"type_cb_{t}"):
        exercise_types.append(t)

if st.button("Сгенерировать", type="primary", disabled=not text_ok or not exercise_types):
    if not text.strip():
        st.warning("Сначала вставьте текст.")
    elif not exercise_types:
        st.warning("Выберите хотя бы один тип упражнения.")
    elif not is_english(text):
        st.error("Не удалось создать упражнения: текст не на английском языке.")
    else:
        with st.spinner("Создаём упражнения, это может занять до минуты..."):
            try:
                results = {}
                for t in exercise_types:
                    results[t] = generate_exercises(text, t)["exercises"]
            except Exception as e:
                st.error(f"Не удалось создать упражнение: {e}")
            else:
                st.session_state["results"] = results
                st.session_state["result_types"] = list(exercise_types)
                st.session_state["gen_id"] = st.session_state.get("gen_id", 0) + 1
                
                for t in st.session_state["result_types"]:
                    st.session_state[f"show_answers_{t}"] = False

                if current_username:
                    with sqlite3.connect(DB_PATH) as conn:
                        conn.execute(
                            """INSERT INTO generation_history
                               (username, text_content, exercise_type, result_json)
                               VALUES (?, ?, ?, ?)""",
                            (
                                current_username,
                                text,
                                ",".join(map(str, exercise_types)),
                                json.dumps(
                                    {str(k): v for k, v in results.items()},
                                    ensure_ascii=False,
                                ),
                            ),
                        )
                        conn.commit()

# Показываем последние сгенерированные упражнения
if "results" in st.session_state:
    base_gen_id = st.session_state["gen_id"]

    for t in st.session_state["result_types"]:
        type_gen_id = f"{base_gen_id}_t{t}"

        st.divider()
        st.subheader(f"{t}. {TYPE_NAMES[t]}")

        show_key = f"show_answers_{t}"
        show_answers = st.session_state.get(show_key, False)

        RENDERERS[t](
            st.session_state["results"][t],
            show_answers,
            type_gen_id,
        )

        ready = show_answers or all_answered(
            t, st.session_state["results"][t], type_gen_id
        )

        if not ready:
            st.caption(HINTS[t])

        if st.button(
            "Показать правильные ответы" if not show_answers
            else "Скрыть правильные ответы",
            key=f"btn_answers_{type_gen_id}",
            disabled=not ready,
        ):
            st.session_state[show_key] = not show_answers
            st.rerun()