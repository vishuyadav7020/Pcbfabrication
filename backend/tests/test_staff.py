import copy

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.contact.models import ContactMessage
from apps.orders.models import Order
from apps.quotes.models import Quote, RateCard
from apps.quotes.storage import get_storage
from apps.staff.models import Courier, PartnerFab

from .test_auth import sign_in
from .test_orders import ADDR, checkout, make_quote

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _seed(db):
    call_command("seed_demo", "--reset", verbosity=0)
    get_storage().objects.clear()


@pytest.fixture
def staff():
    c = APIClient()
    sign_in(c, "staff@example.com")
    call_command("make_admin", "staff@example.com", verbosity=0)
    return c


@pytest.fixture
def customer():
    c = APIClient()
    sign_in(c, "asha@example.com")
    return c


@pytest.fixture
def order_ref(customer):
    qid, key = make_quote(customer)
    return checkout(customer, qid, key).json()["reference"]


def test_admin_api_is_staff_only(customer, api):
    for client, code in ((api, 401), (customer, 403)):
        for url in ("/api/admin/dashboard/", "/api/admin/orders/", "/api/admin/couriers/", "/api/admin/ratecards/",
                    "/api/admin/customers/", "/api/admin/orders.csv"):
            assert client.get(url).status_code == code, url
    assert customer.post("/api/admin/couriers/", {"name": "X"}, format="json").status_code == 403


def test_make_admin_command():
    call_command("make_admin", "boss@example.com", verbosity=0)
    assert User.objects.get(email="boss@example.com").role == "ADMIN"
    call_command("make_admin", "boss@example.com", "--remove", verbosity=0)
    assert User.objects.get(email="boss@example.com").role == "CUSTOMER"


# ---- couriers ---------------------------------------------------------------------
def test_courier_add_edit_remove(staff):
    r = staff.post("/api/admin/couriers/", {"name": "Shree Maruti", "tracking_url_template": "https://track.example/{tracking}"},
                   format="json")
    assert r.status_code == 201, r.json()
    c = r.json()
    assert c["example_url"] == "https://track.example/ABC123" and c["is_active"] is True
    names = [x["name"] for x in staff.get("/api/admin/couriers/").json()]
    assert "Shree Maruti" in names and "Blue Dart" in names  # seeded
    r = staff.patch(f"/api/admin/couriers/{c['id']}/", {"phone": "+91 11 1234 5678"}, format="json")
    assert r.json()["phone"] == "+91 11 1234 5678"
    r = staff.delete(f"/api/admin/couriers/{c['id']}/")
    assert r.json()["removed"] is True and not Courier.objects.filter(name="Shree Maruti").exists()


@pytest.mark.parametrize("payload,field", [
    ({"name": "Blue Dart"}, "name"),                                            # duplicate
    ({"name": "blue dart"}, "name"),                                            # case-insensitive duplicate
    ({"name": "X", "tracking_url_template": "track.example/{tracking}"}, "tracking_url_template"),
    ({"name": "X", "tracking_url_template": "https://track.example/"}, "tracking_url_template"),
])
def test_courier_validation(staff, payload, field):
    r = staff.post("/api/admin/couriers/", payload, format="json")
    assert r.status_code == 400 and field in r.json()["fields"]


def test_removing_used_courier_deactivates_it(staff, order_ref):
    c = Courier.objects.get(name="Delhivery")
    c.tracking_url_template = "https://dl.example/track/{tracking}"
    c.save()
    staff.patch(f"/api/admin/orders/{order_ref}/shipping/", {"courier_id": str(c.pk), "tracking_number": "DL 123"}, format="json")
    r = staff.delete(f"/api/admin/couriers/{c.pk}/").json()
    assert r["removed"] is False and r["deactivated"] is True
    c.refresh_from_db()
    assert c.is_active is False
    o = Order.objects.get()
    assert o.courier == "Delhivery" and o.tracking_url == "https://dl.example/track/DL%20123"  # history kept
    assert "Delhivery" not in [x["name"] for x in staff.get("/api/admin/couriers/?active=1").json()]
    # a removed courier can't be chosen for another order
    other = Courier.objects.get(name="DTDC")
    staff.patch(f"/api/admin/orders/{order_ref}/shipping/", {"courier_id": str(other.pk)}, format="json")
    r = staff.patch(f"/api/admin/orders/{order_ref}/shipping/", {"courier_id": str(c.pk)}, format="json")
    assert r.status_code == 400


# ---- order management ---------------------------------------------------------------
def test_full_order_lifecycle(staff, customer, order_ref):
    base = f"/api/admin/orders/{order_ref}"
    d = staff.get(base + "/").json()
    assert d["customer"]["email"] == "asha@example.com" and d["margin"]["fab_cost_is_actual"] is False
    assert {s["value"] for s in d["next_statuses"]} == {"DFM_ISSUES", "APPROVED", "CANCELLED"}

    staff.post(base + "/comments/", {"body": "Internal: check annular ring", "is_internal": True}, format="json")
    staff.post(base + "/comments/", {"body": "Via too close to the edge"}, format="json")
    staff.post(base + "/status/", {"to": "DFM_ISSUES", "note": "Via near edge"}, format="json")
    cust = customer.get(f"/api/orders/{order_ref}/").json()
    assert [c["body"] for c in cust["comments"]] == ["Via too close to the edge"]  # internal note hidden
    customer.post(f"/api/orders/{order_ref}/approve/")

    fab = PartnerFab.objects.create(name="Shenzhen Fab", lanes=["economy", "express"])
    d = staff.post(base + "/status/", {"to": "IN_FABRICATION"}, format="json")
    assert d.status_code == 400 and "partner fab" in d.json()["error"]
    staff.patch(base + "/fab/", {"partner_fab_id": str(fab.pk), "fab_order_number": "SZ-991", "fab_cost": 90000,
                                 "fab_expected_date": "2026-12-10"}, format="json")
    d = staff.post(base + "/status/", {"to": "IN_FABRICATION"}, format="json").json()
    assert "payment" in d["error"]
    d = staff.post(base + "/payment/", {"paid": True, "reference": "UTR123456"}, format="json").json()
    assert d["payment"]["status"] == "PAID" and "UTR123456" in d["events"][-1]["note"]
    staff.post(base + "/status/", {"to": "IN_FABRICATION"}, format="json")
    staff.post(base + "/status/", {"to": "QC_INSPECTION"}, format="json")
    d = staff.post(base + "/rating/", {"score": 4, "notes": "Good finish, slight mask offset"}, format="json").json()
    assert d["rating"]["score"] == 4

    bd = Courier.objects.get(name="Blue Dart")
    bd.tracking_url_template = "https://bd.example/t?n={tracking}"
    bd.save()
    d = staff.patch(base + "/shipping/", {"courier_id": str(bd.pk), "tracking_number": "BD998877", "shipping_cost": 9000},
                    format="json").json()
    assert d["shipping"]["tracking_url"] == "https://bd.example/t?n=BD998877"
    d = staff.post(base + "/status/", {"to": "SHIPPED"}, format="json").json()
    assert d["status"] == "SHIPPED" and d["shipping"]["shipped_at"]
    m = d["margin"]
    assert m["fab_cost_is_actual"] and m["shipping_cost_is_actual"]
    assert m["gross_margin"] == m["revenue_ex_gst"] - 90000 - 9000
    cust = customer.get(f"/api/orders/{order_ref}/").json()
    assert cust["tracking"] == {"courier": "Blue Dart", "number": "BD998877", "url": "https://bd.example/t?n=BD998877"}
    assert "fab_cost" not in str(cust) and "margin" not in cust  # internal numbers never reach customers
    assert PartnerFab.objects.get(pk=fab.pk).ratings.count() == 1


def test_invalid_transition_rejected(staff, order_ref):
    r = staff.post(f"/api/admin/orders/{order_ref}/status/", {"to": "SHIPPED"}, format="json")
    assert r.status_code == 400 and "can't be changed" in r.json()["error"]


def test_dfm_screenshot_attachment(staff, customer, order_ref):
    base = f"/api/admin/orders/{order_ref}"
    r = staff.post(base + "/attachments/", {"filename": "edge.png", "content_type": "image/png", "size": 2000}, format="json")
    assert r.status_code == 201
    key = r.json()["key"]
    assert staff.post(base + "/comments/", {"body": "See screenshot", "attachment_key": key}, format="json").status_code == 400
    get_storage().put(key, b"\x89PNG....")
    staff.post(base + "/comments/", {"body": "See screenshot", "attachment_key": key, "attachment_name": "edge.png"}, format="json")
    cust = customer.get(f"/api/orders/{order_ref}/").json()
    assert cust["comments"][0]["attachment"]["name"] == "edge.png" and "signed=1" in cust["comments"][0]["attachment"]["url"]
    bad = staff.post(base + "/attachments/", {"filename": "x.exe", "content_type": "application/x-msdownload", "size": 10}, format="json")
    assert bad.status_code == 400
    big = staff.post(base + "/attachments/", {"filename": "x.png", "content_type": "image/png", "size": 6 * 1024 * 1024}, format="json")
    assert "5 MB" in str(big.json())


def test_order_list_filters_and_csv(staff, customer, order_ref):
    rows = staff.get("/api/admin/orders/?status=PENDING_DFM").json()
    assert rows["count"] == 1 and rows["results"][0]["customer"] == "asha@example.com"
    assert staff.get("/api/admin/orders/?status=DELIVERED").json()["count"] == 0
    assert staff.get("/api/admin/orders/?status=UNPAID").json()["count"] == 1
    assert staff.get(f"/api/admin/orders/?q={order_ref[-5:]}").json()["count"] == 1
    r = staff.get("/api/admin/orders.csv")
    body = r.content.decode("utf-8-sig")
    assert r["Content-Type"].startswith("text/csv") and order_ref in body and "gross_margin" in body.splitlines()[0]


def test_csv_neutralises_formulas(staff, customer):
    customer.patch("/api/auth/me/", {"name": "=HYPERLINK(\"http://evil\")"}, format="json")
    qid, key = make_quote(customer)
    checkout(customer, qid, key)
    body = staff.get("/api/admin/orders.csv").content.decode("utf-8-sig")
    assert "'=HYPERLINK" in body


def test_dashboard(staff, order_ref):
    Order.objects.update(dispatch_estimate="2026-01-01")
    d = staff.get("/api/admin/dashboard/").json()
    assert d["awaiting_dfm"] == 1 and d["unpaid"] == 1 and d["orders_month"] >= 0
    assert [o["reference"] for o in d["overdue"]] == [order_ref]
    assert d["rate_card_placeholder"] is True


# ---- manual quotes -----------------------------------------------------------------------
def test_manual_quote_priced_by_staff_then_ordered(staff, customer):
    qid, key = make_quote(customer, {"layers": 2, "width_mm": 600, "height_mm": 600, "quantity": 10, "pincode": "122001"})
    waiting = staff.get("/api/admin/quotes/manual/").json()
    assert len(waiting) == 1 and waiting[0]["reasons"]
    r = staff.post(f"/api/admin/quotes/{qid}/manual-price/", {"goods_amount": 5000000, "cost_estimate": 3500000,
                                                              "dispatch_days": 12}, format="json").json()
    link = r["customer_link"]
    assert r["status"] == "MANUAL_PRICED" and r["total"] > 5000000
    new_key = link.split("key=")[1]
    anon = APIClient()
    assert anon.get(f"/api/quotes/{qid}/?key={key}").status_code == 404  # old link replaced (owner still sees it)
    assert anon.get(f"/api/quotes/{qid}/?key={new_key}").status_code == 200
    q = customer.get(f"/api/quotes/{qid}/?key={new_key}").json()
    assert q["status"] == "MANUAL_PRICED" and q["result"]["lines"][0]["amount"] == 5000000
    o = checkout(customer, qid, new_key, idempotency_key="manual-key-01")
    assert o.status_code == 201, o.json()
    assert o.json()["price"]["goods_total"] == 5000000 and o.json()["price"]["shipping_zone"] == "Rest of India"


# ---- rate cards ---------------------------------------------------------------------------
def test_rate_card_publish_and_history(staff):
    r = staff.get("/api/admin/ratecards/").json()
    data = copy.deepcopy(r["active"]["data"])
    data["markup_pct"] = 25
    data["is_placeholder"] = False
    assert staff.post("/api/admin/ratecards/", {"data": data}, format="json").status_code == 400  # note required
    p = staff.post("/api/admin/ratecards/", {"data": data, "note": "Real markup"}, format="json")
    assert p.status_code == 201 and p.json()["version"] == 2
    h = staff.get("/api/admin/ratecards/").json()
    assert [c["version"] for c in h["history"]] == [2, 1] and h["active"]["version"] == 2
    assert h["history"][0]["created_by"] == "staff@example.com"
    assert staff.get("/api/admin/ratecards/1/").json()["data"]["markup_pct"] == 20
    bad = copy.deepcopy(data)
    bad["gst_pct"] = 80
    r = staff.post("/api/admin/ratecards/", {"data": bad, "note": "oops"}, format="json")
    assert r.status_code == 400 and "gst_pct" in r.json()["error"] and RateCard.objects.count() == 2


# ---- content editors ------------------------------------------------------------------------
def test_capabilities_faq_holidays_crud(staff, api):
    c = staff.post("/api/admin/capabilities/", {"category": "Board", "parameter": "Max layers", "value": "8"}, format="json").json()
    assert any(x["parameter"] == "Max layers" for x in api.get("/api/capabilities/").json())
    staff.patch(f"/api/admin/capabilities/{c['id']}/", {"is_active": False}, format="json")
    assert not any(x["parameter"] == "Max layers" for x in api.get("/api/capabilities/").json())
    f = staff.post("/api/admin/faqs/", {"question": "Do you ship to Nepal?", "answer": "Not yet.", "is_published": True}, format="json").json()
    assert any(x["question"] == "Do you ship to Nepal?" for x in api.get("/api/faqs/").json())
    assert staff.delete(f"/api/admin/faqs/{f['id']}/").status_code == 204
    h = staff.post("/api/admin/holidays/", {"date": "2027-03-22", "name": "Holi"}, format="json")
    assert h.status_code == 201
    dup = staff.post("/api/admin/holidays/", {"date": "2027-03-22", "name": "Holi again"}, format="json")
    sunday = staff.post("/api/admin/holidays/", {"date": "2027-03-21", "name": "Sunday"}, format="json")
    assert dup.status_code == 400 and sunday.status_code == 400 and "Sundays" in str(sunday.json())
    assert staff.get("/api/admin/capabilities/not-an-id/").status_code == 404


def test_site_settings_edit(staff, api):
    r = staff.patch("/api/admin/site/", {"legal_name": "Tamric PCBs Private Limited", "gstin": "06ABCDE1234F1Z4",
                                         "is_placeholder": False}, format="json")
    assert r.status_code == 200
    assert api.get("/api/site/").json()["legal_name"] == "Tamric PCBs Private Limited"
    bad = staff.patch("/api/admin/site/", {"gstin": "06ABCDE1234F1Z5"}, format="json")
    assert bad.status_code == 400


# ---- customers & messages ----------------------------------------------------------------------
def test_customers_and_pay_later(staff, customer, order_ref):
    rows = staff.get("/api/admin/customers/?q=asha").json()
    assert rows[0]["orders"] == 1 and rows[0]["spent"] > 0
    r = staff.patch(f"/api/admin/customers/{rows[0]['id']}/", {"pay_later_approved": True}, format="json")
    assert r.json()["pay_later_approved"] is True and User.objects.get(email="asha@example.com").pay_later_approved
    me = staff.get("/api/admin/customers/?q=staff").json()[0]
    assert staff.patch(f"/api/admin/customers/{me['id']}/", {"is_active": False}, format="json").status_code == 400


def test_messages(staff):
    m = ContactMessage.objects.create(name="A", email="a@example.com", message="Hello there team", consent=True)
    rows = staff.get("/api/admin/messages/?open=1").json()
    assert rows[0]["topic_label"] == "Something else"
    staff.patch(f"/api/admin/messages/{m.pk}/", {"is_handled": True, "message": "tampered"}, format="json")
    m.refresh_from_db()
    assert m.is_handled and m.message == "Hello there team"
    assert staff.get("/api/admin/messages/?open=1").json() == []
