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



 Структура репозитория

.

├── docs/

│ ├── bpmn/ # Диаграммы As-Is и To-Be

│ ├── requirements/ # Функциональные и нефункциональные требования

│ ├── architecture/ # Контекстная диаграмма, компоненты

│ ├── data/ # ER-диаграмма

│ ├── adr/ # Журнал архитектурных решений

│ └── team\_roles.md # Роли и зоны ответственности

├── README.md

└── .gitignore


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
Полное описание: [docs/data-model.md](docs/data-model.md). Код: `MCIKIT/users/models.py`, `MCIKIT/add_event/models.py`.

## Практическая работа №4. Качество кода

- [Настройка среды разработки](docs/module4/environment_setup.md)
- [Отчёт о качестве кода](docs/module4/quality_report.md)
- [Использование ИИ и риски](docs/module4/ai_usage_and_risks.md)
