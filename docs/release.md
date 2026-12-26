# Подготовка дистрибутива

GitHub Actions собирает sdist и wheel в отдельном задании, проверяет их и сохраняет как `distributions` на 14 дней. Все варианты матрицы устанавливают один и тот же wheel. Workflow не имеет прав публикации на PyPI.

## Локальная проверка

Из чистого checkout в виртуальном окружении Python 3.14:

```sh
python -m pip install build twine check-wheel-contents
python -m build --outdir dist/candidate
python -m twine check --strict dist/candidate/*
check-wheel-contents --ignore W004 --package src/django_metrika dist/candidate
```

Нумерованные миграции Django загружаются через `importlib` и не проходят проверку W004 на обычные Python-идентификаторы. Поэтому отдельно сверяем содержимое пакета с `src/django_metrika` и применяем миграции из установленного wheel.

Выберите новый пустой каталог для каждой сборки. Проверьте ровно два файла нужной версии: `django_metrika-<version>.tar.gz` и `django_metrika-<version>-py3-none-any.whl`. По умолчанию `build` строит wheel из sdist, что также проверяет комплектность исходного архива.

Установите wheel по точному пути в чистое окружение и запустите обе тестовые конфигурации по [инструкции](../CONTRIBUTING.md). Проверьте `pip check`, `django check`, `makemigrations --check --dry-run` и `findstatic django_metrika/report.css` с `--settings=tests.admin_settings`. Проверьте, что миграции, шаблон отчёта, CSS, русская локаль `.mo` и MIT-лицензия входят в wheel.

## Перед публикацией

1. Сверьте версию `pyproject.toml`, README и changelog. Подтвердите доступ к имени `django-metrika` на PyPI. Отсутствие проекта в публичном индексе не резервирует имя.
2. Убедитесь, что все проверки прошли на нужном коммите. Сохраните два проверенных файла из одного запуска и их SHA-256. Не смешивайте архивы предыдущих версий.
3. Для публикации через GitHub Actions отдельно настройте PyPI Trusted Publishing с защищённым окружением и точным именем workflow. Не помещайте токены в исходники. При необходимости сначала проверьте установку через TestPyPI.
4. После публикации сверьте хеши и установите точную версию в чистое окружение. Проверьте `migrate`, сбор посещаемости и отображение отчёта.
