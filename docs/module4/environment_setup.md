# Практическая работа №4. Настройка среды разработки

Роль: **разработчик**. Проект: «Афиша молодёжного центра ИКИТ СФУ» (`MC_IKIT`).
Дата: 06.12.2026.

## 1. Цель и окружение

Настроить воспроизводимую среду разработки, подключить форматтер, линтер и
статический анализ, отформатировать код, устранить замечания и выполнить
небольшой рефакторинг без изменения архитектуры.

| Компонент | Версия / значение |
|---|---|
| ОС / IDE | Windows 11 / Visual Studio Code |
| Python (системный) | 3.14.7 |
| Python проекта | **3.12.14** в `.venv312` |
| Django / БД | 5.1.6 / SQLite (dev) |
| Black / Ruff / Bandit | 26.12.0 / 0.17.6 / 1.9.4 |
| pytest / pytest-django / coverage | 9.2.0 / 4.14.0 / 7.18.0 |
| Git-хук | pre-commit 4.7.0 (только Ruff) |

Django 5.1 поддерживает Python 3.10–3.13. На системном Python 3.14 команды
`check`, `runserver` и `bandit` работают, но тестовый клиент падает при
рендеринге шаблонов (`AttributeError: 'super' object has no attribute 'dicts'`).
Поэтому окружение создано на Python 3.12:

```powershell
uv python install 3.12
uv venv -p 3.12 .venv312
uv pip install --python .venv312\Scripts\python.exe -r requirements -r requirements-dev.txt
```

## 2. Настройка IDE

| Расширение | Назначение |
|---|---|
| `ms-python.python`, `ms-python.vscode-pylance` | Python, отладка, автодополнение |
| `ms-python.black-formatter` | Black по сохранению |
| `charliermarsh.ruff` | Линтинг и автоисправления |
| `batisteo.vscode-django` | Подсветка Django-шаблонов |
| `qwtel.sqlite-viewer` | Просмотр `db.sqlite3` |

## 3. Конфигурация инструментов

- **`pyproject.toml`** — единая конфигурация: Black и Ruff с `line-length = 100`
  и `target-version = py312`; исключены миграции, `staticfiles`, `media`,
  виртуальные окружения; pytest (`DJANGO_SETTINGS_MODULE`, `pythonpath`) и
  coverage.
- **Правила Ruff:** `E4, E7, E9, F, I, B, C4, S, SIM, UP, RUF`. Исключены
  `RUF001–003` (кириллица), `RUF012` (атрибуты Django), `S101` в тестах и
  `S105` в `settings.py`.
- **`.editorconfig`** — отступы, UTF-8, LF, длина строки.
- **`requirements-dev.txt`** — инструменты отделены от runtime:

```text
-r requirements
black==26.12.0
ruff==0.17.6
bandit==1.9.4
pre-commit==4.7.0
pytest==9.2.0
pytest-django==4.14.0
coverage==7.18.0
```

- **pre-commit** (`.pre-commit-config.yaml`) — перед коммитом запускает только
  `ruff --fix` для изменённых файлов; Black и Bandit запускаются вручную.

```powershell
.\.venv312\Scripts\python.exe -m pre_commit install   # один раз
.\.venv312\Scripts\python.exe -m pre_commit run --all-files
```

Если хук исправил файлы, коммит блокируется до `git add` и повторного прогона.

## 4. Результаты

| Проверка | До | После |
|---|---|---|
| Black | 24 файла (после настройки — 32) | **38 файлов без изменений** |
| Ruff | **75 замечаний** (17 — кириллица) | **0** (`All checks passed!`) |
| Bandit | 2 (секреты в коде) | **0** |
| `manage.py check` | — | 0 ошибок |
| `check --deploy` | 7 предупреждений | **0** |
| `makemigrations --check` | — | `No changes detected` |
| pre-commit | — | Ruff `Passed` |

Структура замечаний Ruff: `F401` — 26, `I001` — 16, `RUF001–003` — 17,
`F811` — 8, `F821` — 2, остальные (`RUF005`, `SIM201`, `RUF059`, `E402`) — 1–3.

## 5. Секреты

`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` и параметры SMTP читаются из переменных
окружения (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`,
`EMAIL_*`). Добавлен `.env.example`; `.env` исключён через `.gitignore`.
При `DJANGO_DEBUG=0` включаются HTTPS-redirect, secure cookies и HSTS.
Старые ключ и пароль SMTP попали в историю git — считаются
скомпрометированными и заменены.

## 6. Порядок работы перед коммитом

```powershell
.\.venv312\Scripts\Activate.ps1

python -m pre_commit run --all-files          # линтер (автоматически при коммите)
python -m black --check MCIKIT
python -m ruff check MCIKIT
python -m bandit -q -r MCIKIT -x MCIKIT\migrations,MCIKIT\staticfiles

Set-Location MCIKIT
python manage.py check
python manage.py makemigrations --check --dry-run
Set-Location ..

python -m pytest    # после добавления тестов тестировщиком
```

Сейчас `tests.py` — пустые заготовки, поэтому `pytest` завершится с кодом 5
(«no tests ran»). Работоспособность pytest проверена временным набором из
11 smoke-тестов (см. `quality_report.md`).

## 7. Итог

- Среда воспроизводима через файлы репозитория; проект работает на Python 3.12.14.
- Весь прикладной код отформатирован Black; Ruff и Bandit — 0 замечаний.
- Секреты вынесены из кода, production-проверки проходят без предупреждений.
- Линтинг автоматизирован через pre-commit; рефакторинг не изменил схему БД.
- 11 smoke-тестов проходят; тесты и отчёт о покрытии — задача тестировщика.
