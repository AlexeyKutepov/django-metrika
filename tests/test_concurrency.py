import os
import subprocess
import sys
from unittest import skipUnless

from django.db import connection
from django.test import TransactionTestCase

from django_metrika.models import DailyCount, DailyIPCount

WRITER = """
import django
django.setup()
from datetime import date
from django_metrika.rules import CounterKey
from django_metrika.storage import increment, increment_ip

key = CounterKey(date(2026, 1, 1), 'home', 'GET', 200, 'text/html')
for _ in range(500):
    increment(key)
    increment_ip(key, b'x' * 32)
"""


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row-level locking")
class ConcurrentWrites(TransactionTestCase):
    def test_no_lost_updates(self):
        env = dict(os.environ, PGDATABASE=connection.settings_dict["NAME"])
        workers = [subprocess.Popen([sys.executable, "-c", WRITER], env=env) for _ in range(2)]
        try:
            self.assertEqual([worker.wait(timeout=60) for worker in workers], [0, 0])
        finally:
            for worker in workers:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()
        self.assertEqual(DailyCount.objects.get().count, 1000)
        self.assertEqual(DailyIPCount.objects.get().count, 1000)
