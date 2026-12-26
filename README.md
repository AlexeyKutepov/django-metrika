# django-metrika

Серверная статистика для Django-приложений. Библиотека считает HTTP-ответы по именованным маршрутам и предоставляет Python API для отчётов. Поддерживает WSGI и ASGI.

**Версия 0.1.0a1 — альфа.** Доступны сбор, отчёты через Python и очистка старых данных. Дашборды Django Admin запланированы. Установка пока из исходников.

## Установка

Нужны Django 5.2 или 6.0 и совместимая версия Python (от 3.10 для Django 5.2, от 3.12 для Django 6.0). Для PostgreSQL установите драйвер своего проекта.

```sh
git clone https://github.com/AlexeyKutepov/django-metrika.git
python -m pip install ./django-metrika
```

В `settings.py` проекта укажите собственные имена маршрутов и условие сбора:

```python
INSTALLED_APPS += ["django_metrika"]
MIDDLEWARE += ["django_metrika.middleware.CountResponsesMiddleware"]

DJANGO_METRIKA = {
    "ENABLED": True,
    "ROUTES": ["catalog:list", "catalog:detail"],
    "POLICY": "all_eligible",
}
```

По умолчанию запись выключена. Пример выше включает подсчёт всех ответов `GET 200 text/html` для двух маршрутов. Если решение зависит от согласия или правил доступа, вместо `all_eligible` укажите путь к [функции проекта](docs/architecture.md#пример-json-api-без-админки). Она должна вернуть именно `True`. Для JSON API настройте `CONTENT_TYPES`, `METHODS` и `STATUSES`.

Перед запуском приложения:

```sh
python manage.py check
python manage.py migrate
```

Один запрос к `/items/17/` и два к `/items/42/` дадут три ответа по маршруту `catalog:detail`. Счётчик не сохраняет пути, параметры, IP, идентификаторы посетителей и содержимое запросов. Изменять представления и шаблоны не нужно.

## Отчёты

Пример для `python manage.py shell` — сегодня и шесть предыдущих дней в UTC:

```python
from datetime import datetime, timedelta, timezone
from django_metrika import reports

today = datetime.now(timezone.utc).date()
rows = reports.totals(
    start=today - timedelta(days=6),
    end=today + timedelta(days=1),
    group_by=("route", "status"),
    methods=["GET"],
)
print(rows)
# [{'route': 'catalog:detail', 'status': 200, 'total': 3}]
```

`start` включается, `end` исключается. Группировка по умолчанию — `day`. Также доступны `route`, `method`, `status`, `content_type`; фильтры — `routes`, `methods`, `statuses`, `content_types`. Если наблюдений нет, возвращается пустой список.

Единица измерения — ответ, прошедший через middleware. Повторный запрос учитывается повторно. Ответы из внешнего кэша могут не попасть в Django. Счётчики не измеряют уникальных посетителей, сессии или время на странице.

## Эксплуатация

Запись выполняется синхронно в БД. Настройте таймауты подключения и блокировок для своей среды. При ошибке записи или исключении в политике ответ возвращается приложению, счётчик может пропустить запрос. Категория ошибки попадает в логгер `django_metrika.middleware`.

Очистка запускается отдельно. По умолчанию сохраняется 90 календарных дней, включая текущий UTC-день (`RETENTION_DAYS`). Проверьте объём перед удалением и добавьте вторую команду в ежедневное расписание:

```sh
python manage.py metrika_prune --dry-run
python manage.py metrika_prune
```

Для остановки записи установите `ENABLED=False` и перезапустите приложение. История останется доступна. Для полного удаления сначала сохраните нужные данные и выполните `python manage.py migrate django_metrika zero` (удалит таблицу), затем уберите настройки, middleware и приложение, удалите пакет.

## Разработка

Из корня репозитория в виртуальном окружении:

```sh
python -m pip install -e .
python -m django test tests --settings=tests.settings
```

По умолчанию тесты используют SQLite. Для проверки конкурентных записей установите `psycopg[binary]` и задайте `PGDATABASE`, `PGHOST`, `PGUSER`, `PGPASSWORD` для тестового PostgreSQL с правом создания временной БД. CI тестирует установленный wheel.

## Документация

- [Архитектура и конфигурация](docs/architecture.md) — границы компонентов, пример API, правила сбора, хранение и расширения.
- [План разработки](docs/plan.md) — этапы, тестовые проекты и критерии выпуска.

## Лицензия

[MIT](LICENSE)
