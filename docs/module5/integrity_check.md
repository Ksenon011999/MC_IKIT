# Проверка целостности БД

Дата: 14.12.2026. Проверяемая версия: feature/14-dbsm, 6ca5237. SQLite, временная база после migrate.

| Проверка | Фактический результат | Статус |
|---|---|---|
| PRIMARY KEY | Повторный ID мероприятия отклонён | PASS |
| UNIQUE | Повторный username отклонён | PASS |
| NOT NULL | NULL в title_event отклонён | PASS |
| CHECK | max_members = -1 отклонён | PASS |
| FOREIGN KEY | Choice с отсутствующим extra_info_id отклонён при check_constraints | PASS |
| Удаление SQL | Удаление мероприятия со связанным вопросом отклонено | PASS |
| Удаление ORM | Связанный вопрос удалён вместе с мероприятием | PASS |

В SQLite внешние ключи объявлены DEFERRABLE INITIALLY DEFERRED; запрет удаления соответствует NO ACTION, а не явно заданному RESTRICT. CASCADE проверен на уровне Django ORM, не SQL ON DELETE CASCADE.

Дополнительные проверки: оценки 0 и 6, min_team_size=5 при max_team_size=2, роль invalid приняты БД. Четыре потенциальных дефекта описаны в [defects.md](defects.md). Проверки обходили валидацию форм; ошибки интерфейса не подтверждены.

Схема содержит 18 прикладных и служебных таблиц без sqlite_sequence. Сверка с согласованной ER-диаграммой не завершена: актуальный артефакт не установлен. Полный аудит индексов не выполнен.

Скриншоты для загрузки: screenshots/02_integrity_constraints.png, 03_delete_constraints.png, 04_business_constraints.png.

## Ретест ограничений (15.12.2026)

Версия ef2230b, временная SQLite БД, настройки db_retest_settings. Через connection.introspection.get_constraints подтверждены CHECK eventrating_rating_between_1_and_5, extrainfo_team_sizes_valid, users_user_role_valid.

| Поле | Отклонены (IntegrityError) | Приняты |
|---|---|---|
| rating | 0, 6 | 1, 5 |
| min_team_size, max_team_size | (5,2), (0,5), (1,0) | (2,2), (1,5), (NULL,NULL) |
| role | invalid, пустая строка | user, pro_user, super_user |

Все 15 проверок PASS. Записи выполнялись через ORM внутри atomic с откатом успешных проб. DB-01–04 исправлены. Дополнительные скриншоты не приложены.
