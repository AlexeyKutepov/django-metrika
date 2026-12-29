"""Short-lived request pressure counters shared by workers on one host."""

import logging
import os
import sqlite3
import threading
import time
from contextlib import closing
from weakref import finalize

from django.utils.translation import gettext as _

logger = logging.getLogger(__name__)
WINDOW = 300
PAGE_SIZE = 20
PEAK_LIMIT = 10
MINUTE_LIMIT = 120
CLIENT_ERROR_LIMIT = 20


def current_second():
    return int(time.time())


def _connect(path):
    # Dedicated disposable file, separate from the site's database and its backups.
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists():
        path.touch(mode=0o600, exist_ok=True)
    db = sqlite3.connect(path, timeout=0.01, isolation_level=None, check_same_thread=False)
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
        db.execute("PRAGMA max_page_count=8192")
        db.execute("""
            CREATE TABLE IF NOT EXISTS request_rates (
                second INTEGER NOT NULL, ip TEXT NOT NULL, hits INTEGER NOT NULL,
                client_errors INTEGER NOT NULL, server_errors INTEGER NOT NULL,
                PRIMARY KEY (second, ip)
            ) WITHOUT ROWID
        """)
    except sqlite3.Error:
        db.close()
        raise
    return db


def _expire(db, now):
    db.execute("DELETE FROM request_rates WHERE second <= ?", (now - WINDOW,))


class RequestMonitor:
    """Serialize writes on one connection per worker, even with short-lived ASGI threads."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.db = None
        self.pid = None
        self.cleaned = None
        self.warn_after = 0
        self.alert_after = 0

    def record(self, address, status):
        if not self.lock.acquire(timeout=0.01):
            raise TimeoutError
        try:
            self._write(address, status)
        finally:
            self.lock.release()

    def _write(self, address, status):
        if self.db is None or self.pid != os.getpid():
            self.close()
            self.db = _connect(self.path)
            self._close = finalize(self, self.db.close)
            self.pid = os.getpid()
        now = current_second()
        if self.cleaned != now:
            _expire(self.db, now)
            self.cleaned = now
        statement = """
            INSERT INTO request_rates VALUES (?, ?, 1, ?, ?)
            ON CONFLICT(second, ip) DO UPDATE SET
                hits = hits + 1,
                client_errors = client_errors + excluded.client_errors,
                server_errors = server_errors + excluded.server_errors
            """
        values = (now, str(address), 400 <= status < 500, 500 <= status < 600)
        if sqlite3.sqlite_version_info < (3, 35) or now < self.alert_after:
            self.db.execute(statement, values)
            return
        (hits,) = self.db.execute(statement + " RETURNING hits", values).fetchone()
        if hits >= PEAK_LIMIT:
            self.alert_after = now + 60
            logger.warning(
                _(
                    "Request burst: at least %d responses per second from one IP. Check Django Admin."
                ),
                PEAK_LIMIT,
            )

    def close(self):
        if self.db is not None:
            self._close()
            self.db = None
        self.cleaned = None

    def failed(self, exc):
        now = time.monotonic()
        if now >= self.warn_after:
            logger.warning(_("Skipped request rate sample (%s)"), type(exc).__name__)
            self.warn_after = now + 60


def snapshot(path, page):
    """Calculate all totals and the selected page from the same five-minute window."""
    try:
        page = max(1, int(page))
    except (ValueError, TypeError):
        page = 1
    now = current_second()
    offset = (page - 1) * PAGE_SIZE
    try:
        with closing(_connect(path)) as db:
            _expire(db, now)
            db.row_factory = sqlite3.Row
            # Stream aggregates in priority order, retaining only the requested page.
            rows = db.execute(
                """
                WITH rates AS (
                    SELECT ip, sum(hits) AS hits, max(hits) AS peak,
                           sum(CASE WHEN second > :minute THEN hits ELSE 0 END) AS recent,
                           sum(client_errors) AS errors4, sum(server_errors) AS errors5,
                           max(second) - min(second) AS span, :now - max(second) AS age
                    FROM request_rates WHERE second > :start AND second <= :now
                    GROUP BY ip
                )
                SELECT *, (peak >= :peak OR errors4 >= :errors OR recent >= :rate) AS flagged
                FROM rates ORDER BY flagged DESC, peak DESC, hits DESC, ip
                """,
                {
                    "start": now - WINDOW,
                    "now": now,
                    "minute": now - 60,
                    "peak": PEAK_LIMIT,
                    "rate": MINUTE_LIMIT,
                    "errors": CLIENT_ERROR_LIMIT,
                },
            )
            selected = []
            total = flagged = hits = 0
            for total, row in enumerate(rows, 1):
                hits += row["hits"]
                flagged += row["flagged"]
                if offset < total <= offset + PAGE_SIZE:
                    selected.append(dict(row))
    except (OSError, sqlite3.Error):
        return {"unavailable": True}
    return {
        "rows": selected,
        "total": total,
        "flagged": flagged,
        "hits": hits,
        "peak_limit": PEAK_LIMIT,
        "minute_limit": MINUTE_LIMIT,
        "error_limit": CLIENT_ERROR_LIMIT,
        "previous": min(page - 1, max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE))
        if page > 1
        else None,
        "next": page + 1 if total > page * PAGE_SIZE else None,
    }
