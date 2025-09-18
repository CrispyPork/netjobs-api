from urllib.parse import parse_qs
from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.contrib.auth.models import AnonymousUser

class JWTAuthMiddleware(BaseMiddleware):
    def __init__(self, inner): super().__init__(inner); self.jwt_auth = JWTAuthentication()

    async def __call__(self, scope, receive, send):
        token = None
        # Query param ?token=...
        qs = parse_qs(scope.get("query_string", b"").decode())
        if "token" in qs and qs["token"]:
            token = qs["token"][0]
        # Or Authorization header
        if not token:
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization")
            if auth and auth.lower().startswith(b"bearer "):
                token = auth.split()[1].decode()

        if token:
            user = await self._authenticate(token)
            scope["user"] = user
        return await super().__call__(scope, receive, send)

    @database_sync_to_async
    def _authenticate(self, token):
        try:
            validated = self.jwt_auth.get_validated_token(token)
            user = self.jwt_auth.get_user(validated)
            return user
        except Exception:
            return AnonymousUser()
