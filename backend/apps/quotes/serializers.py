import re

from rest_framework import serializers

from .pricing import Spec
from .ratecard import FINISHES, LANES, MASK_COLOURS, SILK_COLOURS, THICKNESSES

ZIP_NAME = re.compile(r"\.zip$", re.IGNORECASE)


class UploadCreateSerializer(serializers.Serializer):
    filename = serializers.CharField(max_length=255)
    size = serializers.IntegerField(min_value=1)

    def validate_filename(self, v: str) -> str:
        if not ZIP_NAME.search(v):
            raise serializers.ValidationError("Please upload a .zip file containing your Gerber and drill files.")
        return v.replace("/", "_").replace("\\", "_")[-200:]

    def validate_size(self, v: int) -> int:
        limit = self.context["max_bytes"]
        if v > limit:
            raise serializers.ValidationError(f"The file is larger than {limit // (1024 * 1024)} MB.")
        return v


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=100)


class SpecSerializer(serializers.Serializer):
    layers = serializers.ChoiceField(choices=[1, 2, 4, 6])
    width_mm = serializers.FloatField(min_value=1, max_value=2000)
    height_mm = serializers.FloatField(min_value=1, max_value=2000)
    quantity = serializers.IntegerField(min_value=1, max_value=1_000_000)
    thickness_mm = serializers.ChoiceField(choices=THICKNESSES, default="1.6")
    copper_oz = serializers.ChoiceField(choices=[1, 2], default=1)
    finish = serializers.ChoiceField(choices=FINISHES, default="HASL_LF")
    mask_colour = serializers.ChoiceField(choices=MASK_COLOURS, default="green")
    silk_colour = serializers.ChoiceField(choices=SILK_COLOURS, default="white")
    lane = serializers.ChoiceField(choices=LANES, default="express")
    electrical_test = serializers.BooleanField(default=True)
    pincode = serializers.RegexField(r"^[1-9][0-9]{5}$", required=False, allow_blank=True, allow_null=True,
                                     error_messages={"invalid": "Enter a valid 6-digit pincode."})



def spec_from(data: dict) -> Spec:
    d = dict(data)
    d["pincode"] = d.get("pincode") or None
    return Spec(**d)


class PriceRequestSerializer(serializers.Serializer):
    spec = SpecSerializer()
    upload_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    upload_token = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class SaveQuoteSerializer(PriceRequestSerializer):
    upload_id = serializers.CharField()
    upload_token = serializers.CharField()
    email = serializers.EmailField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)
