from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import FAQ, Capability, SiteSettings
from .serializers import CapabilitySerializer, FAQSerializer, SiteSettingsSerializer


@api_view(["GET"])
def site(request):
    settings = SiteSettings.load()
    if settings is None:
        return Response({"error": "Site settings have not been configured yet."}, status=503)
    return Response(SiteSettingsSerializer(settings).data)


@api_view(["GET"])
def capabilities(request):
    qs = Capability.objects.filter(is_active=True)
    return Response(CapabilitySerializer(qs, many=True).data)


@api_view(["GET"])
def faqs(request):
    qs = FAQ.objects.filter(is_published=True)
    if request.query_params.get("home") == "1":
        qs = qs.filter(show_on_home=True)
    return Response(FAQSerializer(qs, many=True).data)
