import re

from rest_framework import serializers

from .models import ContactMessage

PHONE_RE = re.compile(r"^\+?[0-9 ()-]{7,20}$")


class ContactSerializer(serializers.ModelSerializer):
    # Honeypot: real people never see or fill this field.
    website = serializers.CharField(required=False, allow_blank=True, write_only=True)

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "company", "topic", "message", "consent", "website"]
        extra_kwargs = {"message": {"min_length": 10}}

    def create(self, validated_data):
        validated_data.pop("website", None)
        return super().create(validated_data)

    def validate_name(self, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise serializers.ValidationError("Please enter your name.")
        return v

    def validate_phone(self, v: str) -> str:
        v = v.strip()
        if v and not PHONE_RE.match(v):
            raise serializers.ValidationError("Enter a valid phone number, e.g. +91 98765 43210.")
        return v

    def validate_consent(self, v: bool) -> bool:
        if not v:
            raise serializers.ValidationError("Please agree so we can use your details to reply.")
        return v
