# Проверка развёртывания — фактические результаты

27.12.2026, Ильина Ксения А. База проекта — ветка feature/module7-deployment, SHA 719d2189d8026b6174a922cff886d55d18828ad5.

## Результаты

| Проверка | Реальный результат |
|---|---|
| Docker CLI 27.5.1, Compose v2.32.4 | Установлены в отдельный временный каталог, версии подтверждены |
| Docker Compose config --quiet | Успех; сервисы db и app, тома media_data и db_data |
| Образы Python 3.12.12-slim-bookworm и PostgreSQL 16.11-alpine | Публичные манифесты Docker Hub ответили HTTP 200 |
| Docker Engine | Попытка запуска rootless-демона отклонена окружением: создание Unix-сокета невозможно |
| Django/зависимости | Установлены в отдельное виртуальное окружение Python 3.12.16; pip check и Django check успешны |
| SQLite | 34/34 тестов прошли; smoke предыдущего модуля повторно успешен |
| PostgreSQL | Реальный отдельный сервер PostgreSQL 16.2 (из локального пакета pgserver, не контейнер), 32 миграции и 34/34 тестов прошли |
| HTTP в PostgreSQL-окружении | Создано мероприятие (201), регистрация PUT (201), повтор PUT (200); count=1; мероприятие видимо в UI |
| Перезапуск PostgreSQL и Django | Повторный GET 200, count=1 после перезапуска с прежним каталогом данных |
| Ruff | Полная проверка кода MCIKIT и smoke-скриптов прошла |
| Сборка образа, Compose up, сохранность именно Docker volume | Успех в GitHub Actions run 46 и PR run 47; оба контейнера healthy; данные сохранены после restart и down/up |
| Публичная среда / другой компьютер | Не проверены |

В контейнере предполагается PostgreSQL 16.11, а локальный тест выполнен на 16.2. Такая проверка подтверждает совместимость реального приложения с PostgreSQL 16, а нужный образ, сеть, healthcheck и том отдельно проверены в GitHub Actions.

## Доказательства

- [compose-config.txt](evidence/compose-config.txt)
- [image-tags.txt](evidence/image-tags.txt)
- [docker-daemon-attempt.txt](evidence/docker-daemon-attempt.txt)
- [local-checks.txt](evidence/local-checks.txt)
- [postgres-local.txt](evidence/postgres-local.txt)
- [postgres-http-smoke.txt](evidence/postgres-http-smoke.txt)
- [failure-local.txt](evidence/failure-local.txt)

- [ci-success-remote.txt](evidence/ci-success-remote.txt) — выдержки реального удалённого прогона и публикации.
- [Скриншот успешного конвейера](evidence/ci-success-46.jpg).

В локальном окружении Docker Engine не запустился; испытание выполнено на GitHub-hosted runner, без использования рабочей базы. На скриншоте — страница Actions, подробности healthcheck и запуска контейнеров — в логе.

Вывод: конфигурация Compose синтаксически валидна, миграции и существующие функции работают на настоящей PostgreSQL, локальная SQLite совместимость сохранена. Испытания реальных контейнеров успешно завершены в [run 46](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138391904). В отдельном Compose-проекте создано мероприятие, повтор PUT не создал дубликат, registered_count=1 до и после перезапуска и пересоздания контейнеров. Повтор инструкции на компьютере коллеги пока не подтверждён.
