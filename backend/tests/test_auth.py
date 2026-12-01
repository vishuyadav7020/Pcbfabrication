import re

import pytest
from django.core import mail

from apps.accounts.india import validate_gstin
from apps.accounts.models import LoginCode, User

pytestmark = pytest.mark.django_db


def code_from_mail() -> str:
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)


def sign_in(api, email="asha@example.com", consent=True):
    assert api.post("/api/auth/otp/request/", {"email": email}, format="json").status_code == 200
    r = api.post("/api/auth/otp/verify/", {"email": email, "code": code_from_mail(), "consent": consent}, format="json")
    assert r.status_code == 200, r.json()
    return r.json()


def test_signup_creates_user_with_consent(api):
    data = sign_in(api, "New@Example.com")
    assert data["email"] == "new@example.com" and data["role"] == "CUSTOMER"
    u = User.objects.get(email="new@example.com")
    assert u.consent_at is not None and u.consent_version and not u.has_usable_password()
    me = api.get("/api/auth/me/").json()
    assert me["authenticated"] is True and me["email"] == "new@example.com"
    assert "sign-in code" in mail.outbox[0].subject


def test_new_user_must_consent_and_code_stays_valid(api):
    api.post("/api/auth/otp/request/", {"email": "b@example.com"}, format="json")
    code = code_from_mail()
    r = api.post("/api/auth/otp/verify/", {"email": "b@example.com", "code": code}, format="json")
    assert r.status_code == 400 and r.json()["consent_required"] is True
    assert not User.objects.filter(email="b@example.com").exists()
    r = api.post("/api/auth/otp/verify/", {"email": "b@example.com", "code": code, "consent": True}, format="json")
    assert r.status_code == 200


def test_existing_user_needs_no_consent(api):
    User.objects.create_user("old@example.com")
    sign_in(api, "old@example.com", consent=False)


def test_wrong_code_counts_attempts_then_locks(api):
    api.post("/api/auth/otp/request/", {"email": "c@example.com"}, format="json")
    good = code_from_mail()
    bad = "000000" if good != "000000" else "111111"
    msgs = [api.post("/api/auth/otp/verify/", {"email": "c@example.com", "code": bad, "consent": True}, format="json").json()["error"]
            for _ in range(LoginCode.MAX_ATTEMPTS)]
    assert "4 attempts left" in msgs[0]
    # locked: even the right code fails now
    r = api.post("/api/auth/otp/verify/", {"email": "c@example.com", "code": good, "consent": True}, format="json")
    assert r.status_code == 400 and "expired" in r.json()["error"]


def test_code_is_single_use_and_only_latest_works(api):
    api.post("/api/auth/otp/request/", {"email": "d@example.com"}, format="json")
    first = code_from_mail()
    api.post("/api/auth/otp/request/", {"email": "d@example.com"}, format="json")
    second = code_from_mail()
    if first != second:
        assert api.post("/api/auth/otp/verify/", {"email": "d@example.com", "code": first, "consent": True}, format="json").status_code == 400
    assert api.post("/api/auth/otp/verify/", {"email": "d@example.com", "code": second, "consent": True}, format="json").status_code == 200
    api.post("/api/auth/logout/")
    assert api.post("/api/auth/otp/verify/", {"email": "d@example.com", "code": second}, format="json").status_code == 400


def test_expired_code(api):
    from datetime import timedelta

    from django.utils import timezone

    api.post("/api/auth/otp/request/", {"email": "e@example.com"}, format="json")
    code = code_from_mail()
    LoginCode.objects.update(created_at=timezone.now() - timedelta(minutes=11))
    assert api.post("/api/auth/otp/verify/", {"email": "e@example.com", "code": code, "consent": True}, format="json").status_code == 400


def test_codes_are_stored_hashed(api):
    api.post("/api/auth/otp/request/", {"email": "f@example.com"}, format="json")
    code = code_from_mail()
    assert code not in LoginCode.objects.get().code_hash


def test_otp_rate_limited_per_email(api, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "otp": "3/10min"}}
    codes = [api.post("/api/auth/otp/request/", {"email": "g@example.com"}, format="json").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_logout_and_disabled_user(api):
    sign_in(api, "h@example.com")
    api.post("/api/auth/logout/")
    assert api.get("/api/auth/me/").json() == {"authenticated": False}
    User.objects.filter(email="h@example.com").update(is_active=False)
    api.post("/api/auth/otp/request/", {"email": "h@example.com"}, format="json")
    r = api.post("/api/auth/otp/verify/", {"email": "h@example.com", "code": code_from_mail()}, format="json")
    assert r.status_code == 403


def test_profile_update_validates_gstin(api):
    sign_in(api)
    r = api.patch("/api/auth/me/", {"name": "Asha", "gstin": "27AAPFU0939F1ZX"}, format="json")
    assert r.status_code == 400 and "check character" in r.json()["fields"]["gstin"][0]
    r = api.patch("/api/auth/me/", {"name": "Asha", "gstin": "27aapfu0939f1zv", "role": "ADMIN"}, format="json")
    assert r.status_code == 200 and r.json()["gstin"] == "27AAPFU0939F1ZV" and r.json()["role"] == "CUSTOMER"


ADDR = {"name": "Asha Verma", "phone": "+91 98765 43210", "line1": "12 MG Road", "city": "Bengaluru",
        "state_code": "29", "pincode": "560001"}


def test_addresses_crud_and_default(api):
    assert api.get("/api/account/addresses/").status_code == 401
    sign_in(api)
    a = api.post("/api/account/addresses/", ADDR, format="json").json()
    assert a["is_default"] is True and a["state"] == "Karnataka"
    b = api.post("/api/account/addresses/", {**ADDR, "line1": "Office", "is_default": True}, format="json").json()
    rows = api.get("/api/account/addresses/").json()
    assert [r["is_default"] for r in rows] == [True, False] and rows[0]["id"] == b["id"]
    assert api.delete(f"/api/account/addresses/{a['id']}/").status_code == 204
    assert len(api.get("/api/account/addresses/").json()) == 1


def test_address_validation(api):
    sign_in(api)
    r = api.post("/api/account/addresses/", {**ADDR, "state_code": "99", "pincode": "0123", "phone": "12",
                                             "gstin": "27AAPFU0939F1ZV"}, format="json")
    assert r.status_code == 400 and {"state_code", "pincode", "phone"} <= set(r.json()["fields"])
    r = api.post("/api/account/addresses/", {**ADDR, "gstin": "27AAPFU0939F1ZV"}, format="json")
    assert "registered in Maharashtra" in r.json()["fields"]["gstin"][0]


def test_cannot_touch_other_users_address(api):
    from rest_framework.test import APIClient

    sign_in(api, "owner@example.com")
    a = api.post("/api/account/addresses/", ADDR, format="json").json()
    other = APIClient()
    sign_in(other, "intruder@example.com")
    assert other.delete(f"/api/account/addresses/{a['id']}/").status_code == 404


@pytest.mark.parametrize("gstin,ok", [
    ("27AAPFU0939F1ZV", True), ("29AAGCB7383J1Z4", True), ("06ABCDE1234F1Z4", True),
    ("27AAPFU0939F1ZX", False), ("99AAPFU0939F1ZV", False), ("27AAPFU0939F1Z", False), ("hello", False),
])
def test_gstin_validation(gstin, ok):
    assert (validate_gstin(gstin) is None) == ok
