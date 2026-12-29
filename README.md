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
│   ├── module7/           # ADR 004, процессы автоматизации, интерфейс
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
├── src/
│   └── module7/workflow/  # Интерфейс и автоматизация модуля 7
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

## Практическая работа №7. Интерфейс и автоматизация

Интерфейс автоматизации бизнес-процессов мероприятий доступен после входа
по адресу `http://127.0.0.1:8000/workflow/` (Django-приложение
`src/module7/workflow/`, работающее поверх `/api/v1/`): каталог мероприятий,
подача и согласование заявок с назначением исполнителя, уведомления, отчёт
за период с экспортом CSV и webhook-подписки. Таблицы модуля 7 создаются
миграцией `workflow.0001_initial`; демонстрационные записи в
`MCIKIT/db.sqlite3` не хранятся — заявки, уведомления и webhook-подписки
создаются через интерфейс или API по мере работы.

- [ADR 004. Подход к реализации интерфейса и автоматизации](docs/module7/adr/004_interface_approach.md)
- [Процессы автоматизации: заявки, согласование, уведомления, webhook, отчёт](docs/module7/automation/processes.md)
- [Описание интерфейса, сценарии и скриншоты](docs/module7/interface/README.md)
- [Скриншоты интерфейса](docs/module7/interface/screenshots/)
- [Спецификация OpenAPI 1.1.0](docs/api/openapi.yaml) и [изменения API 1.1.0](docs/api/changelog.md)
