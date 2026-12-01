from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_safe
from rest_framework.exceptions import APIException, ValidationError

from accounts.models import User
from core.audit import record_event
from core.crypto import decrypt_json
from enrollment import services
from enrollment.models import (
    ConsentReceipt,
    Enrollment,
    EnrollmentQuestionnaire,
    EnrollmentTransition,
)
from enrollment.serializers import ConsentReceiptSerializer, EnrollmentTransitionSerializer
from enrollment.views import visible_enrollments
from programs.participation import participation_records
from programs.serializers import ParticipationSerializer

from .common import key_for_form, mutation, paginate, render_page, staff_required
from .forms_enrollment import EnrollmentTransitionForm


def _visible(request, pk, *, details=False):
    request.user = get_object_or_404(
        User.objects.filter(
            is_active=True,
            email_verified_at__isnull=False,
            role__in={User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN},
        ),
        pk=request.user.pk,
    )
    return get_object_or_404(
        visible_enrollments(request.user, with_details=details),
        pk=pk,
        member__dashboard_hidden_at__isnull=True,
    )


@staff_required()
@require_safe
def enrollment_list(request):
    queryset = visible_enrollments(request.user).filter(member__dashboard_hidden_at__isnull=True)
    selected = request.GET.get("status", "")
    if selected:
        if selected not in Enrollment.Status.values:
            raise ValidationError("Choose a valid enrollment status.")
        queryset = queryset.filter(status=selected)
    page = paginate(request, queryset)
    record_event(request.user, "dashboard.enrollment.listed", request.user)
    return render_page(
        request,
        "staff_dashboard/enrollment/list.html",
        {
            **page,
            "statuses": Enrollment.Status.choices,
            "selected_status": selected,
        },
    )


@staff_required()
@require_http_methods(["GET", "POST"])
def enrollment_detail(request, pk):
    row = _visible(request, pk, details=True)
    form = EnrollmentTransitionForm(
        request.POST if request.method == "POST" else None,
        initial={"expected_version": row.version, "action_key": key_for_form()},
    )
    if request.method == "GET":
        allowed = services.TRANSITIONS.get(row.status, set())
        form.fields["status"].choices = [
            item for item in form.fields["status"].choices if item[0] in allowed
        ]
    response_status = 200
    if request.method == "POST":
        response_status = 400
        if form.is_valid():
            payload = {
                key: value for key, value in form.cleaned_data.items() if key != "action_key"
            }

            def action():
                changed = services.transition_enrollment(
                    actor=request.user, enrollment_id=pk, **payload
                )
                return {"id": str(changed.pk)}

            try:
                result = mutation(
                    request,
                    "dashboard.enrollment.transition",
                    payload,
                    action,
                    authorize=lambda: _visible(request, pk),
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                form.add_error(None, str(error.detail))
                response_status = error.status_code
            else:
                return HttpResponseRedirect(
                    reverse("staff_dashboard:enrollment_detail", args=[result["id"]])
                )
    if request.method == "POST":
        # Failed writes have released their locks; authorization may have changed
        # before this error response is rendered.
        row = _visible(request, pk, details=True)
    answers = decrypt_json(row.answers_ciphertext) if row.answers_ciphertext else {}
    questionnaire = (
        EnrollmentQuestionnaire.objects.filter(pk=row.questionnaire_id)
        .only("title", "version", "questions")
        .first()
    )
    questions = (
        {item["key"]: item["label"] for item in questionnaire.questions} if questionnaire else {}
    )
    answer_rows = [
        {"label": questions.get(key, key), "value": value} for key, value in answers.items()
    ]
    record_event(request.user, "dashboard.enrollment.detail_read", row)
    return render_page(
        request,
        "staff_dashboard/enrollment/detail.html",
        {
            "enrollment": row,
            "profile": getattr(row.member, "member_profile", None),
            "answers": answer_rows,
            "questionnaire": questionnaire,
            "form": form,
            "can_transition": row.status in services.TRANSITIONS,
        },
        status=response_status,
    )


@staff_required()
@require_safe
def enrollment_consents(request, pk):
    row = _visible(request, pk)
    page = paginate(
        request,
        ConsentReceipt.objects.filter(member_id=row.member_id)
        .select_related("document")
        .defer("document__content", "signature_ciphertext"),
    )
    page["items"] = ConsentReceiptSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.enrollment.consents_read", row)
    return render_page(
        request, "staff_dashboard/enrollment/consents.html", {**page, "enrollment": row}
    )


@staff_required()
@require_safe
def enrollment_history(request, pk):
    row = _visible(request, pk)
    page = paginate(request, EnrollmentTransition.objects.filter(enrollment=row))
    page["items"] = EnrollmentTransitionSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.enrollment.history_read", row)
    return render_page(
        request, "staff_dashboard/enrollment/history.html", {**page, "enrollment": row}
    )


@staff_required()
@require_safe
def enrollment_participation(request, pk):
    row = _visible(request, pk)
    page = paginate(request, participation_records(row.member_id))
    page["items"] = ParticipationSerializer(page["items"], many=True).data
    record_event(request.user, "dashboard.enrollment.participation_read", row)
    return render_page(
        request, "staff_dashboard/enrollment/participation.html", {**page, "enrollment": row}
    )
