import threading
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.orders.models import DfmComment, Order, OrderEvent
from apps.orders.models import OrderStatus as S
from apps.orders.workflow import TransitionError, transition
from apps.quotes.models import Quote, Upload
from apps.quotes.storage import get_storage
from drpcb.counters import next_value

from .gerbers import blinky_zip
from .test_auth import sign_in

pytestmark = pytest.mark.django_db

SPEC = {"layers": 2, "width_mm": 50, "height_mm": 30, "quantity": 10, "pincode": "122001"}
ADDR = {"name": "Asha Verma", "phone": "+91 98765 43210", "line1": "12 MG Road", "city": "Bengaluru",
        "state_code": "29", "pincode": "560001"}


@pytest.fixture(autouse=True)
def _seed(db):
    call_command("seed_demo", "--reset", verbosity=0)
    get_storage().objects.clear()


def make_upload(client, data=None):
    data = data or blinky_zip()
    r = client.post("/api/uploads/", {"filename": "b.zip", "size": len(data)}, format="json").json()
    get_storage().put(r["upload"]["fields"]["key"], data)
    client.post(f"/api/uploads/{r['id']}/complete/", {"token": r["token"]}, format="json")
    return r["id"], r["token"]


def make_quote(client, spec=SPEC):
    uid, tok = make_upload(client)
    q = client.post("/api/quotes/", {"spec": spec, "upload_id": uid, "upload_token": tok}, format="json").json()
    return q["id"], q["key"]


@pytest.fixture
def customer():
    c = APIClient()
    sign_in(c, "asha@example.com")
    return c


def checkout(client, qid, key, **extra):
    body = {"quote_id": qid, "quote_key": key, "shipping_address": ADDR, "idempotency_key": "test-key-0001", **extra}
    return client.post("/api/orders/", body, format="json")


def test_checkout_requires_login(api):
    qid, key = make_quote(api)
    r = checkout(api, qid, key)
    assert r.status_code == 401 and r.json()["code"] == "not_authenticated"


def test_checkout_options(customer):
    qid, key = make_quote(customer)
    o = customer.get(f"/api/checkout/options/?quote_id={qid}&key={key}").json()
    assert o["quote"]["reference"].startswith("Q-") and o["already_ordered"] is False
    methods = {m["value"]: m["available"] for m in o["payment_methods"]}
    assert methods == {"razorpay": False, "bank_transfer": True}


def test_checkout_price_uses_delivery_pincode(customer):
    qid, key = make_quote(customer)  # quoted for 122001 (NCR)
    p = customer.post("/api/checkout/price/", {"quote_id": qid, "quote_key": key, "pincode": "560001"},
                      format="json").json()
    assert p["shipping_zone"] == "Rest of India" and p["shipping"] == 12000
    assert "cost_total" not in p


def test_place_order(customer):
    qid, key = make_quote(customer)
    r = checkout(customer, qid, key, notes="Please use matte black if possible")
    assert r.status_code == 201, r.json()
    o = r.json()
    year = timezone.localdate().year % 100
    assert o["reference"] == f"TP{year:02d}-00001"
    assert o["status"] == "PENDING_DFM" and o["payment_status"] == "PENDING"
    assert o["payment_method"] == "bank_transfer" and o["bank_transfer"]["ifsc"]
    assert o["shipping_address"]["state"] == "Karnataka" and o["billing_address"] == o["shipping_address"]
    assert o["price"]["shipping_zone"] == "Rest of India" and "cost_total" not in o["price"]
    assert o["events"][0]["to"] == "PENDING_DFM" and o["events"][0]["by"] == "CUSTOMER"
    assert o["actions"]["cancel"] is True and o["actions"]["reupload"] is False
    order = Order.objects.get()
    assert order.price["cost_total"] > 0  # kept internally for the margin view
    assert order.upload.is_locked and Quote.objects.get(pk=order.quote_id).status == Quote.Status.ORDERED
    # address and profile saved for next time
    assert len(customer.get("/api/account/addresses/").json()) == 1
    assert customer.get("/api/auth/me/").json()["phone"] == ADDR["phone"]


def test_order_is_idempotent(customer):
    qid, key = make_quote(customer)
    a = checkout(customer, qid, key)
    b = checkout(customer, qid, key)
    assert a.status_code == 201 and b.status_code == 200
    assert a.json()["reference"] == b.json()["reference"] and Order.objects.count() == 1


def test_same_quote_cannot_be_ordered_twice(customer):
    qid, key = make_quote(customer)
    checkout(customer, qid, key)
    r = checkout(customer, qid, key, idempotency_key="another-key-02")
    assert r.status_code == 409 and r.json()["code"] == "already_ordered"


def test_price_change_is_confirmed(customer):
    qid, key = make_quote(customer)
    r = checkout(customer, qid, key, expected_total=1)
    assert r.status_code == 409 and r.json()["code"] == "price_changed" and r.json()["total"] > 1
    assert not Order.objects.exists()


def test_expired_quote_must_be_repriced(customer):
    qid, key = make_quote(customer)
    Quote.objects.update(expires_at=timezone.now() - timedelta(days=1))
    r = checkout(customer, qid, key)
    assert r.status_code == 409 and r.json()["code"] == "expired"
    fresh = customer.post(f"/api/quotes/{qid}/refresh/", {"key": key}, format="json").json()
    assert fresh["quote_id"] != qid
    assert checkout(customer, fresh["quote_id"], fresh["key"], idempotency_key="fresh-key-01").status_code == 201


def test_manual_quote_cannot_be_ordered(customer):
    qid, key = make_quote(customer, {**SPEC, "width_mm": 600, "height_mm": 600})
    r = checkout(customer, qid, key)
    assert r.status_code == 400 and r.json()["code"] == "manual"


def test_payment_method_rules(customer, settings):
    qid, key = make_quote(customer)
    assert checkout(customer, qid, key, payment_method="razorpay").json()["code"] == "payment_method"
    settings.PAY_LATER_FOR_ALL = False
    r = checkout(customer, qid, key, payment_method="bank_transfer")
    assert r.status_code == 400 and r.json()["code"] == "payment_method"
    from apps.accounts.models import User
    User.objects.filter(email="asha@example.com").update(pay_later_approved=True)
    assert checkout(customer, qid, key, payment_method="bank_transfer").status_code == 201


def test_gstin_must_match_billing_state(customer):
    qid, key = make_quote(customer)
    r = checkout(customer, qid, key, gstin="27AAPFU0939F1ZV")  # Maharashtra GSTIN, Karnataka address
    assert r.status_code == 400 and "state" in r.json()["fields"]["gstin"][0]
    billing = {**ADDR, "city": "Mumbai", "state_code": "27", "pincode": "400001", "gstin": "27AAPFU0939F1ZV"}
    r = checkout(customer, qid, key, gstin="27AAPFU0939F1ZV", billing_same=False, billing_address=billing)
    assert r.status_code == 201 and r.json()["billing_address"]["state"] == "Maharashtra"
    assert r.json()["shipping_address"]["state"] == "Karnataka"


def test_other_users_cannot_see_or_order(customer):
    qid, key = make_quote(customer)
    ref = checkout(customer, qid, key).json()["reference"]
    other = APIClient()
    sign_in(other, "mallory@example.com")
    assert other.get(f"/api/orders/{ref}/").status_code == 404
    assert other.post(f"/api/orders/{ref}/cancel/").status_code == 404
    assert other.get("/api/orders/").json() == []
    # without the quote key, someone else's quote is invisible
    assert checkout(other, qid, "", idempotency_key="mallory-key-1").status_code == 404


def test_cancel_rules(customer):
    qid, key = make_quote(customer)
    ref = checkout(customer, qid, key).json()["reference"]
    r = customer.post(f"/api/orders/{ref}/cancel/", {"reason": "Ordered by mistake"}, format="json")
    assert r.json()["status"] == "CANCELLED" and r.json()["events"][-1]["note"] == "Ordered by mistake"
    assert customer.post(f"/api/orders/{ref}/cancel/").status_code == 400


def test_cannot_cancel_once_approved(customer):
    qid, key = make_quote(customer)
    ref = checkout(customer, qid, key).json()["reference"]
    transition(Order.objects.get(), S.APPROVED, role="ADMIN")
    r = customer.post(f"/api/orders/{ref}/cancel/")
    assert r.status_code == 400 and "can't be changed" in r.json()["error"]


def test_dfm_issue_reupload_flow(customer):
    qid, key = make_quote(customer)
    ref = checkout(customer, qid, key).json()["reference"]
    order = Order.objects.get()
    assert customer.post(f"/api/orders/{ref}/approve/").status_code == 400  # not in DFM_ISSUES yet
    transition(order, S.DFM_ISSUES, role="ADMIN", note="Drill too close to edge")
    DfmComment.objects.create(order=order, author_role="ADMIN", body="Hole at (45,25) is 0.2 mm from the edge.")
    DfmComment.objects.create(order=order, author_role="ADMIN", body="internal: customer is a repeat buyer", is_internal=True)
    d = customer.get(f"/api/orders/{ref}/").json()
    assert d["actions"]["reupload"] and d["actions"]["approve_as_is"]
    assert [c["body"] for c in d["comments"]] == ["Hole at (45,25) is 0.2 mm from the edge."]

    customer.post(f"/api/orders/{ref}/comments/", {"body": "Thanks, fixing it now."}, format="json")
    uid, tok = make_upload(customer, blinky_zip(drop=("F_Silkscreen",)))
    r = customer.post(f"/api/orders/{ref}/reupload/", {"upload_id": uid, "upload_token": tok}, format="json")
    assert r.status_code == 200, r.json()
    d = r.json()
    assert d["status"] == "PENDING_DFM" and len(d["file_revisions"]) == 2 and d["files"]["id"] == uid
    assert "fixed files" in d["events"][-1]["note"] and d["comments"][-1]["by"] == "CUSTOMER"
    assert Upload.objects.get(pk=order.upload_id).is_locked and Upload.objects.filter(is_locked=True).count() == 2
    # can't re-upload outside DFM_ISSUES
    uid2, tok2 = make_upload(customer)
    assert customer.post(f"/api/orders/{ref}/reupload/", {"upload_id": uid2, "upload_token": tok2}, format="json").status_code == 400


def test_approve_as_is(customer):
    qid, key = make_quote(customer)
    ref = checkout(customer, qid, key).json()["reference"]
    transition(Order.objects.get(), S.DFM_ISSUES, role="ADMIN")
    d = customer.post(f"/api/orders/{ref}/approve/").json()
    assert d["status"] == "APPROVED" and d["events"][-1]["by"] == "CUSTOMER"


def test_reorder_creates_fresh_quote(customer):
    qid, key = make_quote(customer)
    ref = checkout(customer, qid, key).json()["reference"]
    r = customer.post(f"/api/orders/{ref}/reorder/").json()
    assert r["quote_id"] != qid and r["status"] == "PRICED"
    q = Quote.objects.get(reference=r["reference"])
    assert q.upload_id == Order.objects.get().upload_id and q.owner.email == "asha@example.com"
    assert checkout(customer, r["quote_id"], r["key"], idempotency_key="reorder-key-1").json()["reference"].endswith("00002")


def test_dashboard_lists(customer):
    q1, k1 = make_quote(customer)
    make_quote(customer)
    checkout(customer, q1, k1)
    orders = customer.get("/api/orders/").json()
    quotes = customer.get("/api/account/quotes/").json()
    assert len(orders) == 1 and orders[0]["status_label"] == "Awaiting DFM review"
    assert len(quotes) == 1 and quotes[0]["status"] == "PRICED"  # ordered quote not listed twice


def test_workflow_rules():
    order = Order(status=S.PENDING_DFM)
    with pytest.raises(TransitionError):
        transition(order, S.SHIPPED, role="ADMIN")
    with pytest.raises(TransitionError):
        transition(order, S.APPROVED, role="CUSTOMER")


def test_every_status_change_is_logged(customer):
    qid, key = make_quote(customer)
    checkout(customer, qid, key)
    order = Order.objects.get()
    from apps.staff.models import PartnerFab

    transition(order, S.APPROVED, role="ADMIN")
    with pytest.raises(TransitionError, match="partner fab.*payment"):
        transition(order, S.IN_FABRICATION, role="ADMIN")
    order.partner_fab = PartnerFab.objects.create(name="Fab A", lanes=["express"])
    order.payment_status = "PAID"
    order.save()
    transition(order, S.IN_FABRICATION, role="ADMIN")
    transition(order, S.QC_INSPECTION, role="ADMIN")
    with pytest.raises(TransitionError, match="courier and tracking"):
        transition(order, S.SHIPPED, role="ADMIN")
    order.courier, order.tracking_number = "Blue Dart", "BD123"
    order.save()
    for to in (S.SHIPPED, S.DELIVERED):
        transition(order, to, role="ADMIN")
    assert list(OrderEvent.objects.filter(order=order).values_list("to_status", flat=True)) == [
        "PENDING_DFM", "APPROVED", "IN_FABRICATION", "QC_INSPECTION", "SHIPPED", "DELIVERED"]


@pytest.mark.django_db(transaction=True)
def test_counter_is_atomic_under_concurrency():
    from django.db import connection

    results = []

    def work():
        results.extend(next_value("test-concurrency") for _ in range(25))
        connection.close()

    threads = [threading.Thread(target=work) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == list(range(1, 201))
