# Практическая работа №5. Словарь данных и ограничения целостности

## 1. Назначение и оговорка по СУБД
Словарь составлен по текущим Django-моделям проекта: `users.User`, `users.EventOrganizer`, `add_event.Event`, `add_event.EventRating`, `add_event.ExtraInfo`, `add_event.UserAnswer`, `add_event.Choice`.

## 2. Словарь данных

### 2.1. `users_user` — модель `User`
Модель наследуется от Django `AbstractUser`; помимо собственных полей ниже присутствуют унаследованные `username`, `password`, `email`, `first_name`, `last_name`, `is_active`, `is_staff`, `is_superuser` и другие стандартные поля.

| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| users_user | id | AutoField | Идентификатор | PRIMARY KEY |
| users_user | username | CharField | Имя учётной записи | Уникальность задаётся AbstractUser |
| users_user | password | CharField | Хеш пароля | Не хранить открытый пароль |
| users_user | email | EmailField | Электронная почта | Не уникальна по умолчанию |
| users_user | Name_User | CharField(30) | ФИО | NOT NULL по умолчанию |
| users_user | VK_id | CharField(30) | VK ID | NOT NULL; UNIQUE не задан |
| users_user | Number_of_events_attended | IntegerField | Количество посещённых мероприятий | default=0; неотрицательность явно не ограничена |
| users_user | Number_of_group | CharField(30) | Номер группы | NOT NULL |
| users_user | Avatar | ImageField | Аватар | NULL/blank разрешены |
| users_user | role | CharField(10) | Бизнес-роль | choices: user/pro_user/super_user; default=user |

### 2.2. `add_event_event` — модель `Event`
| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| add_event_event | id | AutoField | Идентификатор | PRIMARY KEY |
| add_event_event | title_event | TextField | Название | NOT NULL по умолчанию |
| add_event_event | description_Event | TextField | Описание | NOT NULL по умолчанию |
| add_event_event | event_place | TextField | Место | default=None, но null=True не указан; проверить миграцию |
| add_event_event | event_date | DateField | Дата события | blank=False |
| add_event_event | event_time | TimeField | Время начала | blank=False; default=12:00 |
| add_event_event | Event_photo | ImageField | Фото события | Обязательность проверить по модели/форме |
| add_event_event | max_members | PositiveIntegerField | Лимит участников | blank=True; default=0; смысл нуля уточнить |
| add_event_event | registration_closed | BooleanField | Закрыта ли регистрация | default=False |
| add_event_event | users_members | ManyToManyField → User | Зарегистрированные участники | M2M, промежуточная таблица Django |
| add_event_event | organizers | ManyToManyField → User через EventOrganizer | Организаторы | blank=True; through=EventOrganizer |

### 2.3. `users_eventorganizer` — модель `EventOrganizer`
| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| users_eventorganizer | id | AutoField | Идентификатор | PRIMARY KEY |
| users_eventorganizer | user_id | ForeignKey → User | Назначенный организатор | NOT NULL; CASCADE |
| users_eventorganizer | event_id | ForeignKey → Event | Мероприятие | NOT NULL; CASCADE |
| users_eventorganizer | added_by_id | ForeignKey → User | Кто назначил | NULL; SET_NULL |
| users_eventorganizer | date_added | DateTimeField | Дата назначения | auto_now_add=True |
| users_eventorganizer | (user_id,event_id) | UNIQUE | Пара пользователь–мероприятие | unique_together |

### 2.4. `add_event_eventrating` — модель `EventRating`
| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| add_event_eventrating | id | AutoField | Идентификатор | PRIMARY KEY |
| add_event_eventrating | user_id | ForeignKey → User | Автор оценки | NOT NULL; CASCADE |
| add_event_eventrating | event_id | ForeignKey → Event | Оцениваемое событие | NOT NULL; CASCADE |
| add_event_eventrating | rating | PositiveSmallIntegerField | Оценка | choices 1,2,3,4,5 |
| add_event_eventrating | likes | TextField | Что понравилось | NULL/blank разрешены |
| add_event_eventrating | dislikes | TextField | Что не понравилось | NULL/blank разрешены |
| add_event_eventrating | timestamp | DateTimeField | Время создания | auto_now_add=True |
| add_event_eventrating | (user_id,event_id) | UNIQUE | Одна оценка на пользователя и событие | unique_together |

### 2.5. `add_event_extrainfo` — модель `ExtraInfo`
| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| add_event_extrainfo | id | AutoField | Идентификатор | PRIMARY KEY |
| add_event_extrainfo | event_id | ForeignKey → Event | Родительское мероприятие | NOT NULL; CASCADE |
| add_event_extrainfo | question | TextField | Текст вопроса | NULL/blank разрешены |
| add_event_extrainfo | field_type | CharField(50) | Тип вопроса | choices: text/choice/team |
| add_event_extrainfo | allow_multiple | BooleanField | Разрешён множественный выбор | default=False |
| add_event_extrainfo | min_team_size | PositiveIntegerField | Минимум участников команды | NULL/blank разрешены |
| add_event_extrainfo | max_team_size | PositiveIntegerField | Максимум участников команды | NULL/blank разрешены |

### 2.6. `add_event_choice` — модель `Choice`
| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| add_event_choice | id | AutoField | Идентификатор | PRIMARY KEY |
| add_event_choice | extra_info_id | ForeignKey → ExtraInfo | Вопрос | NOT NULL; CASCADE |
| add_event_choice | value | CharField(200) | Вариант ответа | NOT NULL по умолчанию |

### 2.7. `add_event_useranswer` — модель `UserAnswer`
| Таблица | Поле / столбец | Тип | Описание | Ограничения |
|---|---|---|---|---|
| add_event_useranswer | id | AutoField | Идентификатор | PRIMARY KEY |
| add_event_useranswer | user_id | ForeignKey → User | Автор ответа | NULL/blank разрешены; CASCADE |
| add_event_useranswer | extra_info_id | ForeignKey → ExtraInfo | Вопрос | NULL/blank разрешены; CASCADE |
| add_event_useranswer | answer | TextField | Текст ответа | NULL/blank разрешены |
| add_event_useranswer | is_team_captain | BooleanField | Признак капитана | default=False |
| add_event_useranswer | team_name | CharField(100) | Название команды | NULL/blank разрешены |
| add_event_useranswer | team_members | ManyToManyField → User | Участники команды | M2M, отдельная таблица |

## 3. Ограничения целостности и защищаемые правила
| ID | Правило | Ограничение / механизм | Что защищает |
|---|---|---|---|
| IC-01 | Каждая запись имеет уникальный ID | PRIMARY KEY | Однозначная идентификация |
| IC-02 | Организатор ссылается на существующего пользователя и событие | FOREIGN KEY | Нет ссылок на отсутствующие записи |
| IC-03 | Нельзя дважды назначить одного организатора на одно событие | UNIQUE(user_id,event_id) в EventOrganizer | Нет дубликатов назначения |
| IC-04 | Пользователь оставляет не более одной оценки событию | UNIQUE(user_id,event_id) в EventRating | Нет повторных оценок |
| IC-05 | Оценка находится в диапазоне 1–5 | choices + серверная валидация; CHECK при необходимости | Нет некорректного рейтинга |
| IC-06 | Тип вопроса — только text/choice/team | choices + серверная валидация | Нет неизвестного типа вопроса |
| IC-07 | Лимит и размер команды неотрицательны | PositiveIntegerField | Нет отрицательных значений |
| IC-08 | Вариант ответа относится к существующему вопросу | FOREIGN KEY Choice.extra_info_id | Нет осиротевших вариантов |
| IC-09 | Вопрос относится к существующему мероприятию | FOREIGN KEY ExtraInfo.event_id | Нет вопроса без события |
| IC-10 | При удалении родительского объекта удаляются зависимые записи | CASCADE в объявленных FK | Нет зависимых записей без родителя |
| IC-11 | Удаление автора назначения не удаляет назначение организатора | SET_NULL для added_by | Сохраняется запись назначения |
| IC-12 | Нельзя регистрироваться при закрытой регистрации или сверх лимита | Серверная бизнес-валидация и транзакция | Защита лимита и закрытого события |
| IC-13 | Размер команды соответствует границам | Валидация min_team_size ≤ max_team_size и фактического размера | Нет противоречивых размеров |
| IC-14 | Счётчик посещений неотрицательный | Нужен валидатор/CHECK, если поле используется | Корректная статистика |

Примечание: Django `choices` не во всех случаях создаёт CHECK непосредственно в БД. Для гарантии на уровне БД разработчик/архитектор должны отдельно рассмотреть `CheckConstraint`.

## 4. Допустимые значения перечислений
| Поле | Допустимые значения | По умолчанию |
|---|---|---|
| `User.role` | `user`, `pro_user`, `super_user` | `user` |
| `ExtraInfo.field_type` | `text`, `choice`, `team` | Не задано явно |
| `EventRating.rating` | `1`, `2`, `3`, `4`, `5` | Не задано |


## 5. Сценарии проверки ограничений
| ID | Проверка | Действие | Ожидаемый результат |
|---|---|---|---|
| IC-T01 | PK | Попытаться повторить первичный ключ | Вторая запись отклоняется |
| IC-T02 | FK | Создать Choice со ссылкой на отсутствующий вопрос | Сохранение отклоняется |
| IC-T03 | UNIQUE организатора | Дважды назначить одного пользователя на одно событие | Вторая запись отклоняется |
| IC-T04 | UNIQUE рейтинга | Дважды оценить одно событие от одного пользователя | Вторая запись отклоняется |
| IC-T05 | Диапазон оценки | Проверить 0, 1, 5, 6 | 1 и 5 допустимы; 0 и 6 отклоняются |
| IC-T06 | Тип вопроса | Передать text, choice, team и неизвестное значение | Неизвестное значение отклоняется |
| IC-T07 | Неотрицательный лимит | Передать отрицательный max_members | Значение отклоняется |
| IC-T08 | Размер команды | min=4, max=2 | Валидация отклоняет |
| IC-T09 | Закрытая регистрация | registration_closed=True и отправить регистрацию | Регистрация отклоняется |
| IC-T10 | Лимит | Заполнить событие до лимита и добавить ещё участника | Лимит не превышается |
| IC-T11 | CASCADE | Удалить тестовое событие с вопросами и оценками | Зависимые записи удаляются |
| IC-T12 | SET_NULL | Удалить пользователя из added_by | added_by становится NULL |

Все проверки выполнять на тестовой БД, не на production-данных.

## 6. RPO и RTO — предложение для согласования
- **RPO:** не более 24 часов потери данных при ежедневном резервном копировании.
- **RTO:** восстановление сервиса не более чем за 4 часа после подтверждённого инцидента.

Это предлагаемые целевые значения, а не подтверждённые характеристики инфраструктуры. Специалист по развёртыванию должен согласовать частоту backup, место хранения копий и процедуру восстановления.

## 7. Расхождения и вопросы
1. В отчёте ПР №2 некоторые атрибуты названы упрощённо (`title`, `description`), а в коде — `title_event`, `description_Event`. Словарь ориентирован на код.
2. Уточнить целевую СУБД для SQL-экспериментов: локальная SQLite или PostgreSQL.
3. У `event_place` задан `default=None`, но не указан `null=True`; проверить миграцию.
4. Уточнить обязательность `Event_photo`.
5. Уточнить смысл `max_members=0`.
6. Уточнить, допустимы ли NULL в `UserAnswer.user` и `extra_info`.
7. Уточнить, нужна ли уникальность пары пользователь–вопрос в `UserAnswer`.
8. Сверить словарь с актуальными миграциями и фактическими M2M-таблицами.

## 8. Вывод
Словарь описывает семь моделей по текущему коду. В проекте объявлены PK/FK, уникальность для пары пользователь–событие в EventOrganizer и EventRating, choices для ролей, типов вопросов и оценок. Лимит регистрации, закрытие регистрации и границы команды требуют отдельной бизнес-валидации и тестов. Физические типы и SQL-эксперименты зависят от согласованной СУБД.
