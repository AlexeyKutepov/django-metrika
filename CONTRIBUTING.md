# Contributing

Use an isolated Python environment. Install a supported Django release and the checkout with `python -m pip install -e .`. No running project or customer data is needed.

```sh
python -m django makemigrations --check --dry-run --settings=tests.settings
python -m django test tests --settings=tests.settings
python -m django test tests.test_admin --settings=tests.admin_settings
```

The first suite runs without Django Admin. The second enables admin, auth and sessions. For the PostgreSQL concurrency test, install `psycopg[binary]` and configure `PGDATABASE`, `PGHOST`, `PGUSER` and `PGPASSWORD` for a disposable database server with permission to create test databases.

Run `ruff check src tests benchmarks` and `ruff format --check src tests benchmarks`. After changing translated strings update the `.po` file and compile the `.mo` file using `django-admin compilemessages -l ru` from `src/django_metrika` with GNU gettext installed.

Use synthetic fixtures and include a regression test for behavior changes. Keep integrations optional and keep visitor data out of collection, diagnostic logs, reports and test artifacts. See [SECURITY.md](SECURITY.md) for private reporting and [docs/release.md](docs/release.md) for packaging.
