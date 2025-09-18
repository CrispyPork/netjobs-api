from django.urls import re_path,  path
from .consumers import JobConsumer
websocket_urlpatterns = [  path("ws/jobs/<int:job_id>", JobConsumer.as_asgi()),
                         re_path(r"^ws/jobs/(?P<job_id>\d+)/$", JobConsumer.as_asgi())]