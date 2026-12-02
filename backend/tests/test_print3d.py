import copy
from datetime import datetime

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.quotes.mesh import ModelError, analyse_model
from apps.quotes.models import Quote, RateCard
from apps.quotes.print3d import Model, PrintSpec, parse_print_rates, price_print
from apps.quotes.pricing import IST
from apps.quotes.ratecard import PLACEHOLDER_RATE_CARD, RateCardInvalid
from apps.quotes.storage import get_storage

from .models3d import CUBE_F, box_obj, box_stl
from .test_auth import sign_in
from .test_orders import ADDR

CARD = PLACEHOLDER_RATE_CARD
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=IST)
CUBE = Model(20, 20, 20, 8.0)


def p(**kw):
    model = kw.pop("model", CUBE)
    card = kw.pop("card", CARD)
    spec = PrintSpec(**{"technology": "fdm", "material": "PLA", "colour": "black", "layer_height": "0.2",
                        "quantity": 2, "infill": 20, "finish": "standard", "pincode": "122001", **kw})
    return price_print(spec, model, card, frozenset(), NOW)


# ---- mesh analysis -------------------------------------------------------------------
@pytest.mark.parametrize("name,data", [("cube.stl", box_stl()), ("cube.obj", box_obj())])
def test_analyse_cube(name, data):
    a = analyse_model(data, name)
    assert (a["x_mm"], a["y_mm"], a["z_mm"]) == (20, 20, 20)
    assert a["volume_cm3"] == 8.0 and a["surface_cm2"] == 24.0 and a["watertight"] and a["warnings"] == []


def test_ascii_stl():
    tris = "".join(" facet normal 0 0 0\n  outer loop\n   vertex 0 0 0\n   vertex 10 0 0\n   vertex 0 10 0\n  endloop\n endfacet\n" for _ in range(1))
    a = analyse_model(f"solid t\n{tris}endsolid t\n".encode(), "t.stl")
    assert a["triangles"] == 1 and not a["watertight"]


def test_open_mesh_and_unit_warnings():
    a = analyse_model(box_stl(faces=CUBE_F[:-2]), "open.stl")
    assert not a["watertight"] and "watertight" in a["warnings"][0]
    tiny = analyse_model(box_stl(1, 1, 1), "inch.stl")
    assert any("inches" in w for w in tiny["warnings"])


@pytest.mark.parametrize("data,name,msg", [
    (b"not a model" * 20, "x.stl", "isn't a valid STL"),
    (b"v 0 0 0\n", "x.obj", "no faces"),
    (b"v 0 0 0\nf 1 2 3\n", "x.obj", "missing vertices"),
    (box_stl(), "x.step", "STL or OBJ"),
])
def test_bad_models(data, name, msg):
    with pytest.raises(ModelError, match=msg):
        analyse_model(data, name)


# ---- pricing ---------------------------------------------------------------------------
def test_fdm_reference_price_hand_checked():
    r = p()
    # material per part = 8 cm³ × (0.3 + 0.7 × 0.20) × 1.10 support = 3.872 cm³; × ₹6 = ₹23.232; × 2 = ₹46.464
    # setup ₹150, subtotal ₹196.464 < ₹300 minimum → top-up ₹103.536; markup 20% on every line
    lines = {l.code: (l.amount, l.cost) for l in r.lines}
    assert lines == {"setup": (18000, 15000), "parts": (5576, 4646), "minimum": (12424, 10354)}
    assert r.goods_total == 36000 and r.shipping == 6000 and r.gst == 7560 and r.total == 49560
    assert r.dispatch == {"fdm": "2026-12-04"} and r.lane == "fdm"


def test_infill_layer_height_and_material_drive_price():
    big = Model(100, 100, 50, 500.0)
    base = p(model=big).total
    assert p(model=big, infill=100).total > base
    assert p(model=big, layer_height="0.12").total > base > p(model=big, layer_height="0.28").total
    assert p(model=big, material="TPU", colour="black").total > base


def test_resin_ignores_infill_and_costs_more():
    big = Model(60, 60, 60, 120.0)
    fdm = p(model=big)
    resin = p(model=big, technology="resin", material="standard", colour="grey", layer_height="0.05")
    assert resin.total > fdm.total and resin.dispatch == {"resin": "2026-12-05"}
    assert "infill" not in next(l.label for l in resin.lines if l.code == "parts")


def test_finishing_and_quantity_breaks():
    big = Model(100, 100, 50, 500.0)
    plain, sanded = p(model=big), p(model=big, finish="sanded")
    fin = next(l for l in sanded.lines if l.code == "finish")
    parts = next(l for l in plain.lines if l.code == "parts")
    assert fin.cost == round(parts.cost * 0.25)
    ten = next(l for l in p(model=big, quantity=10).lines if l.code == "parts")
    assert "10% quantity discount" in ten.label


def test_build_volume_rotation_and_manual():
    assert p(model=Model(240, 20, 20, 10)).status == "priced"  # fits FDM 250³
    r = p(model=Model(300, 20, 20, 10))
    assert r.status == "manual" and "build volume" in r.manual_reasons[0] and r.dispatch
    # resin build 218 × 123 × 250: a 240 × 120 × 100 part fits when rotated
    assert p(model=Model(120, 240, 100, 10), technology="resin", material="standard", colour="grey", layer_height="0.05").status == "priced"
    assert p(quantity=501).status == "manual"


def test_non_watertight_warns():
    r = p(model=Model(20, 20, 20, 8.0, watertight=False))
    assert r.status == "priced" and any("watertight" in w for w in r.warnings)


@pytest.mark.parametrize("kw,msg", [
    ({"material": "nylon"}, "unknown material"),
    ({"colour": "pink"}, "isn't available"),
    ({"layer_height": "0.5"}, "layer height"),
    ({"infill": 33}, "infill"),
    ({"finish": "gold"}, "finish"),
])
def test_invalid_print_specs(kw, msg):
    with pytest.raises(ValueError, match=msg):
        p(**kw)


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d["print3d"]["technologies"].pop("resin"), "resin is missing"),
    (lambda d: d["print3d"]["technologies"]["fdm"]["materials"]["PLA"].__setitem__("per_cm3", 6.5), "integer"),
    (lambda d: d["print3d"]["technologies"]["fdm"].__setitem__("build_mm", [250, 250]), "build_mm"),
    (lambda d: d["print3d"]["finishes"].pop("standard"), "standard"),
])
def test_print_rate_validation(mutate, msg):
    raw = copy.deepcopy(CARD)
    mutate(raw)
    with pytest.raises(RateCardInvalid, match=msg):
        parse_print_rates(raw)


# ---- API flow ------------------------------------------------------------------------------
pytestmark_db = pytest.mark.django_db


@pytest.fixture
def seeded(db):
    call_command("seed_demo", "--reset", verbosity=0)
    get_storage().objects.clear()


def upload_model(client, data=None, name="part.stl"):
    data = data if data is not None else box_stl()
    r = client.post("/api/uploads/", {"filename": name, "size": len(data), "kind": "model"}, format="json")
    assert r.status_code == 201, r.json()
    body = r.json()
    assert body["upload"]["fields"]["Content-Type"] == "application/octet-stream"
    get_storage().put(body["upload"]["fields"]["key"], data)
    done = client.post(f"/api/uploads/{body['id']}/complete/", {"token": body["token"]}, format="json")
    return body, done


SPEC = {"technology": "fdm", "material": "PLA", "colour": "black", "layer_height": "0.2", "infill": 20,
        "finish": "standard", "quantity": 2, "pincode": "122001"}


@pytest.mark.django_db
def test_print_options(api, seeded):
    o = api.get("/api/print/options/").json()
    assert [t["value"] for t in o["technologies"]] == ["fdm", "resin"] and o["max_upload_mb"] == 60
    fdm = o["technologies"][0]
    assert fdm["layer_heights"] == ["0.28", "0.2", "0.12"] and "PLA" in [m["value"] for m in fdm["materials"]]


@pytest.mark.django_db
@pytest.mark.parametrize("payload,field", [
    ({"filename": "part.step", "size": 10, "kind": "model"}, "filename"),
    ({"filename": "part.stl", "size": 61 * 1024 * 1024, "kind": "model"}, "size"),
    ({"filename": "part.stl", "size": 10, "kind": "gerber"}, "filename"),
])
def test_model_upload_validation(api, seeded, payload, field):
    r = api.post("/api/uploads/", payload, format="json")
    assert r.status_code == 400 and field in r.json()["fields"]


@pytest.mark.django_db
def test_print_quote_to_order(api, seeded):
    body, done = upload_model(api)
    assert done.status_code == 200 and done.json()["analysis"]["volume_cm3"] == 8.0
    ids = {"upload_id": body["id"], "upload_token": body["token"]}
    price = api.post("/api/print/price/", {"spec": SPEC, **ids}, format="json")
    assert price.status_code == 200 and price.json()["total"] == 49560 and "cost_total" not in price.json()
    bad = api.post("/api/print/price/", {"spec": {**SPEC, "material": "unobtainium"}, **ids}, format="json")
    assert bad.status_code == 400 and "material" in str(bad.json())

    saved = api.post("/api/print/quotes/", {"spec": {**SPEC, "total": 1}, **ids, "email": "maker@example.com"}, format="json")
    assert saved.status_code == 201
    q = saved.json()
    assert q["service"] == "print3d" and q["result"]["total"] == 49560
    assert q["title"].startswith("3D print · FDM · PLA · 20 × 20 × 20 mm")
    assert ["Part volume", "8 cm³"] in q["summary"]
    assert Quote.objects.get(reference=q["reference"]).service == "print3d"

    customer = APIClient()
    sign_in(customer, "maker@example.com")
    order = customer.post("/api/orders/", {"quote_id": q["id"], "quote_key": q["key"], "shipping_address": ADDR,
                                           "idempotency_key": "print-order-1"}, format="json")
    assert order.status_code == 201, order.json()
    o = order.json()
    assert o["service"] == "print3d" and o["price"]["shipping_zone"] == "Rest of India"
    assert o["dispatch_estimate"] and ["Technology", "FDM (filament)"] in o["summary"]
    lst = customer.get("/api/orders/").json()
    assert lst[0]["title"].startswith("3D print")

    reorder = customer.post(f"/api/orders/{o['reference']}/reorder/").json()
    assert Quote.objects.get(reference=reorder["reference"]).service == "print3d"


@pytest.mark.django_db
def test_print_price_requires_model_upload(api, seeded):
    from .gerbers import blinky_zip
    from .test_quote_api import upload as upload_zip

    body, _ = upload_zip(api, blinky_zip())
    r = api.post("/api/print/price/", {"spec": SPEC, "upload_id": body["id"], "upload_token": body["token"]}, format="json")
    assert r.status_code == 400 and "3D model" in str(r.json())


@pytest.mark.django_db
def test_bad_model_upload_rejected(api, seeded):
    body, done = upload_model(api, b"garbage" * 50)
    assert done.status_code == 422 and "STL" in done.json()["error"]


@pytest.mark.django_db
def test_oversize_print_manual_then_staff_price(api, seeded):
    body, _ = upload_model(api, box_stl(400, 50, 50))
    ids = {"upload_id": body["id"], "upload_token": body["token"]}
    q = api.post("/api/print/quotes/", {"spec": SPEC, **ids, "email": "big@example.com"}, format="json").json()
    assert q["status"] == "MANUAL" and "build volume" in q["result"]["manual_reasons"][0]

    staff = APIClient()
    sign_in(staff, "staff@example.com")
    call_command("make_admin", "staff@example.com", verbosity=0)
    waiting = staff.get("/api/admin/quotes/manual/").json()
    assert waiting[0]["service"] == "print3d" and waiting[0]["title"].startswith("3D print")
    r = staff.post(f"/api/admin/quotes/{q['id']}/manual-price/", {"goods_amount": 250000, "dispatch_days": 6}, format="json")
    assert r.status_code == 200, r.json()
    link_key = r.json()["customer_link"].split("key=")[1]
    buyer = APIClient()
    sign_in(buyer, "big@example.com")
    o = buyer.post("/api/orders/", {"quote_id": q["id"], "quote_key": link_key, "shipping_address": ADDR,
                                    "idempotency_key": "big-print-01"}, format="json")
    assert o.status_code == 201, o.json()
    assert o.json()["price"]["goods_total"] == 250000


@pytest.mark.django_db
def test_seed_adds_print3d_to_existing_rate_card(seeded):
    old = copy.deepcopy(PLACEHOLDER_RATE_CARD)
    old.pop("print3d")
    old["markup_pct"] = 33
    RateCard.publish(old, note="pre-3D card")
    call_command("seed_demo", verbosity=0)
    active = RateCard.active()
    assert "print3d" in active.data and active.data["markup_pct"] == 33 and "3D" in active.note
    call_command("seed_demo", verbosity=0)
    assert RateCard.active().version == active.version  # idempotent


@pytest.mark.django_db
def test_publish_validates_print3d(seeded):
    bad = copy.deepcopy(PLACEHOLDER_RATE_CARD)
    bad["print3d"]["technologies"]["fdm"]["setup"] = -1
    with pytest.raises(RateCardInvalid):
        RateCard.publish(bad, note="bad")
