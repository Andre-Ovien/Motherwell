from datetime import timedelta
from uuid import uuid4

import pytest
from django.db.models import F
from django.utils import timezone

from accounts.models import MFADevice, User
from community.models import CommunityBlock, CommunityModerator, CommunityRestriction
from community.services import publish_guidelines
from community_sessions.models import CommunitySession, SessionHost, SessionRegistration
from core.crypto import encrypt_json, fingerprint_json
from enrollment.models import Enrollment, EnrollmentQuestionnaire
from video.models import VideoAdmission, VideoOperation, VideoRoom
from video.operations import repair_pending_revocations

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def context():
    def actor(role):
        return User.objects.create_user(
            email=f"{uuid4()}@example.test",
            password="Synthetic-video-password-384!",
            role=role,
            email_verified_at=timezone.now(),
        )

    host, member, peer = actor(User.Role.CARE), actor(User.Role.MEMBER), actor(User.Role.MEMBER)
    moderator = CommunityModerator.objects.create(user=host)
    now = timezone.now()
    questionnaire = EnrollmentQuestionnaire.objects.create(
        version=1,
        title="Synthetic fixture",
        questions=[{"key": "test", "label": "Synthetic", "type": "boolean"}],
    )
    enrollment = Enrollment.objects.create(
        member=member,
        questionnaire=questionnaire,
        status="approved",
        submitted_at=now,
        approved_at=now,
    )
    session = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest=fingerprint_json({}),
        title="Synthetic session",
        description_ciphertext=encrypt_json({"description": "Synthetic"}),
        starts_at=now - timedelta(minutes=1),
        ends_at=now + timedelta(hours=1),
        display_timezone="America/New_York",
        max_members=2,
        status="live",
    )
    SessionHost.objects.create(session=session, user=host, role="host")
    registration = SessionRegistration.objects.create(session=session, member=member)
    room = VideoRoom.objects.create(
        session=session, room_name=f"mw_{uuid4().hex}", provider_sid="RM_synthetic", status="ready"
    )

    def admission(user, is_host=False):
        return VideoAdmission.objects.create(
            session=session,
            user=user,
            is_host=is_host,
            room_name=room.room_name,
            identity=f"ad_{uuid4().hex}",
        )

    return {
        "host": host,
        "member": member,
        "peer": peer,
        "moderator": moderator,
        "enrollment": enrollment,
        "registration": registration,
        "session": session,
        "room": room,
        "admission": admission,
    }


@pytest.mark.parametrize(
    "change", ["account", "password", "enrollment", "suspension", "registration"]
)
def test_upstream_eligibility_change_queues_revocation_even_for_bulk_orm(context, change):
    admission = context["admission"](context["member"])
    if change == "account":
        User.objects.filter(pk=context["member"].pk).update(is_active=False)
    elif change == "password":
        User.objects.filter(pk=context["member"].pk).update(
            password="!synthetic-inaccessible-password"
        )
    elif change == "enrollment":
        Enrollment.objects.filter(pk=context["enrollment"].pk).update(
            status="suspended", version=F("version") + 1
        )
    elif change == "registration":
        SessionRegistration.objects.filter(pk=context["registration"].pk).update(
            status="removed", version=F("version") + 1
        )
    else:
        CommunityRestriction.objects.create(user=context["member"], is_suspended=True)
    admission.refresh_from_db()
    assert admission.status == "revoke_pending"
    assert admission.version == 2
    assert admission.revoked_at is None  # Local invalidation is not a provider ACK.
    repair_pending_revocations()
    repair_pending_revocations()
    assert VideoOperation.objects.filter(admission=admission, action="revoke").count() == 1


@pytest.mark.parametrize("change", ["moderator", "mfa", "host"])
def test_facilitator_credential_or_authority_change_revokes_host_video(context, change):
    admission = context["admission"](context["host"], is_host=True)
    if change == "moderator":
        CommunityModerator.objects.filter(pk=context["moderator"].pk).update(
            is_active=False, version=F("version") + 1
        )
    elif change == "mfa":
        MFADevice.objects.create(
            user=context["host"], secret_ciphertext=encrypt_json({"secret": "SYNTHETIC"})
        )
    else:
        SessionHost.objects.filter(session=context["session"], user=context["host"]).delete()
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and admission.revoked_at is None


def test_block_revokes_requester_in_shared_room_and_does_not_eject_target(context):
    blocker = context["admission"](context["member"])
    target = context["admission"](context["peer"])
    block = CommunityBlock.objects.create(blocker=context["member"], blocked=context["peer"])
    blocker.refresh_from_db()
    target.refresh_from_db()
    assert blocker.status == "revoke_pending" and target.status == "waiting"
    CommunityBlock.objects.filter(pk=block.pk).update(is_active=True, version=F("version") + 1)
    blocker.refresh_from_db()
    assert blocker.version == 2  # Repeated upstream signals do not duplicate work.


def test_raw_session_cancellation_closes_room_and_materializes_missing_cleanup(context):
    admission = context["admission"](context["member"])
    CommunitySession.objects.filter(pk=context["session"].pk).update(
        status="cancelled", version=F("version") + 1
    )
    admission.refresh_from_db()
    context["room"].refresh_from_db()
    assert admission.status == "revoke_pending" and context["room"].status == "closing"
    repair_pending_revocations()
    assert VideoOperation.objects.filter(room=context["room"], action="revoke").count() == 1
    assert VideoOperation.objects.filter(room=context["room"], action="delete").count() == 1


def test_guideline_publication_keeps_member_and_host_access(context):
    member_access = context["admission"](context["member"])
    host_access = context["admission"](context["host"], is_host=True)
    publish_guidelines(
        actor=context["host"],
        version=1,
        title="Synthetic rules",
        content="Synthetic test policy only.",
    )
    member_access.refresh_from_db()
    host_access.refresh_from_db()
    assert member_access.status == "waiting"
    assert host_access.status == "waiting"
