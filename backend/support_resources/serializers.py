from urllib.parse import urlsplit

from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from core.serializers import StrictSerializer

from .models import ResourcePublication, SupportResource


class SecureURLField(serializers.URLField):
    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        parsed = urlsplit(value)
        if parsed.scheme != "https" or parsed.username or parsed.password:
            raise serializers.ValidationError("Use an HTTPS URL without embedded credentials.")
        return value


class PolicyInputSerializer(StrictSerializer):
    monitoring_notice = serializers.CharField(max_length=2000)
    care_hours = serializers.CharField(max_length=2000)
    response_expectations = serializers.CharField(max_length=2000)
    after_hours_instructions = serializers.CharField(max_length=4000)
    emergency_instructions = serializers.CharField(max_length=4000)
    directory_notice = serializers.CharField(max_length=1000)


class ResourceInputSerializer(StrictSerializer):
    resource_key = serializers.RegexField(r"\A[a-z][a-z0-9_-]{0,63}\Z")
    kind = serializers.ChoiceField(choices=SupportResource.Kind.choices)
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(
        max_length=3000, required=False, default="", allow_blank=True
    )
    call_number = serializers.RegexField(
        r"\A\+?[0-9][0-9 -]{1,30}\Z", max_length=32, required=False, default="", allow_blank=True
    )
    sms_number = serializers.RegexField(
        r"\A\+?[0-9][0-9 -]{1,30}\Z", max_length=32, required=False, default="", allow_blank=True
    )
    chat_url = SecureURLField(max_length=1000, required=False, default="", allow_blank=True)
    website_url = SecureURLField(max_length=1000, required=False, default="", allow_blank=True)
    verification_source_url = SecureURLField(max_length=1000)
    region = serializers.RegexField(
        r"\A[A-Z0-9-]{1,16}\Z", required=False, default="", allow_blank=True
    )
    locality = serializers.CharField(max_length=100, required=False, default="", allow_blank=True)
    postal_code = serializers.RegexField(
        r"\A[A-Z0-9 -]{1,16}\Z", required=False, default="", allow_blank=True
    )

    def validate(self, attrs):
        if not any(
            attrs[field] for field in ("call_number", "sms_number", "chat_url", "website_url")
        ):
            raise serializers.ValidationError("At least one contact action is required.")
        if (attrs["locality"] or attrs["postal_code"]) and not attrs["region"]:
            raise serializers.ValidationError("Local resources require a region.")
        if attrs["kind"] in {"emergency_department", "crisis_service"} and not attrs["region"]:
            raise serializers.ValidationError("Regional service entries require a region.")
        attrs["locality"] = attrs["locality"].casefold()
        return attrs


class PublicationInputSerializer(StrictSerializer):
    country = serializers.ChoiceField(choices=["US"])
    version = serializers.IntegerField(min_value=1, max_value=2**31 - 1)
    title = serializers.CharField(max_length=200)
    review_due_at = serializers.DateTimeField()
    policy = PolicyInputSerializer()
    resources = ResourceInputSerializer(many=True, min_length=1, max_length=100)

    def validate_resources(self, resources):
        keys = [row["resource_key"] for row in resources]
        if len(keys) != len(set(keys)):
            raise serializers.ValidationError("Resource keys must be unique within a publication.")
        if not any(row["kind"] == "emergency" and row["call_number"] for row in resources):
            raise serializers.ValidationError("Include a reviewed emergency call action.")
        crisis_rows = [row for row in resources if row["kind"] == "crisis"]
        if not all(
            any(row[field] for row in crisis_rows)
            for field in ("call_number", "sms_number", "chat_url")
        ):
            raise serializers.ValidationError(
                "Include reviewed crisis call, text, and chat actions."
            )
        return resources


class LocationQuerySerializer(StrictSerializer):
    country = serializers.ChoiceField(choices=["US"])
    region = serializers.RegexField(r"\A[A-Z0-9-]{1,16}\Z", required=False)
    locality = serializers.CharField(max_length=100, required=False)
    postal_code = serializers.RegexField(r"\A[A-Z0-9 -]{1,16}\Z", required=False)

    def validate(self, attrs):
        if (attrs.get("locality") or attrs.get("postal_code")) and not attrs.get("region"):
            raise serializers.ValidationError("Specify a region for local resource filtering.")
        if "locality" in attrs:
            attrs["locality"] = attrs["locality"].casefold()
        return attrs


class PublicationSerializer(serializers.ModelSerializer):
    continuously_monitored = serializers.SerializerMethodField()

    class Meta:
        model = ResourcePublication
        fields = [
            "id",
            "country",
            "version",
            "title",
            "policy",
            "published_at",
            "review_due_at",
            "continuously_monitored",
        ]

    def get_continuously_monitored(self, obj) -> bool:
        return False


class ResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportResource
        fields = [
            "id",
            "resource_key",
            "kind",
            "name",
            "description",
            "call_number",
            "sms_number",
            "chat_url",
            "website_url",
            "verification_source_url",
            "region",
            "locality",
            "postal_code",
        ]


@extend_schema_serializer(many=False)
class ResourcePageSerializer(serializers.Serializer):
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = ResourceSerializer(many=True)
    publication = PublicationSerializer()
