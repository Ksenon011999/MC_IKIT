# API testing — MC_IKIT

Issue #28. Bruno CLI 4.4.0, Python 3.12.14, Django 5.1.6. Tested implementation: feature/15-API, commit 57462f8.

## Environment

Use the developer revision in a separate checkout with dependencies installed. Do not migrate the tracked database. From the directory containing manage.py, activate the Python environment and run:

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

In a second terminal, set API_TEST_DIR to the same directory and PYTHONPATH as above, activate the environment and run from the same Django directory:

```bash
API_KEY=test-student-key API_KEY_USERNAME=api_student python manage.py runserver 127.0.0.1:8001 --settings=test_settings --noreload
```

Create the past event on the fresh database (expected ID 1, users IDs 1–3):

```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/events/ -H 'X-API-Key: test-organizer-key' -H 'Content-Type: application/json' --data '{"title":"Past API Event","description":"Review testing","place":"IKIT","date":"2025-01-20","time":"15:00:00","max_members":20}'
```

## Run

Install Bruno CLI with npm install -g @usebruno/cli. From tests/api in the tester checkout:

```bash
bru run 01_Functional --env Local
bru run 02_Negative --env Local
bru run 03_Security --env Local
```

Run groups in this order: the negative duplicate-review test depends on the review created in the functional group. Recreate the temporary database and fixtures before a complete rerun. Keys in Local.bru are dummy local keys, not production credentials.

Manual malformed JSON verification:

```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/events/ -H 'X-API-Key: test-organizer-key' -H 'Content-Type: application/json' --data-binary '{broken'
```

Expected 400. Known Bruno serialization limitation and pagination discrepancy: see defects.md. The consolidated setup instructions above have not been independently rerun as a single procedure.
