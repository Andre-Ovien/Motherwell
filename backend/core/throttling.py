import hashlib
import hmac
import ipaddress
import math
import time
from functools import lru_cache

import redis
from django.conf import settings
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.throttling import BaseThrottle

SCRIPT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return n
"""


class ThrottleUnavailable(APIException):
    status_code = 503
    default_detail = "Request limiting is temporarily unavailable."
    default_code = "throttle_unavailable"


@lru_cache(maxsize=1)
def throttle_client():
    options = {}
    if settings.REDIS_URL.startswith("rediss://"):
        options = {"ssl_cert_reqs": "required", "ssl_check_hostname": True}
        if settings.REDIS_CA_CERTS:
            options["ssl_ca_certs"] = settings.REDIS_CA_CERTS
    return redis.Redis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=2,
        socket_timeout=2,
        max_connections=10,
        health_check_interval=30,
        **options,
    )


def client_ip(request):
    remote = request.META.get("REMOTE_ADDR", "unknown")
    if remote in getattr(settings, "TRUSTED_PROXY_IPS", []):
        try:
            # Accept only the single value overwritten by the trusted edge;
            # never pick an attacker-controlled element from an XFF chain.
            return str(ipaddress.ip_address(request.META.get("HTTP_X_REAL_IP", "")))
        except ValueError:
            return remote
    return remote


class APIThrottle(BaseThrottle):
    limit = 120
    scope = "api"
    period = 60

    def identities(self, request):
        actor = getattr(request, "user", None)
        if actor and actor.is_authenticated:
            return [f"actor:{actor.pk}"]
        # Do not trust user-supplied X-Forwarded-For. The edge must normalize
        # REMOTE_ADDR and enforce independent connection/body limits.
        return [f"ip:{client_ip(request)}"]

    def allow_request(self, request, view):
        if not getattr(settings, "THROTTLE_ENABLED", True):
            return True
        window = math.floor(time.time() / self.period)
        try:
            allowed = True
            for identity in self.identities(request):
                digest = hmac.new(
                    settings.SECRET_KEY.encode(), identity.encode(), hashlib.sha256
                ).hexdigest()
                key = f"rl:{self.scope}:{window}:{digest}"
                count = throttle_client().eval(SCRIPT, 1, key, self.period + 1)
                allowed = allowed and count <= self.limit
            return allowed
        except redis.RedisError as exc:
            raise ThrottleUnavailable() from exc

    def wait(self):
        return self.period


class AuthThrottle(APIThrottle):
    limit = 10
    scope = "auth"

    def identities(self, request):
        identities = [f"ip:{client_ip(request)}"]
        if not isinstance(request.data, dict):
            raise ValidationError("The request body must be a JSON object.")
        email = str(request.data.get("email", "")).strip().lower()
        if email:
            identities.append(f"email:{email}")
        return identities
