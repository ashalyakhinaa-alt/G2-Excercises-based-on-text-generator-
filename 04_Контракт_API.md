# Контракт API

**Срок:** веха 1 · **Изменение после 17.11 / 19.11 требует обоснования на паре**

**Версия:** 1.0  
**Дата фиксации:** 07.12.2026 
**Согласован:**  

---

## Эндпоинт

**Адрес:** http://127.0.0.1:8000/docs#/%D0%A3%D0%BF%D1%80%D0%B0%D0%B6%D0%BD%D0%B5%D0%BD%D0%B8%D1%8F/generate_exercises 
**Метод:** POST  

## Запрос

```json
{
{
  "text": "Honey bees live in large colonies that can contain up to sixty thousand individuals. Each colony has a single queen, thousands of female workers and, in summer, a few hundred male drones. The queen lays up to two thousand eggs a day, while the workers clean the hive, feed the young, build wax combs and collect nectar and pollen from flowers. When a worker finds a good source of food, she returns to the hive and performs a special waggle dance that tells her sisters the direction and the distance of the flowers. In winter the bees stay inside the hive, cluster around the queen and keep her warm by shivering their wing muscles.",
  "types": [
    2,
    4
  ]
}
}
```

| Поле | Тип | Обязательно | Описание | Ограничения |
|---|---|---|---|---|
|text |string | да  |Английский текст, по которому строятся упражнения |от 200 до 13 000 символов (считается после удаления пробелов по краям); язык — английский |
|types| array of integer | нет | Номера типов упражнений, которые нужно создать | значения 1–5; дубликаты убираются; не пустой; по умолчанию [2]

## Ответ при успехе

```json
{
{
  "results": {
    "2": [
      {
        "question": "What is the primary role of the queen bee in a honeybee colony?",
        "options": [
          "To lay eggs",
          "To collect nectar",
          "To perform the waggle dance",
          "To build wax combs"
        ],
        "answer": "To lay eggs"
      },
      {
        "question": "How many eggs can a queen bee lay per day?",
        "options": [
          "100",
          "500",
          "1000",
          "2000"
        ],
        "answer": "2000"
      },
      {
        "question": "Which statement best describes the behavior of worker bees when they find a good source of food?",
        "options": [
          "They share the food with other bees.",
          "They perform a waggle dance to communicate its location.",
          "They build new wax combs for storing it.",
          "They immediately bring all the food back to the queen."
        ],
        "answer": "They perform a waggle dance to communicate its location."
      },
      {
        "question": "During which season do honeybees typically stay inside the hive and cluster around the queen?",
        "options": [
          "Spring",
          "Summer",
          "Autumn",
          "Winter"
        ],
        "answer": "Winter"
      },
      {
        "question": "What method do worker bees use to keep the queen warm during winter?",
        "options": [
          "They fan their wings to create air currents.",
          "They vibrate their wing muscles to generate heat.",
          "They provide her with extra food.",
          "They cover her with layers of wax."
        ],
        "answer": "They vibrate their wing muscles to generate heat."
      }
    ],
    "4": [
      {
        "question": "Each colony has a single queen, thousands of female workers and, in summer, a few □.",
        "options": [
          "combs",
          "eggs",
          "drones",
          "wing",
          "flowers"
        ],
        "answer": "drones"
      },
      {
        "question": "The queen lays up to two thousand □ a day.",
        "options": [
          "combs",
          "eggs",
          "drones",
          "wing",
          "flowers"
        ],
        "answer": "eggs"
      },
      {
        "question": "When a worker finds a good source of food, she returns to the hive and performs a special waggle dance that tells her sisters the direction and the distance of the □.",
        "options": [
          "combs",
          "eggs",
          "drones",
          "wing",
          "flowers"
        ],
        "answer": "flowers"
      },
      {
        "question": "In winter the bees stay inside the hive, cluster around the queen and keep her warm by shivering their □ muscles.",
        "options": [
          "combs",
          "eggs",
          "drones",
          "wing",
          "flowers"
        ],
        "answer": "wing"
      },
      {
        "question": "Female workers perform various tasks such as cleaning the hive, feeding the young, building wax □ and collecting nectar and pollen from flowers.",
        "options": [
          "combs",
          "eggs",
          "drones",
          "wing",
          "flowers"
        ],
        "answer": "combs"
      }
    ]
  },
  "saved_to_history": false,
  "history_id": null
}
}
```

Типы упражнений:

| № | Название | Сколько заданий |
|---|---|---|
| 1 | Фактические вопросы (без вариантов ответа) | 5 |
| 2 | Тест с вариантами ответа (один правильный) | 5 |
| 3 | Соединить термин с определением | 5 пар (один элемент в массиве) |
| 4 | Заполнить пропуски | 5 |
| 5 | Верно / Неверно / Не сказано в тексте | 7 |

## Ответ при ошибке

```json
422: Error: Unprocessable Content
{
  "detail": "Текст слишком короткий: 5 символов, нужно минимум 200."
}
```

| Ситуация | Код | HTTP |
|---|---|---|
| Пустой текст | `empty_text` | 400 |
| Текст короче минимума (200 символов) | `text_too_short` | 400 |
| Текст длиннее допустимого (13 000 символов) | `text_too_long` | 400 |
| Текст не на английском языке | `text_not_english` | 400 |
| Пустой или неверный список типов, либо неизвестный номер типа | `invalid_types` | 400 |
| Тип есть в списке, но генератор его не поддерживает (сейчас тип 6) | `unsupported_type` | 400 |
| Передан просроченный или недействительный токен | `invalid_token` | 401 |
| Модель после нескольких попыток вернула ответ не по форме | `generation_failed` | 502 |
| Нет связи с GigaChat, не задан ключ или не получен токен | `model_unavailable` | 502 |
| GigaChat не ответил за отведённое время | `generation_timeout` | 504 |

## Эндпоинт

**Адрес:** http://127.0.0.1:8000/docs#/%D0%A2%D0%B5%D0%BA%D1%81%D1%82%D1%8B/validate_text
**Метод:** POST  

## Запрос

```json
{
  "text": "Honey bees live in large colonies that can contain up to sixty thousand individuals. Each colony has a single queen, thousands of female workers and, in summer, a few hundred male drones. The queen lays up to two thousand eggs a day, while the workers clean the hive, feed the young, build wax combs and collect nectar and pollen from flowers. When a worker finds a good source of food, she returns to the hive and performs a special waggle dance that tells her sisters the direction and the distance of the flowers. In winter the bees stay inside the hive, cluster around the queen and keep her warm by shivering their wing muscles.",
}
```

| Поле | Тип | Обязательно | Описание | Ограничения |
|---|---|---|---|---|
| text | string | да | Английский текст, по которому строятся упражнения | от 200 до 13 000 символов (считается после удаления пробелов по краям); язык — английский |

## Ответ при успехе

```json
{
  "valid": true,
  "length": 633,
  "is_english": true,
  "reason": null
}
```

## Ответ при ошибке

```json
422: Error: Unprocessable Content
{
  "detail": "Текст слишком короткий: 5 символов, нужно минимум 200."
}
```

## Ограничения

**Максимальная длина текста:** 13 000 символов (минимум — 200).  
**Ожидаемое время ответа:** до 3 попыток обращения к модели на каждый тип, таймаут одной попытки — 120 с; типы обрабатываются последовательно. Ориентировочно секунды–десятки секунд на тип, в худшем случае — несколько минут. *(Оценка, реальное время не измерялось — замерьте и впишите.)*  
**Нужен ли индикатор загрузки в интерфейсе:** да


## Эндпоинт

**Адрес:** (http://127.0.0.1:8000/docs#/Авторизация/register)
**Метод:** POST  

## Запрос

```json
{
  {
  "username": "anna_k",
  "password": "correct-horse-battery",
  "email": "anna@example.com",
  "first_name": "Anna",
  "last_name": "Karenina"
}
}
```

| Поле | Тип | Обязательно | Описание |
|---|---|---|---|---|
|username |string | да  | логин |
|password |string | да  |пароль |
|email |string | да  |почта |
|first_name |string | да  |имя |
|last_name |string | да  |фамилия |


## Ответ при успехе

```json
{
  "username": "anna_k",
  "name": "Anna Karenina",
  "email": "anna@example.com"
}
```

## Ответ при ошибке

```json
422: Error: Unprocessable Content

```


## Замена на модель

**Дата замены:**  07.12.2026
**Что изменилось в коде:** вызывается `generate_exercises` из `generator.py` с моделью GigaChat
**Потребовались ли правки интерфейса:** нет  

