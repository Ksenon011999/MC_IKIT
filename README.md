# MC\_IKIT

Название проекта - Афиша молодежного центра ИКИТ СФУ
Краткое описание назначения системы - Система нужна для структурирования,учёта мероприятий.Для аналитики деятельности молодежного центра
Список участников команды с указанием ролей:
Ильина Ксения А - Руководитель проекта,Специалист по развертыванию
Илющенко Богдан - разработчик,архитектор
Новикова Мария - аналитик проекта
Михалко Арина - тестировщик
Ссылку на трекер задач: https://github.com/Ksenon011999/MC\_IKIT/issues/2
Базовую информацию о технологическом стеке - Django Python,SQLight

Подробнее — в \[docs/team\_roles.md](docs/team\_roles.md).



## Структура репозитория

```
.
├── docs/
│   ├── bpmn/              # Диаграммы As-Is и To-Be
│   ├── requirements/      # Функциональные и нефункциональные требования
│   ├── architecture/      # Контекстная диаграмма, компоненты
│   ├── data/              # ER-диаграмма
│   ├── adr/               # Журнал архитектурных решений
│   ├── module4/           # Отчёты по качеству кода
│   ├── module5/           # Миграции и слои frontend/backend
│   ├── api/               # OpenAPI, changelog, описание API
│   └── team_roles.md      # Роли и зоны ответственности
├── MCIKIT/                # Django-проект
│   ├── MCIKIT/            # Настройки и корневые URL
│   ├── backend/           # Backend-слой: приложения Django
│   │   ├── users/
│   │   ├── add_event/
│   │   ├── api/           # REST API /api/v1/
│   │   ├── main/
│   │   └── start_page/
│   ├── frontend/          # Frontend-слой: шаблоны и статика
│   │   ├── templates/
│   │   └── static/
│   └── manage.py
├── README.md
└── .gitignore
```

Подробнее о границе слоёв — в [docs/module5/architecture_layers.md](docs/module5/architecture_layers.md).


 Документация

|Артефакт|Ссылка|
|-|-|
|As-Is процесс|\[docs/bpmn/as\_is.png](docs/bpmn/as\_is.png)|
| To-Be процесс|\[docs/bpmn/to\_be.png](docs/bpmn/to\_be.png)|
|Функциональные требования|\[docs/requirements/functional.md](docs/requirements/functional.md)|
|Контекстная диаграмма (C4 L1)|\[docs/architecture/context\_diagram.png](docs/architecture/context\_diagram.png)|
|ER-диаграмма|\[docs/data/er\_diagram.png](docs/data/er\_diagram.png)|
|Нефункциональные требования|\[docs/requirements/non\_functional.md](docs/requirements/non\_functional.md)|
|ADR|\[docs/adr/001\_architecture\_style.md](docs/adr/001\_architecture\_style.md)|



 Статус

\- \[x] Этап 0. Организация

\- \[x] Этап 1. Анализ предметной области

\- \[x] Этап 2. Архитектура и модель данных

\- \[x] Этап 3. NFR и ADR

\- \[x] Этап 4. Отчёт

## Модель данных

Основные сущности: `User`, `Event`, `EventOrganizer`, `EventRating`, `ExtraInfo`, `Choice`, `UserAnswer`.
Полное описание: [docs/data-model.md](docs/data-model.md). Код: `MCIKIT/backend/users/models.py`, `MCIKIT/backend/add_event/models.py`.

## Практическая работа №4. Качество кода

- [Настройка среды разработки](docs/module4/environment_setup.md)
- [Отчёт о качестве кода](docs/module4/quality_report.md)
- [Использование ИИ и риски](docs/module4/ai_usage_and_risks.md)

## Практическая работа №5. Миграции и слоистая архитектура

- [Проверка необходимости миграции](docs/module5/migration_check.md)
- [Разделение на слои frontend/backend](docs/module5/architecture_layers.md)

## Практическая работа №6. REST API

После запуска сервера Swagger UI доступен по адресу
`http://127.0.0.1:8000/api/docs/`, исходный контракт — по адресу
`http://127.0.0.1:8000/api/schema/`.

- [Спецификация OpenAPI 3.0](docs/api/openapi.yaml)
- [Архитектура API, права и результаты ревью](docs/api/README.md)
- [Примеры вызовов curl](docs/api/curl.md)
- [Журнал изменений API](docs/api/changelog.md)
- [ADR 005. Стиль и контракт API](docs/adr/005_api_style.md)

## Интерфейс — практическая работа №7

Текущий интерфейс MC_IKIT представлен серверными Django-шаблонами в
`MCIKIT/frontend/templates/` и статическими файлами в `MCIKIT/frontend/static/`.
Существующие страницы работают через Django views и общую БД. REST API
из работы №6 доступен отдельно; полное подключение нового интерфейса
к API и автоматизация проверяются после реализации командой.
Решение о способе сборки по семи критериям и план отката должны быть
зафиксированы архитектором в `docs/module7/adr/004_interface_approach.md`
(ADR 004 ещё не опубликован на момент подготовки раздела).

| Экран | Локальный путь |
|---|---|
| Стартовая страница | `/` |
| Афиша и календарь | `/main/` |
| Список и карточка мероприятия | `/add_event/`, `/add_event/{id}/` |
| Вход и регистрация аккаунта | `/users/login/`, `/users/register/` |
| Личный профиль и настройки | `/users/accounts/profile/`, `/users/accounts/settings/` |
| Создание и редактирование мероприятия | `/add_event/create/`, `/add_event/{id}/update/` |
| Участники и отзывы | `/add_event/{id}/participants/`, `/add_event/{id}/reviews/` |

**Локальный запуск:** Python 3.12, Django 5.1.6, SQLite. Из корня репозитория
создайте виртуальное окружение и активируйте его. Установите зависимости
из файла `requirements`. Скопируйте `.env.example` в `.env`,
укажите собственный секрет и **абсолютный путь к новой БД в
`DJANGO_DB_PATH`**, чтобы не работать с исходной отслеживаемой БД.

```bash
python -m pip install -r requirements
python MCIKIT/manage.py check
python MCIKIT/manage.py migrate --noinput
python MCIKIT/manage.py runserver 127.0.0.1:8000
```

- Интерфейс: http://127.0.0.1:8000/
- API: http://127.0.0.1:8000/api/v1/events/
- Swagger: http://127.0.0.1:8000/api/docs/
- Администрирование: http://127.0.0.1:8000/admin/

Для доступа к личному кабинету зарегистрируйтесь и войдите в интерфейсе.
Создание мероприятий требует прав ProUser или SuperUser.
Ключ REST API настраивается сервером через `API_KEY` и
`API_KEY_USERNAME`; не передавайте ключ в клиентский код.

Проверка развёртывания на временной БД:

```bash
python module7_smoke.py
```

- [Инструкция по развёртыванию](docs/module7/deployment.md)
- [Фактические результаты и скриншоты](docs/module7/deployment_check.md)
- [Распределение задач и критерии приёмки](docs/module7/project_management.md)

Публичный адрес среды, ADR, новые экраны и сквозная автоматизация
добавляются при интеграции результатов работы №7.

## Практическая работа №8. Docker и CI/CD

Приложение и PostgreSQL запускаются совместно с Docker Compose. Данные
PostgreSQL хранятся в именованном томе, приложение использует настройки
из окружения. Старый локальный SQLite-запуск остаётся доступным.

1. Установите Docker Engine/Desktop с Docker Compose v2.
2. Скопируйте .env.example в .env и задайте собственные случайные
   DJANGO_SECRET_KEY и DB_PASSWORD. Для локального запуска DJANGO_DEBUG=1.
3. Из корня репозитория выполните:

```bash
docker compose config --quiet
docker compose build
docker compose up -d --wait
docker compose ps
```

Интерфейс доступен по http://127.0.0.1:8000/ (параметр APP_PORT).
База не публикуется наружу. `docker compose down` останавливает сервисы,
сохраняя именованные тома. Не используйте down -v для рабочей базы.

Проверка отдельного временного Compose-проекта после сборки образа:

```bash
python module8_smoke.py --image mc-ikit:module8
```

GitHub Actions: build → Ruff → тесты SQLite/PostgreSQL → сборка образа
и Compose smoke → артефакт/публикация в GHCR при доверенном push → итоговый
check. Публикация и сборка образа зависят от предыдущих успешных проверок.
Публикация использует `GITHUB_TOKEN` из Secrets, а Docker-образ получает
только код, статические ресурсы, зависимости и контракт API.

- [Инструкция по развёртыванию](docs/module8/deployment_instruction.md)
- [Фактические проверки и ограничения](docs/module8/deployment_check.md)
- [Конвейер и сценарий отказа](docs/module8/ci_cd_report.md)
- [Паспорт инструментов](docs/module8/tooling_passport.md)
- [Распределение задач](docs/module8/project_management.md)

Подтверждён реальный [успешный прогон CI](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138391904): 34 теста на каждой СУБД, сборка образа, запуск двух контейнеров, проверка сохранности данных и публикация в GHCR. [Намеренный отказ Ruff](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138227828) остановил последующие этапы; исправленный код прошёл также [PR-проверку](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138397071). Защита main требует подтверждения администратором, проверка на компьютере коллеги ещё не выполнена.
