# CI/CD и моделирование отказа

Ответственная — Ильина Ксения А. Workflow: [CI](../../.github/workflows/ci.yml).

Прежний workflow CI содержал только echo-проверку. Новый workflow заменяет её последовательными этапами с сохранением имени итогового job `check`.

| Этап | Что проверяет | Условие запуска |
|---|---|---|
| Build application | Установка зависимостей, pip check, Django check | push/PR/ручной запуск |
| Static analysis | Ruff для исходников и двух smoke-скриптов | build успешно |
| Django tests (SQLite + PostgreSQL) | Существующие тесты на двух СУБД; отдельная временная PostgreSQL | static успешно |
| Build image and Compose smoke | Docker build, запуск и пересоздание контейнеров, проверка данных, сохранение проверенного образа как artifact | tests успешно |
| Publish tested image to GHCR | Публикация именно проверенного образа с тегом SHA | image успешно и доверенный push, не PR |
| check | Обязательный итоговый статус всех этапов, включая публикацию при push | always, даже при сбое |

Публикация использует встроенный `secrets.GITHUB_TOKEN` с packages:write только в job publish. На PR действует contents:read; публикация пропускается, а артефакт доступен в успешном workflow. Для PostgreSQL теста optional secret CI_DB_PASSWORD передаётся из Secrets, при его отсутствии генерируется случайный пароль на время запуска; пароль маскируется. Секреты не встроены в образ и не сохраняются в Git.

## Локальная демонстрация отказа

В локальном снимке временно создан файл `MCIKIT/backend/module8_failure_demo.py`:

```python
print(undefined_module8_demo)
```

Ruff выявил F821, вернул код 1. Файл удалён, повторная команда Ruff вернула код 0. Проверка логики job check на тех же значениях needs при failed static вернула 1; при успешных обязательных этапах PR и skipped publish — 0. Это локальная имитация логики конвейера, а не красный/зелёный запуск GitHub Actions.

Лог: [failure-local.txt](evidence/failure-local.txt). В actionlint 1.7.7 workflow прошёл проверку синтаксиса.

## Защита основной ветки

Требуемое правило: Settings → Branches → Branch protection rules для main, Require a pull request before merging, Require status checks to pass before merging, выбрать итоговый `check` от GitHub Actions. Сохранить существующие требования ревью, запрет force push, удаление защищённой ветки; не обходить проверку администраторами.

Новый workflow следует сначала интегрировать в цепочку веток после ревью команды, чтобы его обязательный check действительно выполнял все этапы. Прежний `check` в существующем main был только echo. Правило защиты не изменено: GitHub connector не предоставляет управления правилами веток, а страница настроек GitHub в доступном браузере вернула 404 (сеанс не авторизован). Нельзя утверждать, что main защищена именно новым CI, пока администратор не подтвердит настройки и фактическую блокировку на PR.

## Удалённая проверка

После отправки ветки проверены фактические статусы Actions и журналы по конкретным SHA. Скриншоты и выдержки приведены ниже.

### Наблюдавшиеся запуски на GitHub

1. [Run 42 (push), SHA d5a137e](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138112399) — build завершился ошибкой: runner Ubuntu 26.04 не нашёл Python 3.12.12. Остальные этапы пропущены, итоговый check — failure. Исправление: закреплена Ubuntu 24.04, Python 3.12.x в CI; версия Docker-образа осталась закреплённой.
2. [Run 44 (push), SHA 2076c5d](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138227828) — build success, Static analysis failure (F821 Undefined name, exit code 1), tests/image/publish skipped, check failure. Это ожидаемый отказ на намеренно созданной ошибке. Файл с ошибкой удалён следующим коммитом.

3. [Run 46 (push), SHA d6ada7b](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138391904) — все шесть этапов success (3 мин 44 с): build, Ruff, тесты (34/34 SQLite и 34/34 PostgreSQL), image и Compose smoke, publish, check. Два сервиса healthy, после restart и down/up count=1.
4. [Run 47 (pull request), SHA d6ada7b](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138397071) — build, static, tests, image, check success; publish skipped по ожидаемому условию PR.

Опубликованный образ: `ghcr.io/ksenon011999/mc_ikit:d6ada7b3f1e033814c4fed70c2fadea100429e1f`, digest `sha256:93c97e65772eef0e8315c2d67e871fb2247271e16be696ab358ee09adff13437`. [Артефакт проверенного образа](https://github.com/Ksenon011999/MC_IKIT/actions/runs/52138391904/artifacts/17987781862) — 65 754 420 байт.

Свидетельства: [красный прогон](evidence/ci-failure-44.jpg), [зелёный прогон](evidence/ci-success-46.jpg), [журнал успешной проверки](evidence/ci-success-remote.txt). Скриншоты сделаны на страницах соответствующих запусков. В журнале присутствует предупреждение о переходе GitHub Actions с Node 20 на Node 24; оно не блокировало запуск, обновление версий actions — задача дальнейшего сопровождения.

Фактический check отказал и затем прошёл; принудительная блокировка слияния в main не подтверждена (см. ограничения выше). PR 31 не слит.
