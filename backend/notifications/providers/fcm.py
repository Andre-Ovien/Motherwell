"""Bounded FCM HTTP v1 transport with a single, process-local OAuth token cache."""

import hashlib
import json
import os
import re
import stat
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from uuid import UUID

import httpx
from django.conf import settings
from django.db import connection
from google.auth import crypt, jwt

OAUTH_URL = "https://oauth2.googleapis.com/token"
OAUTH_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
MAX_BODY_BYTES = 64 * 1024
MAX_CREDENTIAL_BYTES = 64 * 1024
PROJECT_PATTERN = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]\Z")
TOKEN_PATTERN = re.compile(r"[!-~]{16,4096}\Z")
NOTIFICATION_TITLE = "MotherWell"
NOTIFICATION_BODY = "You have an update in MotherWell. Open the app to view it."


class PushProviderError(Exception):
    """Safe operational fields only; never retains provider bodies or credentials."""

    def __init__(self, code, retryable, invalid_token=False, retry_after=None):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.invalid_token = invalid_token
        self.retry_after = retry_after


@dataclass(frozen=True)
class Configuration:
    project: str
    credentials: dict = field(repr=False)
    digest: str
    ttl: int


_cache_lock = threading.Lock()
_cache_key = None
_cache_token = None
_cache_until = 0.0


def _reset_cache():
    global _cache_lock, _cache_key, _cache_token, _cache_until
    _cache_lock = threading.Lock()
    _cache_key = None
    _cache_token = None
    _cache_until = 0.0


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_reset_cache)


def configuration():
    if not getattr(settings, "PUSH_ENABLED", False):
        raise PushProviderError("push_not_configured", retryable=False)
    return validate_configuration(
        getattr(settings, "FCM_PROJECT_ID", ""),
        getattr(settings, "FCM_SERVICE_ACCOUNT_FILE", ""),
        getattr(settings, "FCM_PUSH_TTL_SECONDS", 3600),
    )


def validate_configuration(project, path, ttl):
    """Validate explicit settings/secret data without reading Django settings or doing network I/O."""
    if (
        not isinstance(project, str)
        or not PROJECT_PATTERN.fullmatch(project)
        or not isinstance(path, str)
        or not path
        or len(path) > 4096
        or not Path(path).is_absolute()
        or type(ttl) is not int
        or not 60 <= ttl <= 86_400
    ):
        raise PushProviderError("push_configuration_invalid", retryable=False)
    try:
        metadata = Path(path).stat()
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_CREDENTIAL_BYTES:
            raise ValueError
        with Path(path).open("rb") as handle:
            raw = handle.read(MAX_CREDENTIAL_BYTES + 1)
        if len(raw) > MAX_CREDENTIAL_BYTES:
            raise ValueError
        info = json.loads(raw)
        if (
            not isinstance(info, dict)
            or info.get("type") != "service_account"
            or info.get("project_id") != project
            or info.get("token_uri") != OAUTH_URL
            or not isinstance(info.get("client_email"), str)
            or not re.fullmatch(
                rf"[a-zA-Z0-9][a-zA-Z0-9._-]*@{re.escape(project)}\.iam\.gserviceaccount\.com",
                info["client_email"],
            )
            or not isinstance(info.get("private_key"), str)
            or not 64 <= len(info["private_key"]) <= 16_384
            or not isinstance(info.get("private_key_id"), str)
            or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", info["private_key_id"])
        ):
            raise ValueError
    except (OSError, ValueError, TypeError):
        raise PushProviderError("push_configuration_invalid", retryable=False) from None
    return Configuration(project, info, hashlib.sha256(raw).hexdigest(), ttl)


def _retry_after(value, *, minimum=1):
    seconds = minimum
    if value:
        try:
            if value.isascii() and value.isdigit() and len(value) <= 10:
                seconds = int(value)
            else:
                moment = parsedate_to_datetime(value)
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=UTC)
                seconds = int((moment - datetime.now(UTC)).total_seconds())
        except (ValueError, TypeError, OverflowError):
            pass
    return max(minimum, min(86_400, seconds))


def _request(client, url, *, headers=None, json_body=None, form=None):
    """Request only fixed provider destinations and bound decoded bytes and elapsed time."""
    started = time.monotonic()
    try:
        with client.stream(
            "POST",
            url,
            headers={"Accept-Encoding": "identity", **(headers or {})},
            json=json_body,
            data=form,
        ) as response:
            # Refuse compressed responses so decompression cannot allocate an
            # arbitrarily large intermediate chunk before the byte limit.
            if response.headers.get("content-encoding", "identity").lower() != "identity":
                raise PushProviderError("push_response_invalid", retryable=True)
            raw = bytearray()
            # Do not coalesce network chunks: a slow stream of tiny chunks must
            # reach the elapsed-time check before a larger buffer fills.
            for chunk in response.iter_raw():
                if time.monotonic() - started > 4:
                    raise PushProviderError("push_transport_failed", retryable=True)
                if len(raw) + len(chunk) > MAX_BODY_BYTES:
                    raise PushProviderError("push_response_too_large", retryable=True)
                raw.extend(chunk)
            try:
                payload = json.loads(raw)
            except (ValueError, UnicodeError):
                payload = None
            return response.status_code, payload, response.headers.get("retry-after")
    except httpx.HTTPError:
        raise PushProviderError("push_transport_failed", retryable=True) from None


def _access_token(config, client):
    global _cache_key, _cache_token, _cache_until
    if not _cache_lock.acquire(timeout=2):
        raise PushProviderError("push_oauth_busy", retryable=True, retry_after=10)
    try:
        if _cache_key == config.digest and _cache_token and time.monotonic() < _cache_until:
            return _cache_token
        try:
            signer = crypt.RSASigner.from_service_account_info(config.credentials)
            now = int(time.time())
            assertion = jwt.encode(
                signer,
                {
                    "iss": config.credentials["client_email"],
                    "scope": OAUTH_SCOPE,
                    "aud": OAUTH_URL,
                    "iat": now,
                    "exp": now + 3600,
                },
            ).decode("ascii")
        except (ValueError, TypeError, KeyError):
            raise PushProviderError("push_configuration_invalid", retryable=False) from None
        status, payload, retry = _request(
            client,
            OAUTH_URL,
            form={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
        )
        if status == 429 or status >= 500:
            raise PushProviderError(
                "push_oauth_unavailable",
                retryable=True,
                retry_after=_retry_after(retry, minimum=60),
            )
        if status != 200:
            raise PushProviderError("push_oauth_rejected", retryable=False)
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("access_token"), str)
            or not re.fullmatch(r"[!-~]{16,8192}", payload["access_token"])
            or not isinstance(payload.get("token_type"), str)
            or payload["token_type"].lower() != "bearer"
            or type(payload.get("expires_in")) is not int
            or not 60 <= payload["expires_in"] <= 3600
        ):
            raise PushProviderError("push_oauth_response_invalid", retryable=True)
        _cache_key = config.digest
        _cache_token = payload["access_token"]
        _cache_until = time.monotonic() + payload["expires_in"] - 30
        return _cache_token
    finally:
        _cache_lock.release()


def _expire_token(config):
    global _cache_until
    if _cache_lock.acquire(timeout=2):
        try:
            if _cache_key == config.digest:
                _cache_until = 0.0
        finally:
            _cache_lock.release()


def _fcm_error(status, payload, retry, config):
    details = payload.get("error", {}) if isinstance(payload, dict) else {}
    if not isinstance(details, dict):
        details = {}
    errors = details.get("details", [])
    codes = (
        {
            entry.get("errorCode")
            for entry in errors
            if isinstance(entry, dict)
            and entry.get("@type") == "type.googleapis.com/google.firebase.fcm.v1.FcmError"
            and isinstance(entry.get("errorCode"), str)
        }
        if isinstance(errors, list)
        else set()
    )
    if status == 404 and details.get("status") == "NOT_FOUND" and "UNREGISTERED" in codes:
        return PushProviderError("push_token_unregistered", retryable=False, invalid_token=True)
    if "THIRD_PARTY_AUTH_ERROR" in codes:
        return PushProviderError("push_apns_configuration_invalid", retryable=False)
    if status == 429:
        return PushProviderError(
            "push_quota_exceeded", retryable=True, retry_after=_retry_after(retry, minimum=60)
        )
    if status >= 500:
        return PushProviderError(
            "push_provider_unavailable", retryable=True, retry_after=_retry_after(retry)
        )
    if status == 401:
        _expire_token(config)
        return PushProviderError("push_auth_rejected", retryable=True, retry_after=60)
    # INVALID_ARGUMENT can describe a payload/configuration error as well as a
    # bad registration token. Do not disable a device on that ambiguous signal.
    return PushProviderError("push_provider_rejected", retryable=False)


def send(token, notification_id):
    """Return provider acceptance only, never device-delivered/read confirmation."""
    if connection.in_atomic_block:
        raise RuntimeError("Push provider I/O must run outside database transactions.")
    config = configuration()
    if not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token):
        raise PushProviderError("push_token_invalid", retryable=False, invalid_token=True)
    try:
        notification_id = str(UUID(str(notification_id)))
    except (ValueError, TypeError, AttributeError):
        raise PushProviderError("push_notification_invalid", retryable=False) from None
    payload = {
        "message": {
            "token": token,
            "notification": {"title": NOTIFICATION_TITLE, "body": NOTIFICATION_BODY},
            "data": {"notification_id": notification_id, "schema_version": "1"},
            "android": {
                "priority": "normal",
                "ttl": f"{config.ttl}s",
                "collapse_key": "motherwell-updates",
                "notification": {"tag": notification_id, "visibility": "PRIVATE"},
            },
            "apns": {
                "headers": {
                    "apns-collapse-id": notification_id,
                    "apns-expiration": str(int(time.time()) + config.ttl),
                    "apns-push-type": "alert",
                    "apns-priority": "5",
                },
                "payload": {"aps": {"thread-id": "motherwell-updates"}},
            },
        }
    }
    with httpx.Client(
        timeout=httpx.Timeout(2, connect=2, pool=2),
        limits=httpx.Limits(max_connections=2, max_keepalive_connections=1),
        verify=True,
        trust_env=False,
        follow_redirects=False,
    ) as client:
        access_token = _access_token(config, client)
        status, result, retry = _request(
            client,
            f"https://fcm.googleapis.com/v1/projects/{config.project}/messages:send",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body=payload,
        )
    if status != 200:
        raise _fcm_error(status, result, retry, config)
    name = result.get("name") if isinstance(result, dict) else None
    if not isinstance(name, str) or not re.fullmatch(
        rf"projects/{re.escape(config.project)}/messages/[a-zA-Z0-9_:%.-]{{1,256}}", name
    ):
        raise PushProviderError("push_response_invalid", retryable=True)
    return name
