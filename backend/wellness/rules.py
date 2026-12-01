import json

from django.core.exceptions import ValidationError

from core.questionnaires import validate_answers, validate_questions


def validate_rules(questions, rules):
    validate_questions(questions)
    if not isinstance(rules, list) or len(rules) > 40:
        raise ValidationError("At most 40 explicit flag rules are supported.")
    by_key = {question["key"]: question for question in questions}
    seen = set()
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"question_key", "equals", "action"}:
            raise ValidationError("Flag rules require question_key, equals and action only.")
        key = rule["question_key"]
        if (
            not isinstance(key, str)
            or key not in by_key
            or not isinstance(rule["action"], str)
            or rule["action"] not in {"review", "urgent"}
        ):
            raise ValidationError("Flag rules must reference a defined question and action.")
        validate_answers([by_key[key]], {key: rule["equals"]})
        identity = json.dumps(rule, sort_keys=True, separators=(",", ":"))
        if identity in seen:
            raise ValidationError("Duplicate flag rules are not permitted.")
        seen.add(identity)


def evaluate_rules(rules, answers):
    """Only typed equality from a published definition; no scoring or code evaluation."""
    actions = {
        rule["action"]
        for rule in rules
        if rule["question_key"] in answers
        and type(answers[rule["question_key"]]) is type(rule["equals"])
        and answers[rule["question_key"]] == rule["equals"]
    }
    return bool(actions), "urgent" in actions
