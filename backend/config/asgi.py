import os

from django.core.asgi import get_asgi_application

from core.asgi import BoundedBodyASGI

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
application = BoundedBodyASGI(get_asgi_application())
