from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import UUIDModel


class ResourcePublication(UUIDModel):
    country = models.CharField(max_length=2)
    version = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    policy = models.JSONField()
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    published_at = models.DateTimeField(null=True)
    review_due_at = models.DateTimeField()
    is_current = models.BooleanField(default=False)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["country", "version"], name="support_country_version_unique"
            ),
            models.UniqueConstraint(
                fields=["country"], condition=Q(is_current=True), name="support_one_current_country"
            ),
            models.CheckConstraint(condition=Q(country="US"), name="support_initial_market_us"),
            models.CheckConstraint(condition=Q(version__gte=1), name="support_positive_version"),
            models.CheckConstraint(
                condition=Q(is_current=False) | Q(published_at__isnull=False),
                name="support_current_is_published",
            ),
            models.CheckConstraint(
                condition=Q(published_at__isnull=True)
                | Q(review_due_at__gt=models.F("published_at")),
                name="support_review_after_publication",
            ),
        ]


class SupportResource(UUIDModel):
    class Kind(models.TextChoices):
        EMERGENCY = "emergency", "Emergency assistance"
        CRISIS = "crisis", "Crisis support"
        EMERGENCY_DEPARTMENT = "emergency_department", "Emergency department"
        CRISIS_SERVICE = "crisis_service", "Regional crisis service"

    publication = models.ForeignKey(
        ResourcePublication, on_delete=models.PROTECT, related_name="resources", db_index=False
    )
    resource_key = models.SlugField(max_length=64)
    kind = models.CharField(max_length=24, choices=Kind.choices)
    name = models.CharField(max_length=200)
    description = models.CharField(max_length=3000, blank=True)
    call_number = models.CharField(max_length=32, blank=True)
    sms_number = models.CharField(max_length=32, blank=True)
    chat_url = models.URLField(max_length=1000, blank=True)
    website_url = models.URLField(max_length=1000, blank=True)
    verification_source_url = models.URLField(max_length=1000)
    region = models.CharField(max_length=16, blank=True)
    locality = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=16, blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["publication", "resource_key"], name="support_resource_key_unique"
            ),
            models.CheckConstraint(
                condition=Q(
                    kind__in=["emergency", "crisis", "emergency_department", "crisis_service"]
                ),
                name="support_valid_kind",
            ),
            models.CheckConstraint(
                condition=~Q(call_number="")
                | ~Q(sms_number="")
                | ~Q(chat_url="")
                | ~Q(website_url=""),
                name="support_resource_contact_required",
            ),
        ]
        indexes = [
            models.Index(
                fields=["publication", "region", "locality"], name="support_location_lookup"
            )
        ]
