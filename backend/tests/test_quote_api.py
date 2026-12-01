import copy

import pytest
from django.core.management import call_command

from apps.quotes.models import Quote, RateCard, Upload
from apps.quotes.ratecard import PLACEHOLDER_RATE_CARD, RateCardInvalid
from apps.quotes.storage import get_storage

from .gerbers import blinky_zip

pytestmark = pytest.mark.django_db

SPEC = {"layers": 2, "width_mm": 50, "height_mm": 30, "quantity": 10, "pincode": "122001"}


@pytest.fixture
def card(db):
    call_command("seed_demo", "--reset", verbosity=0)
    return RateCard.active()


@pytest.fixture(autouse=True)
def _clean_storage():
    get_storage().objects.clear()


def upload(api, data: bytes, name="board.zip"):
    r = api.post("/api/uploads/", {"filename": name, "size": len(data)}, format="json")
    assert r.status_code == 201, r.json()
    body = r.json()
    get_storage().put(body["upload"]["fields"]["key"], data)  # what the browser's presigned POST does
    done = api.post(f"/api/uploads/{body['id']}/complete/", {"token": body["token"]}, format="json")
    return body, done


def test_options(api, card):
    o = api.get("/api/quote/options/").json()
    assert o["layers"] == [1, 2, 4, 6] and o["max_upload_mb"] == 25
    assert o["rate_card_placeholder"] is True and o["rate_card_version"] == 1
    assert [l["value"] for l in o["lanes"]] == ["express", "economy"]


@pytest.mark.parametrize("payload,field", [
    ({"filename": "board.rar", "size": 100}, "filename"),
    ({"filename": "board.zip", "size": 26 * 1024 * 1024}, "size"),
])
def test_create_upload_validation(api, card, payload, field):
    r = api.post("/api/uploads/", payload, format="json")
    assert r.status_code == 400 and field in r.json()["fields"]


def test_upload_and_analyse(api, card):
    body, done = upload(api, blinky_zip())
    assert body["upload"]["fields"]["Content-Type"] == "application/zip"
    assert done.status_code == 200
    data = done.json()
    assert data["status"] == "READY"
    assert data["analysis"]["copper_layers"] == 2 and data["analysis"]["width_mm"] == 50.0
    # completing twice is harmless
    again = api.post(f"/api/uploads/{body['id']}/complete/", {"token": body["token"]}, format="json")
    assert again.status_code == 200


def test_bad_upload_is_rejected_and_deleted(api, card):
    body, done = upload(api, b"definitely not a zip")
    assert done.status_code == 422
    assert "isn't a ZIP" in done.json()["error"]
    assert get_storage().size(body["upload"]["fields"]["key"]) is None


def test_complete_without_file(api, card):
    r = api.post("/api/uploads/", {"filename": "a.zip", "size": 10}, format="json").json()
    done = api.post(f"/api/uploads/{r['id']}/complete/", {"token": r["token"]}, format="json")
    assert done.status_code == 422 and "didn't receive" in done.json()["error"]


def test_upload_token_required(api, card):
    body, _ = upload(api, blinky_zip())
    assert api.post(f"/api/uploads/{body['id']}/complete/", {"token": "wrong"}, format="json").status_code == 403
    assert api.get(f"/api/uploads/{body['id']}/download/?token=wrong").status_code == 403
    assert api.get("/api/uploads/not-an-id/download/?token=x").status_code == 404


def test_download_gives_short_lived_signed_url(api, card):
    body, _ = upload(api, blinky_zip())
    r = api.get(f"/api/uploads/{body['id']}/download/?token={body['token']}").json()
    assert "signed=1" in r["url"] and r["expires_in"] == 300


def test_price_estimate_without_upload(api, card):
    r = api.post("/api/quote/price/", {"spec": SPEC}, format="json")
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "priced" and d["total"] == 243552
    assert "cost_total" not in d and all("cost" not in l for l in d["lines"])  # internal numbers hidden
    assert any("Estimate only" in w for w in d["warnings"])


def test_price_uses_server_measured_values(api, card):
    body, _ = upload(api, blinky_zip(trace_mm=0.1))  # 0.1 mm traces: below the 0.127 standard
    ids = {"upload_id": body["id"], "upload_token": body["token"]}
    r = api.post("/api/quote/price/", {"spec": SPEC, **ids}, format="json").json()
    assert r["status"] == "priced" and any("0.1 mm" in w for w in r["warnings"])
    # the browser can't hide the files' real layer count
    r = api.post("/api/quote/price/", {"spec": {**SPEC, "layers": 1}, **ids}, format="json").json()
    assert r["status"] == "manual" and any("2 copper layers" in m for m in r["manual_reasons"])


def test_price_validation_errors(api, card):
    r = api.post("/api/quote/price/", {"spec": {**SPEC, "layers": 3, "pincode": "12"}}, format="json")
    assert r.status_code == 400
    assert {"layers", "pincode"} <= set(r.json()["fields"]["spec"])


def test_save_and_reopen_quote(api, card):
    body, _ = upload(api, blinky_zip())
    r = api.post("/api/quotes/", {
        "spec": {**SPEC, "total": 1},  # extra/forged fields are ignored
        "upload_id": body["id"], "upload_token": body["token"], "email": "a@example.com",
    }, format="json")
    assert r.status_code == 201, r.json()
    saved = r.json()
    assert saved["reference"].startswith("Q-") and saved["result"]["total"] == 243552
    q = Quote.objects.get(reference=saved["reference"])
    assert q.result["cost_total"] == 167000  # internal cost kept for the margin view
    assert q.status == Quote.Status.PRICED and q.rate_card.version == 1

    got = api.get(f"/api/quotes/{saved['id']}/?key={saved['key']}")
    assert got.status_code == 200
    g = got.json()
    assert g["result"]["total"] == 243552 and "cost_total" not in g["result"]
    assert g["upload"]["analysis"]["copper_layers"] == 2 and g["expired"] is False
    assert api.get(f"/api/quotes/{saved['id']}/?key=nope").status_code == 404


def test_save_requires_valid_upload(api, card):
    r = api.post("/api/quotes/", {"spec": SPEC, "upload_id": "507f1f77bcf86cd799439011", "upload_token": "x"},
                 format="json")
    assert r.status_code == 404


def test_new_rate_card_does_not_change_saved_quotes(api, card):
    body, _ = upload(api, blinky_zip())
    saved = api.post("/api/quotes/", {"spec": SPEC, "upload_id": body["id"], "upload_token": body["token"]},
                     format="json").json()
    new = copy.deepcopy(PLACEHOLDER_RATE_CARD)
    new["markup_pct"] = 50
    v2 = RateCard.publish(new, note="price rise")
    assert v2.version == 2 and RateCard.active() == v2
    assert RateCard.objects.filter(is_active=True).count() == 1
    # live prices change...
    assert api.post("/api/quote/price/", {"spec": SPEC}, format="json").json()["total"] > 243552
    # ...the saved quote does not
    g = api.get(f"/api/quotes/{saved['id']}/?key={saved['key']}").json()
    assert g["result"]["total"] == 243552 and g["rate_card_version"] == 1


def test_rate_cards_are_immutable(card):
    card.data = {**card.data, "markup_pct": 1}
    with pytest.raises(ValueError, match="immutable"):
        card.save()


def test_publish_rejects_invalid_rate_card(card):
    with pytest.raises(RateCardInvalid):
        RateCard.publish({"lanes": {}})
    assert RateCard.objects.count() == 1


def test_upload_rate_limited(api, card, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "upload": "2/hour"}}
    codes = [api.post("/api/uploads/", {"filename": "a.zip", "size": 10}, format="json").status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    assert Upload.objects.count() == 2


def test_saved_quote_download_needs_key(api, card):
    body, _ = upload(api, blinky_zip())
    saved = api.post("/api/quotes/", {"spec": SPEC, "upload_id": body["id"], "upload_token": body["token"]},
                     format="json").json()
    assert api.get(f"/api/quotes/{saved['id']}/download/?key=bad").status_code == 404
    r = api.get(f"/api/quotes/{saved['id']}/download/?key={saved['key']}")
    assert r.status_code == 200 and "signed=1" in r.json()["url"]
