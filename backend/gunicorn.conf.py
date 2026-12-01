import os

bind = os.environ.get("BIND", "127.0.0.1:8000")
workers = int(os.environ.get("WEB_WORKERS", "2"))
worker_class = "gthread"
threads = int(os.environ.get("WEB_THREADS", "4"))
timeout = 30
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
preload_app = False  # Database pools must never be shared across fork boundaries.
limit_request_line = 4094
limit_request_fields = 50
limit_request_field_size = 4096
accesslog = None  # Edge logs must omit query strings, credentials, and request bodies.
errorlog = "-"
capture_output = False
