import uuid

from django.conf import settings


class BodyTooLarge(Exception):
    pass


class BoundedBodyASGI:
    """Reject oversized requests before Django's ASGI body spool accumulates them."""

    def __init__(self, application):
        self.application = application

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.application(scope, receive, send)
        limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE
        headers = dict(scope.get("headers", []))
        try:
            declared = int(headers.get(b"content-length", b"0"))
        except ValueError:
            return await self.reject(send, 400)
        if declared < 0:
            return await self.reject(send, 400)
        if declared > limit:
            return await self.reject(send, 413)
        received = 0

        async def limited_receive():
            nonlocal received
            event = await receive()
            if event["type"] == "http.request":
                received += len(event.get("body", b""))
                if received > limit:
                    raise BodyTooLarge()
            return event

        try:
            await self.application(scope, limited_receive, send)
        except BodyTooLarge:
            await self.reject(send, 413)

    @staticmethod
    async def reject(send, status):
        body = (
            b'{"code":"request_too_large"}'
            if status == 413
            else b'{"code":"invalid_content_length"}'
        )
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"cache-control", b"no-store, private"),
                    (b"x-request-id", uuid.uuid4().hex.encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body, "more_body": False})
