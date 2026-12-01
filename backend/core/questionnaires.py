"""A deliberately small, bounded form vocabulary for client-approved questions."""

import re

from django.core.exceptions import ValidationError

FIELD_TYPES = frozenset({"text", "boolean", "choice", "integer"})
FIELD_KEYS = frozenset(
    {"key", "label", "type", "required", "options", "max_length", "minimum", "maximum"}
)


def validate_questions(questions):
    if not isinstance(questions, list) or not 1 <= len(questions) <= 40:
        raise ValidationError("A questionnaire must contain between 1 and 40 questions.")
    seen = set()
    for question in questions:
        if not isinstance(question, dict) or set(question) - FIELD_KEYS:
            raise ValidationError("Invalid question definition.")
        key = question.get("key")
        label = question.get("label")
        kind = question.get("type")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", key):
            raise ValidationError("Question keys must be lower-case identifiers.")
        if key in seen:
            raise ValidationError("Question keys must be unique.")
        seen.add(key)
        if not isinstance(label, str) or not 1 <= len(label.strip()) <= 500:
            raise ValidationError("Each question needs a label of at most 500 characters.")
        if (
            not isinstance(kind, str)
            or kind not in FIELD_TYPES
            or not isinstance(question.get("required", False), bool)
        ):
            raise ValidationError("Invalid question type or required flag.")
        if kind == "choice":
            options = question.get("options")
            if (
                not isinstance(options, list)
                or not 1 <= len(options) <= 30
                or any(not isinstance(v, str) or not 1 <= len(v) <= 200 for v in options)
                or len(options) != len(set(options))
            ):
                raise ValidationError("Choice options must be unique bounded strings.")
        elif "options" in question:
            raise ValidationError("Only choice questions can define options.")
        if "max_length" in question:
            limit = question["max_length"]
            if kind != "text" or type(limit) is not int or not 1 <= limit <= 4000:
                raise ValidationError("Text length must be between 1 and 4000.")
        for bound in ("minimum", "maximum"):
            if bound in question and (kind != "integer" or type(question[bound]) is not int):
                raise ValidationError("Only integer questions can define integer bounds.")
        if (
            "minimum" in question
            and "maximum" in question
            and question["minimum"] > question["maximum"]
        ):
            raise ValidationError("Question minimum cannot exceed maximum.")


def validate_answers(questions, answers):
    """Reject unknown keys and coercion rather than storing arbitrary nested JSON."""
    if not isinstance(answers, dict):
        raise ValidationError("Answers must be an object.")
    known = {question["key"] for question in questions}
    if set(answers) - known:
        raise ValidationError("Answers contain unknown question keys.")
    errors = {}
    for question in questions:
        key = question["key"]
        if key not in answers:
            if question.get("required", False):
                errors[key] = "This answer is required."
            continue
        value = answers[key]
        kind = question["type"]
        if kind == "text":
            valid = isinstance(value, str) and len(value) <= question.get("max_length", 2000)
            if question.get("required", False) and isinstance(value, str) and not value.strip():
                valid = False
        elif kind == "boolean":
            valid = type(value) is bool
        elif kind == "choice":
            valid = isinstance(value, str) and value in question["options"]
        else:
            valid = type(value) is int and -(2**31) <= value <= 2**31 - 1
            if valid and "minimum" in question:
                valid = value >= question["minimum"]
            if valid and "maximum" in question:
                valid = value <= question["maximum"]
        if not valid:
            errors[key] = "This answer does not match the published question."
    if errors:
        raise ValidationError(errors)
