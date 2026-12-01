"""Compatibility wrappers for existing migration references.

Shared typed form validation lives in core so enrollment and wellness use the
same bounded vocabulary and strict answer rules.
"""

from core.questionnaires import validate_answers as _validate_answers
from core.questionnaires import validate_questions as _validate_questions


def validate_questions(questions):
    return _validate_questions(questions)


def validate_answers(questions, answers):
    return _validate_answers(questions, answers)
