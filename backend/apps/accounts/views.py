import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode

import httpx
from django.conf import settings
from django.contrib.auth import authenticate
from django.shortcuts import redirect
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .crypto import decrypt_token, encrypt_token
from .models import GmailAccount, ImapAccount, IntegrationConfig, User
from .serializers import NotificationPreferencesUpdateSerializer, UserMeSerializer

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GMAIL_SCOPES = [
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/gmail.readonly",
]


def _set_jwt_cookies(response: Response, user: User) -> None:
    refresh = RefreshToken.for_user(user)
    access_token = str(refresh.access_token)
    refresh_token = str(refresh)

    response.set_cookie(
        key=settings.JWT_ACCESS_COOKIE,
        value=access_token,
        httponly=True,
        secure=settings.JWT_COOKIE_SECURE,
        samesite=settings.JWT_COOKIE_SAMESITE,
        max_age=int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        path="/",
    )
    response.set_cookie(
        key=settings.JWT_REFRESH_COOKIE,
        value=refresh_token,
        httponly=True,
        secure=settings.JWT_COOKIE_SECURE,
        samesite=settings.JWT_COOKIE_SAMESITE,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path="/",
    )


def _get_google_oauth_creds(user: User | None = None) -> tuple[str, str]:
    if user and user.is_authenticated:
        cfg = IntegrationConfig.objects.filter(user=user).first()
        if cfg and cfg.google_client_id and cfg.encrypted_google_client_secret:
            return cfg.google_client_id, decrypt_token(cfg.encrypted_google_client_secret)
    return settings.GOOGLE_CLIENT_ID, settings.GOOGLE_CLIENT_SECRET


class GoogleLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        client_id, client_secret = _get_google_oauth_creds(getattr(request, "user", None))
        if (
            not client_id
            or not client_secret
            or client_id.startswith("your-")
            or client_secret.startswith("your-")
        ):
            return redirect(f"{settings.FRONTEND_URL}/?oauth_error=not_configured")

        state = secrets.token_urlsafe(32)
        request.session["google_oauth_state"] = state

        params = {
            "client_id": client_id,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(GMAIL_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return redirect(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


class GoogleCallbackView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        code = request.query_params.get("code")
        state = request.query_params.get("state")
        expected_state = request.session.pop("google_oauth_state", None)

        if not code or not state or state != expected_state:
            return Response(
                {"detail": "Invalid OAuth state or authorization code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client_id, client_secret = _get_google_oauth_creds(getattr(request, "user", None))
        token_resp = httpx.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=15.0,
        )
        if token_resp.status_code != 200:
            return Response(
                {"detail": "Failed to exchange Google authorization code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        token_data = token_resp.json()
        access_token = token_data.get("access_token", "")
        refresh_token = token_data.get("refresh_token", "")
        expires_in = int(token_data.get("expires_in", 3600))

        userinfo_resp = httpx.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10.0,
        )
        if userinfo_resp.status_code != 200:
            return Response(
                {"detail": "Failed to fetch Google user profile."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        userinfo = userinfo_resp.json()
        email = userinfo["email"].lower()
        full_name = userinfo.get("name", "")

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"full_name": full_name},
        )
        if not created and full_name and not user.full_name:
            user.full_name = full_name
            user.save(update_fields=["full_name"])

        existing = GmailAccount.objects.filter(user=user, email_address=email).first()
        encrypted_refresh = (
            encrypt_token(refresh_token)
            if refresh_token
            else (existing.encrypted_refresh_token if existing else "")
        )

        gmail_account, _ = GmailAccount.objects.update_or_create(
            user=user,
            email_address=email,
            defaults={
                "encrypted_access_token": encrypt_token(access_token),
                "encrypted_refresh_token": encrypted_refresh,
                "token_expires_at": timezone.now() + timedelta(seconds=expires_in),
                "is_active": True,
            },
        )

        # Trigger asynchronous 30-day backfill
        try:
            from apps.ingestion.tasks import sync_gmail_account

            sync_gmail_account.delay(str(gmail_account.id), full_backfill=True)
        except Exception:
            logger.warning("Failed to enqueue initial Gmail backfill task.")

        response = redirect(settings.FRONTEND_URL)
        _set_jwt_cookies(response, user)
        return response


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        full_name = (request.data.get("full_name") or "").strip()

        if not email or len(password) < 8:
            return Response(
                {"detail": "Valid email and password (min 8 chars) are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if User.objects.filter(email=email).exists():
            return Response(
                {"detail": "An account with this email already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        user = User.objects.create_user(email=email, password=password, full_name=full_name)
        response = Response(UserMeSerializer(user).data, status=status.HTTP_201_CREATED)
        _set_jwt_cookies(response, user)
        return response


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        user = authenticate(request, email=email, password=password)
        if not user:
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        response = Response(UserMeSerializer(user).data, status=status.HTTP_200_OK)
        _set_jwt_cookies(response, user)
        return response


class LogoutView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(settings.JWT_ACCESS_COOKIE, path="/")
        response.delete_cookie(settings.JWT_REFRESH_COOKIE, path="/")
        return response


class MeView(APIView):
    def get(self, request):
        return Response(UserMeSerializer(request.user).data)

    def patch(self, request):
        serializer = NotificationPreferencesUpdateSerializer(
            request.user, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserMeSerializer(request.user).data)


class GmailDisconnectView(APIView):
    def post(self, request):
        accounts = GmailAccount.objects.filter(user=request.user, is_active=True)
        for account in accounts:
            try:
                raw_token = decrypt_token(account.encrypted_refresh_token) or decrypt_token(
                    account.encrypted_access_token
                )
                if raw_token:
                    httpx.post(GOOGLE_REVOKE_URL, params={"token": raw_token}, timeout=5.0)
            except Exception:
                logger.warning("Best-effort Google token revocation failed.")

            account.is_active = False
            account.encrypted_access_token = ""
            account.encrypted_refresh_token = ""
            account.save(
                update_fields=[
                    "is_active",
                    "encrypted_access_token",
                    "encrypted_refresh_token",
                    "updated_at",
                ]
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class ImapConnectView(APIView):
    def post(self, request):
        from apps.ingestion.imap_client import test_imap_connection

        email_address = (request.data.get("email_address") or "").strip().lower()
        imap_host = (request.data.get("imap_host") or "").strip()
        username = (request.data.get("username") or email_address).strip()
        password = request.data.get("password") or ""
        mailbox = (request.data.get("mailbox") or "INBOX").strip() or "INBOX"
        use_ssl = bool(request.data.get("use_ssl", True))
        try:
            imap_port = int(request.data.get("imap_port", 993 if use_ssl else 143))
        except (TypeError, ValueError):
            imap_port = 993

        if not email_address or not imap_host or not username or not password:
            return Response(
                {"detail": "Email, IMAP host, username, and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            test_imap_connection(
                host=imap_host,
                port=imap_port,
                username=username,
                password=password,
                use_ssl=use_ssl,
                mailbox=mailbox,
            )
        except Exception as exc:
            return Response(
                {"detail": f"IMAP connection failed: {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        account, _ = ImapAccount.objects.update_or_create(
            user=request.user,
            email_address=email_address,
            defaults={
                "imap_host": imap_host,
                "imap_port": imap_port,
                "use_ssl": use_ssl,
                "username": username,
                "encrypted_password": encrypt_token(password),
                "mailbox": mailbox,
                "is_active": True,
            },
        )

        try:
            from apps.ingestion.tasks import sync_imap_account

            sync_imap_account.delay(str(account.id), full_backfill=True)
        except Exception:
            logger.warning("Failed to enqueue initial IMAP backfill task.")

        return Response(
            {"detail": "IMAP inbox connected.", "email_address": account.email_address},
            status=status.HTTP_200_OK,
        )


class ImapDisconnectView(APIView):
    def post(self, request):
        ImapAccount.objects.filter(user=request.user, is_active=True).update(
            is_active=False,
            encrypted_password="",
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


def _serialize_settings(user: User, cfg: IntegrationConfig) -> dict:
    env_gemini = bool(
        settings.GEMINI_API_KEY and not settings.GEMINI_API_KEY.startswith("your-")
    )
    env_groq = bool(settings.GROQ_API_KEY and not settings.GROQ_API_KEY.startswith("your-"))
    env_openrouter = bool(
        settings.OPENROUTER_API_KEY and not settings.OPENROUTER_API_KEY.startswith("your-")
    )
    env_opencode = bool(
        settings.OPENCODE_API_KEY and not settings.OPENCODE_API_KEY.startswith("your-")
    )
    env_google_secret = bool(
        settings.GOOGLE_CLIENT_SECRET and not settings.GOOGLE_CLIENT_SECRET.startswith("your-")
    )
    imap_account = user.imap_accounts.filter(is_active=True).first()
    return {
        "gemini_api_key_set": bool(cfg.encrypted_gemini_api_key) or env_gemini,
        "groq_api_key_set": bool(cfg.encrypted_groq_api_key) or env_groq,
        "openrouter_api_key_set": bool(cfg.encrypted_openrouter_api_key) or env_openrouter,
        "opencode_api_key_set": bool(cfg.encrypted_opencode_api_key) or env_opencode,
        "ollama_base_url": cfg.ollama_base_url or getattr(settings, "OLLAMA_BASE_URL", ""),
        "ollama_model": cfg.ollama_model or getattr(settings, "OLLAMA_MODEL", "qwen3.5:2b"),
        "google_client_id": cfg.google_client_id
        or (
            ""
            if settings.GOOGLE_CLIENT_ID.startswith("your-")
            else settings.GOOGLE_CLIENT_ID
        ),
        "google_client_secret_set": bool(cfg.encrypted_google_client_secret)
        or env_google_secret,
        "google_redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "default_backfill_days": cfg.default_backfill_days,
        "gmail_connected": user.gmail_accounts.filter(is_active=True).exists(),
        "imap_connected": imap_account is not None,
        "imap_email": imap_account.email_address if imap_account else "",
        "imap_host": imap_account.imap_host if imap_account else "",
        "imap_port": imap_account.imap_port if imap_account else 993,
        "notification_preferences": UserMeSerializer(user).data["notification_preferences"],
    }


class SettingsView(APIView):
    def get(self, request):
        cfg, _ = IntegrationConfig.objects.get_or_create(user=request.user)
        return Response(_serialize_settings(request.user, cfg))

    def patch(self, request):
        cfg, _ = IntegrationConfig.objects.get_or_create(user=request.user)
        data = request.data

        if "gemini_api_key" in data:
            val = (data.get("gemini_api_key") or "").strip()
            cfg.encrypted_gemini_api_key = encrypt_token(val) if val else ""
        if "groq_api_key" in data:
            val = (data.get("groq_api_key") or "").strip()
            cfg.encrypted_groq_api_key = encrypt_token(val) if val else ""
        if "openrouter_api_key" in data:
            val = (data.get("openrouter_api_key") or "").strip()
            cfg.encrypted_openrouter_api_key = encrypt_token(val) if val else ""
        if "opencode_api_key" in data:
            val = (data.get("opencode_api_key") or "").strip()
            cfg.encrypted_opencode_api_key = encrypt_token(val) if val else ""
        if "google_client_secret" in data:
            val = (data.get("google_client_secret") or "").strip()
            cfg.encrypted_google_client_secret = encrypt_token(val) if val else ""
        if "google_client_id" in data:
            cfg.google_client_id = (data.get("google_client_id") or "").strip()
        if "ollama_base_url" in data:
            cfg.ollama_base_url = (data.get("ollama_base_url") or "").strip()
        if "ollama_model" in data:
            cfg.ollama_model = (data.get("ollama_model") or "").strip() or "qwen3.5:2b"
        if "default_backfill_days" in data:
            try:
                cfg.default_backfill_days = max(
                    1, min(int(data.get("default_backfill_days")), 180)
                )
            except (TypeError, ValueError):
                pass
        cfg.save()

        pref_fields = {
            k: data[k]
            for k in (
                "full_name",
                "web_push_enabled",
                "telegram_chat_id",
                "notify_on_applied",
                "notify_on_rejected",
                "muted_companies",
            )
            if k in data
        }
        if pref_fields:
            serializer = NotificationPreferencesUpdateSerializer(
                request.user, data=pref_fields, partial=True
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()

        return Response(_serialize_settings(request.user, cfg))
