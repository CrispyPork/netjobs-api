from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include

from rest_framework.routers import DefaultRouter
from rest_framework_nested.routers import NestedSimpleRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from accounts.views import csrf_cookie, login_view, logout_view, me

from inventory.views import DeviceViewSet
from templates_app.views import TemplateViewSet, TemplateVersionViewSet
from jobs.views import JobViewSet, JobDeviceViewSet

def health(_): return JsonResponse({"ok": True})

router = DefaultRouter(trailing_slash=False)
router.register(r"devices", DeviceViewSet, basename="device")
router.register(r"templates", TemplateViewSet, basename="template")
router.register(r"templateVersions", TemplateVersionViewSet, basename="template-version")
router.register(r"jobs", JobViewSet, basename="job")
router.register(r"jobDevices", JobDeviceViewSet, basename="job-device")

# nested: /api/jobs/{id}/devices and /api/jobs/{jid}/devices/{did}/logs
jobs_router = NestedSimpleRouter(router, r"jobs", lookup="job")
# (read-only list via @action on JobViewSet) — no extra register needed here

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]

urlpatterns += [
    path("api/auth/csrf", csrf_cookie),   # no trailing slash
    path("api/auth/login", login_view),
    path("api/auth/logout", logout_view),
    path("api/auth/me", me),
]

# urls.py
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns += [
    path("api/auth/token", TokenObtainPairView.as_view()),
    path("api/auth/refresh", TokenRefreshView.as_view()),
]
