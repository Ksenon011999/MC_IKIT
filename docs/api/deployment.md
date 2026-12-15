# Практическая работа №6. Запуск и проверка API

Ответственный за развертывание — К.А. Ильина. API и контракт взяты из
ветки `feature/15-API`. Команды выполняются из корня проекта.

## Локальный Django и Swagger

1. Установите Python 3.12 и зависимости проекта в виртуальном окружении.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements-dev.txt
   if (!(Test-Path .env)) { Copy-Item .env.example .env }
   ```

2. В корневом `.env` задайте `DJANGO_DEBUG=1`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1`,
   `DJANGO_SECRET_KEY`, `API_KEY_USERNAME=api-demo` и `API_KEY`.
   Для ключа Django и API-ключа сгенерируйте два разных значения командой
   `python -c "from secrets import token_urlsafe; print(token_urlsafe(48))"`.
   Файл `.env` храните локально. `DJANGO_DB_PATH` укажите абсолютным путём
   до отдельного файла `api-demo.sqlite3`. Переменные процесса имеют приоритет.

3. Создайте схему и тестового сервисного пользователя с ролью `user`.

   ```powershell
   python MCIKIT/manage.py migrate --noinput
   python MCIKIT/manage.py shell -c "from django.contrib.auth import get_user_model; get_user_model().objects.get_or_create(username='api-demo', defaults={'role': 'user'})"
   python MCIKIT/manage.py runserver 127.0.0.1:8000
   ```

| Интерфейс | Адрес |
|---|---|
| Swagger UI | [127.0.0.1:8000/api/docs/](http://127.0.0.1:8000/api/docs/) |
| OpenAPI YAML | [127.0.0.1:8000/api/schema/](http://127.0.0.1:8000/api/schema/) |
| Базовый URL API | `http://127.0.0.1:8000/api/v1/` |
| Базовый URL Prism | `http://127.0.0.1:4010/` |

В Swagger нажмите **Authorize**, введите локальный `API_KEY` и вызовите
`GET /events/` через **Try it out**. Страница загружает закреплённую версию
интерфейса с CDN. Ключ в Swagger не сохраняется между перезагрузками,
внешний валидатор отключён. Для стенда ключ выдаёт администратор по
закрытому каналу. Переменную `API_KEY_USERNAME` привязывают к активному
сервисному пользователю с ролью, достаточной для задач интеграции.
Стенд запускают через WSGI с HTTPS и отдельными значениями окружения,
включая `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` и собственный `DJANGO_SECRET_KEY`.

## Заглушка для команды

Понадобится Node.js 24 и npm. Prism запускается отдельной командой:

```powershell
npx --yes @stoplight/prism-cli@5.16.0 mock --host 127.0.0.1 --port 4010 docs/api/openapi.yaml
```

```powershell
curl.exe -i -H "X-API-Key: demo-key" "http://127.0.0.1:4010/events/?page=1"
curl.exe -i "http://127.0.0.1:4010/events/"
```

В Prism пути начинаются с `/events/`, `/reviews/` или `/users/`.
Пример `next` в ответе может ссылаться на Django, поэтому клиенту
следует использовать базовый URL выбранной среды. `demo-key` — фиктивное
значение для проверки формы запроса. Реальный ключ здесь не нужен.

## Проверки и артефакты

```powershell
python -m openapi_spec_validator docs/api/openapi.yaml
python -m pytest MCIKIT/backend/api -o addopts="" -q
```

GitHub Actions запускает эти команды для PR в `feature/15-API` или
`main`. Результаты ниже получены локально, на отдельной SQLite.

| Проверка | Результат |
|---|---|
| Валидатор OpenAPI | `docs/api/openapi.yaml: OK` |
| Swagger UI и исходный YAML | Оба маршрута вернули HTTP 200, YAML совпал с файлом репозитория |
| Swagger в Chromium | Отображены 18 операций. Для прогона использованы локальные копии той же закреплённой версии CSS и JS |
| Django API, чтение с ключом | HTTP 200, `application/json` |
| Django API, запрос без ключа | HTTP 401, `application/problem+json`, `WWW-Authenticate: X-API-Key` |
| Django API, создание с ролью `user` | HTTP 403, `application/problem+json` |
| Prism, список мероприятий с фиктивным ключом | HTTP 200, пример списка |
| Prism, запрос без ключа | HTTP 401, обнаружено расхождение примера ошибки |

**Замечание для владельца контракта.** На отсутствие ключа Prism вернул
HTTP 401, а тело общего примера Problem содержало `status: 404`.
В том же примере путь `instance` относительный, хотя схема требует формат
`uri`. Нужно согласовать отдельные примеры для ошибок и повторить
проверку макета. На реальном Django API поля `status` соответствовали
проверенным ответам 401 и 403.

- [Скриншот локального Swagger](evidence/swagger-local.webp)
- [Фактические ответы Django, включая 401 и 403](evidence/http-local.txt)
