from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import OperationalError
from django.urls import reverse
from django.utils import timezone

from accounts.models import CareAssignment, User
from core.crypto import encrypt_json
from staff_dashboard.tests.helpers import staff_client
from wellness.daily_mood_models import DailyMood

pytestmark = pytest.mark.django_db(transaction=True)


def user(role="member"):
    return User.objects.create_user(
        email=f"dashboard-personal-mood-{uuid4()}@example.test",
        role=role,
        first_name="Synthetic",
        email_verified_at=timezone.now(),
    )


def saved(member, mood="calm", *, day=None):
    return DailyMood.objects.create(
        member=member,
        day=day or timezone.now().date(),
        offset_minutes=0,
        mood_ciphertext=encrypt_json({"mood": mood}),
    )


def selected(client, member):
    return client.get(reverse("staff_dashboard:home"), {"member": str(member.pk)})


def test_assigned_staff_messaging_header_shows_only_selected_members_today_mood():
    care, member, other = user("care"), user(), user()
    CareAssignment.objects.create(staff=care, member=member)
    CareAssignment.objects.create(staff=care, member=other)
    saved(member)
    saved(other, "overwhelmed")
    response = selected(staff_client(care), member)
    assert response.status_code == 200
    assert response.context["selected_daily_mood"] == {
        "state": "available",
        "label": "Calm",
        "day": timezone.now().date().isoformat(),
    }
    assert "Today’s mood: Calm · Self-reported" in response.content.decode()
    assert b"Overwhelmed" not in response.content
    assert b"data-render-binding=" in response.content
    assert b'id="chat-presence"' in response.content
    assert (
        reverse("staff_dashboard:messages_member_photo", args=[member.pk])
        in response.content.decode()
    )
    assert b"Private conversation" not in response.content
    assert b'id="e2ee-refresh"' not in response.content


@pytest.mark.parametrize("role", ["care", "admin"])
def test_unassigned_role_cannot_select_member_or_expose_personal_mood(role):
    staff, member = user(role), user()
    saved(member)
    response = selected(staff_client(staff), member)
    assert response.status_code == 404
    assert "Today’s mood: Calm" not in response.content.decode()


def test_revoked_assignment_hides_previously_visible_selected_mood_on_next_request():
    care, member = user("care"), user()
    assignment = CareAssignment.objects.create(staff=care, member=member)
    saved(member)
    client = staff_client(care)
    assert "Today’s mood: Calm" in selected(client, member).content.decode()
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    denied = selected(client, member)
    assert denied.status_code == 404
    assert "Today’s mood: Calm" not in denied.content.decode()


@pytest.mark.parametrize("yesterday", [False, True])
def test_no_current_personal_mood_has_honest_empty_context(yesterday):
    care, member = user("care"), user()
    CareAssignment.objects.create(staff=care, member=member)
    if yesterday:
        saved(member, day=timezone.now().date() - timedelta(days=1))
    response = selected(staff_client(care), member)
    assert response.status_code == 200
    assert response.context["selected_daily_mood"] == {"state": "empty"}
    assert b"No mood shared today." not in response.content
    assert b"data-personal-mood-context hidden" in response.content
    assert "Today’s mood: Calm" not in response.content.decode()


def test_mood_read_failure_is_unavailable_without_breaking_chat_or_showing_empty(monkeypatch):
    care, member = user("care"), user()
    CareAssignment.objects.create(staff=care, member=member)
    client = staff_client(care)

    def unavailable(**kwargs):
        raise OperationalError("Protected synthetic mood/database detail")

    monkeypatch.setattr("staff_dashboard.personal_mood_context.staff_today", unavailable)
    response = selected(client, member)
    assert response.status_code == 200
    assert response.context["selected_daily_mood"] == {"state": "unavailable"}
    html = response.content.decode()
    assert "Today’s mood is unavailable." not in html
    assert "data-personal-mood-context hidden" in html
    assert "No mood shared today." not in html
    assert "Protected synthetic" not in html
    assert 'id="care-messaging"' in html and 'id="e2ee-send" disabled' in html


def test_open_chat_can_refresh_mood_only_while_assigned_and_bound():
    care, member = user("care"), user()
    assignment = CareAssignment.objects.create(staff=care, member=member)
    client = staff_client(care)
    page = selected(client, member)
    headers = {"HTTP_X_MOTHERWELL_BROWSER_BINDING": page.context["staff_messaging_browser_binding"]}
    url = reverse("staff_dashboard:messages_member_mood", args=[member.pk])
    assert client.get(url).status_code == 401
    assert client.get(url, **headers).json() == {"state": "empty"}
    saved(member)
    response = client.get(url, **headers)
    assert response.json()["label"] == "Calm"
    assert "no-store" in response["Cache-Control"]
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    assert client.get(url, **headers).status_code == 403
