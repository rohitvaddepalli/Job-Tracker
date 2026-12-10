from django.urls import path

from .views import (
    GmailDisconnectView,
    GoogleCallbackView,
    GoogleLoginView,
    ImapConnectView,
    ImapDisconnectView,
    LoginView,
    LogoutView,
    MeView,
    RegisterView,
    SettingsView,
)

urlpatterns = [
    path("google/login/", GoogleLoginView.as_view(), name="google-login"),
    path("google/callback/", GoogleCallbackView.as_view(), name="google-callback"),
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("settings/", SettingsView.as_view(), name="auth-settings"),
    path("gmail/disconnect/", GmailDisconnectView.as_view(), name="gmail-disconnect"),
    path("imap/connect/", ImapConnectView.as_view(), name="imap-connect"),
    path("imap/disconnect/", ImapDisconnectView.as_view(), name="imap-disconnect"),
]
