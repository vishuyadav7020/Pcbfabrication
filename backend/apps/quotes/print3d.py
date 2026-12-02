"""3D printing service: rate-card section, spec, and the pricing engine (pure function).

    result = price_print(spec, model, card_data, holidays=..., now=...)

Per part:
    material cm³ = model volume × fill factor × (1 + support allowance)
        FDM fill factor   = shell fraction + (1 − shell fraction) × infill %
        Resin fill factor = 1 (solid parts)
    part cost    = material cm³ × material rate × layer-height factor
Then: setup per technology + parts × quantity (quantity-break discount) → finishing % →
minimum order → markup (folded into lines) → shipping by weight and pincode → GST.
Parts larger than the printer's build volume (in any orientation) need a manual quote.
All money in integer paise; GST, markup, shipping zones and cut-off come from the main rate card.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from .pricing import IST, Line, QuoteResult, _paise, dispatch_date, shipping_for
from .ratecard import RateCardData, RateCardInvalid, parse_rate_card

TECHNOLOGIES = ("fdm", "resin")


@dataclass(frozen=True)
class PrintSpec:
    technology: str
    material: str
    colour: str
    layer_height: str
    quantity: int
    infill: int = 20  # FDM only
    finish: str = "standard"
    pincode: str | None = None


@dataclass(frozen=True)
class Model:
    """Measured from the customer's file on the server (never from the browser)."""

    x_mm: float
    y_mm: float
    z_mm: float
    volume_cm3: float
    watertight: bool = True


def _req(cond: bool, msg: str) -> None:
    if not cond:
        raise RateCardInvalid(msg)


def _money(v, name: str) -> int:
    _req(isinstance(v, int) and not isinstance(v, bool) and v >= 0, f"print3d.{name} must be a non-negative integer (paise)")
    return v


def _num(v, name: str, lo: float = 0, hi: float = 1e9) -> float:
    _req(isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi, f"print3d.{name} must be between {lo} and {hi}")
    return float(v)


def parse_print_rates(raw: dict) -> dict:
    """Validate the rate card's `print3d` section. Returns it unchanged; raises RateCardInvalid."""
    p = raw.get("print3d")
    _req(isinstance(p, dict), "the rate card has no print3d section")
    techs = p.get("technologies", {})
    for t in TECHNOLOGIES:
        _req(t in techs, f"print3d.technologies.{t} is missing")
        tc = techs[t]
        _money(tc.get("setup"), f"{t}.setup")
        _money(tc.get("min_order_value"), f"{t}.min_order_value")
        _num(tc.get("dispatch_days"), f"{t}.dispatch_days", 1, 60)
        build = tc.get("build_mm")
        _req(isinstance(build, list) and len(build) == 3 and all(isinstance(b, (int, float)) and b > 0 for b in build),
             f"print3d.{t}.build_mm must be three positive numbers")
        _req(isinstance(tc.get("layer_heights"), dict) and tc["layer_heights"], f"print3d.{t}.layer_heights is required")
        for lh, mult in tc["layer_heights"].items():
            _num(float(lh), f"{t}.layer_heights key", 0.01, 1)
            _num(mult, f"{t}.layer_heights.{lh}", 0.1, 10)
        _req(isinstance(tc.get("materials"), dict) and tc["materials"], f"print3d.{t}.materials is required")
        for m, mc in tc["materials"].items():
            _money(mc.get("per_cm3"), f"{t}.materials.{m}.per_cm3")
            _num(mc.get("density"), f"{t}.materials.{m}.density", 0.5, 3)
            _req(isinstance(mc.get("colours"), list) and mc["colours"], f"print3d.{t}.materials.{m}.colours is required")
        _num(tc.get("support_pct", 0), f"{t}.support_pct", 0, 200)
    fdm = techs["fdm"]
    _req(isinstance(fdm.get("infill_options"), list) and fdm["infill_options"], "print3d.fdm.infill_options is required")
    for i in fdm["infill_options"]:
        _num(i, "fdm.infill_options", 0, 100)
    _num(fdm.get("shell_fraction"), "fdm.shell_fraction", 0, 1)
    _req(isinstance(p.get("finishes"), dict) and "standard" in p["finishes"], "print3d.finishes needs a 'standard' option")
    for f, fc in p["finishes"].items():
        _num(fc.get("pct"), f"finishes.{f}.pct", 0, 500)
    for q, pct in p.get("quantity_breaks", []):
        _req(int(q) >= 1 and 0 <= float(pct) < 100, "print3d.quantity_breaks entries must be [min_qty >= 1, discount 0-99]")
    _num(p.get("max_quantity"), "max_quantity", 1, 100000)
    return p


def validate_spec(spec: PrintSpec, p: dict) -> None:
    problems = []
    tc = p["technologies"].get(spec.technology)
    if tc is None:
        raise ValueError("unknown technology")
    mat = tc["materials"].get(spec.material)
    if mat is None:
        problems.append("unknown material for this technology")
    elif spec.colour not in mat["colours"]:
        problems.append(f"{spec.material} isn't available in {spec.colour}")
    if spec.layer_height not in tc["layer_heights"]:
        problems.append("unsupported layer height")
    if spec.technology == "fdm" and spec.infill not in tc["infill_options"]:
        problems.append("unsupported infill")
    if spec.finish not in p["finishes"]:
        problems.append("unknown finish")
    if spec.quantity < 1:
        problems.append("quantity must be at least 1")
    if spec.pincode is not None and not (len(spec.pincode) == 6 and spec.pincode.isdigit() and spec.pincode[0] != "0"):
        problems.append("pincode must be 6 digits")
    if problems:
        raise ValueError("; ".join(problems))


def _fits(dims: tuple[float, float, float], build: list[float]) -> bool:
    return all(a <= b for a, b in zip(sorted(dims), sorted(build)))


def price_print(
    spec: PrintSpec,
    model: Model,
    card: dict,
    holidays: frozenset[date] = frozenset(),
    now: datetime | None = None,
) -> QuoteResult:
    base: RateCardData = parse_rate_card(card)
    p = parse_print_rates(card)
    validate_spec(spec, p)
    now = now or datetime.now(tz=IST)
    tc = p["technologies"][spec.technology]
    mat = tc["materials"][spec.material]
    res = QuoteResult(status="priced", lane=spec.technology, quantity=spec.quantity, gst_pct=base.gst_pct,
                      rate_card_placeholder=base.is_placeholder)
    res.dispatch = {spec.technology: dispatch_date(now, int(tc["dispatch_days"]), base.cutoff_hour_ist, holidays).isoformat()}

    dims = (model.x_mm, model.y_mm, model.z_mm)
    if not _fits(dims, tc["build_mm"]):
        b = " × ".join(f"{v:g}" for v in tc["build_mm"])
        res.manual_reasons.append(
            f"The part ({model.x_mm:g} × {model.y_mm:g} × {model.z_mm:g} mm) is larger than our {tc['label']} build volume "
            f"({b} mm). We can often split it into pieces, so we'll quote it manually."
        )
    if spec.quantity > p["max_quantity"]:
        res.manual_reasons.append(f"Quantities above {p['max_quantity']} are quoted manually for the best price.")
    if model.volume_cm3 <= 0.001:
        res.manual_reasons.append("We couldn't measure a volume for this model, so an engineer will price it.")
    if not model.watertight:
        res.warnings.append("The mesh isn't watertight; we'll repair it before printing. The price may be adjusted if repair changes the volume.")
    if res.manual_reasons:
        res.status = "manual"
        return res

    vol = Decimal(str(model.volume_cm3))
    if spec.technology == "fdm":
        shell = Decimal(str(tc["shell_fraction"]))
        fill = shell + (1 - shell) * Decimal(spec.infill) / 100
    else:
        fill = Decimal(1)
    material_cm3 = vol * fill * (1 + Decimal(str(tc.get("support_pct", 0))) / 100)
    layer_mult = Decimal(str(tc["layer_heights"][spec.layer_height]))
    part_cost = material_cm3 * Decimal(mat["per_cm3"]) * layer_mult

    qty = spec.quantity
    discount = 0.0
    for min_q, pct in sorted((int(q), float(d)) for q, d in p.get("quantity_breaks", [])):
        if qty >= min_q:
            discount = pct
    parts = part_cost * qty * (1 - Decimal(str(discount)) / 100)

    label_lh = f"{spec.layer_height} mm layers" + (f", {spec.infill}% infill" if spec.technology == "fdm" else "")
    costs: list[tuple[str, str, Decimal]] = [
        ("setup", f"Setup & slicing ({tc['label']})", Decimal(tc["setup"])),
        ("parts", f"Printing: {qty} × {mat.get('label', spec.material)} part ({label_lh}, {round(float(material_cm3), 1):g} cm³ each)"
                  + (f" ({discount:g}% quantity discount)" if discount else ""), parts),
    ]
    fpct = Decimal(str(p["finishes"][spec.finish]["pct"]))
    if fpct:
        costs.append(("finish", f"Finishing: {p['finishes'][spec.finish]['label']}", parts * fpct / 100))
    subtotal = sum(c for _, _, c in costs)
    if subtotal < tc["min_order_value"]:
        costs.append(("minimum", "Minimum order adjustment", Decimal(tc["min_order_value"]) - subtotal))

    m = 1 + Decimal(str(base.markup_pct)) / 100
    res.lines = [Line(code=c, label=lbl, amount=_paise(v * m), cost=_paise(v)) for c, lbl, v in costs]
    res.goods_total = sum(line.amount for line in res.lines)
    res.cost_total = sum(line.cost for line in res.lines)

    res.weight_g = _paise(material_cm3 * qty * Decimal(str(mat["density"]))) + base.packaging_grams
    if spec.pincode:
        res.shipping, res.shipping_zone = shipping_for(spec.pincode, res.weight_g, base)
    else:
        res.warnings.append("Enter your delivery pincode to include shipping.")
    res.taxable_value = res.goods_total + (res.shipping or 0)
    res.gst = _paise(Decimal(res.taxable_value) * Decimal(str(base.gst_pct)) / 100)
    res.total = res.taxable_value + res.gst
    res.per_board = _paise(Decimal(res.total) / qty)
    return res


def price_print_manual(
    spec: PrintSpec,
    model: Model,
    card: dict,
    goods_amount: int,
    label: str,
    dispatch_days: int,
    cost_estimate: int = 0,
    holidays: frozenset[date] = frozenset(),
    now: datetime | None = None,
) -> QuoteResult:
    """Staff-entered price (pre-GST, incl. markup) for a 3D print that needed a manual quote."""
    base = parse_rate_card(card)
    p = parse_print_rates(card)
    validate_spec(spec, p)
    now = now or datetime.now(tz=IST)
    mat = p["technologies"][spec.technology]["materials"][spec.material]
    res = QuoteResult(status="priced", lane=spec.technology, quantity=spec.quantity, gst_pct=base.gst_pct,
                      rate_card_placeholder=base.is_placeholder)
    res.lines = [Line(code="manual", label=label, amount=goods_amount, cost=cost_estimate)]
    res.goods_total, res.cost_total = goods_amount, cost_estimate
    res.dispatch = {spec.technology: dispatch_date(now, dispatch_days, base.cutoff_hour_ist, holidays).isoformat()}
    res.weight_g = _paise(Decimal(str(model.volume_cm3)) * spec.quantity * Decimal(str(mat["density"]))) + base.packaging_grams
    if spec.pincode:
        res.shipping, res.shipping_zone = shipping_for(spec.pincode, res.weight_g, base)
    res.taxable_value = res.goods_total + (res.shipping or 0)
    res.gst = _paise(Decimal(res.taxable_value) * Decimal(str(base.gst_pct)) / 100)
    res.total = res.taxable_value + res.gst
    res.per_board = _paise(Decimal(res.total) / spec.quantity)
    return res


def model_from(analysis: dict | None) -> Model | None:
    if not analysis or analysis.get("kind") != "model":
        return None
    return Model(analysis["x_mm"], analysis["y_mm"], analysis["z_mm"], analysis["volume_cm3"], analysis.get("watertight", True))


def spec_from_dict(d: dict) -> PrintSpec:
    keys = PrintSpec.__dataclass_fields__
    data = {k: v for k, v in d.items() if k in keys}
    data["pincode"] = data.get("pincode") or None
    return PrintSpec(**data)
