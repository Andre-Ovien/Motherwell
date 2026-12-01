from django.conf import settings
from django.db import models
from django.db.models import Q

from core.models import UUIDModel


class CommunityModerator(UUIDModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="community_moderator"
    )
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(version__gte=1), name="community_moderator_version")
        ]


class CommunityRestriction(UUIDModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="community_restriction"
    )
    is_suspended = models.BooleanField(default=False)
    suspended_until = models.DateTimeField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(version__gte=1), name="community_restriction_version"
            )
        ]


class CommunityParticipation(UUIDModel):
    """Explicit participation preference for the single member community.

    Absence preserves the existing eligibility/guideline-based access contract.
    A retained inactive row records an explicit opt-out; it is not enrollment.
    """

    class LeaveReason(models.TextChoices):
        BREAK = "break", "I’m taking a break"
        TIME = "time", "I don’t use Community often"
        SUPPORT = "support", "I’m not finding the support I need"
        TOPICS = "topics", "The discussions aren’t relevant to me"
        PRIVACY = "privacy", "I have privacy concerns"
        EXPERIENCE = "experience", "I had a negative experience"
        OTHER = "other", "Other"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="community_participation"
    )
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(version__gte=1), name="community_participation_version"
            )
        ]


class CommunityProfile(UUIDModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="community_profile"
    )
    display_name = models.CharField(max_length=60)
    version = models.PositiveIntegerField(default=1)

    @staticmethod
    def default_display_name(user_id):
        return f"Member {user_id.hex[:8]}"

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=~Q(display_name=""), name="community_display_name_nonempty"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="community_profile_version"),
        ]


class Guidelines(UUIDModel):
    version = models.PositiveIntegerField(unique=True)
    title = models.CharField(max_length=200)
    content = models.TextField()
    content_sha256 = models.CharField(max_length=64)
    published_at = models.DateTimeField()
    is_current = models.BooleanField(default=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(version__gte=1), name="community_guidelines_version"
            ),
            models.UniqueConstraint(
                fields=["is_current"],
                condition=Q(is_current=True),
                name="community_one_current_guidelines",
            ),
        ]


class GuidelineAcceptance(UUIDModel):
    member = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_acceptances",
        db_index=False,
    )
    guidelines = models.ForeignKey(Guidelines, on_delete=models.PROTECT)
    content_sha256 = models.CharField(max_length=64)
    accepted_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["member", "guidelines"], name="community_guideline_acceptance_unique"
            )
        ]


class CommunityBlock(UUIDModel):
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_blocks_made",
        db_index=False,
    )
    blocked = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_blocks_received",
        db_index=False,
    )
    is_active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["blocker", "blocked"], name="community_block_pair_unique"
            ),
            models.CheckConstraint(
                condition=~Q(blocker=models.F("blocked")), name="community_block_no_self"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="community_block_version"),
        ]
        indexes = [
            models.Index(
                fields=["blocker", "is_active", "blocked"], name="community_block_forward"
            ),
            models.Index(
                fields=["blocked", "is_active", "blocker"], name="community_block_reverse"
            ),
        ]


class CommunityPost(UUIDModel):
    class Status(models.TextChoices):
        VISIBLE = "visible", "Visible"
        REMOVED = "removed", "Removed"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_posts",
        db_index=False,
    )
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    body_ciphertext = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.VISIBLE)
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["author", "submission_id"], name="community_post_submission_unique"
            ),
            models.CheckConstraint(
                condition=Q(status__in=["visible", "removed"]), name="community_post_valid_status"
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="community_post_version"),
        ]
        indexes = [
            models.Index(fields=["status", "-created_at", "-id"], name="community_post_feed"),
            models.Index(fields=["author", "-created_at", "-id"], name="community_post_author"),
        ]


class CommunityComment(UUIDModel):
    post = models.ForeignKey(
        CommunityPost, on_delete=models.PROTECT, related_name="comments", db_index=False
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_comments",
        db_index=False,
    )
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    body_ciphertext = models.TextField()
    status = models.CharField(
        max_length=10, choices=CommunityPost.Status.choices, default=CommunityPost.Status.VISIBLE
    )
    version = models.PositiveIntegerField(default=1)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["author", "submission_id"], name="community_comment_submission_unique"
            ),
            models.CheckConstraint(
                condition=Q(status__in=["visible", "removed"]),
                name="community_comment_valid_status",
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="community_comment_version"),
        ]
        indexes = [
            models.Index(
                fields=["post", "status", "-created_at", "-id"], name="community_comment_page"
            ),
            models.Index(fields=["author", "-created_at", "-id"], name="community_comment_author"),
        ]


class CommunityReport(UUIDModel):
    class Target(models.TextChoices):
        POST = "post", "Post"
        COMMENT = "comment", "Comment"
        MEMBER = "member", "Member"
        SESSION = "session", "Session"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_REVIEW = "in_review", "In review"
        RESOLVED = "resolved", "Resolved"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="community_reports",
        db_index=False,
    )
    submission_id = models.UUIDField()
    payload_digest = models.CharField(max_length=64)
    target_type = models.CharField(max_length=10, choices=Target.choices)
    target_id = models.UUIDField()
    statement_ciphertext = models.TextField()
    snapshot_ciphertext = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    version = models.PositiveIntegerField(default=1)
    resolved_at = models.DateTimeField(null=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "submission_id"], name="community_report_submission_unique"
            ),
            models.CheckConstraint(
                condition=Q(target_type__in=["post", "comment", "member", "session"]),
                name="community_report_target",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["open", "in_review", "resolved"]),
                name="community_report_status",
            ),
            models.CheckConstraint(condition=Q(version__gte=1), name="community_report_version"),
            models.CheckConstraint(
                condition=Q(status="resolved", resolved_at__isnull=False)
                | (~Q(status="resolved") & Q(resolved_at__isnull=True)),
                name="community_report_resolution_time",
            ),
        ]
        indexes = [
            models.Index(fields=["reporter", "-created_at", "-id"], name="community_report_own"),
            models.Index(fields=["status", "-created_at", "-id"], name="community_report_queue"),
        ]


class CommunityEvent(UUIDModel):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=40)
    target_type = models.CharField(max_length=30)
    target_id = models.UUIDField()
    version = models.PositiveIntegerField()
    note_ciphertext = models.TextField(blank=True)

    class Meta(UUIDModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["target_type", "target_id", "version"],
                name="community_event_version_unique",
            )
        ]
        indexes = [
            models.Index(
                fields=["target_type", "target_id", "-created_at", "-id"],
                name="community_event_history",
            )
        ]
