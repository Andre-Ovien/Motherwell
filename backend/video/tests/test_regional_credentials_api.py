from datetime import timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
from django.db import connection, transaction
from django.utils import timezone

from video import provider, services
from video.models import VideoAdmission

from . import test_audio_spaces
from .test_video import member_admission, ready_room, write

audio_session = test_audio_spaces.audio_session
pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def upstream(monkeypatch, settings):
    settings.SPACES_REGIONAL_DISCOVERY_ENABLED = True
    original_client = httpx.Client
    requests = []
    upstream_state = {"region": "edge-one", "on_request": None}

    def respond(request):
        assert not connection.in_atomic_block, "Discovery must not hold admission or user locks."
        assert str(request.url) == "https://synthetic.livekit.cloud/settings/regions"
        requests.append(request.url.path)
        if callback := upstream_state["on_request"]:
            callback()
        region = upstream_state["region"]
        return httpx.Response(
            200,
            json={"regions": [{"url": f"https://synthetic.{region}.production.livekit.cloud/"}]},
        )

    def client(**options):
        return original_client(transport=httpx.MockTransport(respond), **options)

    monkeypatch.setattr(provider.httpx, "Client", client)
    return upstream_state, requests


def test_audio_credential_replay_keeps_the_vetted_edge_and_restricted_grant(
    host,
    audio_session,
    fake,
    make_member,
    settings,
    upstream,
):
    server, requests = upstream
    room = ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    path = f"/api/v1/video/admissions/{admission.pk}/credentials/"
    key = str(uuid4())
    first = write(member, path, key=key)
    assert first.status_code == 200
    assert requests == ["/settings/regions"]
    assert first.data["regional_url"] == "wss://synthetic.edge-one.production.livekit.cloud"
    assert first.data["url"] == "wss://synthetic.livekit.cloud"
    assert first.data["media_mode"] == "audio" and first.data["media_enabled"] is False
    claims = jwt.decode(
        first.data["token"],
        settings.LIVEKIT_API_SECRET,
        algorithms=["HS256"],
        issuer=settings.LIVEKIT_API_KEY,
    )
    assert claims["sub"] == admission.identity and claims["video"]["room"] == room.room_name
    assert claims["video"]["roomJoin"]
    assert not any(claims["video"][grant] for grant in ["canPublish", "canSubscribe", "roomAdmin"])

    server["region"] = "edge-two"
    replay = write(member, path, key=key)
    assert replay.status_code == 200 and replay.headers["Idempotency-Replayed"] == "true"
    assert replay.data == first.data
    fresh = write(member, path)
    assert fresh.status_code == 200
    assert fresh.data["regional_url"] == "wss://synthetic.edge-two.production.livekit.cloud"
    assert fresh.data["admission_version"] == first.data["admission_version"] + 1


def test_video_uses_the_canonical_endpoint_without_discovery(
    host, session, fake, make_member, upstream
):
    _, requests = upstream
    ready_room(host, session, fake)
    member = make_member()
    admission = member_admission(member, session)
    response = write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/")
    assert response.status_code == 200
    assert response.data["media_mode"] == "video" and "regional_url" not in response.data
    assert not requests


def test_audio_hint_cannot_grant_another_member_or_an_expired_admission(
    host,
    audio_session,
    fake,
    make_member,
    upstream,
    monkeypatch,
):
    _, requests = upstream
    ready_room(host, audio_session, fake)
    owner = make_member()
    admission = member_admission(owner, audio_session)
    path = f"/api/v1/video/admissions/{admission.pk}/credentials/"
    denied = write(make_member(), path)
    assert denied.status_code == 404 and not requests
    assert "token" not in denied.data and "regional_url" not in denied.data
    after_lease = timezone.now() + timedelta(seconds=125)
    monkeypatch.setattr(timezone, "now", lambda: after_lease)
    expired = write(owner, path)
    assert expired.status_code == 409 and not requests
    assert "token" not in expired.data and "regional_url" not in expired.data
    assert not VideoAdmission.objects.get(pk=admission.pk).credential_issued_at


def test_audio_credentials_skip_optional_discovery_inside_an_outer_transaction(
    host, audio_session, fake, make_member, upstream
):
    _, requests = upstream
    ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    with transaction.atomic():
        VideoAdmission.objects.select_for_update().get(pk=admission.pk)
        result = write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/")
        assert result.status_code == 200 and "regional_url" not in result.data
    assert not requests


def test_revocation_during_regional_discovery_is_checked_before_issuing(
    host,
    audio_session,
    fake,
    make_member,
    upstream,
):
    server, requests = upstream
    ready_room(host, audio_session, fake)
    member = make_member()
    admission = member_admission(member, audio_session)
    server["on_request"] = lambda: services.leave_admission(actor=member, admission_id=admission.pk)
    result = write(member, f"/api/v1/video/admissions/{admission.pk}/credentials/")
    assert requests == ["/settings/regions"]
    assert result.status_code == 409
    assert "token" not in result.data and "regional_url" not in result.data
    admission.refresh_from_db()
    assert admission.status == "revoke_pending" and admission.credential_issued_at is None
