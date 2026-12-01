from collections.abc import Mapping

from rest_framework import serializers


class StrictInputMixin:
    """Reject unknown and read-only input consistently across all domains."""

    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise serializers.ValidationError("Expected a JSON object.")
        unknown = set(data) - set(self.fields)
        read_only = {key for key in data if key in self.fields and self.fields[key].read_only}
        if unknown or read_only:
            raise serializers.ValidationError(
                {key: "This field cannot be submitted." for key in sorted(unknown | read_only)}
            )
        return super().to_internal_value(data)


class StrictSerializer(StrictInputMixin, serializers.Serializer):
    pass
