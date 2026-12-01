import ssl
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

from core.public_urls import staff_origin

from .base import *

if env.bool("MESSAGING_ALLOW_SERVER_READABLE_LEGACY", default=False):
    raise ImproperlyConfigured(
        "Server-readable legacy message writes cannot be enabled in production."
    )

if len(SECRET_KEY) < 50 or any(
    word in SECRET_KEY.lower() for word in ("local-only", "tests-only", "change-me")
):
    raise ImproperlyConfigured(
        "A unique production DJANGO_SECRET_KEY of at least 50 characters is required."
    )
if DATA_ENCRYPTION_KEY == "N3Gxr3AetR8zm9XSMsnE_hG-0g9eLtl1DfeAOxMp3bM=":
    raise ImproperlyConfigured("A unique production DATA_ENCRYPTION_KEY is required.")
Fernet(DATA_ENCRYPTION_KEY.encode())
if not ALLOWED_HOSTS or any(host in {"*", "localhost", "127.0.0.1"} for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Explicit production hostnames are required.")
if not PUBLIC_APP_URL.startswith("https://") or "example.invalid" in PUBLIC_APP_URL:
    raise ImproperlyConfigured("An HTTPS PUBLIC_APP_URL is required.")
try:
    staff_origin(PUBLIC_STAFF_URL, ALLOWED_HOSTS)
except ValueError:
    raise ImproperlyConfigured(
        "An HTTPS PUBLIC_STAFF_URL on an explicit allowed hostname is required."
    ) from None
if "example.invalid" in DEFAULT_FROM_EMAIL:
    raise ImproperlyConfigured("A production DEFAULT_FROM_EMAIL is required.")
DATABASES["default"]["OPTIONS"]["sslmode"] = "verify-full"
DATABASES["default"]["OPTIONS"]["sslrootcert"] = env("DB_SSL_ROOT_CERT")
if DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Production requires PostgreSQL.")
if not 1 <= DATABASES["default"]["OPTIONS"]["pool"]["max_size"] <= 20:
    raise ImproperlyConfigured("DB_POOL_MAX_SIZE must be between 1 and 20.")
for url in (REDIS_URL, CELERY_BROKER_URL):
    parsed = urlsplit(url)
    if parsed.scheme != "rediss" or not parsed.hostname or parsed.query:
        raise ImproperlyConfigured("Production Redis requires rediss URLs without query overrides.")
CELERY_BROKER_USE_SSL = {"ssl_cert_reqs": ssl.CERT_REQUIRED, "ssl_check_hostname": True}
if REDIS_CA_CERTS:
    CELERY_BROKER_USE_SSL["ssl_ca_certs"] = REDIS_CA_CERTS

if VIDEO_ENABLED:
    video_url = urlsplit(LIVEKIT_URL)
    if (
        video_url.scheme != "wss"
        or not video_url.hostname
        or not video_url.hostname.endswith(".livekit.cloud")
        or video_url.username
        or video_url.password
        or video_url.query
        or video_url.fragment
        or video_url.path not in {"", "/"}
        or video_url.port not in {None, 443}
        or not LIVEKIT_API_KEY
        or len(LIVEKIT_API_SECRET) < 32
        or not 30 <= VIDEO_TOKEN_TTL_SECONDS <= 120
    ):
        raise ImproperlyConfigured(
            "Video requires verified LiveKit Cloud configuration and a 30-120 second token lifetime."
        )

if PUSH_ENABLED:
    from notifications.providers.fcm import PushProviderError, validate_configuration

    try:
        validate_configuration(FCM_PROJECT_ID, FCM_SERVICE_ACCOUNT_FILE, FCM_PUSH_TTL_SECONDS)
    except PushProviderError:
        raise ImproperlyConfigured(
            "Push requires valid FCM project and service-account configuration."
        ) from None
