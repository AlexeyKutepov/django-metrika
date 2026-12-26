# django-metrika

Серверная статистика посещаемости для Django-приложений. Библиотека измеряет посещаемость именованных маршрутов, показывает отчёты в Django Admin и предоставляет Python API. Поддерживает WSGI и ASGI.

**Версия 0.1.0** · [English documentation](README.md) · [Страница библиотеки](https://alexeykutepov.github.io/django-metrika/)

![Посещаемость на демонстрационных данных в Django Admin](docs/dashboard.png)

## Установка

Нужны Django 5.2 или 6.0 и совместимая версия Python (от 3.10 для Django 5.2, от 3.12 для Django 6.0). Для PostgreSQL установите драйвер своего проекта.

```sh
python -m pip install https://github.com/AlexeyKutepov/django-metrika/releases/download/v0.1.0/django_metrika-0.1.0-py3-none-any.whl
```

В `settings.py` проекта укажите собственные имена маршрутов и условие сбора:

```python
INSTALLED_APPS += ["django_metrika"]
MIDDLEWARE += ["django_metrika.middleware.TrafficMiddleware"]

DJANGO_METRIKA = {
    "ENABLED": True,
    "ROUTES": ["catalog:list", "catalog:detail"],
    "POLICY": "all_eligible",
}
```

По умолчанию запись выключена. Пример выше учитывает посещаемость двух маршрутов по правилу `GET 200 text/html`. Если решение зависит от согласия или правил доступа, вместо `all_eligible` укажите путь к [функции проекта](docs/architecture.md#пример-json-api-без-админки). Она должна вернуть именно `True`. Для JSON API настройте `CONTENT_TYPES`, `METHODS` и `STATUSES`.

Перед запуском приложения:

```sh
python manage.py check
python manage.py migrate
```

Если `/items/17/` открыли один раз, а `/items/42/` дважды, посещаемость маршрута `catalog:detail` составит 3. Счётчик не сохраняет пути, параметры, IP, идентификаторы посетителей и содержимое запросов. Изменять представления и шаблоны не нужно.

## Django Admin

При `USE_I18N = True` библиотека использует активный язык Django. Для русского языка задайте `LANGUAGE_CODE = "ru"`, для английского — `"en"`. В многоязычном проекте используйте `LocaleMiddleware`. Переводы отчёта, сообщений об ошибках и команды очистки входят в пакет. Смена языка не меняет статистику.

При стандартной настройке Django Admin откройте **Django Metrika → Посещаемость**. Для публикации CSS выполните `python manage.py collectstatic --noinput` в рамках обычного развёртывания. При обновлении повторно установите пакет и выполните `migrate`. Старое имя middleware продолжает работать, используйте только одну запись в `MIDDLEWARE`.

Страница доступна суперпользователю и активным сотрудникам с правом `django_metrika.view_dailycount`. Его можно назначить пользователю или группе. Отчёт доступен только для чтения. Отдельных страниц добавления, изменения или удаления счётчиков нет.

На одной странице:

- График посещаемости по дням за выбранный период. Точные значения — в раскрываемой таблице.
- Рейтинг маршрутов, распределение по HTTP-статусам, методам и типам содержимого.
- Общие фильтры с возможностью сохранить ссылку. По умолчанию показаны семь завершённых дней UTC. Для проверки после установки выберите **Сегодня**. Обе даты в форме включены, максимальный период — 366 дней.

Для отдельного экземпляра `AdminSite` зарегистрируйте отчёт явно:

```python
from django_metrika.admin import DailyCountAdmin
from django_metrika.models import DailyCount

custom_site.register(DailyCount, DailyCountAdmin)
```

Для проектов без админки достаточно Python API.

## Python API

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

Посещаемость — число запросов, прошедших заданные фильтры. Повторные открытия и запросы ботов учитываются отдельно. Попадания во внешний кэш могут не дойти до Django. Счётчики не измеряют уникальных посетителей, сессии или время на странице.

## Эксплуатация

Запись выполняется синхронно в БД. Настройте таймауты подключения и блокировок для своей среды. При ошибке записи или исключении в политике счётчик может пропустить запрос, сохранив результат работы приложения. Категория ошибки попадает в логгер `django_metrika.middleware`.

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
python -m django test tests.test_admin --settings=tests.admin_settings
```

По умолчанию тесты используют SQLite. Для проверки конкурентных записей установите `psycopg[binary]` и задайте `PGDATABASE`, `PGHOST`, `PGUSER`, `PGPASSWORD` для тестового PostgreSQL с правом создания временной БД. CI тестирует установленный wheel.

## Документация

- [Архитектура и конфигурация](docs/architecture.md) — границы компонентов, пример API, правила сбора, хранение и расширения.
- [План разработки](docs/plan.md) — этапы, тестовые проекты и критерии выпуска.
- [Нагрузочные тесты](docs/performance.md) — методика, результаты и ограничения SQLite и PostgreSQL.
- [Политика безопасности](SECURITY.md) и [подготовка дистрибутива](docs/release.md).

## Лицензия

[MIT](LICENSE)
