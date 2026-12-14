# Тестирование API — MC_IKIT

Задача #28. Bruno CLI 4.4.0, Python 3.12.14, Django 5.1.6. Проверенная реализация: feature/15-API, коммиты 57462f8 (первичный запуск) и ef2230b (ретест).

## Подготовка окружения

Используйте проверенную версию ветки разработчика в отдельной рабочей директории с установленными зависимостями. Не выполняйте миграции для базы данных, хранящейся в репозитории. В директории с manage.py активируйте окружение Python и выполните:

```bash
export API_TEST_DIR=$(mktemp -d)
cat > "$API_TEST_DIR/test_settings.py" <<'PY'
import os
from pathlib import Path
from MCIKIT.settings import *
DATABASES["default"]["NAME"] = Path(os.environ["API_TEST_DIR"]) / "test.sqlite3"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
PY
export PYTHONPATH="$API_TEST_DIR:$PWD:$PYTHONPATH"
python manage.py migrate --settings=test_settings
python manage.py shell --settings=test_settings <<'PY'
from django.contrib.auth import get_user_model
U = get_user_model()
for name, role in [('api_organizer','pro_user'),('api_student','user'),('api_admin','super_user')]:
    U.objects.create_user(username=name, role=role, Name_User=name, Number_of_group='TEST', VK_id=name)
PY
API_KEY=test-organizer-key API_KEY_USERNAME=api_organizer python manage.py runserver 127.0.0.1:8000 --settings=test_settings --noreload
```

Во втором терминале задайте тот же путь API_TEST_DIR и переменную PYTHONPATH аналогично первому терминалу, активируйте окружение Python и выполните из той же директории Django:

```bash
API_KEY=test-student-key API_KEY_USERNAME=api_student python manage.py runserver 127.0.0.1:8001 --settings=test_settings --noreload
```

В третьем терминале создайте прошедшее мероприятие в новой тестовой базе (ожидаемый ID мероприятия — 1, ID пользователей — 1–3):

```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/events/ -H 'X-API-Key: test-organizer-key' -H 'Content-Type: application/json' --data '{"title":"Past API Event","description":"Review testing","place":"IKIT","date":"2025-01-20","time":"15:00:00","max_members":20}'
```

## Запуск тестов

Установите Bruno CLI командой `npm install -g @usebruno/cli@4.4.0`. В директории tests/api ветки тестировщика выполните:

```bash
bru run 01_Functional --env Local
bru run 02_Negative --env Local
bru run 03_Security --env Local
```

Запускайте группы в указанном порядке: негативный тест повторного отзыва зависит от отзыва, созданного функциональным тестом. Перед полным повторным запуском заново создайте временную базу и тестовые данные. Ключи в Local.bru предназначены только для локального тестирования и не являются рабочими секретами.

Ручная проверка некорректного JSON:

```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/events/ -H 'X-API-Key: test-organizer-key' -H 'Content-Type: application/json' --data-binary '{broken'
```

Ожидаемый статус — 400. Ограничение сериализации Bruno описано в defects.md. Дефект пагинации исправлен на ef2230b. Итог регрессии: 29/30 автоматически, оставшийся статус 400 подтверждён вручную. См. test_report.md. Инструкция составлена по выполненным шагам, но её полный повторный запуск с нуля пока не проверен.
