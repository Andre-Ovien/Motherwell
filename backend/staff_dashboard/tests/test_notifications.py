"""Staff inbox ownership and live source authorization use real synthetic rows."""

from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import OperationalError, connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import CareAssignment, User
from community.models import CommunityModerator, CommunityReport
from core.crypto import encrypt_json
from crisis.models import Concern
from messaging.models import Conversation, Message
from notifications.models import Notification, PushDelivery
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db(transaction=True)


def _user(role="care", name="Synthetic staff"):
    return User.objects.create_user(
        email=f"staff-inbox-{uuid4()}@example.test",
        role=role,
        first_name=name,
        email_verified_at=timezone.now(),
    )


def _concern(member):
    return Concern.objects.create(
        member=member,
        origin="member",
        submission_id=uuid4(),
        payload_digest="synthetic-staff-inbox",
        priority="routine",
        report_ciphertext=encrypt_json({"details": "Protected synthetic inbox source text"}),
    )


def _notice(recipient, source, *, target_type="concern", **overrides):
    return Notification.objects.create(
        recipient=recipient,
        source_key=f"synthetic-staff-inbox:{uuid4()}",
        kind="care",
        target_type=target_type,
        target_id=source.pk,
        source_version=overrides.pop("source_version", getattr(source, "version", 1)),
        expires_at=overrides.pop("expires_at", timezone.now() + timedelta(days=1)),
        **overrides,
    )


def _inbox(client, **query):
    response = client.get(reverse("staff_dashboard:notifications"), query)
    assert response.status_code == 200
    return response


@pytest.mark.parametrize("role", ["member", "care"])
def test_staff_inbox_requires_real_staff_mfa_instead_of_a_django_password_session(role):
    client = Client()
    url = reverse("staff_dashboard:notifications")
    assert client.get(url).url == reverse("staff_dashboard:login")
    client.force_login(_user(role))
    denied = client.get(url)
    assert denied.status_code == 302
    assert denied.url == reverse("staff_dashboard:login")


def test_staff_inbox_shows_only_owned_unexpired_currently_authorized_sources():
    actor, other = _user(), _user()
    member = _user("member", "Protected assigned member name")
    foreign_member = _user("member", "Protected unassigned member name")
    CareAssignment.objects.create(staff=actor, member=member)
    source = _concern(member)
    current = _notice(actor, source)
    other_recipient = _notice(other, source)
    foreign_source = _notice(actor, _concern(foreign_member))
    expired = _notice(actor, source, expires_at=timezone.now() - timedelta(minutes=1))
    stale_version = _notice(actor, source, source_version=source.version + 1)
    before = Notification.objects.count()
    client = staff_client(actor)

    response = _inbox(client)
    rows = response.context["notification_rows"]
    assert [row["id"] for row in rows] == [current.pk]
    assert rows[0]["url"] == reverse("staff_dashboard:care_concern", args=[source.pk])
    assert str(current.pk).encode() in response.content
    for hidden in (other_recipient, foreign_source, expired, stale_version):
        assert str(hidden.pk).encode() not in response.content
    assert member.first_name.encode() not in response.content
    assert foreign_member.first_name.encode() not in response.content
    assert b"Protected synthetic inbox source text" not in response.content
    assert current.source_key.encode() not in response.content
    current.refresh_from_db()
    assert current.read_at is None
    assert Notification.objects.count() == before
    assert not PushDelivery.objects.exists()

    rejected = client.post(reverse("staff_dashboard:notifications"), {})
    assert rejected.status_code == 405
    assert Notification.objects.count() == before
    current.refresh_from_db()
    assert current.read_at is None


def test_staff_inbox_hides_a_notification_when_the_care_assignment_is_revoked():
    actor, member = _user(), _user("member")
    assignment = CareAssignment.objects.create(staff=actor, member=member)
    source = _concern(member)
    notice = _notice(actor, source)
    client = staff_client(actor)
    assert [row["id"] for row in _inbox(client).context["notification_rows"]] == [notice.pk]

    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    hidden = _inbox(client)
    assert hidden.context["notification_rows"] == []
    assert str(notice.pk).encode() not in hidden.content
    assert b"No notifications yet." in hidden.content
    assert client.get(reverse("staff_dashboard:care_concern", args=[source.pk])).status_code == 404


def test_administrator_has_no_notification_source_access_without_a_member_assignment():
    administrator, member = _user("admin"), _user("member")
    notice = _notice(administrator, _concern(member))
    response = _inbox(staff_client(administrator))
    assert response.context["notification_rows"] == []
    assert str(notice.pk).encode() not in response.content


def test_staff_inbox_pages_are_bounded_and_source_checks_do_not_query_per_row():
    actor, member = _user(), _user("member")
    CareAssignment.objects.create(staff=actor, member=member)
    notices = [_notice(actor, _concern(member))]
    client = staff_client(actor)
    _inbox(client)
    with CaptureQueriesContext(connection) as small:
        first = _inbox(client)
    assert len(first.context["notification_rows"]) == 1
    notices.extend(_notice(actor, _concern(member)) for _ in range(25))

    with CaptureQueriesContext(connection) as large:
        page_one = _inbox(client)
    assert len(page_one.context["notification_rows"]) == 25
    assert len(large) == len(small)
    next_url = page_one.context["page"]["next_url"]
    assert next_url is not None
    page_two = client.get(next_url)
    assert page_two.status_code == 200
    assert len(page_two.context["notification_rows"]) == 1
    ids = [
        row["id"]
        for response in (page_one, page_two)
        for row in response.context["notification_rows"]
    ]
    assert len(ids) == len(set(ids)) == 26
    assert set(ids) == {notice.pk for notice in notices}
    assert page_two.context["page"]["next_url"] is None


def test_community_notifications_require_a_current_explicit_moderator_grant():
    actor, reporter = _user(), _user("member")
    report = CommunityReport.objects.create(
        reporter=reporter,
        submission_id=uuid4(),
        payload_digest="synthetic-staff-inbox-report",
        target_type="member",
        target_id=_user("member").pk,
        statement_ciphertext=encrypt_json({"statement": "Protected synthetic moderation text"}),
        snapshot_ciphertext=encrypt_json({"snapshot": "Protected synthetic report evidence"}),
    )
    notice = _notice(actor, report, target_type="community_report")
    client = staff_client(actor)
    assert _inbox(client).context["notification_rows"] == []
    grant = CommunityModerator.objects.create(user=actor)
    allowed = _inbox(client)
    assert [row["id"] for row in allowed.context["notification_rows"]] == [notice.pk]
    assert allowed.context["notification_rows"][0]["url"] == reverse(
        "staff_dashboard:moderation_report", args=[report.pk]
    )
    assert b"Protected synthetic" not in allowed.content

    CommunityModerator.objects.filter(pk=grant.pk).update(
        is_active=False, version=grant.version + 1
    )
    assert _inbox(client).context["notification_rows"] == []


def test_message_notification_resolves_the_authorized_parent_as_earlier_history():
    actor, member = _user(), _user("member")
    CareAssignment.objects.create(staff=actor, member=member)
    conversation = Conversation.objects.create(
        member=member, category="general", last_message_at=timezone.now()
    )
    message = Message.objects.create(
        conversation=conversation, sender=member, body="Protected synthetic earlier message"
    )
    _notice(actor, message, target_type="message")
    response = _inbox(staff_client(actor))
    row = response.context["notification_rows"][0]
    assert row["url"] == reverse("staff_dashboard:care_conversation", args=[conversation.pk])
    assert row["title"] == "Earlier care message"
    assert b"Protected synthetic earlier message" not in response.content
    assert str(message.pk).encode() not in response.content


def test_staff_inbox_database_failure_is_an_unavailable_page_not_an_empty_inbox(monkeypatch):
    client = staff_client(_user())

    def unavailable(*args, **kwargs):
        raise OperationalError("Protected synthetic database detail")

    monkeypatch.setattr("staff_dashboard.notifications.visible_notifications", unavailable)
    response = client.get(reverse("staff_dashboard:notifications"))
    assert response.status_code == 503
    assert response["Retry-After"] == "5"
    assert b"temporarily busy" in response.content
    assert b"No notifications yet." not in response.content
    assert b"Protected synthetic database detail" not in response.content


def test_invalid_staff_inbox_cursor_does_not_render_a_successful_empty_state():
    client = staff_client(_user())
    response = client.get(reverse("staff_dashboard:notifications"), {"cursor": "invalid-cursor"})
    assert response.status_code == 404
    assert b"No notifications yet." not in response.content
