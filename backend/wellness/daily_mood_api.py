import re

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.idempotency import idempotent
from core.permissions import IsCareStaff, IsMember
from core.serializers import StrictSerializer

from . import daily_mood_services as services
from .daily_mood_models import DailyMood


class ISODateField(serializers.DateField):
    def to_internal_value(self, value):
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            self.fail("invalid", format="YYYY-MM-DD")
        return super().to_internal_value(value)


class StrictIntegerField(serializers.IntegerField):
    def to_internal_value(self, value):
        if type(value) is not int:
            self.fail("invalid")
        return super().to_internal_value(value)


class TodayQuery(StrictSerializer):
    offset_minutes = serializers.IntegerField(min_value=-840, max_value=840)


class HistoryQuery(StrictSerializer):
    start = ISODateField()
    end = ISODateField()

    def validate(self, values):
        if not 1 <= (values["end"] - values["start"]).days <= 31:
            raise serializers.ValidationError(
                "Use a start-inclusive, end-exclusive range of 1 to 31 days."
            )
        return values


class MoodWrite(StrictSerializer):
    submission_id = serializers.UUIDField()
    day = ISODateField()
    mood = serializers.ChoiceField(choices=DailyMood.Mood.values)
    expected_version = StrictIntegerField(min_value=0, max_value=2147483647)
    offset_minutes = StrictIntegerField(min_value=-840, max_value=840)


class MoodRecord(serializers.Serializer):
    id = serializers.UUIDField()
    day = serializers.DateField()
    offset_minutes = serializers.IntegerField()
    mood = serializers.ChoiceField(choices=DailyMood.Mood.values)
    version = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class TodayResponse(serializers.Serializer):
    day = serializers.DateField(allow_null=True)
    offset_minutes = serializers.IntegerField(allow_null=True)
    record = MoodRecord(allow_null=True)


class WriteResponse(serializers.Serializer):
    record = MoodRecord()


class HistoryResponse(serializers.Serializer):
    results = MoodRecord(many=True)


def query(request, serializer_class):
    if any(len(values) != 1 for _, values in request.query_params.lists()):
        raise serializers.ValidationError("Repeated query parameters are not supported.")
    serializer = serializer_class(data=request.query_params.dict())
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class MemberDailyMoodToday(APIView):
    permission_classes = [IsMember]

    @extend_schema(parameters=[TodayQuery], responses=TodayResponse)
    def get(self, request):
        return Response(services.member_today(actor=request.user, **query(request, TodayQuery)))

    @extend_schema(
        parameters=[
            OpenApiParameter("Idempotency-Key", str, OpenApiParameter.HEADER, required=True)
        ],
        request=MoodWrite,
        responses={200: WriteResponse, 201: WriteResponse},
    )
    @idempotent("wellness.daily_mood.save", allow_expired_replay=True)
    def put(self, request):
        if request.query_params:
            raise serializers.ValidationError("Put timezone and day in the request body.")
        body = MoodWrite(data=request.data)
        body.is_valid(raise_exception=True)
        data, status = services.save_daily_mood(actor=request.user, **body.validated_data)
        return Response(data, status=status)


class MemberDailyMoodHistory(APIView):
    permission_classes = [IsMember]

    @extend_schema(parameters=[HistoryQuery], responses=HistoryResponse)
    def get(self, request):
        return Response(services.member_history(actor=request.user, **query(request, HistoryQuery)))


class StaffDailyMoodToday(APIView):
    permission_classes = [IsCareStaff]

    @extend_schema(responses=TodayResponse)
    def get(self, request, member_id):
        if request.query_params:
            raise serializers.ValidationError("The member’s last saved timezone offset is used.")
        return Response(services.staff_today(actor=request.user, member_id=member_id))


class StaffDailyMoodHistory(APIView):
    permission_classes = [IsCareStaff]

    @extend_schema(parameters=[HistoryQuery], responses=HistoryResponse)
    def get(self, request, member_id):
        return Response(
            services.staff_history(
                actor=request.user, member_id=member_id, **query(request, HistoryQuery)
            )
        )
