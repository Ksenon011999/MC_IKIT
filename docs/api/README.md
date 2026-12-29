# Архитектура API MC IKIT

Документ фиксирует ресурсы, операции, права, валидацию и технические
решения для API `/api/v1/`. Контракт описан в [openapi.yaml](openapi.yaml),
решение о стиле — в [ADR 005](../adr/005_api_style.md), изменения — в
[changelog.md](changelog.md), примеры — в [curl.md](curl.md).
Расширение версии 1.1.0 для интерфейса и автоматизации модуля 7 описано
в разделе 14 и в [описании интерфейса](../module7/interface/README.md).

## 1. Границы решения

- API реализован в приложении `MCIKIT/backend/api`.
- Используются существующие модели `Event`, `EventRating`, `User`,
  `EventOrganizer`, `UserAnswer`; их схема не менялась. В версии 1.1.0
  отдельные таблицы добавлены миграцией приложения `workflow`
  (см. раздел 14).
- HTML-маршруты и серверный рендеринг продолжают работать.
- Новые эндпоинты добавлены только для ресурсов, которым нужен внешний
  контракт: мероприятия, отзывы, регистрации и пользователи.
- В версии 1.1.0 добавлены ресурсы модуля 7 (приложение
  `src/module7/workflow/`): заявки, уведомления, отчёты и webhook-подписки,
  а также сессионная аутентификация для браузерного интерфейса `/workflow/`
  (см. раздел 14). Существующие ресурсы и их схемы не менялись.
- Существующие JSON-вью (`search_users`, `get_pro_users`, `rate_event` и
  др.) оставлены для фронтенда и не дублируются в `/api/v1/`.

## 2. Ресурсы и операции

| Ресурс | Коллекция | Операции | Вложенность |
|---|---|---|---|
| Мероприятие | `/events/` | список, создание, чтение, изменение, удаление | — |
| Отзыв | `/events/{event_id}/reviews/`, `/reviews/` | список, создание, чтение, изменение, удаление | 2 уровня |
| Регистрация | `/events/{event_id}/registrations/` | список, создание, идемпотентная регистрация, отмена | 2 уровня |
| Пользователь | `/users/` | список, чтение | — |
| Заявка (1.1.0) | `/applications/` | список, создание, чтение, одобрение, отклонение, отзыв | — |
| Уведомление (1.1.0) | `/notifications/` | список, отметить прочитанным, отметить все | — |
| Отчёт (1.1.0) | `/reports/applications/` | сводка за период, экспорт CSV | 2 уровня (`export/`) |
| Webhook-подписка (1.1.0) | `/webhooks/` | список, создание, чтение, изменение, удаление | — |

### Жизненный цикл

- **Мероприятие**: создано → регистрация открыта → регистрация закрыта
  (`registration_closed=true`) → завершено (дата в прошлом). Отдельного
  поля статуса нет; состояние вычисляется по дате и флагу.
- **Регистрация**: отсутствует → создана → отменена. Повторное создание
  дубля запрещено.
- **Отзыв**: отсутствует → создан. Отзыв доступен только после
  завершения мероприятия; повторный отзыв запрещён.
- **Пользователь**: активен → деактивирован (`is_active=false`).
  Деактивированные пользователи не попадают в API.

## 3. Структура URL

```
/api/v1/
├── events/
│   ├── {event_id}/
│   ├── {event_id}/reviews/
│   └── {event_id}/registrations/
│       └── {user_id}/
├── reviews/{review_id}/
├── users/
│   └── {user_id}/
├── applications/                    # 1.1.0
│   ├── {application_id}/
│   │   ├── approve/
│   │   ├── reject/
│   │   └── cancel/
├── notifications/                   # 1.1.0
│   ├── read-all/
│   └── {notification_id}/read/
├── reports/                         # 1.1.0
│   └── applications/
│       └── export/
└── webhooks/                        # 1.1.0
    └── {webhook_id}/
```

Правила:

- существительные во множественном числе;
- идентификаторы только в пути;
- вложенность не глубже двух уровней;
- фильтры, сортировка и пагинация — в query-параметрах;
- версия — в префиксе `/api/v1/`, а не в заголовке.

## 4. Матрица прав

| Операция | Аноним | `user` | `pro_user` | `super_user` | Организатор события |
|---|---:|---:|---:|---:|---:|
| Список/чтение мероприятий | 401 | да | да | да | да |
| Создание мероприятия | 401 | 403 | да | да | — |
| Изменение/удаление мероприятия | 401 | 403 | 403 | 403 | да |
| Список отзывов | 401 | да | да | да | да |
| Создание отзыва | 401 | да | да | да | да |
| Изменение/удаление отзыва | 401 | только свой | только свой | только свой | любой отзыв события |
| Список участников | 401 | 403 | 403 | 403 | да |
| Создание регистрации (POST) | 401 | да | да | да | да |
| Идемпотентная регистрация (PUT) | 401 | только себя | только себя | только себя | только себя |
| Отмена регистрации | 401 | только свою | только свою | только свою | любую |
| Список/чтение пользователей | 401 | да | да | да | да |

Роли определяются полем `User.role`. Организатор события проверяется через
`EventOrganizer`, а не только по роли: ProUser не получает права на чужие
мероприятия.

Матрица для ресурсов версии 1.1.0:

| Операция | `user` | `pro_user` | `super_user` |
|---|---|---|---|
| Список/чтение заявки | свои, назначенные ему и заявки мероприятий, где он организатор | то же | все |
| Создание заявки | да (текущий пользователь — заявитель) | да | да |
| Одобрение/отклонение заявки | 403 | только мероприятия, где он организатор | любая заявка |
| Отзыв заявки | только своя и только `pending` | только своя и только `pending` | только своя и только `pending` |
| Уведомления, отметка прочитанным | только свои | только свои | только свои |
| Отчёт и экспорт CSV | 403 | только мероприятия, где он организатор | все мероприятия |
| Webhook-подписки | 403 | только свои | только свои |

## 5. Фильтрация, сортировка и пагинация

### Мероприятия

| Параметр | Тип | Правило |
|---|---|---|
| `search` | string | подстрока в названии, описании или месте |
| `place` | string | подстрока в месте проведения |
| `date_from`, `date_to` | date | ISO `YYYY-MM-DD`, включительно |
| `registration_closed` | boolean | `true/false`, `1/0`, `yes/no` |
| `organizer` | integer | идентификатор организатора |
| `ordering` | enum | `date`, `-date`, `title`, `-title`; по умолчанию `-date` |
| `page`, `page_size` | integer | страница с 1; размер 1–100, по умолчанию 20 |

Некорректная дата, boolean, `ordering`, `role` или `page_size` (не целое,
меньше 1 или больше 100) возвращают `422`.

### Пользователи

| Параметр | Тип | Правило |
|---|---|---|
| `search` | string | ФИО, username или группа |
| `role` | enum | `user`, `pro_user`, `super_user` |
| `page`, `page_size` | integer | как у мероприятий |

Ответ списка:

```json
{
  "count": 42,
  "next": "http://127.0.0.1:8000/api/v1/events/?page=2",
  "previous": null,
  "results": []
}
```

## 6. Валидация

### Мероприятие

- `title`, `description`, `place`, `date`, `time` обязательны и не пусты;
- `date` — ISO-дата, `time` — ISO-время;
- `max_members` — целое `>= 0`, где `0` означает отсутствие ограничения;
- `organizer_ids` — только пользователи с ролью `pro_user` или
  `super_user`;
- `photo` — изображение, передаётся в `multipart/form-data`;
- создатель автоматически становится организатором.

### Отзыв

- `rating` — целое от 1 до 5;
- `likes`, `dislikes` — необязательные строки;
- мероприятие должно быть в прошлом;
- один пользователь — один отзыв на мероприятие.

### Регистрация

- мероприятие существует;
- регистрация не закрыта;
- есть свободные места (`max_members=0` — без ограничения);
- пользователь ещё не зарегистрирован;
- для мероприятий с дополнительными вопросами API возвращает `422` и
  предлагает веб-форму;
- PUT разрешён только для собственного `user_id`.

### Пользователь

- `search` и `role` необязательны; неизвестная роль — `422`;
- выдаются только активные пользователи.

## 7. Ошибки и HTTP-коды

Все ошибки имеют `Content-Type: application/problem+json`:

```json
{
  "type": "https://mc-ikit.example/problems/validation-error",
  "title": "Validation Error",
  "status": 422,
  "detail": "Request validation failed.",
  "errors": {
    "date": ["Expected an ISO date in YYYY-MM-DD format."]
  }
}
```

| Код | Когда возникает |
|---|---|
| `200` | успешное чтение/изменение, повторный идемпотентный PUT |
| `201` | ресурс создан |
| `204` | ресурс удалён или регистрация отменена |
| `400` | синтаксически некорректный JSON, ошибка разбора |
| `401` | ключ отсутствует или неверен |
| `403` | ключ валиден, но прав недостаточно |
| `404` | ресурс не найден |
| `405` | метод не поддерживается |
| `409` | конфликт: дубль отзыва/регистрации, закрытая регистрация, нет мест |
| `415` | неподдерживаемый `Content-Type` |
| `422` | нарушены правила валидации полей или query-параметров |
| `500` | непредвиденная ошибка, также в формате Problem |

Разделение `400` и `422`: `400` — запрос нельзя разобрать, `422` — запрос
разобран, но данные не проходят бизнес-валидацию.

## 8. Аутентификация и секреты

- Заголовок: `X-API-Key: <key>`.
- Ключ сравнивается с `settings.API_KEY` через
  `secrets.compare_digest`.
- Пользователь API — `settings.API_KEY_USERNAME`, активный пользователь
  Django.
- Значения читаются из переменных окружения. Локально `settings.py`
  автоматически загружает `.env` из корня репозитория или `MCIKIT/.env`;
  уже заданные переменные окружения имеют приоритет. В репозитории
  хранится только `.env.example`, сам `.env` исключён через `.gitignore`.
- При отсутствии ключа или неверном ключе — `401` и заголовок
  `WWW-Authenticate: X-API-Key`.
- При недостаточной роли или чужом ресурсе — `403`.
- В версии 1.1.0 для браузерного интерфейса `/workflow/` добавлена
  `SessionAuthentication`: запросы идут с cookie сессии Django, а для
  `POST`/`PATCH`/`PUT`/`DELETE` передаётся `X-CSRFToken`. Аутентификаторы
  перечислены в порядке `APIKeyAuthentication`, `SessionAuthentication`,
  поэтому запрос без ключа и без сессии по-прежнему получает `401` с
  `WWW-Authenticate: X-API-Key`. Внешние клиенты продолжают работать по
  `X-API-Key`.

Почему API-ключ, а не JWT: у проекта один серверный клиент и нет отдельного
сервиса токенов. Ключ проще, а контракт позволяет позже добавить JWT без
смены ресурсов.

## 9. Идемпотентность и защита от дублей

- `GET`, `PUT`, `DELETE` идемпотентны; `POST` — нет.
- `PUT /events/{event_id}/registrations/{user_id}/`:
  - первый вызов создаёт регистрацию и возвращает `201`;
  - повторный возвращает `200` и `Location`, дубль не создаётся.
- `POST /events/{event_id}/registrations/` при повторе возвращает `409`.
- Повторный отзыв возвращает `409`; уникальность защищена
  `unique_together (user, event)`.
- Создание регистрации выполняется в транзакции с
  `select_for_update()` на мероприятии, поэтому параллельные запросы не
  превышают `max_members`.

## 10. Устройство кода

```
MCIKIT/backend/api/
├── apps.py            # регистрация приложения
├── authentication.py  # APIKeyAuthentication
├── docs.py            # выдача OpenAPI YAML для Swagger UI
├── exceptions.py      # RFC 9457 и Conflict
├── pagination.py      # page/page_size
├── permissions.py     # IsProUser, IsEventOrganizer, ...
├── serializers.py     # схемы и валидация
├── urls.py            # /api/v1/
└── views.py           # CRUD, фильтры, регистрации
```

Поток запроса:

1. `APIKeyAuthentication` определяет пользователя по ключу.
2. DRF выбирает permission-классы представления.
3. Сериализатор валидирует тело, view — query-параметры.
4. Доменные методы модели проверяют правила мероприятия.
5. `problem_exception_handler` приводит любую ошибку к RFC 9457.

Настройки в `MCIKIT/settings.py`:

```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "backend.api.authentication.APIKeyAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "backend.api.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "backend.api.exceptions.problem_exception_handler",
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}
API_KEY = os.getenv("API_KEY", "")
API_KEY_USERNAME = os.getenv("API_KEY_USERNAME", "")
```

### Swagger UI

После запуска сервера интерактивная документация доступна по адресу:

- `http://127.0.0.1:8000/api/docs/` — Swagger UI;
- `http://127.0.0.1:8000/api/schema/` — исходный OpenAPI YAML.

Swagger UI читает тот же `docs/api/openapi.yaml`, который используется для
валидации и ревью, поэтому интерфейс не расходится с контрактом. Кнопка
**Authorize** позволяет ввести `X-API-Key` и выполнять запросы через
**Try it out**. Относительный server `/api/v1` в спецификации обеспечивает
работу Try it out на текущем хосте.

### Фрагменты реализации для отчёта

Аутентификация (`backend/api/authentication.py`):

```python
key = request.headers.get("X-API-Key")
if not key:
    return None

expected_key = getattr(settings, "API_KEY", "")
if not expected_key or not secrets.compare_digest(key, expected_key):
    raise AuthenticationFailed("Invalid API key.")

username = getattr(settings, "API_KEY_USERNAME", "")
user = user_model.objects.get(username=username, is_active=True)
return user, key
```

Валидация полей (`backend/api/serializers.py`):

```python
class ReviewSerializer(serializers.ModelSerializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    likes = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    dislikes = serializers.CharField(required=False, allow_blank=True, allow_null=True)
```

Валидация query-параметров (`backend/api/views.py`):

```python
def _parse_date(value, parameter):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            {parameter: "Expected an ISO date in YYYY-MM-DD format."}
        ) from exc
```

## 11. Результаты валидации спецификации

| Проверка | Команда | Результат |
|---|---|---|
| Синтаксис YAML | `python -c "import yaml; yaml.safe_load(open('docs/api/openapi.yaml'))"` | успешно |
| OpenAPI 3.0.3 | `python -c "from openapi_spec_validator import validate; ..."` | `OpenAPI 3.0.3: valid` |
| Количество путей | — | 20 |
| Количество операций | — | 34 |
| Схемы в `components.schemas` | — | 38 |

Полная команда:

```powershell
python -c "from openapi_spec_validator import validate; from openapi_spec_validator.readers import read_from_filename; spec, _ = read_from_filename(r'docs/api/openapi.yaml'); validate(spec); print('OpenAPI 3.0.3: valid')"
```

## 12. Техническое ревью

Проверено:

- URL соответствуют REST: множественное число, id в пути, вложенность
  не глубже двух уровней;
- нет эндпоинтов, дублирующих HTML-сценарии без необходимости;
- `POST` создаёт, `GET` читает, `PUT` заменяет/создаёт идемпотентно,
  `PATCH` меняет частично, `DELETE` удаляет;
- права проверяются на уровне объекта, а не только роли;
- ошибки единообразны, `400` и `422` разделены;
- секрет не хранится в коде;
- дубли предотвращены проверками и ограничениями БД;
- регистрация защищена от гонок через транзакцию и блокировку строки;
- схема БД не изменилась, миграции не требуются.

Найдено и исправлено в ходе ревью:

| Замечание | Исправление |
|---|---|
| `Location` регистрации собирался вручную | используется `reverse("api:event-registration-detail")` |
| Повторная регистрация не была идемпотентной | добавлен `PUT` с кодами `201/200` |
| Проверка мест могла гоняться при параллельных POST | проверка перенесена в транзакцию с `select_for_update()` |
| Все `ValidationError` могли маскироваться под `400` | `ParseError` остаётся `400`, валидация — `422` |
| Пароль в тестах выглядел как секрет для Bandit | тестовые пользователи создаются без пароля |

Принятые ограничения:

- один статический ключ;
- нет rate limiting;
- загрузка фото не покрыта автотестами;
- мероприятия с дополнительными вопросами регистрируются только через
  веб-форму.

## 13. Проверки

| Команда | Результат |
|---|---|
| `python manage.py check` | без замечаний |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `pytest MCIKIT/backend/api -q` | 17 passed |
| `ruff check MCIKIT` | `All checks passed!` |
| `black --check MCIKIT` | 50 files unchanged |
| `bandit -q -r MCIKIT/backend/api` | без замечаний |
| `openapi-spec-validator` | спецификация валидна |
| `GET /api/docs/` | Swagger UI отдаёт `200` |
| `GET /api/schema/` | OpenAPI YAML отдаётся с `application/yaml` |

## 14. Расширение 1.1.0: заявки, уведомления, отчёты и webhooks (модуль 7)

Реализация находится в `src/module7/workflow/` (модели, сервисы, API и
интерфейс); существующий код `backend/api` и схемы мероприятий, отзывов,
регистраций и пользователей не менялись. Контракт расширен только после
обновления `docs/api/openapi.yaml` и `docs/api/changelog.md`. Архитектурное
решение — [ADR 004](../module7/adr/004_interface_approach.md), процессы и
схемы — [processes.md](../module7/automation/processes.md).

### Ресурсы

- **Applications** (`/applications/`):
  - `GET` — доступные пользователю заявки (`scope=all|my|incoming|assigned`,
    `event`, `status`, пагинация);
  - `POST` — подача заявки текущим пользователем (`event`, `motivation` до
    2000 символов); возвращает `201` и карточку заявки;
  - `GET /applications/{id}/` — карточка с историей; чужая заявка — `403`,
    несуществующая — `404`;
  - `POST /applications/{id}/approve/` — одобрение с обязательным
    `assignee` (активный `pro_user`/`super_user`, не заявитель) и
    необязательным `comment`; заявитель добавляется в участники;
  - `POST /applications/{id}/reject/` — отклонение с обязательным
    `comment` (причиной);
  - `POST /applications/{id}/cancel/` — отзыв ожидающей заявки заявителем.
  - Статусы: `pending`, `approved`, `rejected`, `cancelled`. Активная
    заявка (`pending`/`approved`) уникальна для пары (мероприятие,
    заявитель) — частичный уникальный индекс БД, дубль даёт `409`.
    Повторная подача после `rejected`/`cancelled` разрешена. Закрытая
    регистрация, отсутствие мест, уже оформленное участие или активная
    заявка дают `409`; дополнительные вопросы мероприятия — `422`
    (используется веб-форма).
- **Notifications** (`/notifications/`):
  - `GET` — уведомления текущего пользователя (`unread=true` — только
    непрочитанные);
  - `POST /notifications/{id}/read/` — отметить прочитанным (идемпотентно);
  - `POST /notifications/read-all/` — отметить все прочитанными.
- **Reports**:
  - `GET /reports/applications/` — отчёт по заявкам за период
    (`date_from`, `date_to` по дате создания включительно, `event`,
    `status`): `totals`, `by_event`, `by_assignee`. Доступен `super_user`
    (все мероприятия) и `pro_user` (только мероприятия, где он
    организатор);
  - `GET /reports/applications/export/` — тот же отчёт в CSV
    (`text/csv`, имя файла в `Content-Disposition`); ошибки — в формате
    RFC 9457. Эндпоинт корректно отвечает на браузерный
    `Accept: text/csv, application/problem+json`.
- **Webhooks** (`/webhooks/`, только `pro_user`/`super_user`, владелец
  видит и меняет только свои подписки):
  - `GET/POST /webhooks/` — список и создание подписки (`url`,
    `description`, `events`, `is_active`), секрет генерируется сервером;
  - `GET/PATCH/DELETE /webhooks/{id}/` — чтение, изменение, удаление;
  - события: `application.created`, `application.approved`,
    `application.rejected`, `application.cancelled`; пустой `events` —
    все события;
  - доставка `POST` с JSON, заголовками `X-Webhook-Event`,
    `X-Webhook-Delivery`, `X-Webhook-Signature: sha256=<HMAC-SHA256>`;
    выполняется через `transaction.on_commit`, результат пишется в
    `WebhookDelivery`; ошибка доставки не ломает основной запрос.

### Гарантии автоматизации

Уведомления in-app и webhook-события создаются в одной транзакции с
изменением статуса заявки; при ошибках валидации, прав, состояния или
откате транзакции они не создаются. Подробная матрица — в
[processes.md](../module7/automation/processes.md).

### Проверки

| Команда | Результат |
|---|---|
| `pytest` | 66 passed, 51 subtests passed |
| `pytest src/module7` | 32 passed, 43 subtests passed |
| `python manage.py check` | без замечаний |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `openapi_spec_validator` | OpenAPI 3.0.3 valid: 20 путей, 34 операции, 38 схем |
| `GET /api/docs/`, `GET /api/schema/` | Swagger UI и YAML отдаются |
