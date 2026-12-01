from rest_framework import serializers

from .models import FAQ, Capability, SiteSettings


class SiteSettingsSerializer(serializers.ModelSerializer):
    whatsapp_url = serializers.SerializerMethodField()

    class Meta:
        model = SiteSettings
        fields = [
            "legal_name", "brand_name", "gstin", "address_line1", "address_line2", "city",
            "state", "pincode", "email", "whatsapp", "whatsapp_url", "phone_display", "domain",
            "is_placeholder",
        ]

    def get_whatsapp_url(self, obj) -> str:
        return f"https://wa.me/{obj.whatsapp}"


class CapabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Capability
        fields = ["category", "parameter", "value", "notes"]


class FAQSerializer(serializers.ModelSerializer):
    class Meta:
        model = FAQ
        fields = ["question", "answer", "category", "show_on_home"]
