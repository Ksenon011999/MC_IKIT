# Проверка миграций и начальных данных

14.12.2026, feature/14-dbsm, 6ca5237, Python 3.12.14, SQLite. Использована временная база; рабочая БД не изменялась.

1. Настроить DATABASES["default"]["NAME"] на новый временный файл до django.setup().
2. Выполнить migrate, migrate --check, makemigrations --check --dry-run.
3. Получить список таблиц через connection.introspection.table_names() и SELECT COUNT(*) для каждой.

Результат: 30 миграций успешно применены (contenttypes 2, auth 12, add_event 11, users 1, admin 3, sessions 1). Новых изменений моделей не обнаружено. Создано 18 таблиц.

| Таблица | Записей |
|---|---:|
| auth_permission | 48 |
| django_content_type | 12 |
| django_migrations | 30 |
| Остальные 15 таблиц | 0 |

Всего 90 записей. Служебные данные Django созданы, предметные данные отсутствуют. Отдельная загрузка seed-данных не подтверждена. Требуемая методичкой последовательность 001_create_tables / 002_add_constraints / 003_seed_data не реализована в проверяемой версии.

Скриншоты для загрузки: screenshots/01_migrations_success.png, 05_seed_data.png.
