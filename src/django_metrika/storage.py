from contextlib import nullcontext
from dataclasses import asdict

from django.db import IntegrityError, router, transaction
from django.db.models import F

from .models import DailyCount
from .rules import CounterKey


def increment(key: CounterKey):
    using = router.db_for_write(DailyCount)
    counts = DailyCount.objects.using(using)
    fields = asdict(key)
    existing = counts.filter(**fields)
    # A single UPDATE is already atomic in autocommit. Use a savepoint only
    # when we must protect an enclosing transaction from a failed statement.
    autocommit = transaction.get_autocommit(using)
    with nullcontext() if autocommit else transaction.atomic(using=using):
        if existing.update(count=F("count") + 1):
            return
        try:
            with nullcontext() if autocommit else transaction.atomic(using=using):
                counts.create(**fields)
        except IntegrityError:
            # Another writer may have created this key between UPDATE and INSERT.
            if not existing.update(count=F("count") + 1):
                raise
