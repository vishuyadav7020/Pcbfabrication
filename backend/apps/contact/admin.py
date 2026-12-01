from django.contrib import admin

from .models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "name", "email", "topic", "is_handled")
    list_filter = ("topic", "is_handled")
    search_fields = ("name", "email", "message")
