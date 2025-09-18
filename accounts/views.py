from django.shortcuts import render
from django.contrib.auth import authenticate, login, logout
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf_cookie(_request):
    return Response({"ok": True})

@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    u = authenticate(request, username=request.data.get("username"), password=request.data.get("password"))
    if not u:
        return Response({"detail": "Invalid credentials"}, status=401)
    login(request, u)
    return Response({"ok": True})

@api_view(["POST"])
def logout_view(request):
    logout(request)
    return Response({"ok": True})

@api_view(["GET"])
def me(request):
    u = request.user
    return Response({"username": u.username, "perms": sorted(list(u.get_all_permissions()))})

# Create your views here.
