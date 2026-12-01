from rest_framework import serializers

from apps.accounts.serializers import AddressSerializer, clean_gstin

from .models import PaymentMethod


class AddressInput(AddressSerializer):
    class Meta(AddressSerializer.Meta):
        fields = ["name", "company", "phone", "line1", "line2", "city", "state_code", "pincode", "gstin"]


class CheckoutSerializer(serializers.Serializer):
    quote_id = serializers.CharField()
    quote_key = serializers.CharField(required=False, allow_blank=True)
    shipping_address = AddressInput()
    billing_same = serializers.BooleanField(default=True)
    billing_address = AddressInput(required=False)
    gstin = serializers.CharField(required=False, allow_blank=True, max_length=15)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    idempotency_key = serializers.RegexField(r"^[A-Za-z0-9_-]{8,80}$", required=False)
    expected_total = serializers.IntegerField(required=False, min_value=0)
    save_address = serializers.BooleanField(default=True)

    def validate_gstin(self, v):
        return clean_gstin(v)

    def validate(self, data):
        if not data["billing_same"] and not data.get("billing_address"):
            raise serializers.ValidationError({"billing_address": ["Enter a billing address."]})
        billing = data["shipping_address"] if data["billing_same"] else data["billing_address"]
        gstin = data.get("gstin", "")
        if gstin and gstin[:2] != billing["state_code"]:
            raise serializers.ValidationError(
                {"gstin": ["The GSTIN's state must match the billing address state (it decides CGST/SGST or IGST)."]}
            )
        return data


class TokenUploadSerializer(serializers.Serializer):
    upload_id = serializers.CharField()
    upload_token = serializers.CharField()


class CommentSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=5000, min_length=2)
