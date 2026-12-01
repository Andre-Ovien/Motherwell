"""Validate fixed public links without relying on a request Host header."""

from urllib.parse import urlsplit


def staff_origin(value, allowed_hosts, *, allow_local_http=False):
    try:
        parsed = urlsplit(value)
        hostname, port = parsed.hostname, parsed.port
    except (TypeError, ValueError):
        raise ValueError("Invalid staff origin.") from None
    local_http = (
        allow_local_http and parsed.scheme == "http" and hostname in {"localhost", "127.0.0.1"}
    )
    if (
        not isinstance(value, str)
        or any(character.isspace() or character == "\\" for character in value)
        or not hostname
        or hostname not in allowed_hosts
        or hostname.endswith(".invalid")
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or (not local_http and (parsed.scheme != "https" or port not in {None, 443}))
    ):
        raise ValueError("Invalid staff origin.")
    return value.rstrip("/")
