import pytest
from django.core import mail

from apps.contact.models import ContactMessage

pytestmark = pytest.mark.django_db

VALID = {
    "name": "Asha Verma",
    "email": "asha@example.com",
    "phone": "+91 98765 43210",
    "company": "Example Labs",
    "topic": "quote",
    "message": "Need 20 pcs of a 4-layer board, 80x60 mm.",
    "consent": True,
}


def test_contact_saves_and_emails_admin(api):
    r = api.post("/api/contact/", VALID, format="json")
    assert r.status_code == 201
    msg = ContactMessage.objects.get()
    assert msg.email == "asha@example.com" and msg.ip_address == "127.0.0.1"
    assert len(mail.outbox) == 1 and "Quote or pricing" in mail.outbox[0].subject


def test_contact_validation_errors_are_friendly(api):
    r = api.post("/api/contact/", {**VALID, "email": "nope", "consent": False, "phone": "abc"}, format="json")
    assert r.status_code == 400
    body = r.json()
    assert "error" in body and {"email", "consent", "phone"} <= set(body["fields"])
    assert not ContactMessage.objects.exists()


def test_empty_honeypot_is_accepted(api):
    # Browsers always submit the hidden field, empty.
    r = api.post("/api/contact/", {**VALID, "website": ""}, format="json")
    assert r.status_code == 201
    assert ContactMessage.objects.count() == 1


def test_honeypot_drops_bots(api):
    r = api.post("/api/contact/", {**VALID, "website": "http://spam"}, format="json")
    assert r.status_code == 201
    assert not ContactMessage.objects.exists()


def test_contact_rate_limited(api, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK,
                               "DEFAULT_THROTTLE_RATES": {**settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "contact": "2/hour"}}
    codes = [api.post("/api/contact/", VALID, format="json").status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    assert "Too many requests" in api.post("/api/contact/", VALID, format="json").json()["error"]
