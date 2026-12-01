import os

os.environ.setdefault(
    "DJANGO_SECRET_KEY", "tests-only-motherwell-secret-key-never-use-in-production-123456789"
)
os.environ.setdefault("DATA_ENCRYPTION_KEY", "N3Gxr3AetR8zm9XSMsnE_hG-0g9eLtl1DfeAOxMp3bM=")
os.environ.setdefault(
    "DATABASE_URL", "postgresql://motherwell_test@127.0.0.1:55432/motherwell_test"
)

from .base import *  # noqa: E402

ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
PUBLIC_STAFF_URL = "https://testserver"
DATABASES["default"]["OPTIONS"].pop("pool", None)
SECURE_SSL_REDIRECT = False
SECURE_HSTS_SECONDS = 0
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
THROTTLE_ENABLED = False
SPACES_REGIONAL_DISCOVERY_ENABLED = False
# Historical API tests use synthetic fixtures, never the device runtime.
MESSAGING_ALLOW_SERVER_READABLE_LEGACY = True
COMMUNITY_ALLOW_LEGACY_CONTENT_API = True
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES["staticfiles"]["BACKEND"] = "django.contrib.staticfiles.storage.StaticFilesStorage"
MIDDLEWARE = [
    entry for entry in MIDDLEWARE if entry != "whitenoise.middleware.WhiteNoiseMiddleware"
]
