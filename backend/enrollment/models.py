import hashlib

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import UUIDModel

from .questionnaires import validate_questions


class MemberProfile(UUIDModel):
    class PregnancyStatus(models.TextChoices):
        PREGNANT = "pregnant", "Pregnant"
        POSTPARTUM = "postpartum", "Postpartum"

    member = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="member_profile"
    )
    pregnancy_status = models.CharField(max_length=16, choices=PregnancyStatus.choices)
    estimated_delivery_date = models.DateField(null=True, blank=True)
    baby_birth_date = models.DateField(null=True, blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    version = models.PositiveIntegerField(default=1)

    @property
    def postpartum_elapsed(self):
        if self.pregnancy_status != self.PregnancyStatus.POSTPARTUM or not self.baby_birth_date:
            return ""
        days = (timezone.localdate() - self.baby_birth_date).days
        if days < 0:
            return ""
        weeks, days = divmod(days, 7)
        parts = []
        if weeks:
            parts.append(f"{weeks} week{'s' if weeks != 1 else ''}")
        if days or not weeks:
            parts.append(f"{days} day{'s' if days != 1 else ''}")
        return " ".join(parts)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(version__gte=1), name="profile_positive_version"),
            models.CheckConstraint(
                condition=(
                    Q(
                        pregnancy_status="pregnant",
                        estimated_delivery_date__isnull=False,
                        baby_birth_date__isnull=True,
                    )
                    | Q(
                        pregnancy_status="postpartum",
                        estimated_delivery_date__isnull=True,
                        baby_birth_date__isnull=False,
                    )
                ),
                name="profile_pregnancy_dates_consistent",
            ),
        ]


class ConsentDocument(UUIDModel):
    document_key = models.SlugField(max_length=64)
    version = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    content = models.TextField()
    content_sha256 = models.CharField(max_length=64, editable=False)
    is_required = models.BooleanField(default=True)
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    is_current = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["document_key", "version"], name="consent_document_unique_version"
            ),
            models.UniqueConstraint(
                fields=["document_key"],
                condition=Q(is_current=True),
                name="consent_document_one_current_version",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="consent_document_positive_version"
            ),
            models.CheckConstraint(
                condition=Q(is_current=False) | Q(published_at__isnull=False),
                name="consent_current_requires_publication",
            ),
        ]

    def clean(self):
        super().clean()
        if not self.content.strip() or len(self.content) > 100_000:
            raise ValidationError({"content": "Content must contain 1 to 100000 characters."})

    def save(self, *args, **kwargs):
        # Published versions are additionally protected by a PostgreSQL trigger.
        self.content_sha256 = hashlib.sha256(self.content.encode()).hexdigest()
        if self.pk:
            original = type(self).objects.filter(pk=self.pk, published_at__isnull=False).first()
            if original:
                protected = (
                    "document_key",
                    "version",
                    "title",
                    "content",
                    "content_sha256",
                    "is_required",
                    "published_at",
                )
                if any(getattr(original, field) != getattr(self, field) for field in protected):
                    raise ValidationError("Published consent versions cannot be changed.")
        self.clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.published_at is not None:
            raise ValidationError("Published consent versions cannot be deleted.")
        return super().delete(*args, **kwargs)


class EnrollmentQuestionnaire(UUIDModel):
    version = models.PositiveIntegerField(unique=True)
    title = models.CharField(max_length=200)
    questions = models.JSONField(validators=[validate_questions])
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    is_current = models.BooleanField(default=False, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_current"],
                condition=Q(is_current=True),
                name="questionnaire_one_current_version",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="questionnaire_positive_version"
            ),
            models.CheckConstraint(
                condition=Q(is_current=False) | Q(published_at__isnull=False),
                name="questionnaire_current_requires_publication",
            ),
        ]

    def clean(self):
        super().clean()
        validate_questions(self.questions)

    def save(self, *args, **kwargs):
        self.clean()
        if self.pk:
            original = type(self).objects.filter(pk=self.pk, published_at__isnull=False).first()
            if original and any(
                getattr(original, field) != getattr(self, field)
                for field in ("version", "title", "questions", "published_at")
            ):
                raise ValidationError("Published questionnaires cannot be changed.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.published_at is not None:
            raise ValidationError("Published questionnaires cannot be deleted.")
        return super().delete(*args, **kwargs)


class ConsentReceipt(UUIDModel):
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="consent_receipts"
    )
    document = models.ForeignKey(ConsentDocument, on_delete=models.PROTECT, related_name="receipts")
    document_sha256 = models.CharField(max_length=64)
    signature_ciphertext = models.TextField()
    accepted_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["member", "document"], name="consent_receipt_unique_member_document"
            )
        ]
        indexes = [
            models.Index(fields=["member", "-created_at", "-id"], name="receipt_member_cursor_idx")
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Consent evidence is append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Consent evidence is append-only.")


class Enrollment(UUIDModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        SUSPENDED = "suspended", "Suspended"
        COMPLETED = "completed", "Completed"

    member = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="enrollment"
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=1)
    questionnaire = models.ForeignKey(
        EnrollmentQuestionnaire, on_delete=models.PROTECT, null=True, blank=True
    )
    answers_ciphertext = models.TextField(blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(version__gte=1), name="enrollment_positive_version"),
            models.CheckConstraint(
                condition=Q(
                    status__in=["draft", "submitted", "approved", "suspended", "completed"]
                ),
                name="enrollment_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(status="draft")
                | Q(submitted_at__isnull=False, questionnaire__isnull=False),
                name="enrollment_submission_required",
            ),
            models.CheckConstraint(
                condition=~Q(status="approved") | Q(approved_at__isnull=False),
                name="enrollment_approval_timestamp_required",
            ),
        ]
        indexes = [
            models.Index(fields=["-created_at", "-id"], name="enrollment_cursor_idx"),
            models.Index(
                fields=["status", "-created_at", "-id"], name="enrollment_status_cursor_idx"
            ),
        ]


class EnrollmentTransition(UUIDModel):
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="transitions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    from_status = models.CharField(max_length=16, choices=Enrollment.Status.choices)
    to_status = models.CharField(max_length=16, choices=Enrollment.Status.choices)
    version = models.PositiveIntegerField()
    reason_ciphertext = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "version"], name="enrollment_transition_unique_version"
            )
        ]
        indexes = [
            models.Index(
                fields=["enrollment", "-created_at", "-id"], name="transition_enrollment_idx"
            )
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Enrollment history is append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Enrollment history is append-only.")
