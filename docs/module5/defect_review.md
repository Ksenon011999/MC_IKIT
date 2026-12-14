# Разбор дефектов БД (DB-01 — DB-05)

Источник: реестр дефектов из PR #27 (`feature/14-dbsm`, `6ca5237`).
Проверка и исправления выполнены 14.12.2026 в ветке `feature/15-API`.

## Итоговая таблица

| ID | Вердикт | Исправление |
|---|---|---|
| DB-01, DB-02 (`EventRating.rating` 0 и 6) | Подтверждено, исправлять нужно | `CheckConstraint` `eventrating_rating_between_1_and_5` (1 ≤ rating ≤ 5), миграция `add_event.0012` |
| DB-03 (`min_team_size > max_team_size`) | Подтверждено, исправлять нужно | `CheckConstraint` `extrainfo_team_sizes_valid`: размеры либо `NULL`, либо ≥ 1, и при обоих заданных `min_team_size ≤ max_team_size`; миграция `add_event.0012` |
| DB-04 (несуществующая роль) | Подтверждено, исправлять нужно | `CheckConstraint` `users_user_role_valid`: `role IN ('user', 'pro_user', 'super_user')`; миграция `users.0002` |
| DB-05 (гонка при регистрации) | Подтверждено, исправлять нужно | Проверки и запись объединены в `transaction.atomic()` с блокировкой строки мероприятия через `select_for_update()` |

## Почему исправления нужны

- DB-01 — DB-04 воспроизводятся через ORM: `save()`/`create()` не запускают
  валидаторы и `choices`. Валидация форм и представлений защищает только
  интерфейс, но не данные при импорте, скриптах, админке или будущих вызовах
  API. Правила целостности должны быть в схеме БД.
- DB-05 — реальный риск гонки: до исправления `has_free_slots()` вызывался
  до `transaction.atomic()`, поэтому два параллельных запроса могли оба пройти
  проверку на последнее место и оба записаться.

## DB-01 — DB-04: ограничения в моделях и миграциях

- `backend/add_event/models.py`:
  - `EventRating.Meta.constraints` — `eventrating_rating_between_1_and_5`;
  - `ExtraInfo.Meta.constraints` — `extrainfo_team_sizes_valid`
    (заодно запрещены нулевые размеры команды).
- `backend/users/models.py`:
  - `User.Meta.constraints` — `users_user_role_valid`.
- Миграции:
  - `add_event/migrations/0012_eventrating_eventrating_rating_between_1_and_5_and_more.py`;
  - `users/migrations/0002_user_users_user_role_valid.py`.
- Обе миграции применены к `MCIKIT/db.sqlite3`; перед применением проверено,
  что существующие записи не нарушают новые ограничения.

## DB-05: защита от гонки при регистрации

В `backend/add_event/views.py` добавлены `RegistrationConflict` и
`_register_user(event_id, user, team_registrations, answers)`:

1. внутри `transaction.atomic()` строка мероприятия читается через
   `Event.objects.select_for_update().get(pk=event_id)`;
2. под блокировкой повторно проверяются `registration_closed`,
   `is_user_registered` и `has_free_slots(count)` с учётом всех новых
   участников команды;
3. добавление участников и создание `UserAnswer` выполняются в той же
   транзакции.

Быстрые проверки в самом `event_register` оставлены только для понятного
ответа пользователю; окончательное решение принимается под блокировкой.
Такой же подход уже используется в API (`backend/api/views.py`,
`_register_user`).

Примечание про SQLite: `SELECT ... FOR UPDATE` в SQLite не блокирует строку
(ограничение СУБД), но запись транзакций в SQLite сериализуется на уровне
базы. Для промышленной СУБД (PostgreSQL) `select_for_update()` даёт
необходимую блокировку строки мероприятия.

## Тесты

- `backend/add_event/tests.py`:
  - `DatabaseConstraintTests` — rating 0/6 отклоняются БД, границы 1/5
    принимаются; `min > max` и нулевой размер отклоняются, `min == max`
    принимается;
  - `RegistrationTransactionTests` — проверка свободных мест повторяется
    внутри транзакции; если место занято между быстрой проверкой и записью,
    регистрация отклоняется.
- `backend/users/tests.py`:
  - `UserRoleConstraintTests` — несуществующая роль отклоняется БД,
    известные роли принимаются.

## Проверка

- `pytest`: 31 тест — все проходят.
- На рабочей БД через ORM (с откатом транзакции) подтверждено: `rating=0`,
  `rating=6`, `min_team_size=5 / max_team_size=2`, `role=invalid` отклоняются
  `IntegrityError`.
- `python manage.py migrate --check` и `makemigrations --check --dry-run` —
  без расхождений.
- `black`, `ruff`, `bandit`, `manage.py check` — без замечаний.
