# Практическая работа №4. Использование ИИ и риски

Роль: **разработчик** (материалы для аналитической части). Проект: `MC_IKIT`.
Дата: 06.12.2026.

Собраны промпты, примеры «до/после», ручная проверка и обнаруженные ограничения
ИИ. Классификацию рисков и итоговые выводы заполняет аналитик.

## 1. Как использовался ИИ

Применялся для поиска логических ошибок, черновика рефакторинга (транзакции,
права, обработка ошибок), docstring и объяснения поведения Django ORM.

Не использовался для архитектурных решений без проверки, генерации секретов,
применения изменений без просмотра diff и генерации тестов вместо тестировщика.

## 2. Пример 1. Синхронизация организаторов

**Промпт:**

```text
Проверь form_valid в EventUpdateView: пользователь выбирает дополнительных
организаторов. Найди логические ошибки, предложи минимальный патч и объясни,
почему код может упасть. Не меняй модели и URL.
```

**Проблема.** `current_organizers` — `set[int]`, `new_organizers` — `set[User]`;
разность типов не работает, в `user_id` передаётся объект `User` → `TypeError`.
Операция не атомарна: при ошибке часть организаторов уже удалена.

**До:**

```python
current_organizers = set(
    event.event_organizer_records.exclude(user=self.request.user)
    .values_list("user", flat=True)
)
new_organizers = set(form.cleaned_data.get("additional_organizers", []))

for organizer_id in current_organizers - new_organizers:
    EventOrganizer.objects.filter(event=event, user_id=organizer_id).delete()
for organizer_id in new_organizers - current_organizers:
    EventOrganizer.objects.create(
        user_id=organizer_id, event=event, added_by=self.request.user
    )
```

**После:**

```python
current_organizers = set(
    event.event_organizer_records.exclude(user=self.request.user).values_list(
        "user_id", flat=True
    )
)
new_organizers = {
    organizer.pk for organizer in form.cleaned_data.get("additional_organizers", [])
}

with transaction.atomic():
    response = super().form_valid(form)
    EventOrganizer.objects.filter(
        event=event, user_id__in=current_organizers - new_organizers
    ).delete()
    EventOrganizer.objects.bulk_create(
        [
            EventOrganizer(user_id=pk, event=event, added_by=self.request.user)
            for pk in new_organizers - current_organizers
        ],
        ignore_conflicts=True,
    )
```

**Проверка:** `ModelMultipleChoiceField` возвращает объекты `User`, а
`values_list("user_id")` — ID; smoke-тест подтвердил создание организатора и
302; при исключении транзакция откатывается. **Вердикт:** принято после
исправления типов и добавления транзакции.

## 3. Пример 2. Рефакторинг регистрации

**Промпт:**

```text
Отрефактори event_register: убери print и верни понятные JSON-ошибки; проверь
registration_closed, повторную регистрацию и max_members; проверь размер
команды до записи; не допускай частичной регистрации; сохраняй значения Choice,
а не id; не меняй URL и шаблоны.
```

**До:**

```python
if event.max_members > 0 and event.get_registered_count() >= event.max_members:
    messages.error(request, "Достигнут лимит участников")
    return redirect("add_events:event_detail_view", pk=pk)

event.users_members.add(request.user)      # лимит уже мог быть превышен
captain_answer = UserAnswer.objects.create(...)
```

**После:**

```python
if not event.has_free_slots():
    messages.error(request, "Достигнут лимит участников")
    return detail_url

candidate_ids = {request.user.pk}
# ... candidate_ids.update(member.pk for member in team_members) ...
registered_ids = set(event.users_members.values_list("pk", flat=True))
new_participant_ids = candidate_ids - registered_ids
if not event.has_free_slots(len(new_participant_ids)):
    return JsonResponse({"error": "Достигнут лимит участников"}, status=400)

with transaction.atomic():
    event.users_members.add(request.user)
    # создание капитана, участников и ответов
```

| Что пришлось исправить после ИИ | Исправление |
|---|---|
| Проверка вместимости стояла после `users_members.add()` | Все проверки — до `transaction.atomic()` |
| Учитывались уже зарегистрированные участники | Только новые ID |
| Ответы с выбором сохранялись как `id`/`str(QuerySet)` | `_answer_to_text()` |
| `print()` и широкий `except` | `logger.exception()` и сообщения без деталей |
| Не проверялось название команды | Добавлена проверка `team_name` |

**Проверка:** smoke-тесты анонимной страницы, регистрации, команды и лимита;
откат транзакции; `check`/`makemigrations` — без изменений; Ruff и Black — 0.
**Вердикт:** принято частично, черновик потребовал ручной доработки.

## 4. Остальные исправления

Запросы формулировались как «проверь форму регистрации», «проведи
security-review `settings.py`», «почему падает список участников».

| Проблема | Исправление | Проверка |
|---|---|---|
| `extra_info.title` — поля нет в `ExtraInfo` | `extra_info.question` | сверка с моделью, smoke-тест — 200 |
| Пароль в `TextInput`, `password2 = None` | `PasswordInput` + подтверждение | валидаторы Django, шаблон без правок |
| `SECRET_KEY` и SMTP-пароль в коде | `os.getenv(...)`, `.env.example` | Bandit 0, `check --deploy` 0 |
| `UserAnswerForm.clean()` делал `return` при пустой первой команде | `continue` для остальных команд | регистрация с несколькими командами |

Для настроек итоговый вид (сокращённо):

```python
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "django-insecure-local-development-only")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost").split(",")
    if h.strip()
]
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31_536_000
```

Старые ключ и пароль попали в историю git — они считаются
скомпрометированными и заменены.

## 5. Ошибки и ограничения ИИ

| Риск | Проявление | Мера |
|---|---|---|
| Несуществующие поля и методы | `extra_info.title` | Сверка с `models.py`, smoke-тест |
| Логические ошибки | `set[int]` против `set[User]` | Чтение кода, тест обновления |
| Неоптимальный код | Повторные запросы, `print()` | Ревью, Ruff |
| Устаревшие API | `timezone.datetime.combine` | Ruff, документация Django |
| Небезопасные практики | `@csrf_exempt`, GET-удаление, широкий `except` | POST, `login_required`, логирование |
| Секреты в коде | `SECRET_KEY`, SMTP-пароль | Bandit, env-переменные |
| Избыточное удаление | Предложение удалить все «мёртвые» view | Архитектурное ревью, отклонено |
| Ложная уверенность | «Готово» без тестов | Обязательные smoke-тесты |

## 6. Чек-лист ручной проверки

1. Прочитать diff целиком, а не только ответ ИИ.
2. Сверить каждое обращение к модели с `models.py`.
3. Проверить типы: `QuerySet`, `User`, `int`, `str`.
4. Проверить права, HTTP-методы и CSRF.
5. Проверить транзакции и откат при ошибке.
6. Убедиться, что нет `print`, `TODO`, `pass`, `except Exception`.
7. Запустить Ruff, Black, `manage.py check`, `makemigrations --check`.
8. Запустить тесты и проверить, что секреты не попали в код и логи.

## 7. Рекомендации разработчику

1. Давать ИИ контекст: код, модели, версии, ограничения.
2. Просить объяснить причину ошибки, а не только готовый патч.
3. Не применять изменения без diff-ревью.
4. Не передавать реальные секреты, персональные данные и БД.
5. Тесты генерировать на синтетических данных и проверять сами тесты.
6. Считать ИИ источником черновика, а не истины; фиксировать версии и
   прогонять линтер после каждого изменения.

## 8. Что дополнить аналитику

- классификацию рисков по вероятности и влиянию;
- требования к качеству кода (согласовать с `quality_report.md`);
- позитивные, негативные и граничные сценарии тестирования;
- рекомендации по безопасному использованию ИИ на уровне процесса.
