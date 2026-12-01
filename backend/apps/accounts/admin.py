from django.contrib import admin

from .models import Address, LoginCode, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("email", "name", "company", "role", "pay_later_approved", "is_active", "date_joined")
    list_filter = ("role", "pay_later_approved", "is_active")
    exclude = ("password",)
    search_fields = ("email", "name", "company")


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "city", "state_code", "pincode", "is_default")


@admin.register(LoginCode)
class LoginCodeAdmin(admin.ModelAdmin):
    list_display = ("email", "created_at", "attempts", "used")
    readonly_fields = ("email", "code_hash", "attempts", "used", "created_at", "ip_address")
