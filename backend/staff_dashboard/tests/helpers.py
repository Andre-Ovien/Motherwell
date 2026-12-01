import pyotp
from django.test import Client
from django.utils import timezone

from accounts.models import MFADevice
from core.crypto import decrypt_json, encrypt_json

PASSWORD = "Synthetic-dashboard-password-483!"


def staff_client(user, *, enforce_csrf_checks=False):
    """Exercise the actual password/MFA/browser-session path with synthetic users."""
    user.set_password(PASSWORD)
    user.save(update_fields=["password", "updated_at"])
    device = MFADevice.objects.filter(user=user).first()
    if device is None:
        secret = pyotp.random_base32()
        device = MFADevice.objects.create(
            user=user, secret_ciphertext=encrypt_json({"secret": secret})
        )
    else:
        secret = decrypt_json(device.secret_ciphertext)["secret"]
    client = Client(enforce_csrf_checks=enforce_csrf_checks)
    page = client.get("/staff/login/")
    csrf = page.context["csrf_token"] if enforce_csrf_checks else ""
    result = client.post(
        "/staff/login/", {"email": user.email, "password": PASSWORD, "csrfmiddlewaretoken": csrf}
    )
    assert result.status_code == 302, result.content
    page = client.get("/staff/mfa/")
    csrf = page.context["csrf_token"] if enforce_csrf_checks else ""
    step = max(int(timezone.now().timestamp()) // 30, device.last_used_step + 1)
    result = client.post(
        "/staff/mfa/", {"code": pyotp.TOTP(secret).at(step * 30), "csrfmiddlewaretoken": csrf}
    )
    assert result.status_code == 302 and result.url == "/staff/", result.content
    return client
