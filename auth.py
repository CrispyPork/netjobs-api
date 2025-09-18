from urllib.parse import parse_qs
from channels.middleware import BaseMiddleware
from rest_framework_simplejwt.tokens import AccessToken
from django.contrib.auth.models import AnonymousUser, User

class JWTQueryAuthMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        user = AnonymousUser()
        try:
            qs = parse_qs(scope.get("query_string", b"").decode())
            tok = (qs.get("access") or [None])[0]
            if tok:
                payload = AccessToken(tok)
                uid = payload.get("user_id")
                user = await User.objects.aget(pk=uid)
        except Exception:
            user = AnonymousUser()
        scope["user"] = user
        return await super().__call__(scope, receive, send)