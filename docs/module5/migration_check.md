# Проверка необходимости миграции

## 1. Контекст

По заданию №5 предполагалось реализовать таблицы, ограничения и цепочку
миграций `001_create_tables` → `002_add_constraints` → `003_seed_data`.

Фактическое состояние проекта: схема БД уже реализована и зафиксирована
предыдущими миграциями. В рамках текущей итерации принято ограничение:
**схема БД не меняется**. Поэтому вместо повторного создания таблиц нужно было
проверить, требуется ли новая миграция после перестройки структуры проекта.

Перестройка затронула только расположение Python-пакетов, шаблонов и статики.
Модели, поля, связи, ограничения и метаданные не редактировались.

## 2. Что проверялось

1. Проект проходит системную проверку Django.
2. Модели не расходятся с графом миграций.
3. Все существующие миграции применены к рабочей базе.
4. Перенос приложений в `backend/` не изменил `app_label`, а значит — имена
   таблиц и зависимости миграций.

## 3. Команды и результаты

Все команды выполнялись интерпретатором `.venv312` из каталога `MCIKIT/`.

### 3.1. Системная проверка

```powershell
python manage.py check
```

Результат:

```text
System check identified no issues (0 silenced).
```

### 3.2. Сверка моделей с миграциями

```powershell
python manage.py makemigrations --check --dry-run
```

Результат:

```text
No changes detected
```

Код возврата — `0`. Это означает, что состояние моделей полностью совпадает с
состоянием, описанным миграциями: новых операций `CreateModel`, `AddField`,
`AlterField`, `AddConstraint`, `AddIndex` и подобных не требуется.

### 3.3. Неприменённые миграции

```powershell
python manage.py migrate --check
```

Результат: код возврата `0`, сообщений о неприменённых миграциях нет.

### 3.4. Список миграций приложений

```powershell
python manage.py showmigrations users add_event main start_page
```

Результат:

```text
users
 [X] 0001_initial
add_event
 [X] 0001_initial
 [X] 0002_initial
 [X] 0003_question_answeroption_useranswer
 [X] 0004_eventrating_dislikes_eventrating_likes
 [X] 0005_event_registration_closed
 [X] 0006_choice_alter_useranswer_answer_remove_question_event_and_more
 [X] 0007_event_additional_questions
 [X] 0008_remove_event_additional_questions
 [X] 0009_remove_extrainfo_choices_remove_useranswer_choice_and_more
 [X] 0010_alter_useranswer_answer_alter_useranswer_choices_and_more
 [X] 0011_remove_useranswer_choices_useranswer_team_name
main
 (no migrations)
start_page
 (no migrations)
```

Все 12 миграций приложений (`users` — 1, `add_event` — 11) применены.
`main` и `start_page` собственных моделей для миграций не требуют.

## 4. Почему перенос приложений не потребовал миграции

В `apps.py` каждого приложения сохранён прежний `label`:

```python
class UsersConfig(AppConfig):
    name = "backend.users"
    label = "users"
```

Django использует `label` как идентификатор приложения в графе миграций и в
именах таблиц. Поэтому после переноса:

- зависимости миграций `("users", "0001_initial")` и
  `("add_event", "0001_initial")` остаются корректными;
- строковые ссылки `"users.User"`, `"users.EventOrganizer"`,
  `"add_event.Event"` продолжают разрешаться;
- `AUTH_USER_MODEL = "users.User"` не меняется;
- физические имена таблиц SQLite не меняются.

Иными словами, для Django изменился путь импорта Python-пакета, но не
идентичность приложения и не схема данных.

## 5. Вывод

**Новая миграция не требуется.**

- Расхождений между моделями и миграциями нет.
- Все существующие миграции применены.
- Перенос кода в слои `backend/` и `frontend/` не меняет состояние схемы БД.
- Создавать миграции `001_create_tables`, `002_add_constraints`,
  `003_seed_data` заново нельзя: таблицы и ограничения уже созданы
  существующей цепочкой, а повторное создание привело бы к конфликту схемы.

Рабочая база `MCIKIT/db.sqlite3` командами `migrate`, `makemigrations` без
`--check` или `seed` не изменялась.

## 6. Когда миграция понадобится

Новая миграция будет обязательна, если изменить:

- набор или параметры полей моделей;
- связи `ForeignKey` / `ManyToManyField`;
- `Meta.constraints`, `unique_together`, индексы;
- `db_table` или `app_label`;
- начальные/справочные данные (через data migration).

Проверка остаётся той же:

```powershell
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
```

Если первая команда сообщает `No changes detected`, а вторая завершается с
кодом `0`, миграция не нужна.

## 7. Обновление после разбора дефектов БД (14.12.2026)

Ревью дефектов из PR #27 показало, что правила `EventRating.rating`,
`ExtraInfo.min_team_size/max_team_size` и `User.role` проверялись только в
формах и представлениях, а не в схеме БД. Поэтому в `Meta.constraints` были
добавлены `CheckConstraint`, и миграция понадобилась:

- `add_event.0012_eventrating_eventrating_rating_between_1_and_5_and_more`;
- `users.0002_user_users_user_role_valid`.

Обе миграции применены к рабочей базе. Подробный разбор — в
[defect_review.md](defect_review.md).
