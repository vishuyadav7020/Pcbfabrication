from django.contrib import admin, messages

from .models import Quote, RateCard, Upload


@admin.register(RateCard)
class RateCardAdmin(admin.ModelAdmin):
    list_display = ("version", "is_active", "note", "created_at")
    readonly_fields = ("version", "created_at", "created_by")

    def changelist_view(self, request, extra_context=None):
        card = RateCard.objects.filter(is_active=True).first()
        if card is None:
            self.message_user(request, "No active rate card: instant quotes are switched off.", messages.ERROR)
        elif card.is_placeholder:
            self.message_user(
                request,
                "The active rate card contains PLACEHOLDER numbers. Enter real rates before taking orders.",
                messages.WARNING,
            )
        return super().changelist_view(request, extra_context)

    def has_change_permission(self, request, obj=None):
        return obj is None  # versions are immutable; publish a new one (React admin in Phase 4)


@admin.register(Upload)
class UploadAdmin(admin.ModelAdmin):
    list_display = ("original_name", "status", "size", "created_at")
    list_filter = ("status",)
    readonly_fields = [f.name for f in Upload._meta.fields]


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ("reference", "status", "email", "created_at", "expires_at")
    list_filter = ("status",)
    search_fields = ("reference", "email")
    readonly_fields = [f.name for f in Quote._meta.fields]
