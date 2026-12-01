from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from accounts.models import User
from core.access import visible_member_ids
from core.audit import record_event
from core.crypto import decrypt_json
from core.pagination import BoundedCursorPagination
from core.permissions import IsCareStaff, IsMember
from core.serializers import StrictSerializer

from .models import CheckIn, CheckInTemplate


class ExplicitTimezoneDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else None
        except (ValueError, OverflowError):
            parsed = None
        if parsed is None or not timezone.is_aware(parsed):
            raise serializers.ValidationError("Use an ISO timestamp with an explicit timezone.")
        return super().to_internal_value(value)


class TrendQuerySerializer(StrictSerializer):
    template_id = serializers.UUIDField()
    question_key = serializers.RegexField(r"\A[a-z][a-z0-9_]{0,63}\Z")
    since = ExplicitTimezoneDateTimeField()
    until = ExplicitTimezoneDateTimeField()
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)
    cursor = serializers.CharField(required=False, max_length=2048)

    def validate(self, attrs):
        duration = attrs["until"] - attrs["since"]
        if duration <= timedelta(0) or duration > timedelta(days=90):
            raise serializers.ValidationError(
                {"until": "Use a positive window no longer than 90 days."}
            )
        return attrs


class TrendPointSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    value = serializers.JSONField(
        read_only=True,
        allow_null=True,
        help_text="Typed boolean, integer, or choice value; null means this optional answer was absent.",
    )


class TrendMetricSerializer(serializers.Serializer):
    template_id = serializers.UUIDField(read_only=True)
    template_version = serializers.IntegerField(read_only=True)
    question_key = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)
    type = serializers.CharField(read_only=True)
    options = serializers.ListField(child=serializers.CharField(), read_only=True, allow_null=True)


class TrendWindowSerializer(serializers.Serializer):
    since = serializers.DateTimeField(read_only=True)
    until = serializers.DateTimeField(read_only=True)
    interval = serializers.CharField(read_only=True)


class TrendPageSerializer(serializers.Serializer):
    next = serializers.URLField(read_only=True, allow_null=True)
    previous = serializers.URLField(read_only=True, allow_null=True)
    results = TrendPointSerializer(many=True, read_only=True)
    metric = TrendMetricSerializer(read_only=True)
    window = TrendWindowSerializer(read_only=True)


TREND_PARAMETERS = [
    OpenApiParameter("template_id", OpenApiTypes.UUID, OpenApiParameter.QUERY, required=True),
    OpenApiParameter("question_key", str, OpenApiParameter.QUERY, required=True),
    OpenApiParameter(
        "since",
        OpenApiTypes.DATETIME,
        OpenApiParameter.QUERY,
        required=True,
        description="Inclusive ISO timestamp with an explicit timezone.",
    ),
    OpenApiParameter(
        "until",
        OpenApiTypes.DATETIME,
        OpenApiParameter.QUERY,
        required=True,
        description="Exclusive ISO timestamp with an explicit timezone; window at most 90 days.",
    ),
    OpenApiParameter(
        "page_size", int, OpenApiParameter.QUERY, description="1 to 100 points; default 25."
    ),
    OpenApiParameter("cursor", str, OpenApiParameter.QUERY),
]


def trend_page(request, *, member, action):
    if any(len(request.query_params.getlist(key)) != 1 for key in request.query_params):
        raise ValidationError("Query parameters cannot be repeated.")
    query = TrendQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    filters = query.validated_data
    template = get_object_or_404(
        CheckInTemplate.objects.only("id", "version", "questions"),
        pk=filters["template_id"],
        published_at__isnull=False,
    )
    question = next(
        (question for question in template.questions if question["key"] == filters["question_key"]),
        None,
    )
    if question is None:
        raise ValidationError(
            {"question_key": "Choose a question defined in this template version."}
        )
    if question["type"] == "text":
        raise ValidationError(
            {"question_key": "Free-text answers do not support a trend projection."}
        )
    queryset = CheckIn.objects.filter(
        member_id=member.pk,
        template_id=template.pk,
        created_at__gte=filters["since"],
        created_at__lt=filters["until"],
    ).only("id", "created_at", "answers_ciphertext")
    paginator = BoundedCursorPagination()
    page = paginator.paginate_queryset(queryset, request)
    points = [
        {
            "id": check_in.pk,
            "created_at": check_in.created_at,
            "value": decrypt_json(check_in.answers_ciphertext).get(question["key"]),
        }
        for check_in in page
    ]
    response = paginator.get_paginated_response(TrendPointSerializer(points, many=True).data)
    response.data["metric"] = TrendMetricSerializer(
        {
            "template_id": template.pk,
            "template_version": template.version,
            "question_key": question["key"],
            "label": question["label"],
            "type": question["type"],
            "options": question.get("options"),
        }
    ).data
    response.data["window"] = TrendWindowSerializer(
        {"since": filters["since"], "until": filters["until"], "interval": "[since,until)"}
    ).data
    record_event(request.user, action, member, {"document_id": str(template.pk)})
    return response


class MemberTrendsView(APIView):
    permission_classes = [IsMember]

    @extend_schema(parameters=TREND_PARAMETERS, responses=TrendPageSerializer(many=False))
    def get(self, request):
        return trend_page(request, member=request.user, action="wellness.member.trends.read")


class StaffMemberTrendsView(APIView):
    permission_classes = [IsCareStaff]

    @extend_schema(parameters=TREND_PARAMETERS, responses=TrendPageSerializer(many=False))
    def get(self, request, member_id):
        member = get_object_or_404(
            User.objects.filter(pk__in=visible_member_ids(request.user)).only("id"), pk=member_id
        )
        return trend_page(request, member=member, action="wellness.staff.trends.read")
