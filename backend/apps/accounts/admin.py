from django.contrib import admin

from .models import GmailAccount, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "full_name", "is_active", "is_staff", "date_joined")
    search_fields = ("email", "full_name")


@admin.register(GmailAccount)
class GmailAccountAdmin(admin.ModelAdmin):
    list_display = ("email_address", "user", "is_active", "last_synced_at")
    list_filter = ("is_active",)
    search_fields = ("email_address", "user__email")
    exclude = ("encrypted_access_token", "encrypted_refresh_token")
