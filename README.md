# django-metrika

Measure traffic on named Django routes. View daily traffic, popular routes, HTTP status codes, methods and content types on one read-only Django Admin page, or query the same counters from Python. Supports WSGI and ASGI.

Tested with Django 5.2 and 6.0 on SQLite and PostgreSQL. Django Admin is optional. No JavaScript tracker, analytics cookies, third-party collector or extra service is required.

[Interactive example and setup](https://alexeykutepov.github.io/django-metrika/) · [Release 0.10.0](https://alexeykutepov.github.io/django-metrika/releases/0.10.0/SHA256SUMS) · [Russian documentation](https://github.com/AlexeyKutepov/django-metrika/blob/main/README.ru.md)

![Django Admin report with synthetic traffic by IP, regions and country shares](https://raw.githubusercontent.com/AlexeyKutepov/django-metrika/v0.10.0/docs/dashboard-en.png)

## Install

Install the release wheel from the project’s GitHub Pages site. Use Python 3.10+ for Django 5.2 or Python 3.12+ for Django 6.0.

```sh
python -m pip install https://alexeykutepov.github.io/django-metrika/releases/0.10.0/django_metrika-0.10.0-py3-none-any.whl
```

In the consuming project's `settings.py`, choose the named routes and a collection policy:

```python
INSTALLED_APPS += ["django_metrika"]
MIDDLEWARE += ["django_metrika.middleware.TrafficMiddleware"]

DJANGO_METRIKA = {
    "ENABLED": True,
    "ROUTES": ["catalog:list", "catalog:detail"],
    "POLICY": "all_eligible",
}
```

```sh
python manage.py check
python manage.py migrate
```

If you use Django Admin, run `collectstatic` as part of deployment. Open **Django Metrika → Traffic** as a superuser or grant `django_metrika.view_dailycount` to active staff. The dashboard defaults to the last seven UTC days. Both the seven-day and thirty-day presets include today.

## English and Russian

With `USE_I18N = True`, the dashboard, validation messages and `metrika_prune` follow Django's active language. Set `LANGUAGE_CODE = "en"` or `LANGUAGE_CODE = "ru"` for the default. For per-request selection, put `django.middleware.locale.LocaleMiddleware` after `SessionMiddleware` and before `CommonMiddleware`. The compiled Russian catalog ships in the wheel. Both languages read the same counters.

## Dashboard

Select up to 366 days. Both dates are inclusive. Filter by route, method, status or content type to update the chart and all tables together. Expand **Daily values** to read exact counts. Bookmark the filtered URL to revisit a report.

For a custom `AdminSite`, register the report on that site:

```python
from django_metrika.admin import DailyCountAdmin
from django_metrika.models import DailyCount

custom_site.register(DailyCount, DailyCountAdmin)
```

Hover over a bar for its date and daily count, or expand **Daily values** to read the figures in a table.

## What counts

Collection is off by default. The example counts every non-streaming `GET` with status `200` and type `text/html` on the two listed routes. Configure `METHODS`, `STATUSES` and `CONTENT_TYPES` for other cases, including JSON APIs. Match exact route names including namespaces. Repeated requests count separately. Traffic served entirely upstream is invisible to Django.

If eligibility depends on consent or access rules, replace `all_eligible` with the dotted path to your own synchronous function. Put the middleware providing the required attributes earlier in `MIDDLEWARE`:

```python
def should_count(request, response):
    return getattr(request, "analytics_allowed", False) is True
```

Only a literal `True` allows collection. The package stores daily totals keyed by UTC date, route name, method, status and media type. It does not record individual events, query strings or form data. Paths are off by default. IP processing is off by default.

## Pages

After running `migrate` and `collectstatic`, set `DJANGO_METRIKA["PAGE_ROUTES"] = ["catalog:detail"]` for public routes already listed in `ROUTES`. Never include private data, reset tokens or unbounded user input in tracked paths. Each distinct path and IP increases storage. In Traffic mode the dashboard links to paths ranked by views, with distinct IPs when enabled and a share of all filtered views, including older views without paths. Language prefixes stay distinct. The path limit is 512 URL-encoded characters. Daily cleanup also removes page counters.

Use `reports.page_totals(start=start, end=end)[:20]` for the top 20 rows with `path`, `total` and `unique_ips` (zero if no known IPs). Dates and filters follow `reports.totals`.

## Optional IP grouping

After upgrading, run `migrate` and `collectstatic`. To count distinct IPs as well as requests, set:

```python
DJANGO_METRIKA["COUNT_UNIQUE_IPS"] = True
```

By default the middleware reads `REMOTE_ADDR` and ignores forwarded headers. Behind a reverse proxy, set `IP_RESOLVER` to a dotted path to a synchronous function taking `request` and returning a trusted client address string or `None`. Never trust a client-supplied forwarding header. The resolver runs only after the collection policy allows counting.

The report counts one IP once across the filtered period, even across routes and days. Choose **Metric** in the filter form and click **Apply** to update the whole report. The ranked table shows opens per address with report-local numbers by default. Shared addresses and changing addresses make IP counts different from unique people. Requests without a valid IP contribute to traffic only.

The feature is off by default. It adds database writes and stores counts per daily bucket and keyed HMAC-SHA256 digest. These are linkable pseudonyms. Keep the same Django `SECRET_KEY` across workers: rotation splits counts across keys. Pruning deletes associated IP counts. Use the same database for both models.

**Traffic by IP** shows the six IPs with the most opens and groups the rest under **Other IPs**. Hover over a slice for its address or rank, count and share. Each row shows its share of all opens attributable to IPs across the filtered period. Changing pages does not change the chart.

### People and bots

With IP grouping enabled, the dashboard also estimates **People** and **Bots** by distinct IP. **Traffic** counts all eligible requests. **Unique IPs**, **People** and **Bots** count distinct addresses in the daily series, Pages and route, method, status and content type tables. Each share uses the distinct IP total for the whole selection. An IP may visit several pages, so percentages can add up to more than 100%.

The report classifies addresses once across the filtered period. Every section uses that same set, including country counts and the ranking of opens by IP. Changing the filters can change the classification. The separate five-minute monitor is available in Traffic mode only.

A missing User-Agent or a known crawler, headless browser or automation signature indicates a bot. For HTML responses, a client also looks automated if it sends none of the usual language, HTML Accept or Fetch Metadata hints. Other requests count towards People. A browser-like request takes precedence when an IP has both types of traffic. This keeps shared IPs in just one group. Spoofed headers and privacy tools can cause errors. Do not use the estimates for access control.

Only a numeric classification is added to each IP counter. The middleware does not retain headers, set cookies or call external services. After migration, IPs with only older data remain in the total without a classification. Use `ip_totals(start=start, end=end, split=True)` for the extra `human_ips` and `bot_ips` fields. The default response is unchanged.

### Show IP addresses to superusers

With IP grouping enabled, add `DJANGO_METRIKA["STORE_IP_ADDRESSES"] = True` to store normalized IPv4 and IPv6 addresses. Superusers see them in **Traffic by IP**. Other report viewers see ranks only. Groups without an address in the selected range show **Address not recorded**. Disabling storage hides addresses and stops new writes to the address field. Pruning removes them with the daily counters.

### Countries and flags

Install `python -m pip install "maxminddb>=2.6,<4"` and extract the [DB-IP Country Lite MMDB](https://db-ip.com/db/download/ip-to-country-lite) outside your public directory. Configure the local file and run `python manage.py collectstatic --noinput` to deploy the flag sprite and stylesheet.

```python
DJANGO_METRIKA.update(
    COUNT_UNIQUE_IPS=True,
    STORE_IP_ADDRESSES=True,
    DBIP_COUNTRY_PATH="/srv/geo/dbip-country-lite.mmdb",
)
```

For regions, set the same `DBIP_COUNTRY_PATH` to an extracted [DB-IP City Lite MMDB](https://db-ip.com/db/download/ip-to-city-lite) instead. **Region** appears if the filtered data contains a first-level subdivision. Missing values show a dash. Names use the report language when available, otherwise English.

Every report viewer sees the available geography beside each address or rank. The country chart counts each distinct IP once across **all** filtered pages, routes and days, regardless of opens. Unknown countries remain in the denominator. Expand **Other countries** for individual shares beyond the top six.

Lookups run locally when viewing the report, once per distinct IP, including previously stored addresses. Locations are approximate and may change when you replace the database. Refresh it periodically. No database is bundled with the library. [IP Geolocation by DB-IP](https://db-ip.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The local SVG sprite is adapted from [country-flag-icons](https://www.npmjs.com/package/country-flag-icons) 1.6.20 (MIT).

### Request activity

To investigate bursts on a single host, add the following to the traffic configuration and run `collectstatic`:

```python
DJANGO_METRIKA.update(
    COUNT_UNIQUE_IPS=True,
    STORE_IP_ADDRESSES=True,
    SECURITY_DB="/var/lib/myapp/private/request-rates.sqlite3",
)
MIDDLEWARE.insert(0, "django_metrika.middleware.RequestRateMiddleware")
```

Superusers can expand **Request activity · last 5 minutes** and refresh the snapshot. The table shows responses per IP, the last minute, peak per second, 4xx/5xx totals, span and time since the last response. Span measures the gap between the first and last response in the window, not visit duration. A single response shows a dash.

The monitor flags ≥10 responses in one clock second, ≥120 in the last 60 seconds or ≥20 client errors in five minutes. These are review signals, not bot counts or automatic blocks. With SQLite 3.35+, a burst also emits a warning without the address, at most once per minute per worker.

This optional middleware checks `POLICY` independently for responses passing through it, including unresolved URLs and errors. It skips successful dashboard views and ignores traffic filters. Place it after any middleware your policy or resolver needs. It cannot see upstream traffic or stop a DDoS.

Use a dedicated local SQLite file in a private writable directory outside web roots and backups, shared only by workers on the same host. It holds per-second IP and status-class counters. Writes and report reads delete expired rows; an idle file can retain old rows until next use. Remove the file and its WAL sidecars after stopping workers if retiring the monitor. Lock waits are limited; under load or on storage failure samples may be lost.

## Reports without admin

```python
from datetime import datetime, timedelta, timezone
from django_metrika import reports

today = datetime.now(timezone.utc).date()
rows = reports.totals(start=today, end=today + timedelta(days=1), group_by=("route",))
ips = reports.ip_totals(start=today, end=today + timedelta(days=1))
# Example: {"unique_ips": 2, "attributed": 15} for 15 requests with usable IPs.
```

`start` is inclusive and `end` exclusive. Group by `day` (default), `route`, `method`, `status`, `content_type` or a combination. Filters: `routes`, `methods`, `statuses`, `content_types`. Access to Python reports is the caller's responsibility. The admin permission grants visibility across the entire statistics database, not an individual tenant.

`ip_totals()` returns one dictionary for the whole period by default, or a list when you specify `group_by`. Distinct counts are not additive.

## Operations

Each counted request waits for its database write. Persistent connections, database timeouts and write contention affect latency. Test under your workload. Database failures can cause undercounting. See the [benchmark notes](https://github.com/AlexeyKutepov/django-metrika/blob/main/docs/performance.md).

Run `python manage.py metrika_prune --dry-run` before scheduling `python manage.py metrika_prune` daily. `RETENTION_DAYS` defaults to 90 including today. Disabling collection does not erase historical data.

Licensed under the [MIT License](https://github.com/AlexeyKutepov/django-metrika/blob/main/LICENSE).
