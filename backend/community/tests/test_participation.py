from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import DatabaseError, connections, transaction
from django.urls import reverse

from accounts.models import User
from community import services
from community.models import CommunityEvent, CommunityParticipation, CommunityPost
from core.crypto import decrypt_json
from core.models import AuditEvent
from enrollment.models import Enrollment

from .test_community import api, make_user, member, post, write

pytestmark = pytest.mark.django_db(transaction=True)
PATH = "/api/v1/community/participation/"


def test_legacy_participation_stays_available_without_seeding_memberships(guidelines):
    actor = member(guidelines)
    response = api(actor).get(PATH)
    assert response.status_code == 200
    assert response.data == {
        "is_joined": True,
        "version": 0,
        "updated_at": None,
        "video_enforcement_pending": False,
    }
    assert not CommunityParticipation.objects.exists()
    assert api(actor).get("/api/v1/community/posts/").status_code == 200


def test_leave_and_rejoin_are_real_owner_state_without_withdrawing_other_services(guidelines):
    actor, other = member(guidelines), member(guidelines)
    original = post(actor)
    response = write(api(actor), PATH, {"expected_version": 0, "is_joined": False})
    assert response.status_code == 200 and response.data["version"] == 1
    assert response.data["is_joined"] is False
    assert api(actor).get("/api/v1/community/posts/").status_code == 403
    assert api(actor).get("/api/v1/community/sessions/").status_code == 403
    assert (
        write(
            api(actor),
            "/api/v1/community/posts/",
            {"submission_id": str(uuid4()), "body": "Denied"},
        ).status_code
        == 403
    )
    assert CommunityPost.objects.filter(pk=original.pk).exists()
    assert api(other).get(f"/api/v1/community/posts/{original.pk}/").status_code == 200
    assert api(actor).get("/api/v1/messaging/conversations/").status_code == 200
    assert api(actor).get("/api/v1/wellness/check-ins/").status_code == 200
    assert api(actor).get("/api/v1/enrollment/me/").status_code == 200
    assert User.objects.get(pk=actor.pk).is_active
    assert Enrollment.objects.get(member=actor).status == "approved"
    assert api(other).get(PATH).data["is_joined"] is True
    joined = write(api(actor), PATH, {"expected_version": 1, "is_joined": True})
    assert joined.status_code == 200 and joined.data["version"] == 2
    assert api(actor).get("/api/v1/community/posts/").status_code == 200
    assert CommunityPost.objects.count() == 1


def test_leave_feedback_is_encrypted_once_for_each_membership_transition(guidelines):
    actor = member(guidelines)
    client = api(actor)
    details = "A synthetic, free-form leave reason."
    payload = {
        "expected_version": 0,
        "is_joined": False,
        "reason_code": "other",
        "reason_details": f"  {details}\n ",
    }
    key = str(uuid4())
    first = write(client, PATH, payload, key)
    assert first.status_code == 200, first.data
    assert write(client, PATH, payload, key).data == first.data
    assert write(client, PATH, {**payload, "reason_details": "Different"}, key).status_code == 409
    assert write(client, PATH, {**payload, "expected_version": 1}).status_code == 200
    events = CommunityEvent.objects.filter(actor=actor, action="community_left")
    assert events.count() == 1
    event = events.get()
    assert details not in event.note_ciphertext
    assert decrypt_json(event.note_ciphertext) == {
        "note": f"Other\n{details}",
        "reason_code": "other",
        "reason_details": details,
    }
    assert set(first.data) == {"is_joined", "version", "updated_at", "video_enforcement_pending"}
    assert client.get(PATH).data == first.data
    assert AuditEvent.objects.get(actor=actor, action="community.community_left").metadata == {
        "version": 1
    }

    assert write(client, PATH, {"expected_version": 1, "is_joined": True}).status_code == 200
    second = write(
        client, PATH, {"expected_version": 2, "is_joined": False, "reason_code": "break"}
    )
    assert second.status_code == 200
    assert decrypt_json(events.get(version=3).note_ciphertext) == {
        "note": "I’m taking a break",
        "reason_code": "break",
    }
    join_event = CommunityEvent.objects.get(actor=actor, action="community_joined")
    assert join_event.note_ciphertext == ""


@pytest.mark.parametrize(
    "fields",
    [
        {"reason_code": "unlisted"},
        {"reason_code": "other"},
        {"reason_code": "other", "reason_details": " \n "},
        {"reason_code": "other", "reason_details": 123},
        {"reason_code": "other", "reason_details": "a" * 501},
        {"reason_code": "support", "reason_details": "Private details"},
        {"reason_details": "Missing reason"},
        {"is_joined": True, "reason_code": "privacy"},
        {"is_joined": True, "reason_code": "other", "reason_details": "No feedback on rejoin"},
    ],
)
def test_leave_feedback_is_validated_before_changing_membership(guidelines, fields):
    actor = member(guidelines)
    payload = {"expected_version": 0, "is_joined": False, **fields}
    assert write(api(actor), PATH, payload).status_code == 400
    assert not CommunityParticipation.objects.filter(user=actor).exists()
    assert not CommunityEvent.objects.filter(actor=actor, action="community_left").exists()


def test_opted_out_member_can_rejoin_without_accepting_replacement_guidelines(
    guidelines, moderator
):
    actor = member(guidelines)
    services.change_participation(actor=actor, expected_version=0, is_joined=False)
    services.publish_guidelines(
        actor=moderator,
        version=2,
        title="Synthetic revision",
        content="Synthetic replacement policy",
    )
    assert api(actor).get("/api/v1/community/guidelines/").status_code == 200
    assert write(api(actor), PATH, {"expected_version": 1, "is_joined": True}).status_code == 200


def test_participation_retries_are_version_fenced_and_cannot_target_another_account(guidelines):
    actor, other = member(guidelines), member(guidelines)
    body, key = {"expected_version": 0, "is_joined": False}, str(uuid4())
    first = write(api(actor), PATH, body, key)
    assert first.status_code == 200
    assert write(api(actor), PATH, body, key).json() == first.json()
    assert write(api(actor), PATH, {"expected_version": 1, "is_joined": True}).status_code == 200
    assert write(api(actor), PATH, body, key).status_code == 409
    assert (
        write(
            api(actor), PATH, {"expected_version": 0, "is_joined": False, "user_id": str(other.pk)}
        ).status_code
        == 400
    )
    assert api(other).get(PATH).data["version"] == 0


def test_ineligible_and_nonmember_accounts_cannot_use_participation_controls(guidelines, moderator):
    assert api(make_user(approved=False)).get(PATH).status_code == 200
    for actor in [None, moderator]:
        expected = 401 if actor is None else 403
        assert api(actor).get(PATH).status_code == expected
        assert (
            write(api(actor), PATH, {"expected_version": 0, "is_joined": True}).status_code
            == expected
        )
    actor = make_user()
    assert write(api(actor), PATH, {"expected_version": 0, "is_joined": True}).status_code == 200
    actor.email_verified_at = None
    actor.save(update_fields=["email_verified_at"])
    assert write(api(actor), PATH, {"expected_version": 1, "is_joined": False}).status_code == 403


def test_participation_owner_and_opt_out_history_cannot_be_rewritten_or_deleted(guidelines):
    actor, other = member(guidelines), member(guidelines)
    services.change_participation(actor=actor, expected_version=0, is_joined=False)
    row = CommunityParticipation.objects.get(user=actor)
    with pytest.raises(DatabaseError), transaction.atomic():
        CommunityParticipation.objects.filter(pk=row.pk).delete()
    with pytest.raises(DatabaseError), transaction.atomic():
        CommunityParticipation.objects.filter(pk=row.pk).update(user=other, version=2)
    with pytest.raises(DatabaseError), transaction.atomic():
        CommunityParticipation.objects.filter(pk=row.pk).update(is_active=True)


def test_concurrent_join_and_leave_same_version_do_not_overwrite_each_other(guidelines):
    actor = member(guidelines)
    gate = Barrier(2)

    def change(joined):
        connections.close_all()
        try:
            gate.wait(timeout=10)
            return write(
                api(User.objects.get(pk=actor.pk)),
                PATH,
                {"expected_version": 0, "is_joined": joined},
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(change, [True, False]))
    assert sorted(results) == [200, 409]
    assert CommunityParticipation.objects.get(user=actor).version == 1


def test_members_cannot_create_spaces_or_grant_themselves_host_access(guidelines):
    actor = member(guidelines)
    assert write(api(actor), reverse("community_sessions:staff-list"), {}).status_code == 403
