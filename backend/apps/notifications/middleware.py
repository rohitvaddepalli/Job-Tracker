from http.cookies import SimpleCookie

from channels.db import database_sync_to_async
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User


@database_sync_to_async
def _get_user_from_token(raw_token: str):
    try:
        token = AccessToken(raw_token)
        user_id = token.get(settings.SIMPLE_JWT["USER_ID_CLAIM"])
        return User.objects.get(id=user_id, is_active=True)
    except Exception:
        return AnonymousUser()


class JWTCookieAuthMiddleware:
    """Authenticate ASGI WebSocket connections via HttpOnly JWT access cookie."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        headers = dict(scope.get("headers", []))
        cookie_header = headers.get(b"cookie", b"").decode("utf-8", errors="ignore")
        cookies = SimpleCookie()
        cookies.load(cookie_header)

        access_morsel = cookies.get(settings.JWT_ACCESS_COOKIE)
        if access_morsel and access_morsel.value:
            scope["user"] = await _get_user_from_token(access_morsel.value)
        else:
            scope["user"] = AnonymousUser()

        return await self.inner(scope, receive, send)
