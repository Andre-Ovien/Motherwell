"""Encrypted text storage; callers see plaintext only after authorized reads."""

from django.db import models

from .crypto import decrypt_json, encrypt_json


class EncryptedTextField(models.TextField):
    """Randomized authenticated encryption, including bulk ORM insert paths.

    This field deliberately does not support content filtering or indexing.
    Fail closed on unknown/corrupt storage; never silently serve legacy plaintext.
    """

    prefix = "mwenc1:"

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None:
            return None
        if (not self.blank and not value.strip()) or (
            self.max_length is not None and len(value) > self.max_length
        ):
            raise ValueError("Invalid encrypted text length.")
        return self.prefix + encrypt_json({"text": value})

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        if not value.startswith(self.prefix):
            raise ValueError("Invalid encrypted storage format.")
        decoded = decrypt_json(value[len(self.prefix) :])
        if not isinstance(decoded, dict) or not isinstance(decoded.get("text"), str):
            raise ValueError("Invalid encrypted storage value.")
        return decoded["text"]
