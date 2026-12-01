"""Administrative metadata only; this does not grant clinical record access."""

from django.db.models import Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe
from rest_framework.exceptions import APIException, ValidationError

from accounts import administration as services
from accounts.models import CareAssignment, MFADevice, User
from community.models import CommunityModerator
from core.audit import record_event
from core.crypto import decrypt_json
from core.models import AuditEvent

from .common import key_for_form, mutation, paginate, render_page, staff_required
from .forms_administration import (
    AccountForm,
    AssignmentForm,
    ModeratorForm,
    PrivacyReviewForm,
    SetupForm,
    StaffInvitationForm,
)


def _authorize(request, pk=None):
    services.require_admin(request.user)
    return get_object_or_404(User, pk=pk, dashboard_hidden_at__isnull=True) if pk else None


def _values(form):
    return {key: value for key, value in form.cleaned_data.items() if key != "action_key"}


def _wire(values):
    return {
        key: value.isoformat()
        if hasattr(value, "isoformat")
        else str(value)
        if key.endswith("_id")
        else value
        for key, value in values.items()
    }


@staff_required(role="admin")
@require_safe
def accounts(request):
    queryset = User.objects.filter(dashboard_hidden_at__isnull=True).only(
        "id", "first_name", "last_name", "email", "role", "is_active", "created_at"
    )
    role, query = request.GET.get("role", ""), request.GET.get("q", "").strip()
    if role:
        if role not in User.Role.values:
            raise ValidationError("Choose a supported role.")
        queryset = queryset.filter(role=role)
    if len(query) > 100:
        raise ValidationError("Search using at most 100 characters.")
    if query:
        queryset = queryset.filter(
            Q(email__istartswith=query)
            | Q(first_name__istartswith=query)
            | Q(last_name__istartswith=query)
        )
    page = paginate(request, queryset)
    record_event(request.user, "dashboard.accounts.listed", request.user)
    return render_page(
        request,
        "staff_dashboard/administration/accounts.html",
        {
            **page,
            "selected_role": role,
            "query": query,
            "roles": User.Role.choices,
        },
    )


@staff_required(role="admin")
@require_http_methods(["GET", "POST"])
def invite(request):
    form = StaffInvitationForm(
        request.POST if request.method == "POST" else None, initial={"action_key": key_for_form()}
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = _values(form)
            try:
                result = mutation(
                    request,
                    "accounts.invite",
                    values,
                    lambda: {"id": str(services.invite_staff(actor=request.user, **values).pk)},
                    authorize=lambda: _authorize(request),
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                form.add_error(None, str(error.detail))
                status = error.status_code
            else:
                return HttpResponseRedirect(
                    reverse("staff_dashboard:admin_account", args=[result["id"]])
                )
    staff = User.objects.filter(
        role__in=services.STAFF_ROLES, dashboard_hidden_at__isnull=True
    ).only("id", "first_name", "last_name", "email", "role", "is_active", "created_at")
    page = paginate(request, staff, queryparam="staff_cursor")
    return render_page(
        request,
        "staff_dashboard/administration/invite.html",
        {"form": form, "staff_items": page["items"], "staff_next_url": page["next_url"]},
        status=status,
    )


@staff_required(role="admin")
@require_http_methods(["GET", "POST"])
def account(request, pk):
    target = _authorize(request, pk)
    form = AccountForm(
        request.POST if request.method == "POST" else None,
        initial={
            "action_key": key_for_form(),
            "expected_version": target.profile_version,
            "first_name": target.first_name,
            "last_name": target.last_name,
            "role": target.role,
            "is_active": target.is_active,
        },
    )
    form.fields["role"].choices = (
        [("member", "Member")]
        if target.role == "member"
        else [choice for choice in User.Role.choices if choice[0] != "member"]
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = _values(form)
            try:
                result = mutation(
                    request,
                    "accounts.update",
                    values,
                    lambda: {
                        "id": str(
                            services.update_account(actor=request.user, user_id=pk, **values).pk
                        )
                    },
                    authorize=lambda: _authorize(request, pk),
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                target = _authorize(request, pk)
                form.add_error(None, str(error.detail))
                status = error.status_code
            else:
                return HttpResponseRedirect(
                    reverse("staff_dashboard:admin_account", args=[result["id"]])
                )
    # Separate paged assignment history avoids a per-row lookup and unbounded roster.
    assignments = (
        CareAssignment.objects.filter(member=target, staff__dashboard_hidden_at__isnull=True)
        if target.role == "member"
        else CareAssignment.objects.filter(staff=target, member__dashboard_hidden_at__isnull=True)
    )
    page = paginate(request, assignments.select_related("staff", "member"))
    grant = CommunityModerator.objects.filter(user=target).first()
    from accounts.models import AccountClosureRequest

    record_event(request.user, "dashboard.accounts.viewed", target)
    return render_page(
        request,
        "staff_dashboard/administration/account.html",
        {
            "target": target,
            "form": form,
            **page,
            "assignment_form": AssignmentForm(
                auto_id="assignment_%s", initial={"action_key": key_for_form()}
            ),
            "moderator_form": ModeratorForm(
                auto_id="moderator_%s",
                initial={
                    "action_key": key_for_form(),
                    "expected_version": grant.version if grant else 0,
                    "is_active": bool(grant and grant.is_active),
                },
            ),
            "setup_form": SetupForm(
                auto_id="setup_%s",
                initial={"action_key": key_for_form(), "expected_version": target.profile_version},
            ),
            "mfa_confirmed": MFADevice.objects.filter(
                user=target, confirmed_at__isnull=False
            ).exists(),
            "privacy_requests": AccountClosureRequest.objects.filter(member=target).only(
                "id", "status", "created_at"
            )[:5],
        },
        status=status,
    )


@staff_required(role="admin")
@require_http_methods(["POST"])
def account_action(request, pk, kind):
    _authorize(request, pk)
    forms = {"assignment": AssignmentForm, "moderator": ModeratorForm, "setup": SetupForm}
    form = forms[kind](request.POST)
    if not form.is_valid():
        raise ValidationError(form.errors)
    values = _values(form)

    def action():
        if kind == "assignment":
            services.change_assignment(actor=request.user, member_id=pk, **values)
        elif kind == "moderator":
            services.change_moderator(actor=request.user, user_id=pk, **values)
        else:
            services.resend_staff_setup(actor=request.user, user_id=pk, **values)
        return {"id": str(pk)}

    mutation(
        request,
        f"accounts.{kind}",
        _wire(values),
        action,
        authorize=lambda: _authorize(request, pk),
    )
    return HttpResponseRedirect(reverse("staff_dashboard:admin_account", args=[pk]))


@staff_required(role="admin")
@require_safe
def activity(request):
    queryset = AuditEvent.objects.only(
        "id", "created_at", "action", "actor_id", "target_type", "target_id", "metadata"
    )
    action = request.GET.get("action", "").strip()
    if len(action) > 100:
        raise ValidationError("Use an action of at most 100 characters.")
    if action:
        queryset = queryset.filter(action=action)
    page = paginate(request, queryset)
    record_event(request.user, "dashboard.activity.listed", request.user)
    action_keys = set(
        AuditEvent.objects.exclude(action="").order_by().values_list("action", flat=True).distinct()
    )
    if action:
        action_keys.add(action)
    action_options = [
        (key, key.replace(".", " / ").replace("_", " ").capitalize()) for key in sorted(action_keys)
    ]
    return render_page(
        request,
        "staff_dashboard/administration/activity.html",
        {**page, "selected_action": action, "action_options": action_options},
    )


@staff_required(role="admin")
@require_safe
def privacy_requests(request):
    from accounts.models import AccountClosureRequest

    queryset = AccountClosureRequest.objects.select_related("member").defer(
        "reason_ciphertext", "result_ciphertext"
    )
    selected = request.GET.get("status", "")
    if selected:
        if selected not in {"submitted", "in_review", "closed_retained", "declined"}:
            raise ValidationError("Choose a request status.")
        queryset = queryset.filter(status=selected)
    page = paginate(request, queryset)
    record_event(request.user, "dashboard.privacy.listed", request.user)
    return render_page(
        request,
        "staff_dashboard/administration/privacy_list.html",
        {**page, "selected_status": selected},
    )


@staff_required(role="admin")
@require_http_methods(["GET", "POST"])
def privacy_request(request, pk):
    from accounts.models import AccountClosureRequest
    from accounts.privacy import review_request

    def authorize():
        services.require_admin(request.user)
        return get_object_or_404(AccountClosureRequest.objects.select_related("member"), pk=pk)

    row = authorize()
    form = PrivacyReviewForm(
        request.POST if request.method == "POST" else None,
        initial={"action_key": key_for_form(), "expected_version": row.version},
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = _values(form)
            try:
                result = mutation(
                    request,
                    "privacy.review",
                    values,
                    lambda: {
                        "id": str(review_request(actor=request.user, request_id=pk, **values).pk)
                    },
                    authorize=authorize,
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                row = authorize()
                form.add_error(None, str(error.detail))
                status = error.status_code
            else:
                return HttpResponseRedirect(
                    reverse("staff_dashboard:admin_privacy_request", args=[result["id"]])
                )
    record_event(request.user, "dashboard.privacy.viewed", row)
    return render_page(
        request,
        "staff_dashboard/administration/privacy_detail.html",
        {
            "record": row,
            "form": form,
            "reason": decrypt_json(row.reason_ciphertext) if row.reason_ciphertext else {},
            "result": decrypt_json(row.result_ciphertext) if row.result_ciphertext else {},
        },
        status=status,
    )
