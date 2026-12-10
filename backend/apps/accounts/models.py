import uuid

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email: str, password: str | None = None, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=255)
    full_name = models.CharField(max_length=200, blank=True, default="")
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    # Notification preferences
    web_push_enabled = models.BooleanField(default=True)
    telegram_chat_id = models.CharField(max_length=64, null=True, blank=True)
    notify_on_applied = models.BooleanField(default=False)
    notify_on_rejected = models.BooleanField(default=False)
    muted_companies = models.JSONField(default=list, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        db_table = "accounts_user"

    def __str__(self) -> str:
        return self.email


class GmailAccount(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="gmail_accounts")
    email_address = models.EmailField(max_length=255)
    encrypted_access_token = models.TextField()
    encrypted_refresh_token = models.TextField()
    token_expires_at = models.DateTimeField()
    last_history_id = models.CharField(max_length=64, null=True, blank=True)
    watch_expiration = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_run_emails_scanned = models.PositiveIntegerField(default=0)
    last_run_jobs_updated = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_gmailaccount"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "email_address"],
                name="uq_user_gmail_email",
            ),
        ]
        indexes = [
            models.Index(
                fields=["watch_expiration"],
                name="idx_gmail_watch_exp",
                condition=models.Q(is_active=True),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.email_address} ({'active' if self.is_active else 'inactive'})"


class IntegrationConfig(models.Model):
    """Per-user encrypted API keys and runtime integration settings."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="integration_config"
    )
    encrypted_gemini_api_key = models.TextField(blank=True, default="")
    encrypted_groq_api_key = models.TextField(blank=True, default="")
    encrypted_openrouter_api_key = models.TextField(blank=True, default="")
    encrypted_opencode_api_key = models.TextField(blank=True, default="")
    ollama_base_url = models.CharField(max_length=255, blank=True, default="")
    ollama_model = models.CharField(max_length=100, blank=True, default="qwen3.5:2b")
    google_client_id = models.CharField(max_length=255, blank=True, default="")
    encrypted_google_client_secret = models.TextField(blank=True, default="")
    default_backfill_days = models.PositiveIntegerField(default=60)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_integrationconfig"

    def __str__(self) -> str:
        return f"IntegrationConfig({self.user.email})"


class ImapAccount(models.Model):
    """Generic IMAP inbox credentials (encrypted at rest) for Outlook, iCloud, Fastmail, etc."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="imap_accounts")
    email_address = models.EmailField(max_length=255)
    imap_host = models.CharField(max_length=255)
    imap_port = models.PositiveIntegerField(default=993)
    use_ssl = models.BooleanField(default=True)
    username = models.CharField(max_length=255)
    encrypted_password = models.TextField(blank=True, default="")
    mailbox = models.CharField(max_length=100, default="INBOX")
    last_uid = models.BigIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_run_emails_scanned = models.PositiveIntegerField(default=0)
    last_run_jobs_updated = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_imapaccount"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "email_address"],
                name="uq_user_imap_email",
            ),
        ]

    def __str__(self) -> str:
        state = "active" if self.is_active else "inactive"
        return f"{self.email_address}@{self.imap_host} ({state})"
