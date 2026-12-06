# Практическая работа №4. Отчёт о качестве программного кода

Роль: **архитектор**. Проект: «Афиша молодёжного центра ИКИТ СФУ» (`MC_IKIT`).
Дата: 06.12.2026.

Документ фиксирует стандарты, выбор инструментов, результаты анализа,
архитектурные проблемы, выполненный рефакторинг и рекомендации.

## 1. Контекст

`MC_IKIT` — Django-приложение для публикации мероприятий, регистрации
участников, команд и отзывов.

| Приложение | Назначение |
|---|---|
| `users` | Пользователи, роли, организаторы, профиль |
| `add_event` | Мероприятия, вопросы, ответы, команды, отзывы |
| `main` / `start_page` | Главная страница и стартовая страница |

Критические модули: права и роли (`users.views.profile`, `rate_event`,
`user_list`, `make_*_user`); жизненный цикл мероприятия и регистрация
(`EventCreateView`, `EventUpdateView`, `event_register`, `event_unregister`);
персональные данные и отзывы (`EventParticipantsView`, `add_review`);
модели `User`, `Event`, `EventOrganizer`, `UserAnswer`; формы `EventForm`,
`UserAnswerForm`, `ExtraInfoForm`.

## 2. Стек

| Решение | Обоснование |
|---|---|
| Python 3.12 + Django 5.1 | ORM, аутентификация, формы, CSRF, админка и миграции при минимуме собственного кода |
| Django Templates + Bootstrap | Серверный рендеринг достаточен, SPA не нужен |
| SQLite (dev) | Нулевая настройка; для production — PostgreSQL |
| WSGI | WebSocket не используются |
| VS Code | Pylance, Black, Ruff, Django, SQLite Viewer |
| Black + Ruff + Bandit + pre-commit | Форматирование, линтинг и автоматическая проверка перед коммитом |
| pytest + pytest-django + coverage | Тесты, поддержка Django и отчёт о покрытии |

`djangorestframework` в зависимостях не используется — удалить или задействовать
для API.

## 3. Стандарты

| ID | Стандарт |
|---|---|
| ST-01 | PEP 8, длина строки 100, форматирование только Black |
| ST-02 | Импорты сортируются Ruff: stdlib → сторонние → локальные |
| ST-03 | UTF-8, LF, отступ 4 пробела |
| ST-04 | `snake_case`/`PascalCase`; исторические поля моделей (`Name_User`) — исключение до миграции |
| QU-01 | Новый код проходит `ruff check` и Black без замечаний |
| QU-02 | Вместо `print()` — `logging`; широкий `except` только на границе запроса |
| QU-03 | Изменяющие операции — POST + CSRF; права проверяются на сервере |
| QU-04 | Многотабличные изменения — в `transaction.atomic()` |
| QU-05 | Секреты — только в переменных окружения |
| QU-06 | Новая логика и критические ветки покрываются тестами |
| SE-01 | `DEBUG=False`, случайный `SECRET_KEY`, явный `ALLOWED_HOSTS` |
| SE-02 | В production — HTTPS, secure cookies, HSTS |
| SE-03 | Пароли — `PasswordInput`, подтверждение и валидаторы Django |

## 4. Инструменты

| Инструмент | Роль и настройки |
|---|---|
| **Black** | Форматтер; `line-length = 100`, Python 3.12; миграции, `staticfiles`, `media` исключены |
| **Ruff** | Линтер; группы `E4/E7/E9, F, I, B, C4, S, SIM, UP, RUF`; автоисправления |
| **Bandit** | Анализ безопасности: секреты, `subprocess`, `eval`, `pickle`, `assert` |
| **pre-commit** | Хук `ruff --fix` перед коммитом; проверяет только staged-файлы |
| **Django checks** | `check`, `check --deploy`, `makemigrations --check` |

Исключения Ruff: `RUF012` (атрибуты Django), `RUF001–003` (кириллица),
`S101` в тестах, `S105` в `settings.py`. Security-правила Ruff (`S`) частично
дублируют Bandit и подсвечивают проблемы прямо в IDE.

## 5. Результаты анализа

### 5.1. До изменений

| Инструмент | Результат |
|---|---|
| Ruff | **75 замечаний** (17 — ложные срабатывания на кириллицу) |
| Black | 24 файла (после настройки длины строки — 32) |
| Bandit | 2: hardcoded `SECRET_KEY` и пароль SMTP |
| `check --deploy` | 7 предупреждений |

Структура Ruff: `F401` — 26, `I001` — 16, `RUF001–003` — 17, `F811` — 8,
`F821` — 2, `RUF005`/`SIM201`/`RUF059`/`E402` — по 1–3. Более широкий первый
прогон (80 замечаний) дополнительно содержал `RUF012`, `N999`, `BLE001`;
`RUF012` добавлен в ignore, широкий `except` проверялся вручную.

### 5.2. После изменений

| Инструмент | Результат |
|---|---|
| Ruff | **0** (`All checks passed!`) |
| Black | **38 файлов без изменений** |
| Bandit | **0** |
| `manage.py check` | 0 ошибок |
| `check --deploy` | 0 предупреждений |
| `makemigrations --check` | `No changes detected` |

Скриншот: [`screenshots/quality_checks_terminal.png`](screenshots/quality_checks_terminal.png).

## 6. Исправленные дефекты

| Файл | Проблема → исправление |
|---|---|
| `add_event/views.py` | `EventParticipantsView` обращался к несуществующему `extra_info.title` → `question` |
| `add_event/views.py` | Синхронизация организаторов сравнивала `set[int]` и `set[User]` → сравнение по `pk`, `bulk_create` в транзакции |
| `add_event/views.py` | Аноним попадал в фильтр `team_members=request.user` → фильтр только для авторизованных |
| `add_event/views.py` | Ответы с выбором сохранялись как `id`/`str(QuerySet)` → `_answer_to_text()` |
| `add_event/views.py` | Лимит проверялся после добавления капитана → проверки до записи, только новые участники |
| `add_event/views.py` | Отмена регистрации оставляла ответы и команды → очистка в транзакции |
| `add_event/views.py` | `EventListView` ссылался на отсутствующий шаблон → добавлен `event_list.html` |
| `users/views.py` | `UserSettingsView` без авторизации → `@login_required` |
| `settings.py` | `LOGIN_URL` не задан → редирект на несуществующий `/accounts/login/`; теперь `users:login` |
| `users/views.py` | `rate_event`: `timezone.datetime`, рейтинг строкой → `datetime.combine`, `int` |
| `users/forms.py` | Пароль в `TextInput`, нет `password2` → `PasswordInput` и подтверждение |
| `add_event/forms.py` | `clean()` делал `return` при пустой первой команде → `continue` |
| `users/views.py`, `add_event/views.py` | Смена ролей и удаление по GET, `@csrf_exempt`, `print()` → POST, `@login_required`, логирование |
| `settings.py` | Секреты в репозитории, нет production-защиты → env-переменные, HTTPS/HSTS при `DEBUG=False` |

Удалены дубликаты `Event.is_user_organizer` и `EventReviewsView`, мёртвая
`user_profile`, 26 неиспользуемых импортов; импорты отсортированы. Удалён
лишний `MCIKIT/__init__.py`, мешавший pytest. Добавлены `Event.has_free_slots()`
и `_answer_to_text()`. Создание мероприятия и синхронизация организаторов
обёрнуты в `transaction.atomic()`; `UserAnswer.__str__` устойчив к `None`.

## 7. Архитектурный анализ

Сохранены модульная структура, схема БД, URL-контракты и состав runtime-зависимостей;
бизнес-логика не переносилась между приложениями.

| Приоритет | Проблема | Рекомендация |
|---|---|---|
| **P1** | `add_event/views.py` (~700 строк): регистрация, команды, вопросы и отзывы в одном модуле | Выделить `services/registration.py`, `events.py`, `reviews.py` |
| **P1** | Нет автоматических тестов критических сценариев | pytest + pytest-django: регистрация, роли, отзывы, лимиты, команды |
| **P1** | `EventRating.rating` не ограничен 1–5 на уровне БД | `CheckConstraint` + миграция |
| **P2** | Поля моделей в `PascalCase` | Переименовать в `snake_case` отдельной миграцией |
| **P2** | `Event_photo` без `upload_to`, файлы в `media/None/` | `upload_to='event_posters/'` + миграция |
| **P2** | N+1 запросы в профиле и списке участников | `select_related`/`prefetch_related` |
| **P2** | `UserAnswer.user` допускает `NULL`, код ожидает пользователя | Сделать обязательным или поддержать анонимность явно |
| **P3** | Неиспользуемые `add_extra_info`, `add_choice`, `delete_*` | Удалить или подключить в `urls.py` |
| **P3** | `users.EventOrganizer` ссылается на `add_event.Event` | Перенести связь в `add_event` |
| **P3** | Не используется DRF; SQLite в production; inline CSS/JS и CDN | Удалить DRF, перейти на PostgreSQL, вынести статику и CSP |

Рекомендации: сервисный слой и тонкие представления; тесты как контракт
(критические модули 65–80%, общее покрытие ≥ 50%); ограничения БД; разделение
`settings/` на dev/prod; ротация старых секретов и включение
`pre-commit`/`pytest` в CI (сейчас workflow — заглушка).

## 8. Проверка результата

| Проверка | Результат |
|---|---|
| Окружение | Python 3.12.14 (`.venv312`), Django 5.1.6 |
| `manage.py check` / `makemigrations --check` | 0 ошибок / `No changes detected` |
| `check --deploy` (production env) | 0 предупреждений |
| Ruff / Black / Bandit | 0 / 38 без изменений / 0 |
| `pre-commit run --all-files` | Ruff `Passed` |
| Smoke-тесты | 11 сценариев, `Ran 11 tests ... OK` |
| HTTP-проверка | `/`, `/main/`, `/add_event/`, `/add_event/3/`, `/users/login/`, `/users/register/` — 200 |
| Защита настроек | анонимный `/users/accounts/settings/` → 302 на `/users/login/?next=...` |

Smoke-тесты (временный набор, удалён после проверки) покрывали: анонимную
страницу мероприятия; список участников с командным вопросом; добавление
организатора; `LOGIN_URL`; сохранение значений `Choice`; лимит и безлимитный
режим; полную регистрацию с тремя типами вопросов; блокировку переполнения
команды; повторную регистрацию; создание мероприятия; откат транзакции при
некорректных данных. Подробные сценарии и цели покрытия — у тестировщика.

## 9. Оценка решений ИИ

| Решение | Вердикт |
|---|---|
| `extra_info.title` → `question` | Принято |
| Сравнение организаторов по `pk`, `atomic`, `bulk_create` | Принято после исправления типов |
| `PasswordInput` и `password2` | Принято |
| Секреты в `os.getenv()` | Принято (`check --deploy` — 0) |
| Удалить все «мёртвые» представления | Отклонено: часть может понадобиться |
| Сделать `UserAnswer.user` обязательным | Отложено: нужна миграция |

Промпты, примеры «до/после» и чек-лист — в
[`ai_usage_and_risks.md`](ai_usage_and_risks.md).

## 10. Тестовый фреймворк

Согласованы **pytest + pytest-django + coverage.py**: доступ к БД и `client`,
параметризация граничных сценариев, HTML-отчёт покрытия. Конфигурация уже в
`pyproject.toml`; тестировщику нужно добавить тесты в `MCIKIT/**/tests.py` или
`tests/` и заполнить `docs/module4/test_coverage_report.md`.

| Модуль | Цель |
|---|---:|
| `users/models.py`, `add_event/models.py` | 80% |
| `users/views.py`, `add_event/forms.py` | 70% |
| `add_event/views.py` (критические ветки) | 65% |
| Общее покрытие | ≥ 50% |

## 11. Выводы

- Стандарты утверждены и закреплены в `pyproject.toml`; инструменты обоснованы.
- Ruff, Black и Bandit — без замечаний; линтинг автоматизирован через pre-commit.
- Критические дефекты исправлены, рефакторинг не изменил архитектуру и схему БД.
- Оставшиеся проблемы приоритизированы и не блокируют учебную версию.
- Следующие шаги: тесты и покрытие, затем сервисный слой и ограничения БД.
