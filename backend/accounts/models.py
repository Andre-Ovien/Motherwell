import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.contrib.postgres.indexes import OpClass
from django.db import models
from django.db.models.functions import Lower, Trim, Upper
from django.utils import timezone

from core.models import UUIDModel


class UserManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        return super().normalize_email(email).strip().lower()

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", "admin")
        extra_fields.setdefault("email_verified_at", timezone.now())
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("A superuser must have staff and superuser privileges.")
        if extra_fields["role"] != "admin":
            raise ValueError("A superuser must have the administrator role.")
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, UUIDModel):
    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        CARE = "care", "Care team"
        CLINICAL = "clinical", "Clinical personnel"
        ADMIN = "admin", "Administrator"

    email = models.EmailField(max_length=254, unique=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.MEMBER)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    profile_version = models.PositiveIntegerField(default=0)
    dashboard_hidden_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        indexes = [
            models.Index(fields=["role", "-created_at", "-id"], name="accounts_directory_role"),
            models.Index(OpClass(Upper("email"), "text_pattern_ops"), name="accounts_email_prefix"),
            models.Index(
                OpClass(Upper("first_name"), "text_pattern_ops"), name="accounts_first_prefix"
            ),
            models.Index(
                OpClass(Upper("last_name"), "text_pattern_ops"), name="accounts_last_prefix"
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(email=Lower("email")) & models.Q(email=Trim("email")),
                name="accounts_user_email_canonical",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=["member", "care", "clinical", "admin"]),
                name="accounts_user_valid_role",
            ),
            models.CheckConstraint(
                condition=models.Q(is_staff=False) | ~models.Q(role="member"),
                name="accounts_member_not_staff",
            ),
            models.CheckConstraint(
                condition=models.Q(is_superuser=False)
                | (models.Q(is_staff=True) & models.Q(role="admin")),
                name="accounts_superuser_is_admin",
            ),
        ]

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email(self.email)
        super().save(*args, **kwargs)

    def __str__(self):
        return str(self.pk)

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name


class MemberProfilePhoto(models.Model):
    member = models.OneToOneField(
        User, on_delete=models.CASCADE, primary_key=True, related_name="profile_photo"
    )
    ciphertext = models.TextField(editable=False)


class MemberIdentityProvider(models.TextChoices):
    APPLE = "apple", "Apple"
    GOOGLE = "google", "Google"


class MemberExternalIdentity(UUIDModel):
    member = models.ForeignKey(User, on_delete=models.CASCADE, related_name="external_identities")
    provider = models.CharField(max_length=10, choices=MemberIdentityProvider.choices)
    subject = models.CharField(max_length=255)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "subject"], name="acct_external_subject"),
            models.CheckConstraint(
                condition=models.Q(provider__in=MemberIdentityProvider.values)
                & ~models.Q(subject=""),
                name="acct_external_identity_valid",
            ),
        ]


class MemberSignInChallenge(UUIDModel):
    provider = models.CharField(max_length=10, choices=MemberIdentityProvider.choices)
    nonce_digest = models.CharField(max_length=64, editable=False)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(provider__in=MemberIdentityProvider.values),
                name="acct_external_challenge_provider",
            ),
        ]


class CareAssignment(UUIDModel):
    member = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="staff_assignments", db_index=False
    )
    staff = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="care_assignments", db_index=False
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["member", "staff"], name="accounts_unique_care_assignment"
            ),
            models.CheckConstraint(
                condition=~models.Q(member=models.F("staff")),
                name="accounts_no_self_assignment",
            ),
        ]
        indexes = [
            models.Index(fields=["staff", "is_active", "member"]),
            models.Index(fields=["member", "is_active"]),
        ]


class MemberMessagingDevice(models.Model):
    """Immutable messaging keys. The historical member column identifies the owning account."""

    member = models.ForeignKey(User, on_delete=models.CASCADE, related_name="messaging_devices")
    device_id = models.CharField(max_length=128)
    ed25519 = models.CharField(max_length=43)
    curve25519 = models.CharField(max_length=43)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["member", "device_id"], name="member_chat_device_once")
        ]


class AuthSession(UUIDModel):
    class Channel(models.TextChoices):
        API = "api", "API"
        BROWSER = "browser", "Staff browser"

    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.API)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="auth_sessions", db_index=False
    )
    access_digest = models.CharField(max_length=64, unique=True, editable=False)
    refresh_digest = models.CharField(max_length=64, unique=True, editable=False)
    access_expires_at = models.DateTimeField()
    refresh_expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    mfa_verified_at = models.DateTimeField(null=True, blank=True)
    local_password_login = models.BooleanField(default=False, db_default=False)

    class Meta:
        indexes = [
            models.Index(fields=["user", "revoked_at", "-created_at"]),
            models.Index(fields=["refresh_expires_at"]),
            models.Index(
                fields=["revoked_at"],
                condition=models.Q(revoked_at__isnull=False),
                name="acct_revoked_session_cleanup",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(channel__in=["api", "browser"]), name="accounts_session_channel"
            ),
            models.CheckConstraint(
                condition=models.Q(access_expires_at__lte=models.F("refresh_expires_at")),
                name="accounts_access_within_refresh",
            ),
        ]


class MFADevice(UUIDModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="mfa_device")
    secret_ciphertext = models.TextField(editable=False)
    last_used_step = models.BigIntegerField(default=-1)
    confirmed_at = models.DateTimeField(null=True, blank=True)


class MFAChallenge(UUIDModel):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="mfa_challenges", db_index=False
    )
    token_digest = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(attempts__lte=5), name="accounts_mfa_attempts_bounded"
            )
        ]
        indexes = [models.Index(fields=["user", "consumed_at"])]


class EmailVerificationChallenge(UUIDModel):
    """One bounded, rotating code window per account; never a plaintext code."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="email_verification_challenge"
    )
    generation = models.UUIDField(default=uuid.uuid4, editable=False)
    code_digest = models.CharField(max_length=64, editable=False)
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_sent_at = models.DateTimeField()
    window_started_at = models.DateTimeField()
    sends_in_window = models.PositiveSmallIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(attempts__lte=5), name="accounts_email_attempts_bounded"
            ),
            models.CheckConstraint(
                condition=models.Q(sends_in_window__gte=1, sends_in_window__lte=5),
                name="accounts_email_sends_bounded",
            ),
        ]


# Imported here so Django registers these models with the accounts application.
from .privacy_models import AccountClosureEvent, AccountClosureRequest  # noqa: E402, F401
