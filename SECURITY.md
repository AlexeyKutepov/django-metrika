# Security policy

The latest release is supported. Include the package, Python, Django and database versions in reports. Provide a minimal example using synthetic data, expected behavior and observed impact.

Use [GitHub private reporting](https://github.com/AlexeyKutepov/django-metrika/security/advisories/new) if available. If unavailable, open an issue asking for a private contact channel without including sensitive details. Do not send live credentials, cookies, database dumps or visitor data.

## Access and data boundaries

- The admin page requires an active staff account, permission from the configured `AdminSite`, and `django_metrika.view_dailycount`. It is read-only and not publicly cacheable.
- The permission covers **all** aggregates in the selected database. This package has no tenant column. Separate databases via Django routers when independent visibility is required.
- `reports.totals()` is an internal Python API. Enforce authorization before exposing its output in another view, task or export.
- Keep route names static and non-sensitive. Only configured dimensions are stored. No access logs are imported. The host application's logging, backups, consent rules and pruning schedule are managed separately.
- A custom `POLICY` is trusted application code and receives live Django objects. Do not import a policy from request input. Only the boolean `True` authorizes counting.
- Optional IP grouping stores linkable pseudonymous address digests. Protect the database, backups and Django secret. Only use an `IP_RESOLVER` that verifies the proxy boundary. Forwarding headers received directly from clients are untrusted.
- The optional request monitor writes literal addresses and second-level counters, including errors outside configured traffic routes. Keep `SECURITY_DB` and its sidecars in a dedicated non-public directory writable only by trusted workers. Expiry runs on access. The monitor is best-effort and does not provide rate limiting.
- `STORE_IP_ADDRESSES` additionally stores full IP addresses. Only superusers can see them on the dashboard with this option enabled. Restrict database and backup access separately. Disabling the option does not erase existing rows.
