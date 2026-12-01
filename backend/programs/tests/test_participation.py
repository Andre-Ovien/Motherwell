from datetime import timedelta
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from django.db import DatabaseError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from community_sessions.models import CommunitySession, SessionRegistration
from core.crypto import encrypt_json
from staff_dashboard.tests.helpers import staff_client
from video.models import VideoAdmission

pytestmark = pytest.mark.django_db


def user(role="member"):
    return User.objects.create_user(
        email=f"{uuid4()}@example.test", role=role, email_verified_at=timezone.now()
    )


def api(actor):
    client = APIClient()
    client.force_authenticate(actor)
    return client


def session(creator, *, title="Synthetic session"):
    return CommunitySession.objects.create(
        creator=creator,
        submission_id=uuid4(),
        payload_digest="synthetic",
        title=title,
        description_ciphertext=encrypt_json({"description": "Private description"}),
        starts_at=timezone.now() + timedelta(hours=1),
        ends_at=timezone.now() + timedelta(hours=2),
        display_timezone="America/New_York",
        max_members=100,
    )


def attempt(member, event, **changes):
    return VideoAdmission.objects.create(
        user=member, session=event, room_name="mw_synthetic", identity=uuid4().hex, **changes
    )


def test_own_history_excludes_peer_host_and_registration_only_records():
    member, peer, host = user(), user(), user("care")
    event = session(host)
    SessionRegistration.objects.create(member=member, session=event)
    url = reverse("programs:participation")
    assert api(member).get(url).data["results"] == []
    own = attempt(member, event)
    attempt(peer, event)
    attempt(host, event, is_host=True)
    response = api(member).get(url)
    assert response.status_code == 200
    assert [item["id"] for item in response.data["results"]] == [str(own.pk)]
    entry = response.data["results"][0]
    assert entry["connected_at"] is None and entry["admitted_at"] is None
    assert entry["provider_access_revoked_at"] is None
    for forbidden in (
        "identity",
        "participant_sid",
        "email",
        "description",
        "attended",
        "duration",
    ):
        assert forbidden not in str(response.data)
    assert api(host).get(url).status_code == 403


def test_provider_connection_and_admission_evidence_remain_distinct_after_revocation():
    member, host = user(), user("care")
    event = session(host)
    connected = timezone.now()
    row = attempt(member, event, connected_at=connected)
    entry = api(member).get(reverse("programs:participation")).data["results"][0]
    assert entry["connected_at"] is not None and entry["admitted_at"] is None
    admitted = connected + timedelta(seconds=5)
    VideoAdmission.objects.filter(pk=row.pk).update(status="admitted", admitted_at=admitted)
    revoked = admitted + timedelta(minutes=10)
    VideoAdmission.objects.filter(pk=row.pk).update(status="revoked", revoked_at=revoked)
    entry = api(member).get(reverse("programs:participation")).data["results"][0]
    assert entry["admitted_at"] is not None and entry["provider_access_revoked_at"] is not None
    for field in ("connected_at", "admitted_at", "revoked_at"):
        with pytest.raises(DatabaseError), transaction.atomic():
            VideoAdmission.objects.filter(pk=row.pk).update(**{field: None})
    with pytest.raises(DatabaseError), transaction.atomic():
        VideoAdmission.objects.filter(pk=row.pk).delete()


def test_media_admission_evidence_requires_connected_admitted_state():
    member, host = user(), user("care")
    row = attempt(member, session(host))
    with pytest.raises(DatabaseError), transaction.atomic():
        VideoAdmission.objects.filter(pk=row.pk).update(admitted_at=timezone.now())


def test_staff_requires_current_assignment_and_admin_is_not_a_clinical_bypass():
    member, care, admin = user(), user("care"), user("admin")
    row = attempt(member, session(care))
    url = reverse("programs:staff-participation", kwargs={"member_id": member.pk})
    assert api(admin).get(url).status_code == 404
    assignment = CareAssignment.objects.create(member=member, staff=care)
    assert api(care).get(url).data["results"][0]["id"] == str(row.pk)
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    assert api(care).get(url).status_code == 404
    assert api(member).get(url).status_code == 403
    User.objects.filter(pk=care.pk).update(is_active=False)
    assert api(care).get(url).status_code == 403


def test_cursor_pages_have_constant_queries_as_evidence_rows_grow():
    member, host = user(), user("care")
    event = session(host)
    attempts = [attempt(member, event)]
    client, url = api(member), reverse("programs:participation")
    with CaptureQueriesContext(connection) as one:
        response = client.get(url, {"page_size": 1})
    assert response.status_code == 200
    # Separate revoked attempts retain reconnection history.
    VideoAdmission.objects.filter(user=member).update(status="revoked", revoked_at=timezone.now())
    for _ in range(29):
        attempts.append(attempt(member, event, status="revoked", revoked_at=timezone.now()))
    with CaptureQueriesContext(connection) as many:
        response = client.get(url, {"page_size": 1000})
    assert len(response.data["results"]) == 30 and len(many) == len(one)
    page = client.get(url)
    assert len(page.data["results"]) == 25 and page.data["next"]
    next_page = client.get(url + "?" + urlsplit(page.data["next"]).query)
    assert next_page.status_code == 200 and next_page.data["next"] is None
    items = page.data["results"] + next_page.data["results"]
    assert [item["id"] for item in items] == [str(row.pk) for row in reversed(attempts)]


def test_dashboard_participation_is_assigned_and_escaped():
    from staff_dashboard.tests.test_enrollment_program import enrollment

    member, care, admin = user(), user("care"), user("admin")
    row = enrollment(member=member, assigned_to=care)
    event = session(care, title="<script>synthetic</script>")
    attempt(member, event)
    url = reverse("staff_dashboard:enrollment_participation", args=[row.pk])
    response = staff_client(care).get(url)
    assert response.status_code == 200
    assert b"&lt;script&gt;synthetic&lt;/script&gt;" in response.content
    assert b"do not certify attendance" in response.content
    assert staff_client(admin).get(url).status_code == 404
