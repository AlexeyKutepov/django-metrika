"""Compare the same WSGI endpoint with collection off, filtered and counted."""

import argparse
import os
import platform
import tempfile
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from math import ceil
from pathlib import Path
from threading import Barrier
from time import perf_counter
from uuid import uuid4

import django
from django.conf import settings
from django.core.handlers.wsgi import WSGIHandler
from django.db import connection, connections
from django.db.models import Sum
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.urls import path


def page(request):
    return HttpResponse("OK")


urlpatterns = [path("", page, name="page")]


def configure(directory, postgres):
    database = {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "TEST": {"NAME": str(Path(directory) / "bench.sqlite3")},
    }
    if postgres:
        database = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("PGDATABASE", "postgres"),
            "TEST": {"NAME": "test_metrika_" + uuid4().hex},
        }
    settings.configure(
        SECRET_KEY=uuid4().hex,
        ROOT_URLCONF=__name__,
        ALLOWED_HOSTS=["testserver"],
        INSTALLED_APPS=["django_metrika"],
        MIDDLEWARE=["django_metrika.middleware.TrafficMiddleware"],
        DATABASES={"default": {**database, "CONN_MAX_AGE": None}},
    )
    django.setup()


def worker(handler, barrier, n):
    environ = RequestFactory().get("/").environ

    def request():
        response = handler({**environ, "wsgi.input": BytesIO()}, lambda status, headers: None)
        try:
            if response.status_code != 200 or response.content != b"OK":
                raise RuntimeError("Unexpected response")
        finally:
            response.close()

    try:
        for _ in range(10):
            request()
        barrier.wait(timeout=60)
        started = perf_counter()
        times = []
        for _ in range(n):
            before = perf_counter()
            request()
            times.append((perf_counter() - before) * 1000)
        return started, perf_counter(), times
    finally:
        connections.close_all()


def measure(mode, workers, n):
    from django_metrika.models import DailyCount

    config = {
        "ENABLED": mode != "off",
        "ROUTES": ["unused" if mode == "filtered" else "page"],
        "POLICY": "all_eligible",
    }
    DailyCount.objects.all().delete()
    barrier = Barrier(workers)
    with override_settings(DJANGO_METRIKA=config), ThreadPoolExecutor(workers) as pool:
        handler = WSGIHandler()
        futures = [pool.submit(worker, handler, barrier, n) for _ in range(workers)]
        results = [f.result() for f in futures]
    duration = max(end for _, end, _ in results) - min(start for start, _, _ in results)
    samples = sorted(ms for _, _, times in results for ms in times)
    recorded = DailyCount.objects.aggregate(n=Sum("count"))["n"] or 0
    expected = (n + 10) * workers if mode == "counted" else 0
    p50, p95, p99 = [samples[ceil(p * len(samples)) - 1] for p in (0.50, 0.95, 0.99)]
    print(
        f"{mode:10} {workers:3} {len(samples) / duration:9.1f} "
        f"{p50:8.3f} {p95:8.3f} {p99:8.3f} {recorded}/{expected}",
        flush=True,
    )
    return recorded == expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postgres", action="store_true", help="Use libpq PG* settings.")
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 4])
    parser.add_argument("--requests", type=int, default=500, help="Timed requests per worker.")
    args = parser.parse_args()
    if args.requests < 1 or not all(1 <= n <= 64 for n in args.workers):
        parser.error("Use positive request counts and 1–64 workers.")
    with tempfile.TemporaryDirectory() as directory:
        configure(directory, args.postgres)
        original = connection.settings_dict["NAME"]
        connection.creation.create_test_db(verbosity=0, autoclobber=False)
        try:
            print(
                platform.python_version(),
                django.get_version(),
                connection.vendor,
                connection.get_database_version(),
            )
            print(
                "mode       thr       rps   p50_ms   p95_ms   p99_ms counted/expected (incl warmup)"
            )
            ok = True
            for workers in args.workers:
                for mode in ("off", "filtered", "counted"):
                    ok &= measure(mode, workers, args.requests)
            if not ok:
                raise SystemExit("Counter mismatch")
        finally:
            connection.creation.destroy_test_db(original, verbosity=0)


if __name__ == "__main__":
    main()
