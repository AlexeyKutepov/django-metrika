# Подготовка дистрибутива

В `tests.yml` GitHub Actions собирает sdist и wheel, проверяет их и сохраняет как `distributions` на 14 дней. Все варианты матрицы устанавливают один и тот же wheel. Публикация на PyPI вынесена в отдельный workflow `publish.yml` с ручным запуском.

## Файлы версии 0.8.0

Дистрибутивы и [контрольные суммы](https://alexeykutepov.github.io/django-metrika/releases/0.8.0/SHA256SUMS) для GitHub Release 0.8.0 размещены на GitHub Pages в `docs/releases/0.8.0/`. Каталог с готовыми пакетами исключён из сборки sdist. Ручная публикация на PyPI рассчитана на файлы, прикреплённые к GitHub Release, и для 0.8.0 не запускалась.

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

## Настройка PyPI для первого выпуска

Владелец проекта должен [зарегистрироваться на PyPI](https://pypi.org/account/register/), подтвердить адрес почты и включить двухфакторную аутентификацию. Сохраните коды восстановления в защищённом месте.

В разделе [Publishing](https://pypi.org/manage/account/publishing/) выберите **Add a new pending publisher → GitHub** и нажмите **Add** после заполнения:

| Поле | Значение |
|---|---|
| PyPI Project Name | `django-metrika` |
| Owner | `AlexeyKutepov` |
| Repository name | `django-metrika` |
| Workflow name | `publish.yml` |
| Environment name | `pypi` |

В GitHub окружение `pypi` разрешает публикацию только из ветки `main`. GitHub Actions получает краткосрочное разрешение через Trusted Publishing. Пароли и долгосрочные токены в репозитории не нужны. Имя на PyPI резервируется только при успешном создании проекта.

## Выпуск из GitHub Releases

1. Сверьте версию `pyproject.toml`, README и changelog. Дождитесь успешного CI на выпускаемом коммите.
2. Прикрепите к релизу GitHub с тегом `v<version>` оба файла из одного запуска `distributions` и файл `SHA256SUMS`. В каталоге с двумя архивами выполните `sha256sum *.whl *.tar.gz > SHA256SUMS` (GNU coreutils, окончания строк LF).
3. Укажите версию без `v` и результат `sha256sum SHA256SUMS` в `VERSION` и `MANIFEST_SHA256` в `.github/workflows/publish.yml`. Отправьте изменения в `main`.
4. В [Publish to PyPI](https://github.com/AlexeyKutepov/django-metrika/actions/workflows/publish.yml) выберите **Run workflow** для `main`. Снятый флажок запускает только сверку архивов с контрольными суммами. Для загрузки запустите workflow с флажком **Upload the verified GitHub release to PyPI**. Пересборки нет.
5. Сверьте SHA-256 обоих файлов на PyPI с `SHA256SUMS`. В чистом окружении выполните `python -m pip install --index-url https://pypi.org/simple django-metrika==<version>` с номером версии вместо `<version>`. Проверьте `pip check`, `migrate`, сбор посещаемости и отображение отчёта.
