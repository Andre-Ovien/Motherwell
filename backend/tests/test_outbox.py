from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import connections, transaction
from django.utils import timezone

from core.models import OutboxEvent
from core.outbox import MAX_ATTEMPTS, DeliveryNotConfigured, claim_batch, enqueue, finish


@pytest.mark.django_db
def test_outbox_is_atomic_and_deduplicated():
    with pytest.raises(RuntimeError), transaction.atomic():
        enqueue("test.created", {"token": "synthetic-token"}, dedupe_key="event-1")
        raise RuntimeError("rollback")
    assert not OutboxEvent.objects.exists()
    first = enqueue("test.created", {"token": "synthetic-token"}, dedupe_key="event-1")
    second = enqueue("test.created", {"token": "synthetic-token"}, dedupe_key="event-1")
    assert first.pk == second.pk
    assert "synthetic-token" not in first.payload_ciphertext
    with pytest.raises(ValueError, match="different event"):
        enqueue("test.created", {"token": "different"}, dedupe_key="event-1")


@pytest.mark.django_db
def test_expired_lease_cannot_acknowledge_a_new_worker_claim():
    enqueue("test.created", {})
    old = claim_batch()[0]
    OutboxEvent.objects.filter(pk=old.pk).update(locked_until=timezone.now() - timedelta(seconds=1))
    new = claim_batch()[0]
    assert old.lease_id != new.lease_id
    assert finish(old) == 0
    assert finish(new) == 1
    event = OutboxEvent.objects.get()
    assert event.delivered_at is not None
    assert not event.payload_ciphertext


@pytest.mark.django_db
def test_unconfigured_delivery_is_retained_and_observable():
    enqueue("messaging.message_created", {"message_id": "synthetic"})
    event = claim_batch()[0]
    finish(event, DeliveryNotConfigured())
    event.refresh_from_db()
    assert event.failed_at and not event.delivered_at
    assert event.last_error_code == "delivery_not_configured"
    assert event.payload_ciphertext
    assert claim_batch() == []


@pytest.mark.django_db
def test_repeated_worker_crashes_have_a_finite_delivery_budget():
    event = enqueue("test.created", {})
    for _ in range(MAX_ATTEMPTS):
        assert len(claim_batch()) == 1
        OutboxEvent.objects.filter(pk=event.pk).update(
            locked_until=timezone.now() - timedelta(seconds=1)
        )
    assert claim_batch() == []
    event.refresh_from_db()
    assert event.attempts == MAX_ATTEMPTS
    assert event.failed_at is not None
    assert event.last_error_code == "attempts_exhausted"


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_workers_claim_disjoint_bounded_batches():
    for number in range(8):
        enqueue("test.created", {"number": number})
    barrier = Barrier(2)

    def worker():
        try:
            barrier.wait(timeout=5)
            return [row.pk for row in claim_batch(limit=4)]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        batches = list(executor.map(lambda _: worker(), range(2)))
    assert len(batches[0]) == len(batches[1]) == 4
    assert set(batches[0]).isdisjoint(batches[1])
