from django.conf import settings

class DevCorsCredsMiddleware:
    def __init__(self, get_response): self.get_response = get_response
    def __call__(self, request):
        resp = self.get_response(request)
        origin = request.headers.get("Origin")
        if origin in settings.CORS_ALLOWED_ORIGINS:
            resp["Access-Control-Allow-Credentials"] = "true"
        return resp