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
    # Protect a caller's outer transaction if collecting metrics fails.
    with transaction.atomic(using=using):
        if existing.update(count=F("count") + 1):
            return
        try:
            with transaction.atomic(using=using):
                counts.create(**fields)
        except IntegrityError:
            # Another writer may have created this key between UPDATE and INSERT.
            if not existing.update(count=F("count") + 1):
                raise
