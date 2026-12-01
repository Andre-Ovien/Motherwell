import json
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from urllib.parse import parse_qs
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.db import transaction

from notifications.providers import fcm

HTTP_CLIENT = httpx.Client
PROJECT = "motherwell-synthetic"
FCM_URL = f"https://fcm.googleapis.com/v1/projects/{PROJECT}/messages:send"
DEVICE_TOKEN = "synthetic-sensitive-device-token:0123456789"
ACCESS_TOKEN = "synthetic-sensitive-oauth-token-0123456789"
MESSAGE_NAME = f"projects/{PROJECT}/messages/0:12345%synthetic"


@pytest.fixture(scope="module")
def private_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()


@pytest.fixture
def provider_config(settings, tmp_path, private_key):
    path = tmp_path / "service-account.json"
    path.write_text(
        json.dumps(
            {
                "type": "service_account",
                "project_id": PROJECT,
                "private_key_id": "synthetic-key-id",
                "private_key": private_key,
                "client_email": f"synthetic@{PROJECT}.iam.gserviceaccount.com",
                "token_uri": fcm.OAUTH_URL,
            }
        )
    )
    settings.PUSH_ENABLED = True
    settings.FCM_PROJECT_ID = PROJECT
    settings.FCM_SERVICE_ACCOUNT_FILE = str(path)
    settings.FCM_PUSH_TTL_SECONDS = 3600
    fcm._reset_cache()
    yield path
    fcm._reset_cache()


def response(status, payload, **headers):
    return httpx.Response(
        status,
        headers={"content-type": "application/json", **headers},
        stream=httpx.ByteStream(json.dumps(payload).encode()),
    )


@contextmanager
def transport(monkeypatch, handler):
    clients = []

    def factory(**options):
        assert options["verify"] is True
        assert options["trust_env"] is False
        assert options["follow_redirects"] is False
        assert options["timeout"].read == 2
        client = HTTP_CLIENT(transport=httpx.MockTransport(handler), **options)
        clients.append(client)
        return client

    monkeypatch.setattr(fcm.httpx, "Client", factory)
    yield clients
    assert clients and all(client.is_closed for client in clients)


def oauth_response():
    return response(200, {"access_token": ACCESS_TOKEN, "token_type": "Bearer", "expires_in": 3600})


def test_send_signs_bounded_oauth_and_generic_payload_and_reuses_single_cache(
    provider_config, private_key, monkeypatch
):
    calls = []
    notification_id = uuid4()

    def handler(request):
        calls.append(request)
        assert request.headers["accept-encoding"] == "identity"
        if str(request.url) == fcm.OAUTH_URL:
            form = parse_qs(request.content.decode())
            assert form["grant_type"] == ["urn:ietf:params:oauth:grant-type:jwt-bearer"]
            key = serialization.load_pem_private_key(private_key.encode(), password=None)
            claims = jwt.decode(
                form["assertion"][0],
                key.public_key(),
                algorithms=["RS256"],
                audience=fcm.OAUTH_URL,
                issuer=f"synthetic@{PROJECT}.iam.gserviceaccount.com",
            )
            assert claims["scope"] == fcm.OAUTH_SCOPE
            assert claims["exp"] - claims["iat"] == 3600
            assert set(claims) == {"iss", "scope", "aud", "iat", "exp"}
            return oauth_response()
        assert str(request.url) == FCM_URL
        assert request.headers["authorization"] == f"Bearer {ACCESS_TOKEN}"
        body = json.loads(request.content)["message"]
        assert set(body) == {"token", "notification", "data", "android", "apns"}
        assert body["token"] == DEVICE_TOKEN
        assert body["notification"] == {
            "title": "MotherWell",
            "body": "You have an update in MotherWell. Open the app to view it.",
        }
        assert body["data"] == {"notification_id": str(notification_id), "schema_version": "1"}
        assert body["android"]["collapse_key"] == "motherwell-updates"
        assert body["android"]["notification"]["tag"] == str(notification_id)
        assert body["android"]["notification"]["visibility"] == "PRIVATE"
        assert body["android"]["ttl"] == "3600s"
        assert body["apns"]["headers"]["apns-collapse-id"] == str(notification_id)
        assert int(body["apns"]["headers"]["apns-expiration"]) - int(time.time()) in {3599, 3600}
        return response(200, {"name": MESSAGE_NAME})

    with transport(monkeypatch, handler) as clients:
        assert fcm.send(DEVICE_TOKEN, notification_id) == MESSAGE_NAME
        assert fcm.send(DEVICE_TOKEN, notification_id) == MESSAGE_NAME
        assert len(clients) == 2
    assert len(calls) == 3


@pytest.mark.parametrize(
    ("status", "payload", "retry", "code", "retryable", "invalid", "delay"),
    [
        (
            404,
            {
                "error": {
                    "status": "NOT_FOUND",
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError",
                            "errorCode": "UNREGISTERED",
                        }
                    ],
                }
            },
            None,
            "push_token_unregistered",
            False,
            True,
            None,
        ),
        (
            404,
            {
                "error": {
                    "status": "NOT_FOUND",
                    "details": [{"@type": "other", "errorCode": "UNREGISTERED"}],
                }
            },
            None,
            "push_provider_rejected",
            False,
            False,
            None,
        ),
        (
            400,
            {"error": {"status": "INVALID_ARGUMENT", "message": DEVICE_TOKEN}},
            None,
            "push_provider_rejected",
            False,
            False,
            None,
        ),
        (
            403,
            {"error": {"status": "PERMISSION_DENIED"}},
            None,
            "push_provider_rejected",
            False,
            False,
            None,
        ),
        (
            401,
            {
                "error": {
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.firebase.fcm.v1.FcmError",
                            "errorCode": "THIRD_PARTY_AUTH_ERROR",
                        }
                    ]
                }
            },
            None,
            "push_apns_configuration_invalid",
            False,
            False,
            None,
        ),
        (401, {"error": {}}, None, "push_auth_rejected", True, False, 60),
        (
            429,
            {"error": {"status": "RESOURCE_EXHAUSTED"}},
            "12",
            "push_quota_exceeded",
            True,
            False,
            60,
        ),
        (429, {"error": {}}, "120", "push_quota_exceeded", True, False, 120),
        (503, {"error": {}}, "360", "push_provider_unavailable", True, False, 360),
        (500, None, None, "push_provider_unavailable", True, False, 1),
    ],
)
def test_errors_have_safe_codes_and_only_definitive_unregistered_disables_device(
    provider_config, monkeypatch, status, payload, retry, code, retryable, invalid, delay
):
    def handler(request):
        if str(request.url) == fcm.OAUTH_URL:
            return oauth_response()
        return response(status, payload, **({"retry-after": retry} if retry else {}))

    with transport(monkeypatch, handler), pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert error.value.code == code
    assert error.value.retryable is retryable
    assert error.value.invalid_token is invalid
    assert error.value.retry_after == delay
    assert DEVICE_TOKEN not in str(error.value) and ACCESS_TOKEN not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.parametrize(
    "provider_response",
    [
        lambda: response(200, {"name": "projects/another-project/messages/1"}),
        lambda: response(200, []),
        lambda: httpx.Response(200, stream=httpx.ByteStream(b"not-json")),
        lambda: httpx.Response(200, stream=httpx.ByteStream(b"x" * (64 * 1024 + 1))),
        lambda: httpx.Response(
            200, headers={"content-encoding": "gzip"}, stream=httpx.ByteStream(b"x")
        ),
        lambda: httpx.Response(
            307, headers={"location": "https://attacker.test"}, stream=httpx.ByteStream(b"")
        ),
    ],
)
def test_bad_success_oversized_compressed_or_redirect_responses_are_not_accepted(
    provider_config, monkeypatch, provider_response
):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if str(request.url) == fcm.OAUTH_URL:
            return oauth_response()
        return provider_response()

    with transport(monkeypatch, handler), pytest.raises(fcm.PushProviderError):
        fcm.send(DEVICE_TOKEN, uuid4())
    assert calls == [fcm.OAUTH_URL, FCM_URL]


@pytest.mark.parametrize(
    ("change", "value"),
    [
        ("token_uri", "https://attacker.test/token"),
        ("project_id", "another-project"),
        ("type", "external_account"),
        ("client_email", "attacker@example.test"),
        ("private_key", "invalid-key"),
    ],
)
def test_credentials_are_constrained_before_any_network_call(
    provider_config, monkeypatch, change, value
):
    info = json.loads(provider_config.read_text())
    info[change] = value
    provider_config.write_text(json.dumps(info))
    monkeypatch.setattr(
        fcm.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network client")
    )
    with pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert error.value.code == "push_configuration_invalid"
    assert not error.value.retryable


@pytest.mark.parametrize(
    ("status", "payload", "code", "retryable"),
    [
        (
            400,
            {"error": "invalid_grant", "error_description": ACCESS_TOKEN},
            "push_oauth_rejected",
            False,
        ),
        (503, {}, "push_oauth_unavailable", True),
        (429, {}, "push_oauth_unavailable", True),
        (
            200,
            {"access_token": ACCESS_TOKEN, "token_type": [], "expires_in": 3600},
            "push_oauth_response_invalid",
            True,
        ),
        (
            200,
            {"access_token": ACCESS_TOKEN, "token_type": "Bearer", "expires_in": True},
            "push_oauth_response_invalid",
            True,
        ),
    ],
)
def test_oauth_failures_are_bounded_and_do_not_send_push(
    provider_config, monkeypatch, status, payload, code, retryable
):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return response(status, payload)

    with transport(monkeypatch, handler), pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert calls == [fcm.OAUTH_URL]
    assert error.value.code == code and error.value.retryable is retryable
    assert ACCESS_TOKEN not in str(error.value)


def test_transient_transport_error_never_contains_sensitive_request_or_response(
    provider_config, monkeypatch
):
    def handler(request):
        raise httpx.ReadTimeout(ACCESS_TOKEN + DEVICE_TOKEN, request=request)

    with transport(monkeypatch, handler), pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert error.value.code == "push_transport_failed" and error.value.retryable
    assert error.value.__cause__ is None
    assert ACCESS_TOKEN not in str(error.value) and DEVICE_TOKEN not in str(error.value)


def test_retry_after_dates_and_bounds():
    date = format_datetime(datetime.now(UTC) + timedelta(minutes=5))
    assert 298 <= fcm._retry_after(date) <= 300
    assert fcm._retry_after("9999999999") == 86_400
    assert fcm._retry_after("garbage", minimum=60) == 60
    assert fcm._retry_after("0", minimum=60) == 60


def test_rotated_secret_replaces_the_single_oauth_cache(provider_config, monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        if str(request.url) == fcm.OAUTH_URL:
            return oauth_response()
        return response(200, {"name": MESSAGE_NAME})

    with transport(monkeypatch, handler):
        fcm.send(DEVICE_TOKEN, uuid4())
        previous_digest = fcm._cache_key
        info = json.loads(provider_config.read_text())
        info["private_key_id"] = "rotated-synthetic-key-id"
        provider_config.write_text(json.dumps(info))
        fcm.send(DEVICE_TOKEN, uuid4())
    assert [str(request.url) for request in requests] == [
        fcm.OAUTH_URL,
        FCM_URL,
        fcm.OAUTH_URL,
        FCM_URL,
    ]
    assert fcm._cache_key != previous_digest
    assertion = parse_qs(requests[2].content.decode())["assertion"][0]
    assert jwt.get_unverified_header(assertion)["kid"] == "rotated-synthetic-key-id"


def test_auth_rejection_expires_cache_for_next_attempt_without_disabling_device(
    provider_config, monkeypatch
):
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if str(request.url) == fcm.OAUTH_URL:
            return oauth_response()
        if len(calls) == 2:
            return response(401, {"error": {"status": "UNAUTHENTICATED"}})
        return response(200, {"name": MESSAGE_NAME})

    with transport(monkeypatch, handler):
        with pytest.raises(fcm.PushProviderError) as error:
            fcm.send(DEVICE_TOKEN, uuid4())
        assert error.value.retryable and not error.value.invalid_token
        assert fcm.send(DEVICE_TOKEN, uuid4()) == MESSAGE_NAME
    assert calls == [fcm.OAUTH_URL, FCM_URL, fcm.OAUTH_URL, FCM_URL]


def test_configuration_helper_reads_only_explicit_values(provider_config, settings, monkeypatch):
    settings.PUSH_ENABLED = False
    settings.FCM_SERVICE_ACCOUNT_FILE = "/does-not-exist"
    monkeypatch.setattr(
        fcm.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network client")
    )
    config = fcm.validate_configuration(PROJECT, str(provider_config), 3600)
    assert config.project == PROJECT and config.ttl == 3600
    assert "private_key" not in repr(config) and "BEGIN PRIVATE KEY" not in repr(config)


def test_oversized_secret_is_rejected_before_transport(provider_config, monkeypatch):
    provider_config.write_bytes(b"x" * (64 * 1024 + 1))
    monkeypatch.setattr(
        fcm.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network client")
    )
    with pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert error.value.code == "push_configuration_invalid"


def test_streaming_deadline_stops_slow_provider_even_below_byte_limit(provider_config, monkeypatch):
    clock = [0]
    monkeypatch.setattr(fcm.time, "monotonic", lambda: clock[0])

    class SlowStream(httpx.SyncByteStream):
        def __iter__(self):
            clock[0] += 5
            yield b'{"name":"ignored"}'
            pytest.fail("The response must stop before consuming more slow chunks.")

    def handler(request):
        if str(request.url) == fcm.OAUTH_URL:
            return oauth_response()
        return httpx.Response(200, stream=SlowStream())

    with transport(monkeypatch, handler), pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert error.value.code == "push_transport_failed" and error.value.retryable


@pytest.mark.django_db
def test_send_rejects_network_io_inside_transaction(provider_config, monkeypatch):
    monkeypatch.setattr(
        fcm.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network client")
    )
    with transaction.atomic(), pytest.raises(RuntimeError, match="outside database transactions"):
        fcm.send(DEVICE_TOKEN, uuid4())


def test_disabled_configuration_never_opens_transport(settings, monkeypatch):
    settings.PUSH_ENABLED = False
    monkeypatch.setattr(
        fcm.httpx, "Client", lambda **kwargs: pytest.fail("Unexpected network client")
    )
    with pytest.raises(fcm.PushProviderError) as error:
        fcm.send(DEVICE_TOKEN, uuid4())
    assert error.value.code == "push_not_configured"
    assert not error.value.retryable and not error.value.invalid_token
