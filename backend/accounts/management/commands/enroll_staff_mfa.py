import pyotp
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import AuthSession, MFAChallenge, MFADevice, User
from core.audit import record_event
from core.crypto import encrypt_json


class Command(BaseCommand):
    help = "Provision or replace a staff TOTP device through a trusted administrator terminal."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--replace", action="store_true")

    def handle(self, *args, **options):
        with transaction.atomic():
            user = (
                User.objects.select_for_update()
                .filter(email=User.objects.normalize_email(options["email"]))
                .first()
            )
            if user is None or user.role == User.Role.MEMBER or not user.is_active:
                raise CommandError("An active staff-role account is required.")
            device = MFADevice.objects.filter(user=user).first()
            if device is not None and not options["replace"]:
                raise CommandError(
                    "A device already exists. Use --replace for an authorized recovery."
                )
            secret = pyotp.random_base32()
            ciphertext = encrypt_json({"secret": secret})
            if device is None:
                device = MFADevice.objects.create(user=user, secret_ciphertext=ciphertext)
            else:
                device.secret_ciphertext = ciphertext
                device.last_used_step = -1
                device.confirmed_at = None
                device.save(
                    update_fields=[
                        "secret_ciphertext",
                        "last_used_step",
                        "confirmed_at",
                        "updated_at",
                    ]
                )
            now = timezone.now()
            AuthSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=now)
            MFAChallenge.objects.filter(user=user, consumed_at__isnull=True).update(consumed_at=now)
            record_event(
                actor=None,
                action="auth.mfa_provisioned",
                target=device,
                metadata={"reason_code": "privileged_cli"},
            )
        # This is intentionally restricted to the operator's terminal, never an API/log.
        self.stdout.write(
            "Store this enrollment URI securely and deliver it through a trusted channel:"
        )
        self.stdout.write(
            pyotp.TOTP(secret).provisioning_uri(name=str(user.pk), issuer_name="MotherWell")
        )
