from uuid import UUID

from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_GET

from accounts.models import User
from community.models import CommunityReport
from crisis.models import Concern
from enrollment.models import Enrollment
from messaging.models import Conversation
from programs.models import Announcement, ProgramPublication
from wellness.models import CheckIn

from .common import capabilities, dashboard_member_ids, render_page, staff_required
from .messages_delegation import browser_binding
from .personal_mood_context import personal_mood_context


@require_GET
@staff_required
def home(request):
    caps = capabilities(request.user)
    context = {"capabilities": caps}
    if request.GET.get("member") and not caps["can_care"]:
        raise Http404
    if caps["can_care"]:
        members = dashboard_member_ids(request.user)
        enrollments = Enrollment.objects.filter(member_id__in=members, status="submitted")
        checkins = CheckIn.objects.filter(member_id__in=members).exclude(review_status="reviewed")
        concerns = Concern.objects.filter(member_id__in=members).exclude(status="closed")
        context["enrollment_pending"] = enrollments.count()
        context["checkins_pending"] = checkins.count()
        context["concerns_open"] = concerns.count()
        context["conversations_open"] = Conversation.objects.filter(
            member_id__in=members, status="open"
        ).count()
        # Each source is bounded before merging. These are actual outstanding
        # records, never a combined clinical timeline or an unscoped member list.
        tasks = []
        sources = (
            (
                concerns.order_by("-priority", "created_at", "id"),
                "care_concern",
                "Concern follow-up",
                "concern",
                "lilac",
            ),
            (
                checkins.order_by("-is_urgent", "created_at", "id"),
                "care_checkin",
                "Wellness review",
                "heart",
                "pink",
            ),
            (
                enrollments.order_by("created_at", "id"),
                "enrollment_detail",
                "Enrollment review",
                "members",
                "lime",
            ),
        )
        for queryset, route, label, icon, tone in sources:
            for record in queryset.select_related("member")[:10]:
                urgent = (
                    getattr(record, "is_urgent", False)
                    or getattr(record, "priority", "") == "urgent"
                )
                tasks.append(
                    {
                        "member": record.member.get_full_name() or "Member",
                        "initial": (record.member.first_name or "M")[0],
                        "label": label,
                        "icon": icon,
                        "tone": tone,
                        "urgent": urgent,
                        "created_at": record.created_at,
                        "url": reverse(f"staff_dashboard:{route}", args=[record.pk]),
                        "status": record.get_status_display()
                        if hasattr(record, "status")
                        else record.get_review_status_display(),
                    }
                )
        context["overview_tasks"] = sorted(
            tasks, key=lambda task: (not task["urgent"], task["created_at"])
        )[:10]
        assigned_members = (
            User.objects.filter(pk__in=members)
            .select_related("member_profile", "enrollment")
            .order_by("first_name", "last_name", "id")
        )
        workspace_members = list(assigned_members[:20])
        selected_id = request.GET.get("member")
        if selected_id:
            try:
                selected_id = UUID(selected_id)
            except (ValueError, TypeError, AttributeError):
                raise Http404 from None
            selected = next(
                (member for member in workspace_members if member.pk == selected_id), None
            )
            if selected is None:
                selected = get_object_or_404(assigned_members, pk=selected_id)
                workspace_members = [selected, *workspace_members[:19]]
        else:
            selected = workspace_members[0] if workspace_members else None
        context.update(workspace_members=workspace_members, selected_member=selected)
        if selected:
            context["selected_daily_mood"] = personal_mood_context(
                actor=request.user, member_id=selected.pk
            )
            request.staff_messaging_panel = True
            context["staff_messaging_browser_binding"] = browser_binding(request.staff_auth)
            context["staff_messaging_actor_id"] = str(request.user.pk)
            context["selected_profile"] = getattr(selected, "member_profile", None)
            context["selected_enrollment"] = getattr(selected, "enrollment", None)
            selected_checkins = CheckIn.objects.filter(member=selected)
            selected_concerns = Concern.objects.filter(member=selected)
            context["selected_checkins_pending"] = selected_checkins.exclude(
                review_status="reviewed"
            ).count()
            context["selected_concerns_open"] = selected_concerns.exclude(status="closed").count()
            context["selected_checkins"] = list(
                selected_checkins.order_by("-created_at", "-id")[:3]
            )
            context["selected_concerns"] = list(
                selected_concerns.order_by("-created_at", "-id")[:3]
            )
    if caps["can_moderate"]:
        context["community_service_queue"] = not settings.COMMUNITY_ALLOW_LEGACY_CONTENT_API
        if not context["community_service_queue"]:
            context["reports_open"] = CommunityReport.objects.exclude(status="resolved").count()
    if caps["can_admin"]:
        context["announcement_drafts"] = Announcement.objects.filter(status="draft").count()
        context["program_current"] = (
            ProgramPublication.objects.filter(is_current=True)
            .only("id", "title", "revision")
            .first()
        )
    return render_page(request, "staff_dashboard/home.html", context)


def csrf_failure(request, reason=""):
    return render_page(
        request,
        "staff_dashboard/error.html",
        {"message": "This form could not be verified. Reload the page and try again."},
        status=403,
    )
