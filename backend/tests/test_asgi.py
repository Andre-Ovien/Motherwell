import asyncio

import pytest
from django.test import override_settings

from core.asgi import BoundedBodyASGI


def test_chunked_body_is_rejected_before_django_accumulates_it():
    passed_bytes = []
    sent = []

    async def app(scope, receive, send):
        while True:
            event = await receive()
            passed_bytes.append(len(event.get("body", b"")))
            if not event.get("more_body"):
                break

    async def scenario():
        chunks = iter(
            [
                {"type": "http.request", "body": b"a" * 10, "more_body": True},
                {"type": "http.request", "body": b"b" * 10, "more_body": False},
            ]
        )

        async def receive():
            return next(chunks)

        async def send(message):
            sent.append(message)

        await BoundedBodyASGI(app)(
            {"type": "http", "path": "/api/test/", "headers": []}, receive, send
        )

    with override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=16):
        asyncio.run(scenario())
    assert passed_bytes == [10]
    assert sent[0]["status"] == 413


@pytest.mark.parametrize("path", ["/api/test/", "/health/live/", "/unknown/", "/static/missing"])
def test_declared_oversized_body_is_rejected_without_reading(path):
    async def forbidden(*args):
        raise AssertionError("Oversized request must not reach the app or receive.")

    sent = []

    async def send(message):
        sent.append(message)

    asyncio.run(
        BoundedBodyASGI(forbidden)(
            {"type": "http", "path": path, "headers": [(b"content-length", b"9999999")]},
            forbidden,
            send,
        )
    )
    assert sent[0]["status"] == 413
