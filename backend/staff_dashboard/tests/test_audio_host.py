"""Live audio uses the same confirmed provider grants as mobile admissions."""

import json
import re
from datetime import timedelta
from uuid import uuid4

import jwt
import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import AuthSession, User
from care_continuity.models import SpaceReplay
from community.models import CommunityModerator, CommunityProfile
from community.services import set_moderator
from community_sessions.models import CommunitySession, SessionHost
from core.crypto import encrypt_json
from staff_dashboard.common import STAFF_AUTH_SESSION_KEY, STAFF_LAST_SEEN_KEY
from staff_dashboard.tests.helpers import staff_client
from video import operations, provider, services
from video.models import VideoAdmission, VideoOperation, VideoRoom
from video.tests.test_video import FakeProvider, send_webhook, webhook_body

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture(autouse=True)
def video_config(settings, monkeypatch):
    settings.VIDEO_ENABLED = True
    settings.LIVEKIT_URL = "wss://synthetic.livekit.cloud"
    settings.LIVEKIT_API_KEY = "synthetic-api-key"
    settings.LIVEKIT_API_SECRET = "synthetic-test-secret-that-is-not-a-real-provider-secret"
    fake = FakeProvider()
    monkeypatch.setattr(provider, "get_provider", lambda: fake)
    return fake


def create_user(role):
    return User.objects.create_user(
        email=f"{uuid4()}@example.test",
        role=role,
        email_verified_at=timezone.now(),
        first_name="Private legal name",
    )


def create_space(host, *, media_mode="audio", ended=False, status="live"):
    now = timezone.now()
    if ended:
        now -= timedelta(hours=2)
    session = CommunitySession.objects.create(
        creator=host,
        submission_id=uuid4(),
        payload_digest="synthetic",
        title="Synthetic dashboard Space",
        description_ciphertext=encrypt_json({"description": "Synthetic test Space"}),
        starts_at=now - timedelta(minutes=5),
        ends_at=now + timedelta(hours=1),
        display_timezone="UTC",
        max_members=5,
        media_mode=media_mode,
        status=status,
    )
    SessionHost.objects.create(session=session, user=host, role="host")
    return session


@pytest.fixture
def space():
    actor = create_user("care")
    CommunityModerator.objects.create(user=actor)
    return create_space(actor)


class BrowserHost:
    def __init__(self, space, *, actor=None, csrf=False):
        self.actor = actor or space.creator
        self.client = staff_client(self.actor, enforce_csrf_checks=csrf)
        self.detail = self.client.get(
            reverse("staff_dashboard:moderation_session", args=[space.pk])
        )
        self.panel = self.detail.context[
            "video_host" if space.media_mode == "video" else "audio_host"
        ]
        self.url = self.panel["url"]
        self.binding = self.panel["binding"]

    def state(self):
        return self.client.get(self.url, HTTP_X_MOTHERWELL_BROWSER_BINDING=self.binding)

    def action(self, *, key=None, csrf=True, url=None, **payload):
        cookie = self.client.cookies.get("csrftoken")
        return self.client.post(
            url or self.url,
            json.dumps(payload),
            content_type="application/json",
            HTTP_X_MOTHERWELL_BROWSER_BINDING=self.binding,
            HTTP_IDEMPOTENCY_KEY=key or str(uuid4()),
            HTTP_X_CSRFTOKEN=cookie.value if csrf and cookie else "",
        )


def test_live_audio_page_and_api_are_scoped_to_current_mfa_host_binding(space, settings):
    host = BrowserHost(space)
    assert host.detail.status_code == 200
    assert host.detail.wsgi_request.staff_audio_host_page is True
    assert settings.LIVEKIT_API_SECRET.encode() not in host.detail.content
    assert settings.LIVEKIT_API_KEY.encode() not in host.detail.content
    cookie_session = host.client.session
    last_staff_activity = (timezone.now() - timedelta(seconds=5)).timestamp()
    cookie_session[STAFF_LAST_SEEN_KEY] = last_staff_activity
    cookie_session.save()
    state = host.state()
    assert state.status_code == 200
    assert "no-store" in state["Cache-Control"]
    assert host.client.session[STAFF_LAST_SEEN_KEY] == last_staff_activity
    assert state.json() == {
        "admission": None,
        "admission_connected": False,
        "room_status": None,
        "participants": [],
    }
    assert host.client.get(host.url).status_code == 401
    password_only = Client()
    password_only.force_login(space.creator)
    assert (
        password_only.get(host.url, HTTP_X_MOTHERWELL_BROWSER_BINDING=host.binding).status_code
        == 401
    )
    cohost = create_user("care")
    CommunityModerator.objects.create(user=cohost)
    SessionHost.objects.create(session=space, user=cohost, role="cohost")
    replacement = BrowserHost(space, actor=cohost)
    assert replacement.binding != host.binding
    replacement.binding = host.binding
    assert replacement.state().status_code == 401
    assert replacement.action(action="join").status_code == 401
    unassigned = create_user("admin")
    CommunityModerator.objects.create(user=unassigned)
    stranger = staff_client(unassigned)
    page = stranger.get(reverse("staff_dashboard:moderation_session", args=[space.pk]))
    assert page.context["audio_host"] is None
    session = AuthSession.objects.get(pk=host.client.session[STAFF_AUTH_SESSION_KEY])
    session.revoked_at = timezone.now()
    session.save(update_fields=["revoked_at"])
    assert host.state().status_code == 401


def test_video_host_recording_requires_active_recorder_in_matching_ready_room(space):
    video = create_space(space.creator, media_mode="video")
    host = BrowserHost(video)
    room_name = f"mw_{uuid4().hex}"
    replay = SpaceReplay.objects.create(
        session_id=video.pk,
        room=room_name,
        phase="recording",
        enabled_at=timezone.now(),
    )

    assert host.state().json()["recording"] is False
    room = VideoRoom.objects.create(session=video, room_name=room_name)
    assert host.state().json()["recording"] is False
    room.status = VideoRoom.Status.READY
    room.save(update_fields=["status"])

    replay.room = f"mw_{uuid4().hex}"
    replay.save(update_fields=["room"])
    assert host.state().json()["recording"] is False
    replay.room = room_name
    replay.phase = "starting"
    replay.save(update_fields=["room", "phase"])
    assert host.state().json()["recording"] is False

    replay.phase = "recording"
    replay.save(update_fields=["phase"])
    confirmed = host.state()
    assert confirmed.status_code == 200
    assert confirmed.json()["recording"] is True
    unauthorized = host.client.get(host.url)
    assert unauthorized.status_code == 401 and "recording" not in unauthorized.json()

    replay.phase = "processing"
    replay.save(update_fields=["phase"])
    assert host.state().json()["recording"] is False


def end_call_fields(response, detail_url):
    dialog = re.search(
        r"<dialog\b[^>]*\bdata-end-call-dialog\b[^>]*>(.*?)</dialog>",
        response.content.decode(),
        re.DOTALL,
    )
    assert dialog is not None
    form = re.search(r'(<form\b[^>]*\bmethod="post"[^>]*>)(.*?)</form>', dialog[1], re.DOTALL)
    assert form is not None
    action = re.search(r'\baction="([^"]*)"', form[1])
    assert action is None or action[1] in {"", detail_url}
    fields = dict(
        re.findall(r'<(?:input|button)\b[^>]*\bname="([^"]+)"[^>]*\bvalue="([^"]+)"', form[2])
    )
    return {
        key: fields[key]
        for key in ("action", "action_key", "expected_version", "csrfmiddlewaretoken")
    }


def test_confirmed_audio_end_space_accepts_same_origin_form(space):
    detail_url = reverse("staff_dashboard:moderation_session", args=[space.pk])
    host = BrowserHost(space, csrf=True)
    assert host.detail["Referrer-Policy"] == "same-origin"
    fields = {
        "action": "complete",
        "action_key": host.detail.context["actions"]["complete"],
        "expected_version": space.version,
        "csrfmiddlewaretoken": str(host.detail.context["csrf_token"]),
    }
    assert host.client.post(detail_url, fields, HTTP_ORIGIN="null").status_code == 403
    assert host.client.post(detail_url, fields, HTTP_ORIGIN="http://testserver").status_code == 302
    space.refresh_from_db()
    assert space.status == "completed"


def test_confirmed_video_end_call_is_host_scoped_and_closes_the_shared_room(space, video_config):
    video = create_space(space.creator, media_mode="video")
    detail_url = reverse("staff_dashboard:moderation_session", args=[video.pk])
    room = VideoRoom.objects.create(
        session=video, room_name=f"mw_{uuid4().hex}", status=VideoRoom.Status.READY
    )
    SpaceReplay.objects.create(
        session_id=video.pk, room=room.room_name, phase="recording", enabled_at=timezone.now()
    )
    host = BrowserHost(video, csrf=True)
    guest = create_user("member")
    admissions = [
        VideoAdmission.objects.create(
            session=video,
            user=participant,
            room_name=room.room_name,
            identity=f"ad_{uuid4().hex}",
            status=VideoAdmission.Status.ADMITTED,
            is_host=participant == space.creator,
            admitted_at=timezone.now(),
        )
        for participant in (space.creator, guest)
    ]
    active_admissions = VideoAdmission.objects.filter(pk__in=[row.pk for row in admissions])

    assert host.detail["Referrer-Policy"] == "same-origin"
    html = host.detail.content.decode()
    assert re.search(r"<button\b[^>]*\bdata-end-call(?=[\s>=])", html)
    assert "data-leave" in html  # Waiting hosts can still cancel their own join.
    assert "Session details" in html
    for route in ("moderation_registrations", "moderation_session_history", "moderation_video"):
        assert reverse(f"staff_dashboard:{route}", args=[video.pk]) in html
    assert all(
        label not in html
        for label in (
            "Session action",
            "Cancel session",
            "Video enforcement",
            "Audio is recorded for members to replay.",
        )
    )
    fields = end_call_fields(host.detail, detail_url)
    assert fields["action"] == "complete" and fields["expected_version"] == str(video.version)
    assert len(fields["action_key"]) == 36
    missing_csrf = {key: value for key, value in fields.items() if key != "csrfmiddlewaretoken"}
    assert host.client.post(detail_url, missing_csrf).status_code == 403
    assert host.client.post(detail_url, fields, HTTP_ORIGIN="null").status_code == 403

    admin = create_user("admin")
    CommunityModerator.objects.create(user=admin)
    admin_browser = staff_client(admin, enforce_csrf_checks=True)
    nonhost_page = admin_browser.get(detail_url)
    assert nonhost_page.status_code == 200
    assert b"data-end-call-dialog" not in nonhost_page.content
    assert b"Save session action" in nonhost_page.content
    assert b'value="cancel"' in nonhost_page.content
    forged = {**fields, "csrfmiddlewaretoken": str(nonhost_page.context["csrf_token"])}
    assert admin_browser.post(detail_url, forged).status_code == 403

    CommunitySession.objects.filter(pk=video.pk).update(version=video.version + 1)
    assert host.client.post(detail_url, fields).status_code == 409
    assert not VideoOperation.objects.filter(room=room).exists()
    assert active_admissions.filter(status="admitted").count() == 2

    confirmed_fields = end_call_fields(host.client.get(detail_url), detail_url)
    assert confirmed_fields["expected_version"] == str(video.version + 1)
    for _ in range(2):
        completed = host.client.post(detail_url, confirmed_fields, HTTP_ORIGIN="http://testserver")
        assert completed.status_code == 302 and completed.url == detail_url
    video.refresh_from_db()
    room.refresh_from_db()
    assert video.status == "completed" and room.status == "closing"
    assert video.events.filter(action="complete").count() == 1
    assert active_admissions.filter(status="revoke_pending").count() == 2
    assert not video_config.calls
    assert host.state().status_code == 409
    assert b"data-end-call-dialog" not in host.client.get(detail_url).content

    assert operations.process_batch() == 3
    room.refresh_from_db()
    assert room.status == "closed"
    assert active_admissions.filter(status="revoked").count() == 2
    assert [action for action, *_ in video_config.calls] == ["revoke", "revoke", "delete"]


def test_scheduled_video_host_can_still_start_and_edit_the_session(space):
    video = create_space(space.creator, media_mode="video", status="scheduled")
    client = staff_client(video.creator)
    page = client.get(reverse("staff_dashboard:moderation_session", args=[video.pk]))
    assert page.status_code == 200 and b"data-end-call-dialog" not in page.content
    assert b'value="start"' in page.content
    edit_url = reverse("staff_dashboard:moderation_session_edit", args=[video.pk])
    assert edit_url.encode() in page.content


@pytest.mark.parametrize("mode", ["audio", "video"])
def test_browser_join_waits_for_provision_and_signed_callback_then_can_leave(
    space, settings, video_config, mode
):
    if mode == "video":
        space = create_space(space.creator, media_mode=mode)
    host = BrowserHost(space, csrf=True)
    assert host.action(action="join", csrf=False).status_code == 403
    assert not VideoRoom.objects.filter(session=space).exists()
    pending = host.action(action="join")
    assert pending.status_code == 200
    assert pending.json() == {"admission": None, "room_status": "pending"}
    assert operations.process_batch() == 1
    room = VideoRoom.objects.get(session=space)
    assert room.status == "ready"
    join_key = str(uuid4())
    joined = host.action(action="join", key=join_key).json()["admission"]
    assert host.action(action="join", key=join_key).json()["admission"] == joined
    assert VideoAdmission.objects.filter(session=space, user=space.creator).count() == 1
    assert joined["status"] == "waiting" and joined["role"] == "host"
    admission_id = joined["id"]
    credential_key = str(uuid4())
    credential_response = host.action(
        action="credentials",
        admission_id=admission_id,
        key=credential_key,
    )
    assert credential_response.status_code == 200
    assert "no-store" in credential_response["Cache-Control"]
    credential = credential_response.json()["credentials"]
    replay = host.action(action="credentials", admission_id=admission_id, key=credential_key)
    assert replay.json()["credentials"] == credential
    assert credential["media_mode"] == mode and credential["media_enabled"] is False
    claims = jwt.decode(credential["token"], settings.LIVEKIT_API_SECRET, algorithms=["HS256"])
    assert claims["video"]["room"] == room.room_name
    assert claims["video"]["canPublish"] is False
    assert claims["video"]["canSubscribe"] is False
    assert not host.state().json()["admission_connected"]
    kwargs = {
        "action": "admit",
        "admission_id": admission_id,
        "expected_version": credential["admission_version"],
    }
    assert host.action(**kwargs).status_code == 409
    live_admission = VideoAdmission.objects.get(pk=admission_id)
    assert send_webhook(settings, webhook_body(room, live_admission)).status_code == 200
    confirmed = host.state().json()
    assert confirmed["admission_connected"]
    assert confirmed["admission"]["status"] == "waiting"
    assert "token" not in confirmed["admission"]
    kwargs["expected_version"] = confirmed["admission"]["version"]
    assert host.action(**kwargs).json()["admission"]["status"] == "admit_pending"
    assert operations.process_batch() == 1
    assert host.state().json()["admission"]["status"] == "admitted"
    assert (
        host.action(action="credentials", admission_id=admission_id, key=credential_key).status_code
        == 409
    )
    assert (
        host.action(action="leave", admission_id=admission_id).json()["admission"]["status"]
        == "revoke_pending"
    )
    assert operations.process_batch() == 1
    assert host.state().json()["admission"] is None
    assert [action for action, *_ in video_config.calls] == ["provision", "enable", "revoke"]


def test_roster_and_speaker_actions_use_verified_scope_and_community_alias(space, settings):
    browser = BrowserHost(space)
    assert browser.action(action="join").status_code == 200
    assert operations.process_batch() == 1
    room = VideoRoom.objects.get(session=space)
    listener = create_user("member")
    CommunityProfile.objects.create(user=listener, display_name="Synthetic community name")
    admission, _ = services.request_admission(actor=listener, session_id=space.pk)
    assert browser.state().json()["participants"] == []
    services.issue_credentials(actor=listener, admission_id=admission.pk)
    assert send_webhook(settings, webhook_body(room, admission)).status_code == 200
    assert operations.process_batch() == 1
    admission.refresh_from_db()
    services.request_speaker(
        actor=listener,
        admission_id=admission.pk,
        expected_version=admission.version,
        requested=True,
    )
    result = browser.state()
    assert listener.email.encode() not in result.content
    assert b"Private legal name" not in result.content
    assert admission.identity.encode() not in result.content
    (speaker,) = result.json()["participants"]
    assert speaker["display_name"] == "Synthetic community name"
    assert speaker["connected"] is True and speaker["speaker_requested"] is True
    assert speaker["role"] == "listener"
    request = {
        "action": "promote",
        "admission_id": speaker["id"],
        "expected_version": speaker["version"],
    }
    assert browser.action(action="credentials", admission_id=speaker["id"]).status_code == 404
    assert browser.action(action="leave", admission_id=speaker["id"]).status_code == 404
    different_space = create_space(space.creator)
    other_url = reverse("staff_dashboard:audio_host", args=[different_space.pk])
    assert browser.action(url=other_url, **request).status_code == 404
    assert browser.action(**{**request, "expected_version": True}).status_code == 400
    assert browser.action(**request).json()["admission"]["status"] == "admit_pending"
    assert operations.process_batch() == 1
    assert browser.state().json()["participants"][0]["role"] == "speaker"
    set_moderator(actor=create_user("admin"), user_id=browser.actor.pk, is_active=False)
    assert browser.state().status_code == 403
    assert browser.action(**request).status_code == 403


@pytest.mark.parametrize("media_mode", ["audio", "video"])
def test_host_poll_fetches_the_roster_and_aliases_in_one_query(space, media_mode):
    session = space if media_mode == "audio" else create_space(space.creator, media_mode="video")
    browser = BrowserHost(session)
    room = VideoRoom.objects.create(session=session, room_name=f"mw_{uuid4().hex}", status="ready")

    def add_guest(label):
        member = create_user("member")
        if label:
            CommunityProfile.objects.create(user=member, display_name=label)
        VideoAdmission.objects.create(
            session=session,
            user=member,
            room_name=room.room_name,
            identity=f"ad_{uuid4().hex}",
            participant_sid=f"PA_{uuid4().hex}",
        )

    add_guest("Synthetic guest")
    with CaptureQueriesContext(connection) as small:
        response = browser.state()
    assert response.status_code == 200
    assert [row["display_name"] for row in response.json()["participants"]] == ["Synthetic guest"]
    for _ in range(10):
        add_guest(None)
    with CaptureQueriesContext(connection) as large:
        response = browser.state()
    assert response.status_code == 200
    assert [row["display_name"] for row in response.json()["participants"]] == [
        "Synthetic guest",
        *["Member"] * 10,
    ]
    assert len(small) == len(large)
    aliases = [
        query["sql"] for query in large if 'FROM "community_communityprofile"' in query["sql"]
    ]
    assert len(aliases) == 1 and 'FROM "video_videoadmission"' in aliases[0]


@pytest.mark.parametrize(
    ("status", "shown", "hidden"),
    [
        ("draft", "Publish schedule", "Start Space"),
        ("scheduled", "Start Space", "End for everyone"),
        ("live", "End for everyone", "Start Space"),
        ("completed", "Space history", "Cancel Space"),
        ("cancelled", "Space history", "Cancel Space"),
    ],
)
def test_audio_space_shows_controls_for_its_state(space, status, shown, hidden):
    space = create_space(space.creator, status=status)
    client = staff_client(space.creator)
    url = reverse("staff_dashboard:moderation_session", args=[space.pk])
    response = client.get(url)
    assert response.status_code == 200
    html = response.content.decode()
    assert shown in html and hidden not in html
    assert "Save session action" not in html and "Video host controls" not in html
    assert ('name="action" value="cancel"' in html) == (status in {"draft", "scheduled", "live"})
    if status == "live":
        assert "People in the Space" in html and "Mic requests" in html
        assert "data-space-audio" in html and "data-space-requests" in html


def test_audio_space_cancellation_reopens_with_reason_error_and_preserves_key(space):
    client = staff_client(space.creator)
    url = reverse("staff_dashboard:moderation_session", args=[space.pk])
    page = client.get(url)
    keys = page.context["actions"]
    assert keys["cancel"] != keys["complete"]
    payload = {
        "action_key": str(keys["cancel"]),
        "expected_version": space.version,
        "action": "cancel",
    }
    response = client.post(url, payload)
    assert response.status_code == 400
    assert '<details name="space-lifecycle" open>' in response.content.decode()
    assert str(keys["cancel"]) == str(response.context["actions"]["cancel"])
    response = client.post(url, {**payload, "note": "Test cancellation"})
    assert response.status_code == 302
    space.refresh_from_db()
    assert space.status == "cancelled"


def test_inactive_and_video_sessions_cannot_expose_audio_panel_or_credentials(space):
    host = BrowserHost(space)
    video_space = create_space(space.creator, media_mode="video")
    page = host.client.get(reverse("staff_dashboard:moderation_session", args=[video_space.pk]))
    assert page.context["audio_host"] is None
    video_url = reverse("staff_dashboard:audio_host", args=[video_space.pk])
    assert host.action(action="join", url=video_url).status_code == 404
    expired_space = create_space(space.creator, ended=True)
    page = host.client.get(reverse("staff_dashboard:moderation_session", args=[expired_space.pk]))
    assert page.context["audio_host"] is None
    host.url = reverse("staff_dashboard:audio_host", args=[expired_space.pk])
    assert host.state().status_code == 409
    assert host.action(action="join").status_code == 409
    assert not VideoOperation.objects.exists()


def test_status_reconciles_provider_shutdown_before_confirming_the_host(space, settings):
    host = BrowserHost(space)
    provision = host.action(action="join")
    assert provision.json()["room_status"] == "pending"
    assert operations.process_batch() == 1
    admission = host.action(action="join").json()["admission"]
    assert admission["status"] == "waiting"
    settings.VIDEO_ENABLED = False
    state = host.state()
    assert state.status_code == 200
    assert state.json()["admission"]["status"] == "revoke_pending"
    assert VideoOperation.objects.filter(
        admission_id=admission["id"], action=VideoOperation.Action.REVOKE
    ).exists()
