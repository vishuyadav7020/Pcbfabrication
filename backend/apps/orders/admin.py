from django.contrib import admin

from .models import DfmComment, Order, OrderEvent


class EventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    readonly_fields = ("from_status", "to_status", "note", "actor", "actor_role", "created_at")
    can_delete = False


class CommentInline(admin.TabularInline):
    model = DfmComment
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Read-mostly until the React admin (Phase 4). Change status via the workflow, not this form."""

    list_display = ("reference", "user", "status", "payment_status", "total", "created_at")
    list_filter = ("status", "payment_status")
    search_fields = ("reference", "user__email")
    readonly_fields = ("reference", "user", "quote", "upload", "rate_card", "spec", "price", "total", "status",
                       "file_revisions", "idempotency_key", "created_at", "updated_at")
    inlines = [EventInline, CommentInline]
