import re

from rest_framework import serializers

from .india import STATES, validate_gstin
from .models import Address, User

PHONE_RE = re.compile(r"^\+?[0-9 ()-]{10,20}$")


def clean_gstin(v: str) -> str:
    v = (v or "").strip().upper()
    if v and (err := validate_gstin(v)):
        raise serializers.ValidationError(err)
    return v


class OtpRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class OtpVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Enter the 6-digit code from the email."})
    consent = serializers.BooleanField(default=False)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["email", "name", "phone", "company", "gstin", "role", "pay_later_approved", "date_joined"]
        read_only_fields = ["email", "role", "pay_later_approved", "date_joined"]

    def validate_gstin(self, v):
        return clean_gstin(v)

    def validate_phone(self, v):
        if v and not PHONE_RE.match(v.strip()):
            raise serializers.ValidationError("Enter a valid phone number, e.g. +91 98765 43210.")
        return v.strip()


class AddressSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)
    state = serializers.SerializerMethodField()

    class Meta:
        model = Address
        fields = ["id", "name", "company", "phone", "line1", "line2", "city", "state_code", "state", "pincode",
                  "gstin", "is_default"]

    def get_state(self, obj) -> str:
        return STATES.get(obj.state_code, "")

    def validate_state_code(self, v):
        if v not in STATES:
            raise serializers.ValidationError("Choose a state.")
        return v

    def validate_pincode(self, v):
        if not re.fullmatch(r"[1-9]\d{5}", v or ""):
            raise serializers.ValidationError("Enter a valid 6-digit pincode.")
        return v

    def validate_phone(self, v):
        if not PHONE_RE.match((v or "").strip()):
            raise serializers.ValidationError("Enter a 10-digit mobile number for the courier.")
        return v.strip()

    def validate_gstin(self, v):
        return clean_gstin(v)

    def validate(self, data):
        gstin, state = data.get("gstin"), data.get("state_code")
        if gstin and state and gstin[:2] != state:
            raise serializers.ValidationError(
                {"gstin": [f"This GSTIN is registered in {STATES.get(gstin[:2], 'another state')}, but the address is in {STATES.get(state)}."]}
            )
        return data
