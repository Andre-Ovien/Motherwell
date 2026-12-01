import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.test import override_settings
from rest_framework.test import APIRequestFactory

from core.throttling import client_ip


def test_proxy_client_identity_requires_explicit_trust_and_single_valid_ip():
    request = APIRequestFactory().get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_REAL_IP="192.0.2.5")
    assert client_ip(request) == "127.0.0.1"
    with override_settings(TRUSTED_PROXY_IPS=["127.0.0.1"]):
        assert client_ip(request) == "192.0.2.5"
        request.META["HTTP_X_REAL_IP"] = "192.0.2.5, 192.0.2.6"
        assert client_ip(request) == "127.0.0.1"


def _production_environment():
    return {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
        "DATA_ENCRYPTION_KEY": Fernet.generate_key().decode(),
        "DATABASE_URL": "postgresql://app:unused@database.example.test/motherwell",
        "DB_SSL_ROOT_CERT": "/mounted/ca.pem",
        "REDIS_URL": "rediss://cache.example.test:6379/0",
        "CELERY_BROKER_URL": "rediss://cache.example.test:6379/1",
        "DJANGO_ALLOWED_HOSTS": "api.example.test",
        "PUBLIC_APP_URL": "https://app.example.test",
        "PUBLIC_STAFF_URL": "https://api.example.test",
        "DEFAULT_FROM_EMAIL": "noreply@example.test",
        "VIDEO_ENABLED": "false",
        "LIVEKIT_URL": "",
        "LIVEKIT_API_KEY": "",
        "LIVEKIT_API_SECRET": "",
        "VIDEO_TOKEN_TTL_SECONDS": "120",
        "PUSH_ENABLED": "false",
        "FCM_PROJECT_ID": "",
        "FCM_SERVICE_ACCOUNT_FILE": "",
        "FCM_PUSH_TTL_SECONDS": "3600",
    }


def test_production_settings_pass_deployment_checks_without_network_access():
    result = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=Path(__file__).resolve().parents[1],
        env=_production_environment(),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_render_health_probe_reaches_application_without_https_redirect():
    program = """
import django
from django.test import Client
from unittest.mock import patch

django.setup()
client = Client(HTTP_HOST="api.example.test")
with patch("core.views.connection") as database, patch("core.views.throttle_client") as redis:
    assert client.get("/health/ready/").status_code == 200
    database.cursor.assert_called_once()
    redis.return_value.ping.assert_called_once()
    redis.return_value.ping.side_effect = ConnectionError
    assert client.get("/health/ready/").status_code == 503
assert client.get("/staff/").status_code == 301
"""
    result = subprocess.run(
        [sys.executable, "-c", program],
        cwd=Path(__file__).resolve().parents[1],
        env={
            **_production_environment(),
            "DJANGO_SETTINGS_MODULE": "config.settings.render",
            "TRUST_HTTPS_PROXY": "true",
        },
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_production_cannot_disable_redis_certificate_verification_through_url():
    env = _production_environment()
    env["REDIS_URL"] += "?ssl_cert_reqs=none"
    result = subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode != 0
    assert "without query overrides" in result.stderr


@pytest.mark.parametrize(
    ("overrides", "valid"),
    [
        ({}, True),
        ({"LIVEKIT_URL": "ws://project.livekit.cloud"}, False),
        ({"LIVEKIT_URL": "wss://project.livekit.cloud.attacker.test"}, False),
        ({"LIVEKIT_URL": "wss://credential@project.livekit.cloud"}, False),
        ({"LIVEKIT_URL": "wss://project.livekit.cloud?redirect=example.test"}, False),
        ({"LIVEKIT_URL": "wss://project.livekit.cloud/other"}, False),
        ({"LIVEKIT_URL": "wss://project.livekit.cloud:8443"}, False),
        ({"LIVEKIT_API_KEY": ""}, False),
        ({"LIVEKIT_API_SECRET": "short-secret"}, False),
        ({"VIDEO_TOKEN_TTL_SECONDS": "29"}, False),
        ({"VIDEO_TOKEN_TTL_SECONDS": "121"}, False),
    ],
)
def test_production_video_requires_cloud_endpoint_credentials_and_short_tokens(overrides, valid):
    env = {
        **_production_environment(),
        "VIDEO_ENABLED": "true",
        "LIVEKIT_URL": "wss://synthetic.livekit.cloud",
        "LIVEKIT_API_KEY": "synthetic-key",
        "LIVEKIT_API_SECRET": secrets.token_urlsafe(32),
        **overrides,
    }
    result = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if valid:
        assert result.returncode == 0, result.stdout + result.stderr
    else:
        assert result.returncode != 0
        assert "Video requires verified LiveKit Cloud configuration" in result.stderr


def test_enabled_push_validates_fixed_project_credentials_at_startup_without_network(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    info = {
        "type": "service_account",
        "project_id": "synthetic-project",
        "client_email": "sender@synthetic-project.iam.gserviceaccount.com",
        "private_key_id": "synthetic-key-id",
        "private_key": key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode(),
        "token_uri": "https://oauth2.googleapis.com/token",
    }
    secret_file = tmp_path / "synthetic-service-account.json"
    secret_file.write_text(json.dumps(info))
    env = {
        **_production_environment(),
        "PUSH_ENABLED": "true",
        "FCM_PROJECT_ID": info["project_id"],
        "FCM_SERVICE_ACCOUNT_FILE": str(secret_file),
    }

    def check():
        return subprocess.run(
            [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )

    valid = check()
    assert valid.returncode == 0, valid.stdout + valid.stderr
    info["token_uri"] = "https://attacker.example.test/token"
    secret_file.write_text(json.dumps(info))
    rejected = check()
    assert rejected.returncode != 0
    assert "Push requires valid FCM project" in rejected.stderr
    assert info["private_key"] not in rejected.stderr
