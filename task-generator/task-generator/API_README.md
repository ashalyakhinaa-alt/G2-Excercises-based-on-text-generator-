# REST API на FastAPI

FastAPI-слой к проекту «Генератор упражнений по тексту». Работает **рядом** со Streamlit
(`app.py` не менялся) и использует те же ресурсы:

| Ресурс | Кто использует |
|---|---|
| `generator.py` — `generate_exercises`, `MIN_TEXT_CHARS`, `MAX_TEXT_CHARS` | Streamlit и API |
| `cefr_leveled_texts.csv` — тексты по уровням A1–C2 | Streamlit и API |
| `history.db`, таблица `generation_history` (SQLite) | Streamlit и API — история общая |
| `config.yaml` — пользователи, bcrypt-хэши | Streamlit и API — аккаунты общие |

## Установка и запуск

```bash
python -m pip install -r requirements-api.txt
python -m uvicorn api.main:app --reload --port 8000     # из корня проекта, рядом с app.py
```

* Swagger UI: http://localhost:8000/docs (кнопка **Authorize** — вход по логину/паролю)
* ReDoc: http://localhost:8000/redoc
* OpenAPI-схема: http://localhost:8000/openapi.json

Streamlit запускается как раньше: `python -m streamlit run app.py` (порт 8501).

## Структура

```
api/
  main.py          приложение, описание, теги, CORS, middleware, обработчик ошибок SQLite
  config.py        пути, настройки из переменных окружения, справочники (типы, уровни)
  schemas.py       Pydantic-модели с описаниями и примерами (источник документации Swagger)
  services.py      датасет, проверка текста (длина + язык), вызов generate_exercises
  grading.py       проверка ответов (правила как в render_type1..6)
  database.py      SQLite: история
  security.py      пользователи из config.yaml, bcrypt, JWT, зависимости авторизации
  routers/
    meta.py        /health, /meta/exercise-types, /meta/levels, /meta/limits
    texts.py       /texts/random, /texts/stats, /texts/validate
    exercises.py   /exercises/generate, /exercises/check
    auth.py        /auth/register, /auth/login, /auth/token, /auth/me
    history.py     /history, /history/{id} (GET, DELETE)
tests/             test_grading.py, test_storage.py, test_api.py
```

## Эндпоинты

| Метод и путь | Авторизация | Назначение |
|---|---|---|
| `GET /health` | — | состояние базы и датасета |
| `GET /meta/exercise-types` | — | 6 типов: название, структура полей |
| `GET /meta/levels` | — | уровни CEFR и число текстов |
| `GET /meta/limits` | — | мин./макс. длина текста и др. |
| `GET /texts/random?level=B1` | — | «🎲 Выбрать случайный текст» |
| `GET /texts/stats` | — | статистика датасета |
| `POST /texts/validate` | — | проверить свой текст без вызова модели |
| `POST /exercises/generate` | необязательна | сгенерировать упражнения; с токеном — сохраняется в историю |
| `POST /exercises/check` | — | подсчитать «N из M» по ответам пользователя |
| `POST /auth/register` | — | регистрация (запись в `config.yaml`) |
| `POST /auth/login` / `POST /auth/token` | — | вход: JSON / форма OAuth2 (для Swagger) |
| `GET /auth/me` | обязательна | текущий пользователь |
| `GET /history` | обязательна | страница истории (`limit`, `offset`) |
| `GET /history/{id}` | обязательна | запись целиком: текст + упражнения |
| `DELETE /history/{id}` | обязательна | удалить запись |

## Переменные окружения

`DB_PATH`, `AUTH_CONFIG_PATH`, `CEFR_PATH`, `API_SECRET_KEY` (по умолчанию берётся `cookie.key`
из `config.yaml`), `API_TOKEN_EXPIRE_MINUTES` (1440), `API_CORS_ORIGINS` (`*`; в продакшене укажите свои домены).

## Что важно знать

* **Генератор = GigaChat.** Упражнения создаёт `generator.py`: по 5 заданий в типах 1–4, 7 в типе 5.
  Нужен ключ (`key.txt` рядом с `generator.py`, `GIGACHAT_AUTH_KEY` или секреты Streamlit);
  `GET /health` показывает, найден ли он (`generator_key`).
* **Тип 6 не реализован в `generator.py`** (в нём промпты и счётчики только для 1–5), хотя в интерфейсе
  Streamlit он есть и при выборе завершится ошибкой «Тип упражнения должен быть от 1 до 5». API честно
  отвечает 422 и помечает тип флагом `generation_available: false`. Проверка ответов к типу 6 в API уже готова —
  как только добавите тип в генератор, он заработает без изменений в API (кроме `SUPPORTED_TYPES`, он
  читается из `generator.PROMPTS` автоматически).
* **Долгие запросы.** Если модель отвечает не по форме, генератор повторяет запрос (до 3 раз, таймаут 120 с).
  Эндпоинты синхронные (`def`), FastAPI гонит их через пул потоков, и остальные запросы не блокируются.
  Типы одного запроса выполняются последовательно. Ошибки: `504` — таймаут GigaChat, `502` — нет связи,
  нет ключа или модель не вернула корректный JSON.
* Схема упражнений сверена с `generator.to_contract` (у типа 1 `options` — пустой список, у типа 3 есть `question`).
* **Регистрация и Streamlit.** API переписывает `config.yaml` атомарно, а Streamlit перечитывает
  его при каждом перезапуске скрипта, так что гонок практически нет. Но не запускайте несколько
  процессов API с регистрацией одновременно.
* **Нет ограничения частоты запросов** (rate limit) и блокировки подбора паролей. Перед публикацией
  в интернет добавьте их (например, `slowapi` или nginx) и включите HTTPS.
* Поведение, отличающееся от Streamlit: у `langdetect` зафиксирован `seed`, чтобы определение
  языка было стабильным.

## Тесты

```bash
python -m pip install pytest httpx
pytest tests/
```
`test_grading.py` и `test_storage.py` не требуют FastAPI; `test_api.py` — сквозные тесты HTTP.
