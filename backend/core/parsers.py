from django.conf import settings
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser
from rest_framework.utils import json


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate object key.")
        result[key] = value
    return result


class BoundedObjectJSONParser(JSONParser):
    """One unambiguous JSON object with bounded bytes, nesting, and node count."""

    def parse(self, stream, media_type=None, parser_context=None):
        raw = stream.read(settings.DATA_UPLOAD_MAX_MEMORY_SIZE + 1)
        if len(raw) > settings.DATA_UPLOAD_MAX_MEMORY_SIZE:
            raise ParseError("Request exceeds the body limit.")
        try:
            value = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=json.strict_constant,
            )
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise ParseError("Invalid JSON request.") from exc
        if not isinstance(value, dict):
            raise ParseError("The request body must be a JSON object.")
        stack = [(value, 0)]
        nodes = 0
        while stack:
            node, depth = stack.pop()
            nodes += 1
            if depth > 32 or nodes > 10_000:
                raise ParseError("Request structure exceeds the complexity limit.")
            if isinstance(node, dict):
                stack.extend((child, depth + 1) for child in node.values())
            elif isinstance(node, list):
                stack.extend((child, depth + 1) for child in node)
        return value
