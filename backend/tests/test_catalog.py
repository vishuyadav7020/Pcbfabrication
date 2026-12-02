import pytest
from django.core.management import call_command

from apps.catalog.models import FAQ, Capability, SiteSettings

pytestmark = pytest.mark.django_db


def test_health(api):
    r = api.get("/api/health/")
    assert r.status_code == 200 and r.json()["db"] == "ok"


def test_site_settings_unconfigured_is_friendly(api):
    r = api.get("/api/site/")
    assert r.status_code == 503 and "error" in r.json()


def test_site_settings(api, seeded):
    data = api.get("/api/site/").json()
    assert data["brand_name"] == "LaminixPCB"
    assert data["is_placeholder"] is True
    assert data["whatsapp_url"] == "https://wa.me/918447685442"


def test_capabilities_only_active(api, seeded):
    total = Capability.objects.count()
    Capability.objects.filter(parameter="Material").update(is_active=False)
    rows = api.get("/api/capabilities/").json()
    assert len(rows) == total - 1
    assert {"category", "parameter", "value", "notes"} == set(rows[0])


def test_faqs_published_and_home_filter(api, seeded):
    FAQ.objects.filter(question__startswith="How do I pay").update(is_published=False)
    all_ = api.get("/api/faqs/").json()
    home = api.get("/api/faqs/?home=1").json()
    assert len(all_) == FAQ.objects.filter(is_published=True).count()
    assert 0 < len(home) < len(all_) and all(f["show_on_home"] for f in home)


def test_seed_is_idempotent(seeded):
    call_command("seed_demo", verbosity=0)
    assert SiteSettings.objects.count() == 1
    from apps.catalog.management.commands.seed_demo import load_seed

    seed = load_seed()
    assert Capability.objects.count() == len(seed["capabilities"]) + len(seed["print3d_capabilities"])


def test_csrf_endpoint_sets_cookie(api):
    r = api.get("/api/csrf/")
    assert "csrftoken" in r.cookies
