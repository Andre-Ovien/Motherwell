import os

import environ

environ.Env.read_env(".env")
os.environ.setdefault(
    "DJANGO_SECRET_KEY", "local-only-motherwell-change-before-any-shared-environment-123456789"
)
os.environ.setdefault("DATA_ENCRYPTION_KEY", "N3Gxr3AetR8zm9XSMsnE_hG-0g9eLtl1DfeAOxMp3bM=")
os.environ.setdefault(
    "DATABASE_URL", "postgresql://motherwell:motherwell@127.0.0.1:5432/motherwell"
)

from .base import *  # noqa: E402

DEBUG = env.bool("DJANGO_DEBUG", default=True)
LOCAL_DEVELOPMENT = True
WEB_ACCOUNT_DELETION_ENABLED = env.bool("WEB_ACCOUNT_DELETION_ENABLED", default=True)
LOCAL_CARE_REQUEST_STAFF_ID = env("LOCAL_CARE_REQUEST_STAFF_ID", default="")
LOCAL_PASSWORD_DEMO_STAFF_ID = env("LOCAL_PASSWORD_DEMO_STAFF_ID", default="")
LOCAL_PASSWORD_DEMO_ADMIN_ID = env("LOCAL_PASSWORD_DEMO_ADMIN_ID", default="")
LOCAL_REMEMBERED_STAFF_IDS = frozenset(env.list("LOCAL_REMEMBERED_STAFF_IDS", default=[]))
MESSAGING_ALLOW_SERVER_READABLE_LEGACY = env.bool(
    "MESSAGING_ALLOW_SERVER_READABLE_LEGACY", default=False
)
DEVELOPMENT_TERMINAL_VERIFICATION_CODES = env.bool(
    "DEVELOPMENT_TERMINAL_VERIFICATION_CODES", default=False
)
PUBLIC_STAFF_URL = PUBLIC_STAFF_URL or "http://localhost:8000"
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
development_email_directory = env("DEVELOPMENT_EMAIL_DIRECTORY", default="")
if development_email_directory:
    # Private, ignored local inbox for web-reset delivery tests. Production
    # settings never read this option and continue to require SMTP delivery.
    EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    EMAIL_FILE_PATH = development_email_directory

MOTHERWELL_LOCAL_RECORDING = env.bool(
    "MOTHERWELL_LOCAL_RECORDING", default=not bool(MOTHERWELL_RECORDING_S3)
)
MOTHERWELL_LOCAL_RECORDING_DIR = BASE_DIR / ".local" / "recordings"
