"""REST API (FastAPI) для проекта «Генератор упражнений по тексту».

API работает рядом со Streamlit-приложением и использует те же ресурсы:
    * generator.py              — генерация упражнений (generate_exercises);
    * cefr_leveled_texts.csv    — датасет текстов по уровням CEFR;
    * history.db (SQLite)       — таблица generation_history (история заданий);
    * config.yaml               — учётные записи (streamlit_authenticator).

Запуск (из корня проекта, рядом с app.py):
    python -m uvicorn api.main:app --reload --port 8000
Документация: http://localhost:8000/docs  (Swagger)  и  /redoc.
"""
from .config import API_VERSION

__version__ = API_VERSION
