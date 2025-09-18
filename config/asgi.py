import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application
from django.urls import re_path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_asgi_app = get_asgi_application()

from auth import JWTQueryAuthMiddleware  # noqa: E402
from jobs.consumers import JobConsumer  # noqa: E402


application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": JWTQueryAuthMiddleware(
            URLRouter([re_path(r"^ws/jobs/(?P<job_id>\w+)$", JobConsumer.as_asgi())])
        ),
    }
)
