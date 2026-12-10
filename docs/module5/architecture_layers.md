# Слои frontend/backend в проекте MC_IKIT

## 1. Цель и ограничения

Задача — сделать границу между backend-логикой и frontend-представлением явной
на уровне структуры каталогов, не меняя поведение приложения.

Ограничения, которые соблюдались:

- база данных и схема не менялись;
- URL-адреса и их имена не менялись;
- бизнес-логика, формы, права доступа и шаблоны не переписывались;
- frontend остаётся слоем внутри Django-проекта, а не отдельной программой,
  SPA или вторым уровнем развёртывания;
- рендеринг по-прежнему серверный, в том же процессе Django.

## 2. Итоговая структура

```
MCIKIT/                     # корень Django-проекта (BASE_DIR)
├── manage.py
├── MCIKIT/                 # настройки, корневые URL, wsgi/asgi
│   ├── settings.py
│   └── urls.py
├── backend/                # BACKEND: Python-код и работа с данными
│   ├── __init__.py
│   ├── users/              # приложение users (label = users)
│   ├── add_event/          # приложение add_event (label = add_event)
│   ├── main/               # приложение main (label = main)
│   └── start_page/         # приложение start_page (label = start_page)
└── frontend/               # FRONTEND: только представление
    ├── templates/          # Django-шаблоны
    │   ├── base.html
    │   ├── main_page.html
    │   ├── users/
    │   ├── events/
    │   └── start_page/
    └── static/             # CSS, шрифты, изображения
        ├── css/
        ├── users/
        └── start_page/
```

`MCIKIT/backend/` — Python-пакет. Внутри каждого приложения остались
`models.py`, `forms.py`, `views.py`, `urls.py`, `admin.py`, `apps.py`,
`templatetags/` и `migrations/`.

`MCIKIT/frontend/` не содержит Python-кода. Это логический слой шаблонов и
статических ресурсов того же Django-проекта.

## 3. Граница ответственности

| Компонент | Слой | Назначение |
|---|---|---|
| `models.py` | backend | модели, связи, ограничения БД |
| `migrations/` | backend | история схемы БД |
| `forms.py` | backend | валидация и правила ввода |
| `views.py` | backend | обработка запросов, доступ, бизнес-сценарии |
| `urls.py` | backend | контракт URL |
| `admin.py` | backend | административная конфигурация |
| `templatetags/` | backend | Python-расширения шаблонов |
| `templates/` | frontend | HTML-разметка и отображение |
| `static/` | frontend | CSS, шрифты, изображения, клиентские файлы |

Формы остаются в backend, хотя описывают поля интерфейса: в Django форма —
это прежде всего валидация и преобразование данных, а не разметка.

`templatetags/` остаются в backend, потому что это исполняемый Python-код,
подключаемый к шаблонам.

## 4. Соответствие старой и новой структуры

| Было | Стало |
|---|---|
| `MCIKIT/users/` | `MCIKIT/backend/users/` |
| `MCIKIT/add_event/` | `MCIKIT/backend/add_event/` |
| `MCIKIT/main/` | `MCIKIT/backend/main/` |
| `MCIKIT/start_page/` | `MCIKIT/backend/start_page/` |
| `MCIKIT/templates/` | `MCIKIT/frontend/templates/` |
| `MCIKIT/users/templates/users/` | `MCIKIT/frontend/templates/users/` |
| `MCIKIT/add_event/templates/events/` | `MCIKIT/frontend/templates/events/` |
| `MCIKIT/main/templates/main_page.html` | `MCIKIT/frontend/templates/main_page.html` |
| `MCIKIT/start_page/templates/start_page/` | `MCIKIT/frontend/templates/start_page/` |
| `MCIKIT/static/` | `MCIKIT/frontend/static/` |
| `MCIKIT/users/static/users/` | `MCIKIT/frontend/static/users/` |
| `MCIKIT/start_page/static/start_page/` | `MCIKIT/frontend/static/start_page/` |

Имена каталогов внутри `templates/` и `static/` сохранены, поэтому все
существующие вызовы `render(..., "users/login.html")`, `{% extends "base.html" %}`
и `{% static 'users/css/login.css' %}` работают без изменений.

## 5. Что изменено в конфигурации

### `MCIKIT/MCIKIT/settings.py`

```python
INSTALLED_APPS = [
    # ...
    "backend.main.apps.MainConfig",
    "backend.users.apps.UsersConfig",
    "backend.start_page.apps.StartPageConfig",
    "backend.add_event.apps.AddEventConfig",
]

TEMPLATES[0]["DIRS"] = [BASE_DIR / "frontend" / "templates"]

STATICFILES_DIRS = [BASE_DIR / "frontend" / "static"]
```

`STATIC_ROOT` остался прежним: `BASE_DIR / "staticfiles"`.

### `MCIKIT/MCIKIT/urls.py`

```python
path("main/", include("backend.main.urls")),
path("users/", include("backend.users.urls", namespace="users")),
path("", include("backend.start_page.urls")),
path("add_event/", include("backend.add_event.urls", namespace="add_events")),
```

Сами маршруты и их имена не менялись.

### `apps.py`

У каждого приложения указан новый путь пакета и сохранён прежний `label`:

```python
class UsersConfig(AppConfig):
    name = "backend.users"
    label = "users"
```

`label` — ключевое решение. Именно он определяет:

- имена таблиц БД (`users_user`, `add_event_event` и т. д.);
- зависимости миграций (`("users", "0001_initial")`);
- строковые ссылки моделей (`"users.User"`, `"users.EventOrganizer"`,
  `"add_event.Event"`);
- значение `AUTH_USER_MODEL = "users.User"`.

Поэтому физический перенос пакетов не воспринимается Django как изменение
схемы данных.

### Импорты между приложениями

Межприложенческие импорты переведены на новый пакет:

```python
from backend.users.models import EventOrganizer
from backend.add_event.models import Event, EventRating
from backend.users.admin import EventOrganizerInline
```

В `pyproject.toml` обновлён `known-first-party = ["MCIKIT", "backend"]`.

## 6. Правила дальнейшей разработки

1. Новый Python-код размещать только в `MCIKIT/backend/<app>/`.
2. Новый шаблон класть в `MCIKIT/frontend/templates/<namespace>/`.
3. Новые CSS, JS, шрифты и изображения класть в `MCIKIT/frontend/static/<namespace>/`.
4. Не импортировать Django-модули из `frontend/`: там не должно быть `.py`-файлов.
5. Не размещать HTML/CSS в `backend/`: слой представления должен оставаться в одном месте.
6. При добавлении приложения указывать `name = "backend.<app>"` и явный
   `label = "<app>"`, если на label завязаны БД или строковые ссылки.
7. Имена URL и имена шаблонов считать частью контракта: менять их только
   осознанно, вместе с проверками.

## 7. Проверка отсутствия изменений поведения

Перед перестройкой и после неё снят одинаковый baseline:

- HTTP-статусы и `Location` для 18 маршрутов;
- результаты `reverse()` для 17 именованных маршрутов;
- разрешение 26 шаблонов через загрузчик Django;
- наличие 22 статических файлов через `staticfiles.finders`.

Итог: JSON-снимки до и после полностью совпали.

Дополнительно:

| Проверка | Результат |
|---|---|
| `python manage.py check` | `System check identified no issues (0 silenced).` |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `python manage.py migrate --check` | код возврата `0`, неприменённых миграций нет |
| `ruff check .` | `All checks passed!` |
| `black --check .` | 39 файлов без изменений |
| `bandit -q -r MCIKIT ...` | замечаний нет |
| `collectstatic --dry-run` | статика собирается, 68 файлов к копированию |

## 8. Известные ограничения

- Проект остаётся монолитным Django-приложением. Разделение логическое:
  frontend и backend работают в одном процессе и развёртываются вместе.
- Шаблоны по-прежнему используют серверный рендеринг; API-слоя между
  frontend и backend нет.
- В `frontend/templates/events/event_register.html` есть ранее существовавшая
  проблема: используется фильтр `get_field` без загрузки библиотеки
  `form_filters`. Перестройка её не создавала и не исправляла, чтобы не менять
  поведение в рамках этой задачи.
- Часть шаблонов содержит жёстко заданные пути `/static/...`. Они продолжат
  работать, пока сохраняется `STATIC_URL = "/static/"` и имена каталогов.

## 9. Откат

Перестройка выполнена в рабочей копии без коммита. Откат — стандартными
средствами Git: вернуть предыдущую версию каталогов и файлов из коммита
`ce0a10a` (или из ветки, где изменения будут закоммичены). База данных при
откате не затрагивается.
