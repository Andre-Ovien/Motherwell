from datetime import datetime
from uuid import UUID

from django.contrib import messages
from django.db.models import CharField, OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import APIException

from accounts.models import User
from community import services as community_services
from community.models import (
    CommunityComment,
    CommunityEvent,
    CommunityPost,
    CommunityProfile,
    CommunityReport,
    CommunityRestriction,
)
from community.policy import require_moderator
from community.serializers import (
    CommentSerializer,
    EventSerializer,
    ModeratorReportSerializer,
    PostSerializer,
)
from community_sessions import services as session_services
from community_sessions.models import (
    CommunitySession,
    RegistrationEvent,
    SessionEvent,
    SessionRegistration,
)
from community_sessions.serializers import RegistrationEventSerializer, SessionEventSerializer
from core.audit import record_event
from core.crypto import decrypt_json
from video import services as video_services
from video.models import VideoAdmission, VideoOperation, VideoRoom

from .audio_host import audio_host_context
from .common import key_for_form, mutation, paginate, render_page, staff_required
from .forms_moderation import (
    ContentActionForm,
    CreateSessionForm,
    ProvisionForm,
    RegistrationActionForm,
    ReportActionForm,
    RestrictionForm,
    SessionActionForm,
    UpdateSessionForm,
    VideoActionForm,
)


def _authorize(request):
    return require_moderator(request.user)


def _initial(row=None):
    return {"action_key": key_for_form(), **({"expected_version": row.version} if row else {})}


def _canonical(value):
    if isinstance(value, (UUID, datetime)):
        return value.isoformat() if isinstance(value, datetime) else str(value)
    if isinstance(value, dict):
        return {key: _canonical(item) for key, item in value.items() if key != "action_key"}
    if isinstance(value, (tuple, list)):
        return [_canonical(item) for item in value]
    return value


def _perform(
    request, form, operation, action, authorize=None, success_message="The action was saved."
):
    guard = authorize or (lambda: _authorize(request))
    if not form.is_valid():
        guard()
        return False, 400
    try:
        mutation(
            request,
            operation,
            _canonical(form.cleaned_data),
            action,
            authorize=guard,
        )
    except APIException as error:
        if error.status_code in {401, 403, 404}:
            raise
        form.add_error(None, str(error.detail))
        guard()
        return False, error.status_code
    messages.success(request, success_message)
    return True, 200


def _result(row):
    return {"id": str(row.pk), "version": row.version}


def _aliases(queryset, field="member_id"):
    return queryset.annotate(
        display_alias=Coalesce(
            Subquery(
                CommunityProfile.objects.filter(user_id=OuterRef(field)).values("display_name")[:1]
            ),
            Value("Member"),
            output_field=CharField(),
        )
    )


@staff_required()
@require_http_methods(["GET"])
def reports(request):
    _authorize(request)
    rows = CommunityReport.objects.defer(
        "statement_ciphertext", "snapshot_ciphertext", "payload_digest"
    )
    status = request.GET.get("status", "")
    if status in CommunityReport.Status.values:
        rows = rows.filter(status=status)
    record_event(request.user, "dashboard.community.reports.read", request.user)
    return render_page(
        request,
        "staff_dashboard/moderation/reports.html",
        {"page": paginate(request, rows), "status_filter": status},
    )


def _reported_member(report):
    if report.target_type == "member":
        return report.target_id
    if report.target_type in {"post", "comment"}:
        model = CommunityPost if report.target_type == "post" else CommunityComment
        return model.objects.filter(pk=report.target_id).values_list("author_id", flat=True).first()
    return None


@staff_required()
@require_http_methods(["GET", "POST"])
def report_detail(request, pk):
    _authorize(request)
    row = get_object_or_404(CommunityReport, pk=pk)
    form = ReportActionForm(
        request.POST if request.method == "POST" else None, initial=_initial(row)
    )
    if request.method == "GET":
        form.fields["action"].choices = (
            [("reopen", "Reopen")]
            if row.status == "resolved"
            else [("start", "Start review"), ("resolve", "Resolve")]
        )
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.community.report",
            lambda: _result(
                community_services.moderate_report(
                    actor=request.user,
                    report_id=pk,
                    **{
                        key: value
                        for key, value in form.cleaned_data.items()
                        if key != "action_key"
                    },
                )
            ),
        )
        if saved:
            return redirect("staff_dashboard:moderation_report", pk=pk)
    record_event(request.user, "dashboard.community.report.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/report.html",
        {
            "report": ModeratorReportSerializer(row).data,
            "row": row,
            "form": form,
            "member_id": _reported_member(row),
        },
        status=status,
    )


@staff_required()
@require_http_methods(["GET"])
def posts(request):
    _authorize(request)
    rows = community_services.moderator_posts().defer("body_ciphertext", "payload_digest")
    status = request.GET.get("status", "")
    if status in CommunityPost.Status.values:
        rows = rows.filter(status=status)
    record_event(request.user, "dashboard.community.posts.read", request.user)
    return render_page(
        request,
        "staff_dashboard/moderation/posts.html",
        {"page": paginate(request, rows), "status_filter": status},
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def post_detail(request, pk):
    _authorize(request)
    row = get_object_or_404(community_services.moderator_posts(), pk=pk)
    form = ContentActionForm(
        request.POST if request.method == "POST" else None, initial=_initial(row)
    )
    if request.method == "GET":
        form.fields["action"].choices = (
            [("restore", "Restore content")]
            if row.status == "removed"
            else [("remove", "Remove content")]
        )
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.community.post",
            lambda: _result(
                community_services.moderate_content(
                    actor=request.user,
                    target_type="post",
                    target_id=pk,
                    **{
                        key: value
                        for key, value in form.cleaned_data.items()
                        if key != "action_key"
                    },
                )
            ),
        )
        if saved:
            return redirect("staff_dashboard:moderation_post", pk=pk)
    page = paginate(request, community_services.moderator_comments().filter(post_id=pk))
    page["items"] = CommentSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.community.post.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/post.html",
        {"post": PostSerializer(row).data, "row": row, "form": form, "page": page},
        status=status,
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def comment_detail(request, pk):
    _authorize(request)
    row = get_object_or_404(community_services.moderator_comments(), pk=pk)
    form = ContentActionForm(
        request.POST if request.method == "POST" else None, initial=_initial(row)
    )
    if request.method == "GET":
        form.fields["action"].choices = (
            [("restore", "Restore content")]
            if row.status == "removed"
            else [("remove", "Remove content")]
        )
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.community.comment",
            lambda: _result(
                community_services.moderate_content(
                    actor=request.user,
                    target_type="comment",
                    target_id=pk,
                    **{
                        key: value
                        for key, value in form.cleaned_data.items()
                        if key != "action_key"
                    },
                )
            ),
        )
        if saved:
            return redirect("staff_dashboard:moderation_comment", pk=pk)
    record_event(request.user, "dashboard.community.comment.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/comment.html",
        {"comment": CommentSerializer(row).data, "row": row, "form": form},
        status=status,
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def member_detail(request, member_id):
    _authorize(request)
    member = get_object_or_404(User.objects.only("id", "role"), pk=member_id, role="member")
    row = CommunityRestriction.objects.filter(user_id=member_id).first()
    form = RestrictionForm(
        request.POST if request.method == "POST" else None,
        initial={"action_key": key_for_form(), "expected_version": row.version if row else 0},
    )
    status = 200
    if request.method == "POST":

        def action():
            data = form.cleaned_data
            result = community_services.restrict_member(
                actor=request.user,
                member_id=member_id,
                expected_version=data["expected_version"],
                is_suspended=data["action"] == "suspend",
                suspended_until=data["suspended_until"],
                note=data["note"],
            )
            return _result(result)

        saved, status = _perform(request, form, "dashboard.community.restriction", action)
        if saved:
            return redirect("staff_dashboard:moderation_member", member_id=member_id)
    alias = (
        CommunityProfile.objects.filter(user_id=member_id)
        .values_list("display_name", flat=True)
        .first()
        or "Member"
    )
    record_event(request.user, "dashboard.community.member.read", member)
    return render_page(
        request,
        "staff_dashboard/moderation/member.html",
        {"member_id": member_id, "alias": alias, "restriction": row, "form": form},
        status=status,
    )


@staff_required()
@require_http_methods(["GET"])
def content_history(request, target_type, pk):
    _authorize(request)
    models = {
        "communitypost": CommunityPost,
        "communitycomment": CommunityComment,
        "communityreport": CommunityReport,
        "communityrestriction": CommunityRestriction,
    }
    model = models.get(target_type)
    if model is None:
        from django.http import Http404

        raise Http404
    row = get_object_or_404(model, pk=pk)
    page = paginate(request, CommunityEvent.objects.filter(target_type=target_type, target_id=pk))
    page["items"] = EventSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.community.history.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/history.html",
        {"page": page, "history_title": "Moderation history"},
    )


def _session(request, pk, *, include_hosts=False):
    _authorize(request)
    return get_object_or_404(session_services.staff_sessions(include_hosts=include_hosts), pk=pk)


def _session_fields(data):
    return {
        key: data[key]
        for key in (
            "title",
            "description",
            "starts_at",
            "ends_at",
            "display_timezone",
            "max_members",
            "host_ids",
        )
    }


def _create_session_form(request):
    return CreateSessionForm(
        request.POST if request.method == "POST" else None,
        initial={
            "action_key": key_for_form(),
            "submission_id": key_for_form(),
            "primary_host": request.user.pk,
        },
    )


def _sessions_page(request, *, form, reopen=False, status=200):
    rows = session_services.staff_sessions(include_hosts=False).defer(
        "description_ciphertext", "payload_digest"
    )
    state = request.GET.get("status", "")
    if state not in CommunitySession.Status.values:
        state = ""
    if state:
        rows = rows.filter(status=state)
    return render_page(
        request,
        "staff_dashboard/moderation/sessions.html",
        {
            "page": paginate(request, rows, ordering=("starts_at", "id")),
            "status_filter": state,
            "session_status_options": CommunitySession.Status.choices,
            "create_session_form": form,
            "reopen_session_dialog": reopen,
        },
        status=status,
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def sessions(request):
    _authorize(request)
    if request.method == "POST":
        return _process_session_create(request, from_dialog=True)
    record_event(request.user, "dashboard.sessions.list.read", request.user)
    return _sessions_page(request, form=_create_session_form(request))


@staff_required()
@require_http_methods(["GET", "POST"])
def session_create(request):
    _authorize(request)
    return _process_session_create(request)


def _process_session_create(request, *, from_dialog=False):
    form = _create_session_form(request)
    status = 200
    if request.method == "POST":
        result = {}

        def action():
            row, _ = session_services.create_session(
                actor=request.user,
                submission_id=form.cleaned_data["submission_id"],
                media_mode=form.cleaned_data.get("media_mode") or None,
                **_session_fields(form.cleaned_data),
            )
            result["id"] = row.pk
            return _result(row)

        if form.is_valid():
            try:
                result = mutation(
                    request,
                    "dashboard.sessions.create",
                    _canonical(form.cleaned_data),
                    action,
                    authorize=lambda: _authorize(request),
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                form.add_error(None, str(error.detail))
                _authorize(request)
                status = error.status_code
            else:
                messages.success(request, "The session draft was saved.")
                return redirect("staff_dashboard:moderation_session", pk=result["id"])
        else:
            _authorize(request)
            status = 400
        if from_dialog:
            return _sessions_page(request, form=form, reopen=True, status=status)
    return render_page(
        request,
        "staff_dashboard/moderation/session_form.html",
        {"form": form, "form_title": "Create group session"},
        status=status,
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def session_detail(request, pk):
    row = _session(request, pk, include_hosts=True)
    hosts = list(row.hosts.all())
    is_host = any(host.user_id == request.user.pk for host in hosts)
    form = SessionActionForm(
        request.POST if request.method == "POST" else None, initial=_initial(row)
    )
    choices = []
    if row.status == "draft":
        choices.append(("schedule", "Publish schedule"))
    if row.status == "scheduled" and is_host:
        choices.append(("start", "Start session"))
    if row.status == "live" and is_host:
        choices.append(("complete", "Complete session"))
    if row.status not in {"completed", "cancelled"}:
        choices.append(("cancel", "Cancel session"))
    if request.method == "GET":
        form.fields["action"].choices = choices
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.sessions.action",
            lambda: _result(
                session_services.act_on_session(
                    actor=request.user,
                    session_id=pk,
                    **{
                        key: value
                        for key, value in form.cleaned_data.items()
                        if key != "action_key"
                    },
                )
            ),
            authorize=lambda: _session(request, pk),
            success_message={
                "schedule": "The schedule was published.",
                "start": "Live audio is open."
                if row.media_mode == "audio"
                else "The session is live.",
                "complete": "The session has ended.",
                "cancel": "The session was cancelled.",
            }.get(request.POST.get("action"), "The action was saved."),
        )
        if saved:
            return redirect("staff_dashboard:moderation_session", pk=pk)
    record_event(request.user, "dashboard.sessions.detail.read", row)
    description = decrypt_json(row.description_ciphertext)["description"]
    if row.media_mode == CommunitySession.MediaMode.AUDIO:
        action_keys = {
            action: form["action_key"].value()
            if form["action"].value() == action
            else key_for_form()
            for action, _ in choices
        }
        return render_page(
            request,
            "staff_dashboard/moderation/audio_space.html",
            {
                "session": row,
                "description": description,
                "form": form,
                "actions": action_keys,
                "is_host": is_host,
                "window_ended": timezone.now() >= row.ends_at,
                "audio_host": audio_host_context(request, row, is_host=is_host),
            },
            status=status,
        )
    video_host = audio_host_context(request, row, is_host=is_host, mode="video")
    return render_page(
        request,
        "staff_dashboard/moderation/session.html",
        {
            "session": row,
            "description": description,
            "form": form,
            "can_act": bool(choices),
            "is_host": is_host,
            "audio_host": None,
            "video_host": video_host,
            "end_call_action_key": key_for_form() if video_host else None,
        },
        status=status,
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def session_edit(request, pk):
    row = _session(request, pk, include_hosts=True)
    hosts = sorted(row.hosts.all(), key=lambda host: (host.role != "host", str(host.pk)))
    initial = {
        "title": row.title,
        "description": decrypt_json(row.description_ciphertext)["description"],
        "starts_at": row.starts_at,
        "ends_at": row.ends_at,
        "display_timezone": row.display_timezone,
        "max_members": row.max_members,
        "primary_host": hosts[0].user_id if hosts else None,
        "cohost_ids": [host.user_id for host in hosts[1:]],
        **_initial(row),
    }
    form = UpdateSessionForm(
        request.POST if request.method == "POST" else None,
        initial=initial,
        current_hosts=[host.user_id for host in hosts],
    )
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.sessions.update",
            lambda: _result(
                session_services.act_on_session(
                    actor=request.user,
                    session_id=pk,
                    expected_version=form.cleaned_data["expected_version"],
                    action="update",
                    changes=_session_fields(form.cleaned_data),
                )
            ),
            authorize=lambda: _session(request, pk),
        )
        if saved:
            return redirect("staff_dashboard:moderation_session", pk=pk)
    return render_page(
        request,
        "staff_dashboard/moderation/session_form.html",
        {"form": form, "form_title": "Edit group session", "session": row},
        status=status,
    )


@staff_required()
@require_http_methods(["GET"])
def registrations(request, pk):
    row = _session(request, pk)
    page = paginate(request, _aliases(SessionRegistration.objects.filter(session_id=pk)))
    record_event(request.user, "dashboard.sessions.registrations.read", row)
    return render_page(
        request, "staff_dashboard/moderation/registrations.html", {"session": row, "page": page}
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def registration_detail(request, pk, registration_id):
    session = _session(request, pk)
    row = get_object_or_404(
        _aliases(SessionRegistration.objects.filter(session_id=pk)), pk=registration_id
    )
    form = RegistrationActionForm(
        request.POST if request.method == "POST" else None, initial=_initial(row)
    )
    if request.method == "GET":
        form.fields["action"].choices = (
            [("reinstate", "Reinstate to cancelled")]
            if row.status == "removed"
            else [("remove", "Remove registration")]
        )
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.sessions.registration",
            lambda: _result(
                session_services.moderate_registration(
                    actor=request.user,
                    session_id=pk,
                    registration_id=registration_id,
                    **{
                        key: value
                        for key, value in form.cleaned_data.items()
                        if key != "action_key"
                    },
                )
            ),
            authorize=lambda: _session(request, pk),
        )
        if saved:
            return redirect(
                "staff_dashboard:moderation_registration", pk=pk, registration_id=registration_id
            )
    page = paginate(request, RegistrationEvent.objects.filter(registration=row))
    page["items"] = RegistrationEventSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.sessions.registration.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/registration.html",
        {"session": session, "registration": row, "form": form, "page": page},
        status=status,
    )


@staff_required()
@require_http_methods(["GET"])
def session_history(request, pk):
    row = _session(request, pk)
    page = paginate(request, SessionEvent.objects.filter(session=row))
    page["items"] = SessionEventSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.sessions.history.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/history.html",
        {"page": page, "history_title": "Session history", "session": row},
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def video_roster(request, pk):
    session = _session(request, pk)
    video_services.require_host(request.user, pk)
    provision = ProvisionForm(
        request.POST if request.method == "POST" else None, initial={"action_key": key_for_form()}
    )
    status = 200
    if request.method == "POST":

        def action():
            row = video_services.provision_room(actor=request.user, session_id=pk)
            return _result(row)

        saved, status = _perform(
            request,
            provision,
            "dashboard.video.provision",
            action,
            authorize=lambda: video_services.require_host(request.user, pk),
        )
        if saved:
            return redirect("staff_dashboard:moderation_video", pk=pk)
    page = paginate(
        request,
        _aliases(VideoAdmission.objects.filter(session_id=pk), field="user_id").defer(
            "identity", "room_name", "participant_sid"
        ),
    )
    room = VideoRoom.objects.filter(session_id=pk).only("id", "status", "last_error_code").first()
    operations = list(
        VideoOperation.objects.filter(room__session_id=pk)
        .values("id", "action", "status", "last_error_code", "created_at")
        .order_by("-created_at", "-id")[:10]
    )
    record_event(request.user, "dashboard.video.roster.read", session)
    return render_page(
        request,
        "staff_dashboard/moderation/video.html",
        {
            "session": session,
            "page": page,
            "room": room,
            "operations": operations,
            "form": provision,
        },
        status=status,
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def video_admission(request, pk, admission_id):
    session = _session(request, pk)
    video_services.require_host(request.user, pk)
    row = get_object_or_404(
        _aliases(VideoAdmission.objects.filter(session_id=pk), field="user_id"), pk=admission_id
    )
    form = VideoActionForm(
        request.POST if request.method == "POST" else None, initial=_initial(row)
    )
    form.fields["action"].choices = (
        [("admit", "Request media admission")]
        if row.is_host
        else [("admit", "Request media admission"), ("remove", "Request removal")]
    )
    if session.media_mode == "audio" and not row.is_host and row.status == "admitted":
        form.fields["action"].choices = [
            ("demote", "Move to listeners") if row.is_speaker else ("promote", "Invite to speak"),
            ("remove", "Request removal"),
        ]
    status = 200
    if request.method == "POST":
        saved, status = _perform(
            request,
            form,
            "dashboard.video.admission",
            lambda: _result(
                video_services.host_action(
                    actor=request.user,
                    admission_id=admission_id,
                    **{
                        key: value
                        for key, value in form.cleaned_data.items()
                        if key != "action_key"
                    },
                )
            ),
            authorize=lambda: video_services.require_host(request.user, pk),
        )
        if saved:
            return redirect(
                "staff_dashboard:moderation_video_admission", pk=pk, admission_id=admission_id
            )
    record_event(request.user, "dashboard.video.admission.read", row)
    return render_page(
        request,
        "staff_dashboard/moderation/video_admission.html",
        {"session": session, "admission": row, "form": form},
        status=status,
    )
