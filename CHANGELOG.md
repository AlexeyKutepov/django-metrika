# Changelog

## 0.1.0 — 2026-12-26

First public release. Install the wheel from GitHub Releases.

- Count traffic for selected named routes under WSGI or ASGI. Store daily aggregates without visitor identifiers.
- Explore daily traffic and four breakdowns in Django Admin or query the same totals from Python.
- Use Django's active language for the dashboard, configuration checks, report errors, middleware warnings and retention command. English and Russian are included.
- New installations create the table in a single migration. Upgrading from an alpha? Run `migrate` and `collectstatic` as usual.

## 0.1.0a3

- Show **Traffic / Посещаемость** for the selected dates only. The dashboard no longer fetches or plots an additional date range.
- Use `django_metrika.middleware.TrafficMiddleware` in new installations. The original middleware path remains an alias. Configure it only once.
- Enforce active staff membership even when the host uses a custom admin admission policy.
- Avoid unnecessary transaction boundaries on the common autocommit write path. Add a repeatable traffic benchmark.
- Upgrade: run `migrate` for the label-only migration and refresh collected static files. Stored totals and permission codenames do not change.

## 0.1.0a2

- Added the read-only Django Admin dashboard with shared filters, English and Russian text, and support for custom admin sites.

## 0.1.0a1

- Added server-side traffic counting, policy hooks, aggregate reports and retention management.
