from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parents[2]
env = environ.Env()
SECRET_KEY = env("DJANGO_SECRET_KEY")
DATA_ENCRYPTION_KEY = env("DATA_ENCRYPTION_KEY")
# Blank disables the private Messages authorization bridge. This is an
# independent service-to-service secret, never a mobile app configuration value.
MESSAGING_SERVICE_SHARED_SECRET = env("MESSAGING_SERVICE_SHARED_SECRET", default="")
DASHBOARD_MESSAGES_RELAY_ORIGIN = env("DASHBOARD_MESSAGES_RELAY_ORIGIN", default="")
COMMUNITY_SERVICE_SHARED_SECRET = env("COMMUNITY_SERVICE_SHARED_SECRET", default="")
COMMUNITY_ALLOW_LEGACY_CONTENT_API = env.bool("COMMUNITY_ALLOW_LEGACY_CONTENT_API", default=False)
COMMUNITY_STAFF_ORIGIN = env("COMMUNITY_STAFF_ORIGIN", default="")
COMMUNITY_STAFF_ALLOWED_ORIGINS = env.list("COMMUNITY_STAFF_ALLOWED_ORIGINS", default=[])
# New care messages must use the separate endpoint-encrypted transport. Only
# isolated tests or explicit synthetic local compatibility checks opt in below.
MESSAGING_ALLOW_SERVER_READABLE_LEGACY = False
DEBUG = False
LOCAL_DEVELOPMENT = False
DEVELOPMENT_TERMINAL_VERIFICATION_CODES = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "drf_spectacular",
    "core",
    "accounts",
    "enrollment",
    "messaging",
    "wellness",
    "crisis",
    "support_resources",
    "community",
    "community_sessions",
    "video",
    "care_continuity",
    "programs",
    "notifications",
    "staff_dashboard",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "core.middleware.RequestSafetyMiddleware",
    "core.community_boundary.CommunityContentBoundaryMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "staff_dashboard.middleware.StaffSessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
AUTH_USER_MODEL = "accounts.User"
MEMBER_APPLE_CLIENT_ID = env("MEMBER_APPLE_CLIENT_ID", default="")
MEMBER_GOOGLE_CLIENT_ID = env("MEMBER_GOOGLE_CLIENT_ID", default="")
WEB_ACCOUNT_DELETION_ENABLED = env.bool("WEB_ACCOUNT_DELETION_ENABLED", default=False)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = 3600
DATABASES = {"default": env.db("DATABASE_URL")}
DATABASES["default"].update(
    {
        "CONN_MAX_AGE": 0,
        "CONN_HEALTH_CHECKS": True,
        "DISABLE_SERVER_SIDE_CURSORS": True,
        "ATOMIC_REQUESTS": False,
    }
)
DATABASES["default"].setdefault("OPTIONS", {}).update(
    {
        "connect_timeout": 5,
        "options": "-c statement_timeout=10000 -c lock_timeout=3000 -c idle_in_transaction_session_timeout=15000",
        "pool": {
            "min_size": 0,
            "max_size": env.int("DB_POOL_MAX_SIZE", default=5),
            "timeout": 5,
            "max_idle": 60,
            "max_lifetime": 1800,
        },
    }
)
REDIS_URL = env("REDIS_URL", default="redis://127.0.0.1:6379/0")
REDIS_CA_CERTS = env("REDIS_CA_CERTS", default=None)
TRUSTED_PROXY_IPS = env.list("TRUSTED_PROXY_IPS", default=[])
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_TASK_IGNORE_RESULT = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_POOL_LIMIT = 5
CELERY_BROKER_CONNECTION_TIMEOUT = 5
CELERY_BROKER_TRANSPORT_OPTIONS = {
    "visibility_timeout": 180,
    "socket_timeout": 5,
    "socket_connect_timeout": 5,
}
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_WORKER_MAX_TASKS_PER_CHILD = 500
CELERY_WORKER_MAX_MEMORY_PER_CHILD = 256_000
CELERY_TASK_SOFT_TIME_LIMIT = 45
CELERY_TASK_TIME_LIMIT = 60
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_BEAT_SCHEDULE = {
    "outbox": {"task": "core.tasks.dispatch_outbox", "schedule": 10.0},
    "maintenance": {"task": "core.tasks.cleanup_expired_records", "schedule": 3600.0},
    "session_expiry": {"task": "community_sessions.tasks.expire_sessions", "schedule": 60.0},
    "session_reminders": {
        "task": "community_sessions.tasks.queue_session_reminders",
        "schedule": 60.0,
    },
    "video_operations": {"task": "video.tasks.process_video_operations", "schedule": 10.0},
    "video_reconciliation": {"task": "video.tasks.reconcile_video_eligibility", "schedule": 30.0},
    "push_delivery": {"task": "notifications.tasks.dispatch_push", "schedule": 10.0},
}
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.authentication.BearerAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.BoundedCursorPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_PARSER_CLASSES": ["core.parsers.BoundedObjectJSONParser"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["core.throttling.APIThrottle"],
    "EXCEPTION_HANDLER": "core.exceptions.exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
    "UNAUTHENTICATED_USER": None,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "MotherWell API",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["core.permissions.IsAdministrator"],
    "ENUM_NAME_OVERRIDES": {
        "EnrollmentStatusEnum": "enrollment.models.Enrollment.Status",
        "AccountClosureStatusEnum": "accounts.models.AccountClosureRequest.Status",
        "ConversationStatusEnum": "messaging.models.Conversation.Status",
        "ConversationCategoryEnum": "messaging.models.Conversation.Category",
        "UserRoleEnum": "accounts.models.User.Role",
        "WellnessReviewStatusEnum": "wellness.models.CheckIn.ReviewStatus",
        "ConcernStatusEnum": "crisis.models.Concern.Status",
        "ConcernPriorityEnum": "crisis.models.Concern.Priority",
        "ConcernOriginEnum": "crisis.models.Concern.Origin",
        "ConcernActionEnum": "crisis.models.ConcernEvent.Action",
        "ConcernFollowUpKindEnum": "crisis.models.ConcernEvent.FollowUpKind",
        "CommunityPostStatusEnum": "community.models.CommunityPost.Status",
        "CommunityReportTargetEnum": "community.models.CommunityReport.Target",
        "CommunityReportStatusEnum": "community.models.CommunityReport.Status",
        "CommunitySessionStatusEnum": "community_sessions.models.CommunitySession.Status",
        "SessionMediaModeEnum": "community_sessions.models.CommunitySession.MediaMode",
        "SessionRegistrationStatusEnum": "community_sessions.models.SessionRegistration.Status",
        "VideoRoomStatusEnum": "video.models.VideoRoom.Status",
        "VideoAdmissionStatusEnum": "video.models.VideoAdmission.Status",
        "VideoOperationStatusEnum": "video.models.VideoOperation.Status",
        "VideoOperationActionEnum": "video.models.VideoOperation.Action",
        "ProgramContentStatusEnum": "programs.models.ContentRecord.Status",
        "ProgramContentActionEnum": ["update", "publish", "withdraw"],
    },
}
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 100
FILE_UPLOAD_MAX_MEMORY_SIZE = 16 * 1024
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"
SESSION_COOKIE_NAME = "motherwell_staff_session"
SESSION_COOKIE_PATH = "/staff/"
SESSION_ENGINE = "django.contrib.sessions.backends.db"
CSRF_FAILURE_VIEW = "staff_dashboard.views.csrf_failure"
STAFF_IDLE_TIMEOUT_SECONDS = 1200
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "no-referrer"
X_FRAME_OPTIONS = "DENY"
SECURE_SSL_REDIRECT = True
if env.bool("TRUST_HTTPS_PROXY", default=False):
    # Only enable behind a network-restricted proxy that overwrites this header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_TIMEOUT = 5
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@example.invalid")
PUBLIC_APP_URL = env("PUBLIC_APP_URL", default="https://example.invalid")
PUBLIC_STAFF_URL = env("PUBLIC_STAFF_URL", default="")
IDEMPOTENCY_RETENTION_SECONDS = 24 * 3600
IDEMPOTENCY_RESPONSE_MAX_BYTES = 64 * 1024
VIDEO_ENABLED = env.bool("VIDEO_ENABLED", default=False)
SPACES_REGIONAL_DISCOVERY_ENABLED = env.bool("SPACES_REGIONAL_DISCOVERY_ENABLED", default=True)
LIVEKIT_URL = env("LIVEKIT_URL", default="")
LIVEKIT_API_KEY = env("LIVEKIT_API_KEY", default="")
LIVEKIT_API_SECRET = env("LIVEKIT_API_SECRET", default="")
VIDEO_TOKEN_TTL_SECONDS = env.int("VIDEO_TOKEN_TTL_SECONDS", default=120)
PUSH_ENABLED = env.bool("PUSH_ENABLED", default=False)
FCM_PROJECT_ID = env("FCM_PROJECT_ID", default="")
FCM_SERVICE_ACCOUNT_FILE = env("FCM_SERVICE_ACCOUNT_FILE", default="")
FCM_PUSH_TTL_SECONDS = env.int("FCM_PUSH_TTL_SECONDS", default=3600)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"safe": {"()": "core.logging.SafeLogFilter"}},
    "formatters": {"safe": {"format": "{asctime} {levelname} {name} {message}", "style": "{"}},
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "safe", "filters": ["safe"]}
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.server": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
        "django.db.backends": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# Recording destinations and Apple push credentials belong to the deployment environment.
MOTHERWELL_CONTINUITY_SITE = "care_continuity.site.MotherWellSite"
MOTHERWELL_RECORDING_S3 = env.json("MOTHERWELL_RECORDING_S3", default={})
MOTHERWELL_VOIP_APNS = env.json("MOTHERWELL_VOIP_APNS", default={})
MOTHERWELL_LOCAL_RECORDING = False
CELERY_BEAT_SCHEDULE["care_calls"] = {"task": "care_continuity.tasks.reconcile", "schedule": 4.0}
