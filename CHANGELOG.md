# Changelog

## 0.10.0

- Move Traffic, Unique IPs, People and Bots to a report-wide Metric filter. Apply the same filtered IP set to daily counts, pages, rankings, countries and all breakdowns. Run `collectstatic`. No schema change from 0.9.0.

## 0.9.0

- Add opt-in `PAGE_ROUTES`, a paginated Pages table and `reports.page_totals`. Run `migrate` and `collectstatic`. Existing route totals are preserved.

## 0.8.0 — 2026-12-31

- Estimate human and bot IPs in the dashboard and in `ip_totals(split=True)` when IP grouping is enabled. Run `migrate` and `collectstatic`. IPs with only pre-upgrade data remain in the total without a classification.

## 0.7.1 — 2026-12-29

- Keep page opens and percentage shares in separate table cells even with a cached or missing stylesheet. Refresh the dashboard CSS URL and run `collectstatic` on deployment. No data migration is needed.

## 0.7.0 — 2026-12-29

- Add a traffic-by-IP donut and percentage column. The six busiest IPs and the combined remainder account for all attributed opens in the filtered period, across pages.
- Show the first administrative region when the local MMDB supplies it. DB-IP Country Lite remains supported. To add regions, point `DBIP_COUNTRY_PATH` to an extracted DB-IP City Lite MMDB.
- Run `collectstatic` to update the dashboard styles. No migrations are required.

## 0.6.0 — 2026-12-29

- Show the localized date, metric name and daily count immediately on hover in the Django Admin chart. The tooltip follows the selected traffic or unique IP series and shows a dash for missing data.
- Run `collectstatic` to update the chart styles. No migrations or settings changes are required.

## 0.5.0 — 2026-12-29

- Add an optional superuser-only five-minute request monitor with per-IP rates, response spans, HTTP errors and burst warnings. It does not change traffic totals or block requests.
- Enable `RequestRateMiddleware` and `SECURITY_DB` with IP storage on a single host. Run `collectstatic`. No Django schema change from 0.4.0.

## 0.4.0 — 2026-12-28

- Add optional offline DB-IP country lookup for stored IPv4 and IPv6 addresses, local SVG flags and a chart of unique IP shares across the full filtered period.
- Install the `countries` extra or `maxminddb`, set `DBIP_COUNTRY_PATH` and run `collectstatic`. No schema change from 0.3.0.

## 0.3.0 — 2026-12-28

- Include today (UTC) in the default report and the last 7 and 30 days.
- Add optional storage of IPv4 and IPv6 addresses and show them to superusers in the filtered IP table. Staff with ordinary report access continue to see ranks.
- Run `migrate` and set `STORE_IP_ADDRESSES` alongside `COUNT_UNIQUE_IPS` to opt in. Existing totals and groups are preserved. The migration leaves old addresses empty.

## 0.2.0 — 2026-12-28

- Add opt-in unique IP counts across filtered periods and days, a single-series chart switch and a paginated, report-local IP ranking.
- Add `reports.ip_totals()` and a configurable trusted client address resolver. The default ignores forwarded headers.
- Keep existing traffic totals. Run `migrate` and `collectstatic`, then set `COUNT_UNIQUE_IPS` to `True` to start grouping. Previously collected traffic has no IP data.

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
