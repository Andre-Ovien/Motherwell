import logging


class SafeLogFilter(logging.Filter):
    """Do not let framework error logs reproduce URLs, SQL, or exception values."""

    def filter(self, record):
        if record.name.startswith(
            ("django.request", "django.server", "django.db.backends", "django.security")
        ):
            record.msg = "Framework request/database event; investigate by request ID and metrics."
            record.args = ()
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None
        return True
