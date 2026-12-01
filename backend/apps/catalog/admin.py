from django.contrib import admin

from .models import FAQ, Capability, Holiday, SiteSettings

admin.site.register(SiteSettings)


@admin.register(Capability)
class CapabilityAdmin(admin.ModelAdmin):
    list_display = ("category", "parameter", "value", "sort_order", "is_active")
    list_filter = ("category", "is_active")


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "category", "sort_order", "is_published", "show_on_home")


admin.site.register(Holiday)
