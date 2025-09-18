from django.conf import settings
from django.http import JsonResponse
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import AllowAny
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status

def set_refresh_cookie(resp, refresh: str):
    resp.set_cookie(
        settings.REFRESH_COOKIE_NAME, refresh,
        httponly=True, secure=settings.REFRESH_COOKIE_SECURE,
        samesite=settings.REFRESH_COOKIE_SAMESITE, path=settings.REFRESH_COOKIE_PATH,
        max_age=7*24*3600,
    )

class CookieTokenObtainPairView(TokenObtainPairView):
    permission_classes = [AllowAny]
    def post(self, request, *args, **kwargs):
        res = super().post(request, *args, **kwargs)   # returns access/refresh
        data = res.data
        refresh = data.pop("refresh", None)
        if refresh:
            resp = JsonResponse(data)
            set_refresh_cookie(resp, refresh)
            return resp
        return res

class CookieTokenRefreshView(TokenRefreshView):
    permission_classes = [AllowAny]
    def post(self, request, *args, **kwargs):
        # read refresh from cookie if not in body
        if "refresh" not in request.data:
            tok = request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
            if not tok:
                return Response({"detail":"no refresh"}, status=401)
            request._full_data = request._full_data.copy()  # DRF hack to mutate
            request._full_data["refresh"] = tok
        res = super().post(request, *args, **kwargs)
        data = res.data
        refresh = data.pop("refresh", None)
        resp = JsonResponse(data)
        if refresh:
            set_refresh_cookie(resp, refresh)
        return resp

@api_view(["POST"])
def logout_view(_request):
    # blacklist current refresh if present
    tok = _request.COOKIES.get(settings.REFRESH_COOKIE_NAME)
    if tok:
        try:
            RefreshToken(tok).blacklist()
        except Exception:
            pass
    resp = Response({"ok": True})
    resp.delete_cookie(settings.REFRESH_COOKIE_NAME, path=settings.REFRESH_COOKIE_PATH)
    return resp

@api_view(["GET"])
def me(request):
    u = request.user
    if not u.is_authenticated:
        return Response(status=401)
    return Response({"username": u.username, "perms": sorted(list(u.get_all_permissions()))})
