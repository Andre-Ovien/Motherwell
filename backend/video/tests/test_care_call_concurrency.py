from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from uuid import uuid4

import pytest
from django.db import connection, connections
from django.db.models import Q
from django.utils import timezone

from accounts.models import CareAssignment
from accounts.tests.test_authentication import member
from care_continuity import outreach
from care_continuity.models import Offer
from notifications.models import Notification
from programs.models import ProgramActivity
from video import care_calls
from video.exceptions import VideoConflict
from video.models import CareCall

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.concurrency]


def test_same_creator_request_key_conflicts_across_concurrent_assignments(monkeypatch):
    staff = member("creator@example.test", role="care")
    assignments = [
        CareAssignment.objects.create(staff=staff, member=member(f"patient{index}@example.test"))
        for index in range(2)
    ]
    key = uuid4()
    starts_at = timezone.now() + timedelta(days=1)
    payload = {"action": "create", "mode": "video", "starts_at": starts_at.isoformat()}
    row_written = Event()
    second_write = Event()
    original = care_calls.create_notification

    def pause_before_commit(**kwargs):
        row_written.set()
        assert second_write.wait(10)
        return original(**kwargs)

    monkeypatch.setattr(care_calls, "create_notification", pause_before_commit)

    def observe_second_write(execute, sql, params, many, context):
        if 'INSERT INTO "video_carecall"' in sql or "FOR NO KEY UPDATE" in sql:
            second_write.set()
        return execute(sql, params, many, context)

    def create(index):
        try:
            if index == 0:
                return care_calls.calls_action(staff, uuid4(), assignments[0], payload, key)
            assert row_written.wait(10)
            with connection.execute_wrapper(observe_second_write), pytest.raises(VideoConflict):
                care_calls.calls_action(staff, uuid4(), assignments[1], payload, key)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(create, 0)
        second = pool.submit(create, 1)
        assert first.result(timeout=15)["mode"] == "video"
        second.result(timeout=15)

    assert (
        CareCall.objects.count()
        == ProgramActivity.objects.count()
        == Notification.objects.count()
        == 1
    )


def test_expired_offer_status_poll_and_new_invitation_share_lock_order(monkeypatch):
    staff = member("caller@example.test", role="care")
    recipient = member("recipient@example.test")
    CareAssignment.objects.create(staff=staff, member=recipient)
    expired = outreach.invite(staff, recipient.pk, "audio", uuid4())
    Offer.objects.filter(pk=expired.pk).update(ring_until=timezone.now() - timedelta(seconds=1))
    offer_updated = Event()
    invitation_started = Event()
    original = outreach._expire

    def coordinated_expiration(now, pair):
        # Separate the status poll from the invite by its requested scope.
        if pair == Q(pk=expired.pk) or pair == Q(member=recipient) | Q(provider=recipient):
            original(now, pair)
            offer_updated.set()
            assert invitation_started.wait(10)
        else:
            invitation_started.set()
            original(now, pair)

    def observe_invitation_lock(execute, sql, params, many, context):
        if "FOR NO KEY UPDATE" in sql:
            invitation_started.set()
        return execute(sql, params, many, context)

    def poll():
        try:
            return outreach.act(recipient, expired.pk, "read")
        finally:
            connections.close_all()

    def invite():
        try:
            assert offer_updated.wait(10)
            with connection.execute_wrapper(observe_invitation_lock):
                return outreach.invite(staff, recipient.pk, "video", uuid4())
        finally:
            connections.close_all()

    monkeypatch.setattr(outreach, "_expire", coordinated_expiration)
    with ThreadPoolExecutor(max_workers=2) as pool:
        prior = pool.submit(poll)
        next_offer = pool.submit(invite)
        assert prior.result(timeout=15).status == "missed"
        assert next_offer.result(timeout=15).status == "ringing"

    assert Offer.objects.filter(ended__isnull=True).count() == 1
