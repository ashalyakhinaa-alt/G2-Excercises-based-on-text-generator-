Название проекта: Генератор упражнений по тексту

Поддерживаемый язык: английский

Суть: по своему языковому уровню пользователь выбирает текст или вставляет свой. Система генерирует упражнения заданного типа (можно сразу выбрать несколько типов).
Система проверяет задания и выводит количество правильных ответов, показывая неверные ответы и правильные. 

Запуск:

<img width="1489" height="320" alt="image" src="https://github.com/user-attachments/assets/3023ce0a-862f-4b07-884f-b75fdb2bbae5" />

<img width="792" height="800" alt="image" src="https://github.com/user-attachments/assets/6782cf4b-64b8-4fba-81c7-8aaa92c93bcc" />

<img width="901" height="816" alt="image" src="https://github.com/user-attachments/assets/34092aa8-e27a-496c-a5ee-66a713e7d9d8" />

Инструкция:

1) клонируйте репозиторий на свой компьютер: git clone https://github.com/ashalyakhinaa-alt/G2-Excercises-based-on-text-generator-.git

2) получите свой ключ авторизации по инструкции: https://developers.sber.ru/docs/ru/gigachat/api/reference/rest/post-token

3) запустите проект по команде python -m streamlit run app.py


Стек:
Компонент	Технология
Интерфейс	Streamlit
API	FastAPI
База данных	SQLite
Генерация упражнений	GigaChat API (Сбер)
Язык	Python 3.10

```text
Структура репозитория
├── task-generator/task-generator/   # код приложения (app.py и модули)
├── 01_Карточка_проекта.md           # паспорт проекта
├── 02_Обзор_решений.md              # обзор решений
├── 03_Риск-реестр.md                # риски
├── 04_Контракт_API.md               # контракт API
├── 05_Dataset_card.md               # описание датасета
├── 06_Журнал_экспериментов.md       # журнал экспериментов
└── README.md
```

Быстрый старт
1. Клонирование


bash
git clone https://github.com/ashalyakhinaa-alt/G2-Excercises-based-on-text-generator-.git
cd G2-Excercises-based-on-text-generator-/task-generator/task-generator

2. Виртуальное окружение и зависимости


bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

3. Ключ GigaChat

Получи ключ авторизации по инструкции Сбера и передай его приложению через переменную окружения:

bash
export GIGACHAT_CREDENTIALS="твой_ключ"      # Windows (PowerShell): $env:GIGACHAT_CREDENTIALS="твой_ключ"


4. Запуск интерфейса

bash
python -m streamlit run app.py


5. Запуск API

bash
uvicorn main:app --reload --port 8000


Как это работает

Пользователь выбирает уровень и текст (из датасета или свой).

Пользователь отмечает нужные типы упражнений.

Сервис отправляет текст, уровень и типы упражнений в GigaChat API и получает задания.

Пользователь отвечает на задания.

Система сравнивает ответы с правильными и показывает результат.

API

Подробное описание эндпоинтов, примеры запросов и ответов, коды ошибок и история изменений находятся в 04_Контракт_API.md.


Ограничения:

Поддерживается только английский язык.

Для генерации нужен ключ GigaChat и доступ к интернету.

Качество упражнений зависит от ответов внешней LLM и может отличаться между запусками.

Команда:

Коновалова Анастасия Павловна, работа с интерфейсом приложения, работа с моделями

Шаляхина Арина Дмитриевна, работа с моделями, авторизацией пользователей
