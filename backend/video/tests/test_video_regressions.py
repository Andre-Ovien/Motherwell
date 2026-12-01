import json
from datetime import timedelta
from io import StringIO
from uuid import uuid4

import jwt
import pytest
from django.core.management import call_command
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from community import policy
from community.models import CommunityBlock, CommunityProfile
from community_sessions.models import CommunitySession
from core.crypto import encrypt_json, fingerprint_json
from video import operations, provider, services
from video.models import VideoAdmission, VideoOperation, VideoRoom

from .test_video import (
    client,
    connect,
    member_admission,
    ready_room,
    send_webhook,
    user,
    webhook_body,
    write,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_revocation_repair_does_not_starve_records_beyond_batch(host, session, fake):
    room = ready_room(host, session, fake)
    for _ in range(65):
        actor = user()
        VideoAdmission.objects.create(
            session=session,
            user=actor,
            room_name=room.room_name,
            identity=f"ad_{uuid4().hex}",
            status="revoke_pending",
            revocation_requested_at=timezone.now(),
        )
    operations.repair_pending_revocations(limit=50)
    assert VideoOperation.objects.filter(action="revoke").count() == 50
    operations.repair_pending_revocations(limit=50)
    assert VideoOperation.objects.filter(action="revoke").count() == 65


def test_blocked_room_deletions_do_not_starve_other_runnable_work(host, session, fake):
    ready_room(host, session, fake)
    for _ in range(25):
        row = CommunitySession.objects.create(
            creator=host,
            submission_id=uuid4(),
            payload_digest=fingerprint_json({}),
            title="Blocked synthetic room",
            description_ciphertext=encrypt_json({}),
            starts_at=session.starts_at,
            ends_at=session.ends_at,
            display_timezone="UTC",
            max_members=1,
            status="live",
        )
        room = VideoRoom.objects.create(
            session=row, room_name=f"mw_{uuid4().hex}", status="closing"
        )
        VideoAdmission.objects.create(
            session=row,
            user=user(),
            room_name=room.room_name,
            identity=f"ad_{uuid4().hex}",
            status="revoke_pending",
            revocation_requested_at=timezone.now(),
        )
        services._operation(room, VideoOperation.Action.DELETE)
    room = session.video_room
    room.status = "pending"
    room.version += 1
    room.save(update_fields=["status", "version"])
    desired = services._operation(room, VideoOperation.Action.PROVISION)
    selected = operations.claim_operation()
    assert selected is not None and selected.pk == desired.pk


def test_closing_room_repair_creates_missing_delete_work(host, session, fake):
    room = ready_room(host, session, fake)
    VideoRoom.objects.filter(pk=room.pk).update(status="closing", version=2)
    operations.repair_pending_revocations()
    assert VideoOperation.objects.filter(room=room, action="delete", target_version=2).count() == 1
    operations.repair_pending_revocations()
    assert VideoOperation.objects.filter(room=room, action="delete").count() == 1


def test_hard_worker_crashes_exhaust_finite_attempt_budget(host, session):
    services.provision_room(actor=host, session_id=session.pk)
    for _ in range(10):
        assert operations.claim_operation() is not None
        VideoRoom.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
    assert operations.claim_operation() is None
    assert VideoOperation.objects.get().status == "failed"
    assert VideoOperation.objects.get().attempts == 10


def test_only_confirmed_admitted_viewers_get_current_safe_peer_mapping(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    first, second = make_member(), make_member()
    CommunityProfile.objects.create(user=first, display_name="First alias")
    CommunityProfile.objects.create(user=second, display_name="Second alias")
    one = connect(settings, first, room, member_admission(first, session))
    two = connect(settings, second, room, member_admission(second, session))
    route = f"/api/v1/video/sessions/{session.pk}/participants/"
    assert client(first).get(route).status_code == 409
    for admission in (one, two):
        services.host_action(
            actor=host,
            admission_id=admission.pk,
            expected_version=admission.version,
            action="admit",
        )
    operations.process_batch()
    response = client(first).get(route)
    assert response.status_code == 200, response.data
    assert len(response.data["results"]) == 2
    assert {row["display_name"] for row in response.data["results"]} == {
        "First alias",
        "Second alias",
    }
    assert "PRIVATE LEGAL NAME" not in str(response.data) and "@example.test" not in str(
        response.data
    )
    with transaction.atomic(), policy.policy_lock():
        CommunityBlock.objects.create(blocker=second, blocked=first)
        services.invalidate_block_pair(second.pk, first.pk)
    response = client(first).get(route)
    assert response.status_code == 200
    assert len(response.data["results"]) == 1


def test_provider_transport_is_tls_bounded_scoped_and_context_managed(monkeypatch, settings):
    import httpx

    calls = []
    actual_client = httpx.Client

    def handler(request):
        calls.append(request)
        data = json.loads(request.content)
        token = jwt.decode(
            request.headers["Authorization"].split()[1],
            settings.LIVEKIT_API_SECRET,
            algorithms=["HS256"],
            issuer=settings.LIVEKIT_API_KEY,
        )
        assert token["exp"] - token["nbf"] <= 30
        if request.url.path.endswith("RemoveParticipant"):
            assert data["revoke_token_ts"] > 0
            assert token["video"]["roomAdmin"] is True
            assert token["video"]["room"] == "mw_synthetic"
        return httpx.Response(200, json={"sid": "RM_synthetic"})

    def configured_client(**kwargs):
        assert kwargs["verify"] is True and kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False
        return actual_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(provider.httpx, "Client", configured_client)
    adapter = provider.LiveKitCloudProvider()
    assert adapter.provision("mw_synthetic", 5)["sid"] == "RM_synthetic"
    adapter.revoke("mw_synthetic", "ad_synthetic", 123456)
    assert len(calls) == 2


def test_global_user_invalidation_is_constant_query_count_and_repairs_in_batches(
    host, session, fake
):
    actor = user()
    for number in range(61):
        row = CommunitySession.objects.create(
            creator=host,
            submission_id=uuid4(),
            payload_digest=fingerprint_json({}),
            title=f"Synthetic{number}",
            description_ciphertext=encrypt_json({}),
            starts_at=session.starts_at,
            ends_at=session.ends_at,
            display_timezone="UTC",
            max_members=1,
            status="live",
        )
        room = VideoRoom.objects.create(
            session=row,
            room_name=f"mw_{uuid4().hex}",
            status="ready",
            provider_sid=f"RM_{uuid4().hex}",
        )
        VideoAdmission.objects.create(
            session=row, user=actor, room_name=room.room_name, identity=f"ad_{uuid4().hex}"
        )
    with transaction.atomic(), policy.policy_lock(), CaptureQueriesContext(connection) as captured:
        assert services.invalidate_community_user(actor.pk, "suspended") == 61
    assert len(captured) == 2
    assert not VideoOperation.objects.exists()
    assert VideoAdmission.objects.filter(user=actor, status="revoke_pending").count() == 61
    operations.repair_pending_revocations(limit=50)
    assert VideoOperation.objects.filter(action="revoke").count() == 50
    operations.repair_pending_revocations(limit=50)
    assert VideoOperation.objects.filter(action="revoke").count() == 61


def test_malformed_provider_ack_is_retryable_and_never_marks_room_ready(
    host, session, fake, monkeypatch
):
    services.provision_room(actor=host, session_id=session.pk)
    monkeypatch.setattr(fake, "provision", lambda *args: {})
    assert operations.process_batch() == 1
    assert VideoRoom.objects.get().status == "pending"
    assert VideoOperation.objects.get().status == "pending"
    assert VideoOperation.objects.get().last_error_code == "provider_unavailable"


def test_full_rejoin_after_initial_credential_window_requires_release_and_readmission(
    settings, host, session, fake, make_member
):
    room = ready_room(host, session, fake)
    member = make_member()
    old = connect(settings, member, room, member_admission(member, session))
    services.host_action(
        actor=host, admission_id=old.pk, expected_version=old.version, action="admit"
    )
    operations.process_batch()
    old.refresh_from_db()
    assert old.status == "admitted"
    # Model the passage of the initial credential window without altering the
    # session's immutable schedule or the signing library's real UTC clock.
    VideoAdmission.objects.filter(pk=old.pk).update(
        credential_issued_at=timezone.now() - timedelta(minutes=3),
        credential_expires_at=timezone.now() - timedelta(seconds=1),
    )
    assert send_webhook(settings, webhook_body(room, old, sid="PA_rejoined")).status_code == 200
    old.refresh_from_db()
    assert old.status == "revoke_pending"
    assert write(member, f"/api/v1/video/admissions/{old.pk}/credentials/").status_code == 409
    operations.process_batch()
    old.refresh_from_db()
    assert old.status == "revoked"
    fresh = member_admission(member, session)
    assert fresh.pk != old.pk and fresh.identity != old.identity
    fresh = connect(settings, member, room, fresh)
    assert fresh.status == "waiting"
    services.host_action(
        actor=host, admission_id=fresh.pk, expected_version=fresh.version, action="admit"
    )
    operations.process_batch()
    fresh.refresh_from_db()
    assert fresh.status == "admitted"


def test_operator_status_is_aggregate_and_retry_keeps_fresh_claim_validation(host, session):
    services.provision_room(actor=host, session_id=session.pk)
    operation = VideoOperation.objects.get()
    VideoOperation.objects.filter(pk=operation.pk).update(
        status="failed", attempts=10, last_error_code="provider_unavailable"
    )
    out = StringIO()
    call_command("video_queue_status", stdout=out)
    assert "action=provision status=failed total=1" in out.getvalue()
    assert host.email not in out.getvalue() and str(session.pk) not in out.getvalue()
    call_command("retry_video_operation", str(operation.pk), stdout=StringIO())
    operation.refresh_from_db()
    assert operation.status == "pending" and operation.attempts == 0
    assert operations.claim_operation().pk == operation.pk


@pytest.mark.parametrize(
    ("method", "payload", "content_type", "accepted"),
    [
        ("delete", {"code": "not_found", "msg": "Room absent"}, "application/json", True),
        ("delete", {"code": "bad_route", "msg": "Unknown method"}, "application/json", False),
        ("delete", {"code": "not_found"}, "application/json", False),
        ("delete", "<html>Not found</html>", "text/html", False),
        ("revoke", {"code": "not_found", "msg": "Room absent"}, "application/json", False),
    ],
)
def test_only_valid_delete_room_absence_is_idempotent(
    monkeypatch, method, payload, content_type, accepted
):
    import httpx

    actual_client = httpx.Client
    body = payload if isinstance(payload, str) else json.dumps(payload)

    def handler(request):
        return httpx.Response(404, content=body, headers={"content-type": content_type})

    monkeypatch.setattr(
        provider.httpx,
        "Client",
        lambda **kwargs: actual_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    adapter = provider.LiveKitCloudProvider()

    def call():
        if method == "delete":
            return adapter.delete("mw_synthetic")
        return adapter.revoke("mw_synthetic", "ad_synthetic", 123456)

    if accepted:
        assert call() == {}
    else:
        with pytest.raises(provider.ProviderError):
            call()


def test_delete_crash_replay_closes_room_after_provider_confirms_absence(
    monkeypatch, host, session, fake
):
    import httpx

    room = ready_room(host, session, fake)
    with transaction.atomic(), policy.policy_lock():
        services.invalidate_session(session.pk, "session_cancelled")
    actual_client = httpx.Client
    calls = []

    def handler(request):
        assert request.url.path.endswith("/DeleteRoom")
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(200, json={})
        return httpx.Response(404, json={"code": "not_found", "msg": "Room absent"})

    monkeypatch.setattr(
        provider.httpx,
        "Client",
        lambda **kwargs: actual_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    monkeypatch.setattr(provider, "get_provider", provider.LiveKitCloudProvider)
    operation = operations.claim_operation()
    assert operation.action == "delete"
    assert operations.execute(operation) == {}  # Crash before finish commits.
    VideoRoom.objects.filter(pk=room.pk).update(locked_until=timezone.now() - timedelta(seconds=1))
    assert operations.process_batch() == 1
    room.refresh_from_db()
    operation.refresh_from_db()
    assert room.status == "closed"
    assert operation.status == "succeeded" and operation.attempts == 2
    assert len(calls) == 2
