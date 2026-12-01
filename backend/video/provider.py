import re
import subprocess
from datetime import timedelta
from io import BytesIO
from urllib.parse import urlsplit

import httpx
import jwt
from django.conf import settings
from django.db import connection
from livekit import api
from rest_framework.exceptions import ParseError

from core.parsers import BoundedObjectJSONParser

from .exceptions import VideoUnavailable


class ProviderError(Exception):
    pass


def configuration(*, require_enabled=True):
    url = getattr(settings, "LIVEKIT_URL", "")
    parsed = urlsplit(url)
    key = getattr(settings, "LIVEKIT_API_KEY", "")
    secret = getattr(settings, "LIVEKIT_API_SECRET", "")
    try:
        port = parsed.port
    except ValueError:
        raise VideoUnavailable() from None
    if (
        (require_enabled and not getattr(settings, "VIDEO_ENABLED", False))
        or parsed.scheme != "wss"
        or not parsed.hostname
        or not parsed.hostname.endswith(".livekit.cloud")
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or port not in {None, 443}
        or not key
        or len(secret) < 32
    ):
        raise VideoUnavailable()
    return url.rstrip("/"), key, secret


def join_token(room_name, identity, ttl, *, media_mode="video", private_call=False):
    if media_mode not in {"audio", "video"}:
        raise ProviderError("unsupported_media_mode")
    url, key, secret = configuration()
    if private_call and (
        not re.fullmatch(r"care_[0-9a-f]{32}", room_name) or identity not in {"member", "provider"}
    ):
        raise ProviderError("invalid_care_call")
    grants = api.VideoGrants(
        room_join=True,
        room=room_name,
        room_admin=False,
        room_create=False,
        room_list=False,
        room_record=False,
        ingress_admin=False,
        can_publish=private_call,
        can_publish_sources=["microphone"] if media_mode == "audio" else ["camera", "microphone"],
        can_subscribe=private_call,
        can_publish_data=False,
        can_update_own_metadata=False,
        recorder=False,
        agent=False,
        can_manage_agent_session=False,
        can_subscribe_metrics=False,
    )
    token = (
        api.AccessToken(key, secret)
        .with_identity(identity)
        .with_grants(grants)
        .with_attributes({"motherwell.media_mode": media_mode})
        .with_ttl(timedelta(seconds=ttl))
        .to_jwt()
    )
    claims = jwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        issuer=key,
        options={"require": ["exp", "nbf", "iss", "sub"]},
    )
    return url, token, claims["exp"]


def capabilities():
    """Expose deployment readiness without revealing any provider configuration."""
    try:
        configuration(require_enabled=False)
        configured = True
    except VideoUnavailable:
        configured = False
    return {
        "enabled": bool(getattr(settings, "VIDEO_ENABLED", False)),
        "provider_configured": configured,
        "supported_media_modes": ["audio", "video"],
    }


def _mac_worker_regions(project, token):
    # macOS may abort a forked Gunicorn worker when DNS first initializes
    # Objective-C. Run the system TLS client in a freshly executed process.
    # stdin keeps the zero-grant bearer out of the process list.
    result = subprocess.run(
        [
            "/usr/bin/curl",
            "--disable",
            "--silent",
            "--fail",
            "--proto",
            "=https",
            "--proxy",
            "",
            "--max-time",
            "2",
            "--max-filesize",
            "16384",
            "--header",
            "@-",
            "--write-out",
            "\\n%{http_code}",
            f"https://{project}/settings/regions",
        ],
        input=f"Authorization: Bearer {token}\n".encode("ascii"),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin"},
        timeout=3,
        check=False,
    )
    raw, _, status = result.stdout.rpartition(b"\n")
    if result.returncode or status != b"200" or len(raw) > 16 * 1024:
        return b"{}"
    return raw


def audio_regional_url(*, mac_web_worker=False):
    """Look up an optional same-project edge without granting room access."""
    project_url, key, secret = configuration()
    project = urlsplit(project_url).hostname or ""
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if not re.fullmatch(rf"{label}\.livekit\.cloud", project):
        return None
    if project_url != f"wss://{project}":
        return None
    # Use a distinct identity with no room or media rights. The discovery
    # request never carries a member's room token or follows a redirect.
    token = (
        api.AccessToken(key, secret)
        .with_identity("region-discovery")
        .with_ttl(timedelta(seconds=20))
        .with_grants(
            api.VideoGrants(
                room_join=False,
                can_publish=False,
                can_subscribe=False,
                can_publish_data=False,
                can_update_own_metadata=False,
            )
        )
        .to_jwt()
    )
    edge = re.compile(
        rf"https://({re.escape(project.split('.')[0])}\.{label}\.production\.livekit\.cloud)/?"
    )
    try:
        if mac_web_worker:
            raw = _mac_worker_regions(project, token)
        else:
            with httpx.Client(
                timeout=2, verify=True, trust_env=False, follow_redirects=False
            ) as client:
                with client.stream(
                    "GET",
                    f"https://{project}/settings/regions",
                    headers={"Authorization": f"Bearer {token}"},
                ) as response:
                    if response.status_code != 200:
                        return None
                    raw = bytearray()
                    for chunk in response.iter_bytes():
                        raw.extend(chunk)
                        if len(raw) > 16 * 1024:
                            return None
        regions = BoundedObjectJSONParser().parse(BytesIO(raw)).get("regions")
        if isinstance(regions, list):
            for item in regions:
                url = item.get("url") if isinstance(item, dict) else None
                match = edge.fullmatch(url) if isinstance(url, str) else None
                if match:
                    return "wss://" + match[1]
    except (OSError, subprocess.TimeoutExpired, httpx.HTTPError, ValueError, ParseError):
        pass
    return None


def media_permissions(media_mode, is_speaker):
    if media_mode not in {"audio", "video"}:
        raise ProviderError("unsupported_media_mode")
    publish = bool(is_speaker) if media_mode == "audio" else True
    return {
        "can_publish": publish,
        "can_subscribe": True,
        "can_publish_data": False,
        "can_update_metadata": False,
        # LiveKit TrackSource: CAMERA=1, MICROPHONE=2. An empty source
        # allowlist is unrestricted when publishing is true, so never use it
        # for a speaker. Waiting credentials grant no publish or subscribe.
        "can_publish_sources": ([2] if media_mode == "audio" else [1, 2]) if publish else [],
        "hidden": False,
        "recorder": False,
        "agent": False,
        "can_subscribe_metrics": False,
        "can_manage_agent_session": False,
    }


def permissions_acknowledged(result, media_mode, is_speaker):
    """Require the provider's actual permission ACK before claiming admission."""
    permission = result.get("permission") if isinstance(result, dict) else None
    if not isinstance(permission, dict):
        return False
    expected = media_permissions(media_mode, is_speaker)
    for key, value in expected.items():
        camel = key.split("_")[0] + "".join(word.title() for word in key.split("_")[1:])
        if key in permission and camel in permission and permission[key] != permission[camel]:
            return False
        actual = permission.get(
            key, permission.get(camel, [] if isinstance(value, list) else False)
        )
        if isinstance(value, list):
            if not isinstance(actual, list):
                return False
            sources = {"CAMERA": 1, "MICROPHONE": 2, "SCREEN_SHARE": 3, "SCREEN_SHARE_AUDIO": 4}
            normalized = [
                sources.get(item, item) if isinstance(item, str) else item for item in actual
            ]
            if any(type(item) is not int for item in normalized) or sorted(normalized) != value:
                return False
        elif type(actual) is not bool or actual != value:
            return False
    return True


class LiveKitCloudProvider:
    """Short-lived context-managed transport; no provider IO in database transactions."""

    def __init__(self):
        url, self.key, self.secret = configuration(require_enabled=False)
        self.base_url = "https://" + urlsplit(url).netloc

    def _call(self, method, data, *, room_name="", create=False):
        if connection.in_atomic_block:
            raise RuntimeError("Provider IO must run outside database transactions.")
        grants = api.VideoGrants(
            room_admin=bool(room_name),
            room=room_name,
            room_create=create,
            room_join=False,
            room_record=False,
            can_publish=False,
            can_subscribe=False,
            can_publish_data=False,
        )
        token = (
            api.AccessToken(self.key, self.secret)
            .with_grants(grants)
            .with_ttl(timedelta(seconds=30))
            .to_jwt()
        )
        try:
            with httpx.Client(
                timeout=httpx.Timeout(5, connect=2, pool=2),
                limits=httpx.Limits(max_connections=2, max_keepalive_connections=1),
                verify=True,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                with client.stream(
                    "POST",
                    f"{self.base_url}/twirp/livekit.RoomService/{method}",
                    headers={"Authorization": f"Bearer {token}"},
                    json=data,
                ) as response:
                    raw = bytearray()
                    for chunk in response.iter_bytes():
                        raw.extend(chunk)
                        if len(raw) > 64 * 1024:
                            raise ProviderError("provider_response_too_large")
                    if response.status_code != 200:
                        # A worker can crash after DeleteRoom succeeds and before
                        # its local acknowledgment commits. Only a protocol-valid
                        # missing-room response confirms the desired deletion.
                        # RemoveParticipant still requires a positive revocation
                        # ACK, including the explicit token cutoff.
                        if method == "DeleteRoom" and response.status_code == 404:
                            payload = BoundedObjectJSONParser().parse(BytesIO(raw))
                            meta = payload.get("meta", {}) if isinstance(payload, dict) else None
                            if (
                                response.headers.get("content-type", "").split(";", 1)[0]
                                == "application/json"
                                and isinstance(payload, dict)
                                and payload.get("code") == "not_found"
                                and isinstance(payload.get("msg"), str)
                                and set(payload) <= {"code", "msg", "meta"}
                                and isinstance(meta, dict)
                                and all(
                                    isinstance(key, str) and isinstance(value, str)
                                    for key, value in meta.items()
                                )
                            ):
                                return {}
                        raise ProviderError("provider_rejected")
                    payload = BoundedObjectJSONParser().parse(BytesIO(raw or b"{}"))
                    if not isinstance(payload, dict):
                        raise ProviderError("provider_invalid_response")
                    return payload
        except (httpx.HTTPError, ValueError, ParseError) as error:
            raise ProviderError("provider_transport_failed") from error

    def provision(self, room_name, max_participants):
        return self._call(
            "CreateRoom",
            {
                "name": room_name,
                "max_participants": max_participants,
                "empty_timeout": 300,
                "departure_timeout": 30,
            },
            create=True,
        )

    def enable(self, room_name, identity, *, media_mode, is_speaker):
        return self._call(
            "UpdateParticipant",
            {
                "room": room_name,
                "identity": identity,
                "permission": media_permissions(media_mode, is_speaker),
            },
            room_name=room_name,
        )

    def revoke(self, room_name, identity, cutoff):
        # Explicit cutoff is required: Cloud's default includes a one-minute buffer.
        return self._call(
            "RemoveParticipant",
            {"room": room_name, "identity": identity, "revoke_token_ts": cutoff},
            room_name=room_name,
        )

    def delete(self, room_name):
        # LiveKit authorizes DeleteRoom with roomCreate, not roomAdmin.
        # Keep the internal control token free of unrelated participant grants.
        return self._call("DeleteRoom", {"room": room_name}, create=True)


def get_provider():
    return LiveKitCloudProvider()
