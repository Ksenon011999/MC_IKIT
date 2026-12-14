# Отчёт о тестировании и покрытии кода

## Инструменты
Предварительный выбор: Django TestCase / SimpleTestCase и Coverage.py. Согласование с архитектором и аналитиком ожидается.

## Запуск
Из каталога `MCIKIT`, в подготовленной среде с зависимостями проекта:

```bash
python -m pip install -r requirements-dev.txt
python -m coverage run manage.py test MCIKIT.tests users.test_module4 add_event.test_module4
python -m coverage report -m
python -m coverage html
```

Для проверки всех тестов проекта: `python -m coverage run manage.py test`.

## Результаты
На момент подготовки документа тесты не запускались. Фактическое количество пройденных тестов, дефекты, проценты покрытия и скриншоты будут добавлены после запуска. HTML-отчёт формируется в `MCIKIT/htmlcov/`.
