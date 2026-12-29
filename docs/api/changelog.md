# Журнал изменений API

Формат основан на [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/).
Версия API соответствует префиксу пути `/api/v1/`.

## [1.1.0] — 2026-12-28

Расширение контракта для практической работы №7 (интерфейс и автоматизация).
Схема существующих ресурсов не менялась; добавлены новые таблицы приложения
`workflow` и сессионная аутентификация для браузера.

### Добавлено

- Аутентификация браузера: `SessionAuthentication` в дополнение к
  `X-API-Key`; для `POST`/`PATCH`/`PUT`/`DELETE` требуется `X-CSRFToken`.
  Внешние клиенты продолжают работать по `X-API-Key`.
- Ресурс **Applications**:
  - `GET /applications/` — доступные пользователю заявки с фильтрами
    `scope` (`all`, `my`, `incoming`, `assigned`), `event`, `status`;
  - `POST /applications/` — подача заявки текущим пользователем;
    дубль активной заявки, закрытая регистрация, отсутствие мест,
    наличие дополнительных вопросов и уже оформленное участие дают `409`/`422`;
  - `GET /applications/{application_id}/` — карточка с историей;
  - `POST /applications/{application_id}/approve/` — одобрение
    ответственным лицом с обязательным назначением исполнителя
    (`pro_user`/`super_user`, не заявитель);
  - `POST /applications/{application_id}/reject/` — отклонение с обязательной
    причиной;
  - `POST /applications/{application_id}/cancel/` — отзыв ожидающей заявки
    заявителем.
- Ресурс **Notifications**:
  - `GET /notifications/` — уведомления текущего пользователя, фильтр
    `unread=true`;
  - `POST /notifications/{notification_id}/read/` — отметить прочитанным;
  - `POST /notifications/read-all/` — отметить все прочитанными.
- Ресурс **Reports**:
  - `GET /reports/applications/` — отчёт по заявкам за период
    (`date_from`, `date_to`, `event`, `status`) с агрегатами по статусам,
    мероприятиям и исполнителям; доступен `super_user` и `pro_user`
    (только свои мероприятия);
  - `GET /reports/applications/export/` — экспорт того же отчёта в CSV.
- Ресурс **Webhooks**:
  - `GET/POST /webhooks/` — список и создание подписок владельца
    (`pro_user`/`super_user`);
  - `GET/PATCH/DELETE /webhooks/{webhook_id}/` — управление своей подпиской;
  - события `application.created`, `application.approved`,
    `application.rejected`, `application.cancelled`;
  - доставка `POST` с заголовками `X-Webhook-Event`, `X-Webhook-Delivery`,
    `X-Webhook-Signature: sha256=<HMAC-SHA256>`; журнал доставок хранится
    на сервере.
- Уведомления in-app и webhook создаются только при успешной операции и
  не отправляются при ошибках валидации, прав, состояния или откате
  транзакции.

### Примечания

- Версия пути остаётся `/api/v1/`, изменения обратно совместимы.

## [1.0.1] — 2026-12-15

### Исправлено

- `page_size` вне диапазона 1–100 или не целое число теперь возвращает
  `422 Unprocessable Entity` (`application/problem+json`) на всех списочных
  ресурсах, а не `200` с молчаливым ограничением до 100 (API-DEF-02).

## [1.0.0] — 2026-12-11

Первая версия публичного контракта. Схема БД не менялась, миграции не
требуются.

### Добавлено

- Базовый префикс `/api/v1/` и приложение `backend/api`.
- Интерактивная документация Swagger UI: `GET /api/docs/`.
- Выдача исходного контракта: `GET /api/schema/` (`application/yaml`).
- Аутентификация по API-ключу в заголовке `X-API-Key`.
  - ключ и пользователь читаются из `API_KEY` и `API_KEY_USERNAME`;
  - отсутствующий или неверный ключ — `401`;
  - недостаточно прав — `403`.
- Единая модель ошибок RFC 9457 (`application/problem+json`) с полями
  `type`, `title`, `status`, `detail`; для валидации добавляется `errors`.
- Ресурс **Events**:
  - `GET /events/` — список с фильтрами `search`, `place`, `date_from`,
    `date_to`, `registration_closed`, `organizer` и сортировкой `ordering`;
  - `POST /events/` — создание (роли `pro_user`, `super_user`);
  - `GET /events/{event_id}/` — получение;
  - `PUT/PATCH /events/{event_id}/` — изменение организатором;
  - `DELETE /events/{event_id}/` — удаление организатором.
- Ресурс **Reviews**:
  - `GET/POST /events/{event_id}/reviews/`;
  - `GET/PUT/PATCH/DELETE /reviews/{review_id}/`;
  - отзыв только на прошедшее мероприятие;
  - повторный отзыв — `409`;
  - изменение и удаление доступны автору или организатору.
- Ресурс **Registrations**:
  - `GET /events/{event_id}/registrations/` — список участников для
    организатора;
  - `POST /events/{event_id}/registrations/` — регистрация текущего
    пользователя, дубль — `409`;
  - `PUT /events/{event_id}/registrations/{user_id}/` — идемпотентная
    регистрация: `201` при создании, `200` при повторе;
  - `DELETE /events/{event_id}/registrations/{user_id}/` — отмена своей
    регистрации или регистрации участника организатором.
- Ресурс **Users**:
  - `GET /users/` — список с фильтрами `search`, `role`;
  - `GET /users/{user_id}/` — получение.
- Пагинация `page` / `page_size` (по умолчанию 20, максимум 100).
- Валидация входных данных: `400` для некорректного запроса, `422` для
  нарушения правил полей, `409` для конфликтов состояния.
- Примеры вызовов в [curl.md](curl.md).

### Ограничения версии

- Регистрация через API недоступна для мероприятий с дополнительными
  вопросами — используется веб-форма.
- Один статический API-ключ на один Django-пользователь.
- Загрузка фотографии мероприятия поддерживается через
  `multipart/form-data`, но не покрыта автоматическими тестами.

### Планы

- Несколько API-ключей или JWT с коротким сроком жизни.
- WebSocket для live-обновлений и очередь для фоновых задач.
- Mock-сервер и коллекция Bruno/Postman в `tests/api/`.
