from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import jwt
import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment
from accounts.services import _issue_session_locked
from accounts.tests.test_authentication import member
from care_continuity.models import RecordingState
from care_continuity.recorded_call import Call
from care_continuity.tasks import reconcile
from enrollment.models import MemberProfile
from notifications.models import Notification
from notifications.routing import visible_notifications
from programs.models import ProgramActivity
from staff_dashboard.tests.test_messages_proxy import _headers, _setup
from video.care_calls import close_finished_calls
from video.models import CareCall

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def pair(settings, monkeypatch):
    from video.care_calls import httpx

    staff, user, link, browser, session = _setup()
    cid = uuid4()
    claim = {
        "member_id": str(user.pk),
        "assigned_to_id": str(staff.pk),
        "id": str(cid),
        "state": "staff_active",
    }
    settings.DASHBOARD_MESSAGES_RELAY_ORIGIN = "http://127.0.0.1:59991"
    settings.LIVEKIT_URL = "wss://test.livekit.cloud"
    settings.LIVEKIT_API_KEY = "calltest"
    settings.LIVEKIT_API_SECRET = "synthetic-care-call-key-for-unit-tests-only"
    settings.VIDEO_ENABLED = True

    def detail(self, url, headers):
        assert str(cid) in url
        assert headers.get("Authorization", "").startswith("Bearer ")
        return httpx.Response(200, json=claim, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", detail)
    phone = APIClient()
    phone.credentials(HTTP_AUTHORIZATION=f"Bearer {_issue_session_locked(user).access}")

    def mobile(data=None, key=None):
        url = reverse("video:care-calls", args=[cid, "member_device"])
        return (
            phone.get(url)
            if data is None
            else phone.post(url, data, format="json", HTTP_IDEMPOTENCY_KEY=str(key or uuid4()))
        )

    def web(data=None, key=None):
        url = reverse("staff_dashboard:care_calls", args=[user.pk, cid])
        return (
            browser.get(url, **_headers(session))
            if data is None
            else browser.post(
                url,
                data,
                content_type="application/json",
                HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
                **_headers(session),
            )
        )

    return mobile, web, claim, link


@pytest.fixture
def active_recorder(settings, monkeypatch):
    from livekit import api

    from care_continuity import runtime

    settings.MOTHERWELL_RECORDING_S3 = {"bucket": "synthetic-recording-test"}
    jobs = {}

    async def start(req):
        info = api.EgressInfo(
            egress_id=str(uuid4()),
            room_name=req.room_name,
            room_composite=req,
            status=api.EGRESS_ACTIVE,
        )
        jobs[info.egress_id] = info
        return info

    async def list_jobs(req):
        return api.ListEgressResponse(
            items=[
                j
                for j in jobs.values()
                if (not req.egress_id or req.egress_id == j.egress_id)
                and (not req.room_name or req.room_name == j.room_name)
            ]
        )

    @asynccontextmanager
    async def client():
        yield SimpleNamespace(
            room=AsyncMock(),
            egress=SimpleNamespace(
                start_room_composite_egress=start, list_egress=list_jobs, stop_egress=AsyncMock()
            ),
        )

    monkeypatch.setattr(runtime, "client", client)


@pytest.mark.parametrize(
    "mode, sources", [("audio", ["microphone"]), ("video", ["microphone", "camera"])]
)
def test_phone_and_assigned_browser_share_private_room_only_after_pickup(
    pair, mode, sources, settings, active_recorder, monkeypatch
):
    mobile, web, claim, link = pair
    key = uuid4()
    action = {"action": "create", "mode": mode}
    claim["state"] = "awaiting_staff"
    assert mobile(action, key).status_code == web(action).status_code == 403
    claim["state"] = "staff_active"
    call = mobile(action, key).json()
    assert mobile(action, key).json()["id"] == web(action).json()["id"] == call["id"]
    assert web().json()["calls"] == [call]
    assert (
        visible_notifications(link.staff, Notification.objects.all()).get().target_type
        == "care_call"
    )

    def act(client, action):
        reply = client({"action": action, "call_id": call["id"]})
        assert reply.status_code == 200, reply.content
        return reply.json()

    assert "token" not in act(web, "join")
    assert act(mobile, "notice")["state"] == "notice"
    assert act(mobile, "heard")["state"] == "notice"
    monkeypatch.setattr("care_continuity.recorded_call.NOTICE_SECONDS", 0)
    assert act(mobile, "heard")["state"] == "ready"
    for client, role in [(mobile, "member"), (web, "provider")]:
        r = client({"action": "join", "call_id": call["id"]})
        assert r.status_code == 200, r.content
        token = jwt.decode(
            r.json()["token"],
            settings.LIVEKIT_API_SECRET,
            algorithms=["HS256"],
            issuer=settings.LIVEKIT_API_KEY,
        )
        grants = token["video"]
        assert grants["room"] == f"care_{call['id'].replace('-', '')}" and token["sub"] == role
        assert grants["canPublish"] and grants["canSubscribe"] and not grants["canPublishData"]
        assert set(grants["canPublishSources"]) == set(sources)
        assert not grants["roomAdmin"] and not grants["roomRecord"]
    assert mobile({"action": "end", "call_id": call["id"]}).status_code == 200
    assert web({"action": "join", "call_id": call["id"]}).status_code == 409
    assert not visible_notifications(link.staff, Notification.objects.all()).exists()
    assert ProgramActivity.objects.count() == 0


@pytest.mark.parametrize("mode", ["audio", "video"])
def test_scheduled_call_dates_visibility_retry_revocation_and_cancel(pair, mode):
    mobile, web, _, link = pair
    starts = timezone.now() + timedelta(days=2)
    key = uuid4()
    item = {"action": "create", "mode": mode, "starts_at": starts.isoformat()}
    assert mobile(item, key).status_code == 403
    assert not CareCall.objects.exists()
    assert not ProgramActivity.objects.exists()
    assert not Notification.objects.exists()

    response = web(item, key)
    assert response.status_code == 200, response.content
    result = response.json()
    assert web(item, key).json() == result
    assert mobile(item, key).status_code == 403
    assert mobile().json()["calls"] == [result]
    assert ProgramActivity.objects.filter(member=link.member, starts_at=starts).count() == 1
    other_mode = "audio" if mode == "video" else "video"
    assert web({**item, "mode": other_mode}, key).status_code == 409
    join = {"action": "join", "call_id": result["id"]}
    assert mobile(join).status_code == 409
    CareCall.objects.filter(pk=result["id"]).update(starts_at=timezone.now() - timedelta(seconds=1))
    with patch(
        "video.care_calls.runtime.private_media", AsyncMock(return_value={"state": "notice"})
    ):
        joined = mobile(join)
    assert joined.status_code == 200, joined.content
    assert joined.json()["state"] == "notice"
    assert "token" not in joined.json()

    link.is_active = False
    link.save()
    assert mobile().status_code == web().status_code == 403
    link.is_active = True
    link.save()
    assert web({"action": "end", "call_id": result["id"]}).status_code == 200
    assert mobile().json()["calls"] == []
    assert not ProgramActivity.objects.exists()


def test_changed_claim_or_different_member_cannot_obtain_credentials(pair):
    mobile, web, claim, link = pair
    call = mobile({"action": "create", "mode": "video"}).json()
    action = {"action": "join", "call_id": call["id"]}
    other = member("another-provider@example.test", role="care")
    CareAssignment.objects.create(staff=other, member=link.member)
    claim["assigned_to_id"] = str(other.pk)
    assert web(action).status_code == 403
    assert mobile(action).status_code == 404
    claim["member_id"] = str(other.pk)
    assert mobile(action).status_code == 403
    assert (
        Client().get(reverse("video:care-calls", args=[claim["id"], "member_device"])).status_code
        == 401
    )


def test_reused_call_key_rejects_changed_mode_and_replay_after_hangup(pair):
    mobile, web, _, _ = pair
    action = {"action": "create", "mode": "audio"}
    first = mobile(action).json()
    key = uuid4()
    assert web(action, key).json() == first
    assert web(action, key).json() == first
    assert web({**action, "mode": "video"}, key).status_code == 409

    assert mobile({"action": "end", "call_id": first["id"]}).status_code == 200
    assert web(action, key).status_code == 409
    assert CareCall.objects.count() == Notification.objects.count() == 1


def test_cleanup_closes_rooms_after_expiry_or_lost_heartbeat(pair):
    mobile, _, _, _ = pair
    call = mobile({"action": "create", "mode": "audio"}).json()
    CareCall.objects.filter(pk=call["id"]).update(member_seen=timezone.now() - timedelta(minutes=3))
    with patch("video.provider.get_provider") as provider:
        close_finished_calls()
        provider.return_value.delete.assert_called_once()
    assert mobile().json()["calls"] == []


def test_reconciler_processes_ongoing_and_recent_unfinished_recordings(pair, settings, monkeypatch):
    mobile, _, _, _ = pair
    settings.MOTHERWELL_VOIP_APNS = {}
    call = mobile({"action": "create", "mode": "audio"}).json()
    now = timezone.now().timestamp()
    recent_id, stale_id, ready_id = uuid4(), uuid4(), uuid4()
    snapshots = [
        Call(call["id"], "audio", created=now - 200),
        Call(str(recent_id), "audio", created=now - 200, last_active=now - 3, ended="hangup"),
        Call(str(stale_id), "audio", created=now - 200, ended="hangup"),
        Call(str(ready_id), "audio", created=now - 20, ended="hangup", recording_ready=True),
    ]
    RecordingState.objects.bulk_create(
        [RecordingState(pk=state.id, snapshot=asdict(state)) for state in snapshots]
    )
    provider_sync = AsyncMock()
    monkeypatch.setattr("care_continuity.tasks.sync_private", provider_sync)

    reconcile()

    assert {(str(entry.args[0]), entry.args[1]) for entry in provider_sync.await_args_list} == {
        (call["id"], True),
        (str(recent_id), False),
    }


def test_postpartum_tracking_uses_birth_date_not_signup_or_due_date():
    today = timezone.localdate()
    profile = MemberProfile(pregnancy_status="postpartum", baby_birth_date=today)
    assert profile.postpartum_elapsed == "0 days"
    profile.baby_birth_date = today - timedelta(days=15)
    assert profile.postpartum_elapsed == "2 weeks 1 day"
    profile.pregnancy_status = "pregnant"
    assert profile.postpartum_elapsed == ""


@pytest.mark.parametrize("mode", ["audio", "video"])
@pytest.mark.parametrize(
    "discovery", ["regional", "unavailable", "dns-unavailable", "revoked", "recorder-ended"]
)
def test_assigned_staff_outreach_rings_foreground_member_and_ends(
    mode, discovery, active_recorder, monkeypatch, settings
):
    import sys

    from asgiref.sync import sync_to_async
    from django.db import connection

    from care_continuity.models import Offer
    from care_continuity.store import DjangoCallStore

    settings.LIVEKIT_URL = "wss://test.livekit.cloud"
    settings.LIVEKIT_API_KEY = "synthetic"
    settings.LIVEKIT_API_SECRET = "synthetic-care-call-key-for-unit-tests-only"
    settings.VIDEO_ENABLED = True
    settings.SPACES_REGIONAL_DISCOVERY_ENABLED = True
    staff, member, assignment, browser, session = _setup()
    phone = APIClient()
    phone.credentials(HTTP_AUTHORIZATION=f"Bearer {_issue_session_locked(member).access}")
    url = reverse("staff_dashboard:provider_outreach", args=[member.pk])
    headers = _headers(session)

    def staff_post(path, body, key=None):
        return browser.post(
            path,
            body,
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
            **headers,
        )

    key = uuid4()
    assert browser.get(url).status_code == 401
    offer = staff_post(url, {"mode": mode}, key).json()
    assert offer["state"] == "ringing"
    assert staff_post(url, {"mode": mode}, key).json()["id"] == offer["id"]
    assert phone.get("/api/v1/calling/incoming/").json()["call"] == offer
    staff_url = reverse("staff_dashboard:provider_outreach_detail", args=[member.pk, offer["id"]])
    phone_url = "/api/v1/calling/offers/" + offer["id"] + "/"
    regional_url = "wss://test.edge-one.production.livekit.cloud"
    public_addresses = ["8.8.8.8", "2001:4860:4860::8888"]
    requests = []

    def discover(*, mac_web_worker):
        assert mac_web_worker is (sys.platform == "darwin")
        requests.append("regional")
        return None if discovery == "unavailable" else regional_url

    def invalidate_during_lookup():
        try:
            if discovery == "revoked":
                Offer.objects.filter(pk=offer["id"]).update(status="ended", ended=timezone.now())
            elif discovery == "recorder-ended":
                DjangoCallStore().update(offer["id"], lambda call: call.end("recorder_unavailable"))
        finally:
            connection.close()

    async def resolve(host):
        assert host == "test.livekit.cloud"
        requests.append("addresses")
        if discovery in {"revoked", "recorder-ended"}:
            await sync_to_async(invalidate_during_lookup, thread_sensitive=False)()
        if discovery == "dns-unavailable":
            raise OSError("Synthetic DNS failure")
        return ["127.0.0.1", *public_addresses]

    monkeypatch.setattr("video.provider.audio_regional_url", discover)
    monkeypatch.setattr("care_continuity.runtime._resolve_media_ips", resolve)
    assert staff_post(staff_url, {"action": "join"}).status_code == 403

    def member_act(action):
        return phone.post(phone_url, {"action": action}, format="json")

    assert member_act("accept").json()["state"] == "answered"
    assert staff_post(staff_url, {"action": "join"}).json()["state"] == "waiting_for_member"
    assert member_act("join").json() == {"state": "notice"}
    assert member_act("notice").json()["state"] == "notice"
    monkeypatch.setattr("care_continuity.recorded_call.NOTICE_SECONDS", 0)
    assert member_act("heard").json()["state"] == "ready"
    staff_grant = staff_post(staff_url, {"action": "join"})
    assert staff_grant.status_code == 200 and "regional_url" not in staff_grant.json()
    assert "media_addresses" not in staff_grant.json()
    assert staff_grant.json()["url"] == "wss://test.livekit.cloud"
    assert not requests
    member_grant = member_act("join")
    assert sorted(requests) == ["addresses", "regional"]
    if discovery == "revoked":
        assert member_grant.status_code == 403
    if discovery in {"revoked", "recorder-ended"}:
        assert not {"url", "token", "regional_url", "media_addresses"}.intersection(
            member_grant.json()
        )
        return
    assert member_grant.status_code == 200
    assert member_grant.json()["url"] == "wss://test.livekit.cloud"
    assert member_grant.json().get("regional_url") == (
        None if discovery == "unavailable" else regional_url
    )
    assert member_grant.json().get("media_addresses") == (
        None if discovery == "dns-unavailable" else public_addresses
    )
    for result, identity in [(staff_grant, "provider"), (member_grant, "member")]:
        token = jwt.decode(
            result.json()["token"], settings.LIVEKIT_API_SECRET, algorithms=["HS256"]
        )
        assert token["sub"] == identity and token["video"]["room"] == "care_" + offer["id"].replace(
            "-", ""
        )
        expected_sources = {"microphone", "camera"} if mode == "video" else {"microphone"}
        assert set(token["video"]["canPublishSources"]) == expected_sources
    assert member_act("hangup").json()["state"] == "ended"
    assert staff_post(staff_url, {"action": "join"}).status_code == 403
    assignment.is_active = False
    assignment.save()
    assert browser.get(url, **headers).status_code == 403


def test_development_dns_preserves_the_hostname_for_tls():
    import asyncio
    import socket

    from care_continuity.macos_resolver import MacDevelopmentResolver

    async def resolve():
        resolver = MacDevelopmentResolver()
        result = await resolver.resolve("localhost", 443, socket.AF_INET)
        assert result and all(item["hostname"] == "localhost" for item in result)
        assert all(item["port"] == 443 and item["host"].startswith("127.") for item in result)
        await resolver.close()

    asyncio.run(resolve())


def test_private_recording_serves_seekable_audio_only_to_assigned_session(settings, tmp_path):
    from dataclasses import asdict
    from io import BytesIO

    from care_continuity.local_media import CHUNK, destination, seal
    from care_continuity.models import LocalCapture, Offer, RecordingState
    from care_continuity.recorded_call import Call
    from staff_dashboard.messages_delegation import browser_binding

    _, member, assignment, browser, session = _setup()
    settings.LOCAL_DEVELOPMENT = True
    settings.MOTHERWELL_LOCAL_RECORDING = True
    settings.MOTHERWELL_LOCAL_RECORDING_DIR = tmp_path
    now = timezone.now()
    offer = Offer.objects.create(
        member=member,
        provider=assignment.staff,
        assignment=assignment,
        mode="audio",
        request_id=uuid4(),
        created=now,
        ring_until=now,
        ended=now,
        status="ended",
    )
    call = Call(
        str(offer.pk),
        "audio",
        now.timestamp(),
        ended="hangup",
        notice_finished=True,
        recording_ready=True,
    )
    RecordingState.objects.create(pk=offer.pk, snapshot=asdict(call))
    data = b"OggS" + b"12345678" * 10000
    size = seal(BytesIO(data), call.object_key, destination(call.object_key))
    LocalCapture.objects.create(
        room=call.room, object_key=call.object_key, phase="complete", size=size
    )
    library = reverse("staff_dashboard:private_call_recordings", args=[member.pk])
    recording = reverse("staff_dashboard:private_call_audio", args=[member.pk, offer.pk])
    response = browser.get(library)
    assert response.status_code == 200 and b"<audio controls" in response.content
    assert "media-src 'self'" in response["Content-Security-Policy"]
    assert browser.get(recording).status_code == 403
    url = recording + "?session=" + browser_binding(session)
    assert Client().get(url).status_code == 401
    assert browser.head(url)["Content-Length"] == str(size)
    response = browser.get(url, HTTP_RANGE=f"bytes={CHUNK - 2}-{CHUNK + 3}")
    assert response.status_code == 206 and response["Accept-Ranges"] == "bytes"
    assert b"".join(response.streaming_content) == data[CHUNK - 2 : CHUNK + 4]
    assert browser.get(url, HTTP_RANGE="bytes=999999-").status_code == 416
    assignment.is_active = False
    assignment.save()
    assert browser.get(url).status_code == 403
