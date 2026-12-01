"""Pricing engine: pure-function tests with hand-checked numbers (all paise)."""

import copy
from datetime import date, datetime

import pytest

from apps.quotes.pricing import IST, Detected, Spec, add_working_days, dispatch_date, price_quote, shipping_for
from apps.quotes.ratecard import PLACEHOLDER_RATE_CARD, RateCardInvalid, parse_rate_card

RATES = parse_rate_card(PLACEHOLDER_RATE_CARD)
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=IST)  # Tuesday, before cutoff
BASE = Spec(layers=2, width_mm=50, height_mm=30, quantity=10, pincode="122001")


def q(**kw):
    detected = kw.pop("detected", None)
    holidays = kw.pop("holidays", frozenset())
    now = kw.pop("now", NOW)
    rates = kw.pop("rates", RATES)
    spec = Spec(**{**BASE.__dict__, **kw})
    return price_quote(spec, rates, detected, holidays, now)


def lines(r):
    return {l.code: l.amount for l in r.lines}


def test_reference_quote_hand_checked():
    r = q()
    # setup 1200.00 + boards 150 cm² × 1.20 = 180.00, e-test 250 + 10 × 4 = 290.00; × 1.20 markup
    assert lines(r) == {"setup": 144000, "boards": 21600, "etest": 34800}
    assert r.goods_total == 200400
    assert r.cost_total == 167000
    # 150 cm² × 1.6 mm = 24 cm³ × 1.85 g = 44 g + 150 g packaging → first 500 g, NCR
    assert r.weight_g == 194 and r.shipping == 6000 and r.shipping_zone == "Delhi NCR"
    assert r.taxable_value == 206400
    assert r.gst == 37152  # 18%
    assert r.total == 243552
    assert r.per_board == 24355
    assert r.status == "priced" and not r.manual_reasons
    assert r.rate_card_placeholder is True


def test_totals_always_add_up():
    for kw in [dict(), dict(quantity=137, finish="ENIG", mask_colour="black"), dict(layers=4, thickness_mm="0.8", copper_oz=2)]:
        r = q(**kw)
        assert sum(l.amount for l in r.lines) == r.goods_total
        assert r.goods_total + r.shipping + r.gst == r.total


def test_surcharges():
    plain = lines(q())
    r = lines(q(thickness_mm="0.8", copper_oz=2, finish="ENIG", mask_colour="black", silk_colour="black",
                electrical_test=False))
    base_cost = 120000 + 18000
    assert r["thickness"] == round(base_cost * 0.10 * 1.2)
    assert r["copper"] == round(base_cost * 0.30 * 1.2)
    assert r["finish"] == round((80000 + 35 * 150) * 1.2)
    assert r["mask"] == round(30000 * 1.2)
    assert r["silk"] == round(15000 * 1.2)
    assert "etest" not in r and "etest" in plain


def test_small_drill_surcharge_from_detected_files():
    r = lines(q(detected=Detected(min_drill_mm=0.25)))
    assert r["drill"] == round((50000 + 138000 * 0.15) * 1.2)
    assert "drill" not in lines(q(detected=Detected(min_drill_mm=0.3)))


def test_quantity_breaks_discount_area_only():
    r100 = q(quantity=100)
    boards = next(l for l in r100.lines if l.code == "boards")
    assert boards.cost == round(120 * 1500 * 0.90)  # 10% at 100+
    assert "10% quantity discount" in boards.label
    assert next(l for l in r100.lines if l.code == "setup").cost == 120000


def test_price_per_board_falls_with_quantity():
    assert q(quantity=100).per_board < q(quantity=10).per_board < q(quantity=5).per_board


def test_minimum_order_value_top_up():
    r = q(width_mm=10, height_mm=10, quantity=5, electrical_test=False, lane="economy")
    # economy setup 400 + 5 × 1 cm² × 0.55 = 402.75 < 600 minimum
    m = next(l for l in r.lines if l.code == "minimum")
    assert m.cost == 60000 - 40275
    assert r.cost_total == 60000


def test_economy_is_cheaper_but_slower():
    exp, eco = q(lane="express"), q(lane="economy")
    assert eco.total < exp.total
    assert eco.dispatch["economy"] > exp.dispatch["express"]


def test_no_pincode_means_no_shipping_but_still_priced():
    r = q(pincode=None)
    assert r.status == "priced" and r.shipping is None
    assert r.total == r.goods_total + r.gst
    assert any("pincode" in w for w in r.warnings)


@pytest.mark.parametrize(
    "pincode,zone",
    [("110001", "Delhi NCR"), ("122001", "Delhi NCR"), ("201301", "Delhi NCR"), ("160017", "North India"),
     ("560001", "Rest of India"), ("781001", "North-East, J&K, islands")],
)
def test_shipping_zones(pincode, zone):
    assert shipping_for(pincode, 400, RATES)[1] == zone


def test_shipping_weight_blocks():
    assert shipping_for("560001", 500, RATES)[0] == 12000
    assert shipping_for("560001", 501, RATES)[0] == 12000 + 5500
    assert shipping_for("560001", 1600, RATES)[0] == 12000 + 3 * 5500


@pytest.mark.parametrize(
    "kw,needle",
    [
        (dict(width_mm=520, height_mm=100), "larger than our instant-quote limit"),
        (dict(layers=4, width_mm=350, height_mm=350), "300 × 400"),
        (dict(width_mm=5, height_mm=20), "panelising"),
        (dict(quantity=6000), "Quantities above 5000"),
        (dict(width_mm=300, height_mm=300, quantity=200), "m² of board"),
        (dict(detected=Detected(min_drill_mm=0.15)), "smallest drill"),
        (dict(detected=Detected(copper_layers=4)), "4 copper layers but 2"),
    ],
)
def test_manual_quote_cases(kw, needle):
    r = q(**kw)
    assert r.status == "manual" and r.total == 0 and not r.lines
    assert any(needle in m for m in r.manual_reasons), r.manual_reasons
    assert set(r.dispatch) == {"express", "economy"}  # still shown


def test_thin_traces_warn_but_still_price():
    r = q(detected=Detected(min_trace_mm=0.099))
    assert r.status == "priced" and r.total > 0
    assert any("0.099 mm" in w and "DFM" in w for w in r.warnings)


def test_rotated_board_fits():
    assert q(width_mm=480, height_mm=380).status == "priced"  # 380 × 480 fits 400 × 500


def test_billed_area_never_below_measured():
    r = q(width_mm=20, height_mm=20, detected=Detected(width_mm=50, height_mm=30))
    assert r.area_cm2_per_board == 15
    assert any("smaller than your files" in w for w in r.warnings)
    # within 2% tolerance: keep what the customer typed
    assert q(width_mm=49.8, height_mm=30, detected=Detected(width_mm=50, height_mm=30)).area_cm2_per_board == 14.94


def test_fewer_detected_layers_is_a_warning_only():
    r = q(layers=4, detected=Detected(copper_layers=2))
    assert r.status == "priced" and any("2 copper layers" in w for w in r.warnings)


def test_invalid_spec_rejected():
    with pytest.raises(ValueError, match="thickness"):
        q(thickness_mm="1.5")
    with pytest.raises(ValueError, match="pincode"):
        q(pincode="012345")


# ---- dispatch dates ---------------------------------------------------------
XMAS = frozenset({date(2026, 12, 25)})


def test_working_days_skip_sundays_and_holidays():
    assert add_working_days(date(2026, 12, 24), 4, XMAS) == date(2026, 12, 30)


def test_dispatch_before_and_after_cutoff():
    before = datetime(2026, 12, 24, 10, 0, tzinfo=IST)
    after = datetime(2026, 12, 24, 15, 0, tzinfo=IST)
    assert dispatch_date(before, 4, 14, XMAS) == date(2026, 12, 30)
    assert dispatch_date(after, 4, 14, XMAS) == date(2026, 12, 31)


def test_dispatch_uses_ist_not_utc():
    # 09:00 UTC = 14:30 IST: already past the 14:00 cutoff
    from datetime import timezone as tz
    assert dispatch_date(datetime(2026, 12, 24, 9, 0, tzinfo=tz.utc), 4, 14, XMAS) == date(2026, 12, 31)


def test_quote_dispatch_dates_respect_holidays():
    r = q(now=datetime(2026, 12, 24, 10, 0, tzinfo=IST), holidays=XMAS)
    assert r.dispatch["express"] == "2026-12-30"


# ---- rate card validation -----------------------------------------------------
def test_placeholder_rate_card_is_valid():
    assert RATES.lanes["express"].setup["2"] == 120000


@pytest.mark.parametrize(
    "mutate,msg",
    [
        (lambda d: d["lanes"].pop("economy"), "lanes.economy"),
        (lambda d: d["lanes"]["express"]["setup"].pop("4"), "missing '4'"),
        (lambda d: d["lanes"]["express"]["per_cm2"].__setitem__("2", -1), "non-negative"),
        (lambda d: d["lanes"]["express"]["per_cm2"].__setitem__("2", 1.5), "integer"),
        (lambda d: d.__setitem__("gst_pct", 99), "gst_pct"),
        (lambda d: d["pincode_zones"].__setitem__("56", "mars"), "unknown zone"),
        (lambda d: d["pincode_zones"].pop("*"), "default"),
        (lambda d: d.__setitem__("quantity_breaks", [[0, 5]]), "quantity_breaks"),
    ],
)
def test_rate_card_validation(mutate, msg):
    raw = copy.deepcopy(PLACEHOLDER_RATE_CARD)
    mutate(raw)
    with pytest.raises(RateCardInvalid, match=msg):
        parse_rate_card(raw)


def test_rate_card_drives_price():
    raw = copy.deepcopy(PLACEHOLDER_RATE_CARD)
    raw["markup_pct"] = 0
    raw["gst_pct"] = 0
    r = q(rates=parse_rate_card(raw), pincode=None)
    assert r.total == r.cost_total == 167000
