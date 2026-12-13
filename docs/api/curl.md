# Примеры вызовов API

Примеры предполагают, что сервер запущен на
`http://127.0.0.1:8000`, а в окружении заданы `API_KEY` и
`API_KEY_USERNAME`.

Интерактивная документация: `http://127.0.0.1:8000/api/docs/`.
Исходный OpenAPI YAML: `http://127.0.0.1:8000/api/schema/`.

## Подготовка

Создайте пользователя, от имени которого будет работать ключ. Роль
`super_user` нужна, чтобы демонстрировать создание мероприятий; для
проверки `403` создайте отдельного пользователя с ролью `user` и выпустите
для него второй ключ.

```powershell
cd C:\ISRIS\MC_IKIT\MCIKIT
..\.venv312\Scripts\python.exe manage.py shell -c "from django.contrib.auth import get_user_model; U=get_user_model(); u,_=U.objects.get_or_create(username='api-service', defaults={'Name_User':'API Service','VK_id':'','Number_of_group':'','role':'super_user'}); u.role='super_user'; u.is_active=True; u.save(); print('api user id:', u.pk)"
```

Можно не задавать переменные вручную: `MCIKIT/MCIKIT/settings.py` при
старте автоматически читает `.env` из корня репозитория (или
`MCIKIT/.env`). Реальные переменные окружения имеют приоритет над файлом.
Если `.env` ещё нет, скопируйте `.env.example` в `.env` и заполните
значения:

```powershell
Copy-Item .env.example .env
# отредактируйте .env: DJANGO_SECRET_KEY, API_KEY, API_KEY_USERNAME
..\.venv312\Scripts\python.exe manage.py runserver
```

Ключ для заголовка `X-API-Key` можно посмотреть так:

```powershell
Select-String -Path .env -Pattern '^API_KEY='
```

Либо задайте переменные **до** запуска `runserver` явно:

```powershell
$env:DJANGO_DEBUG = "1"
$env:API_KEY = "change-me-to-a-random-api-key"
$env:API_KEY_USERNAME = "api-service"
..\.venv312\Scripts\python.exe manage.py runserver
```

В bash:

```bash
export DJANGO_DEBUG=1
export API_KEY=change-me-to-a-random-api-key
export API_KEY_USERNAME=api-service
python manage.py runserver
```

> В Windows PowerShell команда `curl` может быть алиасом
> `Invoke-WebRequest`. Используйте `curl.exe` или вызывайте примеры в
> Git Bash. В примерах ниже подставьте свой `event_id` / `user_id`.

## 1. Список мероприятий с фильтрами и пагинацией

```bash
curl -s -G "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $API_KEY" \
  --data-urlencode "search=Hackathon" \
  --data-urlencode "date_from=2026-01-01" \
  --data-urlencode "ordering=-date" \
  --data-urlencode "page=1" \
  --data-urlencode "page_size=5"
```

Ответ `200`:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 12,
      "title": "Hackathon 2027",
      "description": "Programming contest",
      "place": "IKIT building, room 3-21",
      "date": "2027-05-15",
      "time": "18:30:00",
      "photo": null,
      "max_members": 40,
      "registration_closed": false,
      "registered_count": 0,
      "average_rating": 0.0,
      "organizers": [],
      "questions": []
    }
  ]
}
```

## 2. Создание мероприятия

Доступно роли `pro_user` или `super_user`.

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Hackathon 2027",
    "description": "Programming contest",
    "place": "IKIT building, room 3-21",
    "date": "2027-05-15",
    "time": "18:30:00",
    "max_members": 40,
    "organizer_ids": []
  }'
```

Ответ `201` содержит созданное мероприятие и `id`. Создатель автоматически
становится организатором.

С загрузкой фотографии:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $API_KEY" \
  -F "title=Hackathon 2027" \
  -F "description=Programming contest" \
  -F "place=IKIT building" \
  -F "date=2027-05-15" \
  -F "time=18:30:00" \
  -F "max_members=40" \
  -F "photo=@poster.jpg"
```

## 3. Получение, изменение и удаление мероприятия

```bash
curl -s "http://127.0.0.1:8000/api/v1/events/12/" \
  -H "X-API-Key: $API_KEY"
```

```bash
curl -s -X PATCH "http://127.0.0.1:8000/api/v1/events/12/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"max_members": 50, "registration_closed": true}'
```

```bash
curl -s -i -X DELETE "http://127.0.0.1:8000/api/v1/events/12/" \
  -H "X-API-Key: $API_KEY"
```

Ответ `204 No Content`.

## 4. Отзывы

Список отзывов:

```bash
curl -s "http://127.0.0.1:8000/api/v1/events/1/reviews/?page=1&page_size=10" \
  -H "X-API-Key: $API_KEY"
```

Создание отзыва на прошедшее мероприятие:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/events/1/reviews/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"rating": 5, "likes": "Great organization", "dislikes": ""}'
```

Повторный отзыв от того же пользователя:

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/1/reviews/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"rating": 4}'
```

Ответ `409 Conflict` в формате RFC 9457.

Изменение и удаление отзыва (автор или организатор):

```bash
curl -s -X PATCH "http://127.0.0.1:8000/api/v1/reviews/3/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"rating": 4}'
```

```bash
curl -s -i -X DELETE "http://127.0.0.1:8000/api/v1/reviews/3/" \
  -H "X-API-Key: $API_KEY"
```

## 5. Регистрации

Создание регистрации текущего пользователя:

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/12/registrations/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{}'
```

Ответ `201` и заголовок `Location`. Повторный `POST` вернёт `409`.

Идемпотентная регистрация через `PUT` (подставьте свой `user_id`):

```bash
curl -s -i -X PUT "http://127.0.0.1:8000/api/v1/events/12/registrations/7/" \
  -H "X-API-Key: $API_KEY"
```

Первый вызов — `201`, повторный — `200`, дубль не создаётся.

Список участников (только организатор):

```bash
curl -s "http://127.0.0.1:8000/api/v1/events/12/registrations/" \
  -H "X-API-Key: $API_KEY"
```

Отмена регистрации:

```bash
curl -s -i -X DELETE "http://127.0.0.1:8000/api/v1/events/12/registrations/7/" \
  -H "X-API-Key: $API_KEY"
```

Ответ `204`.

## 6. Пользователи

```bash
curl -s -G "http://127.0.0.1:8000/api/v1/users/" \
  -H "X-API-Key: $API_KEY" \
  --data-urlencode "search=Ivanov" \
  --data-urlencode "role=pro_user" \
  --data-urlencode "page=1" \
  --data-urlencode "page_size=20"
```

```bash
curl -s "http://127.0.0.1:8000/api/v1/users/7/" \
  -H "X-API-Key: $API_KEY"
```

## 7. Ошибочные сценарии

### 401 — нет ключа

```bash
curl -s -i "http://127.0.0.1:8000/api/v1/events/"
```

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
WWW-Authenticate: X-API-Key

{
  "type": "https://mc-ikit.example/problems/unauthorized",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication credentials were not provided."
}
```

### 401 — неверный ключ

```bash
curl -s -i "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: wrong-key"
```

### 403 — недостаточно прав

Выпустите ключ для пользователя с ролью `user` и попробуйте создать
мероприятие:

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $REGULAR_USER_KEY" \
  -H "Content-Type: application/json" \
  -d '{"title":"Forbidden","description":"No rights","place":"Hall","date":"2027-05-15","time":"18:30:00"}'
```

```json
{
  "type": "https://mc-ikit.example/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "ProUser or SuperUser role is required."
}
```

### 400 — некорректный JSON

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{not-json'
```

### 404 — несуществующий ресурс

```bash
curl -s -i "http://127.0.0.1:8000/api/v1/events/99999/" \
  -H "X-API-Key: $API_KEY"
```

### 409 — конфликт

Повторная регистрация, закрытая регистрация, отсутствие мест или повторный
отзыв. Пример — повторный `POST` регистрации:

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/12/registrations/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{}'
```

### 415 — неподдерживаемый Content-Type

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: text/plain" \
  -d 'plain text'
```

### 422 — нарушение валидации

```bash
curl -s -i -X POST "http://127.0.0.1:8000/api/v1/events/12/reviews/" \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"rating": 6}'
```

```json
{
  "type": "https://mc-ikit.example/problems/validation-error",
  "title": "Validation Error",
  "status": 422,
  "detail": "Request validation failed.",
  "errors": {
    "rating": ["Ensure this value is less than or equal to 5."]
  }
}
```

Некорректный фильтр:

```bash
curl -s -i -G "http://127.0.0.1:8000/api/v1/events/" \
  -H "X-API-Key: $API_KEY" \
  --data-urlencode "date_from=not-a-date"
```

## 8. Проверка идемпотентности

```bash
# 201 — создано
curl -s -o /dev/null -w "%{http_code}\n" -X PUT \
  "http://127.0.0.1:8000/api/v1/events/12/registrations/7/" \
  -H "X-API-Key: $API_KEY"

# 200 — уже существует, дубль не создан
curl -s -o /dev/null -w "%{http_code}\n" -X PUT \
  "http://127.0.0.1:8000/api/v1/events/12/registrations/7/" \
  -H "X-API-Key: $API_KEY"
```

Проверить количество регистраций:

```bash
curl -s "http://127.0.0.1:8000/api/v1/events/12/registrations/" \
  -H "X-API-Key: $API_KEY"
```

`count` не увеличивается после повторного `PUT`.
