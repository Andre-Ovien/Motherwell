import logging
from unittest.mock import Mock, patch

import pytest
import redis
from django.test import override_settings
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.views import APIView

from core.logging import SafeLogFilter
from core.throttling import AuthThrottle, ThrottleUnavailable


@pytest.mark.django_db
def test_api_is_private_uncacheable_and_rejects_oversized_body():
    client = APIClient()
    response = client.get("/api/v1/auth/me/")
    assert response.status_code in {401, 403}
    assert response["Cache-Control"] == "no-store, private"
    assert response["X-Request-ID"]
    response = client.post("/api/v1/auth/login/", {"password": "x" * 70_000}, format="json")
    assert response.status_code == 413


def test_auth_rate_limit_failure_is_closed_and_forwarded_ip_is_untrusted():
    request = APIRequestFactory().post(
        "/api/login/",
        {"email": "TEST@example.test"},
        format="json",
        REMOTE_ADDR="192.0.2.1",
        HTTP_X_FORWARDED_FOR="1.2.3.4",
    )
    from rest_framework.parsers import JSONParser
    from rest_framework.request import Request

    request = Request(request, parsers=[JSONParser()])
    throttle = AuthThrottle()
    identities = throttle.identities(request)
    assert "ip:192.0.2.1" in identities and "ip:1.2.3.4" not in identities
    with (
        override_settings(THROTTLE_ENABLED=True),
        patch("core.throttling.throttle_client") as client,
    ):
        client.return_value.eval.side_effect = redis.ConnectionError("sensitive diagnostic")
        with pytest.raises(ThrottleUnavailable):
            throttle.allow_request(request, None)


def test_framework_logging_strips_sql_urls_and_exception_values():
    record = logging.LogRecord(
        "django.request", logging.ERROR, "", 0, "private@example.test /reset?token=secret", (), None
    )
    record.exc_text = "sensitive stack"
    SafeLogFilter().filter(record)
    assert "secret" not in record.getMessage()
    assert record.exc_text is None


def test_unexpected_errors_do_not_disclose_internal_details():
    class FailureView(APIView):
        authentication_classes = []
        permission_classes = []
        throttle_classes = []

        def get(self, request):
            raise RuntimeError("sensitive health record text")

    response = FailureView.as_view()(APIRequestFactory().get("/api/test/"))
    assert response.status_code == 500
    assert "sensitive" not in str(response.data)


def test_auth_limiter_uses_atomic_bounded_redis_operations():
    from rest_framework.parsers import JSONParser
    from rest_framework.request import Request

    request = Request(
        APIRequestFactory().post("/", {"email": "private@example.test"}, format="json"),
        parsers=[JSONParser()],
    )
    fake = Mock()
    fake.eval.return_value = 11
    with (
        override_settings(THROTTLE_ENABLED=True),
        patch("core.throttling.throttle_client", return_value=fake),
    ):
        assert AuthThrottle().allow_request(request, None) is False
    assert fake.eval.call_count == 2
    for call in fake.eval.call_args_list:
        assert "private@example.test" not in str(call)


@pytest.mark.django_db
def test_non_object_auth_body_is_rejected_without_a_server_error():
    with override_settings(THROTTLE_ENABLED=True):
        response = APIClient().post("/api/v1/auth/login/", ["invalid"], format="json")
    assert response.status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize(
    "raw",
    [
        '{"email":"first@example.test","email":"second@example.test"}',
        '{"nested":' + "[" * 100 + "0" + "]" * 100 + "}",
        '{"nested":' + "[" * 2000 + "0" + "]" * 2000 + "}",
        '{"value":NaN}',
    ],
)
def test_ambiguous_or_pathological_json_gets_a_controlled_error(raw):
    response = APIClient().post("/api/v1/auth/login/", raw, content_type="application/json")
    assert response.status_code == 400


@pytest.mark.django_db
@pytest.mark.parametrize(
    "role,expected", [("member", 403), ("care", 403), ("clinical", 403), ("admin", 200)]
)
def test_schema_requires_administrator_role_not_just_staff_flag(role, expected):
    from django.utils import timezone

    from accounts.models import User

    actor = User.objects.create_user(
        email=f"schema-{role}@example.test",
        role=role,
        is_staff=role != "member",
        email_verified_at=timezone.now(),
    )
    client = APIClient()
    client.force_authenticate(actor)
    assert client.get("/api/v1/schema/").status_code == expected
