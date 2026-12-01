from .production import *

# Render's HTTP readiness probe must execute the database and Redis checks.
# A redirect alone passes the platform's health check.
SECURE_REDIRECT_EXEMPT = [r"^health/(?:live|ready)/$"]
