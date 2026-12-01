"""The pricing engine: a pure function, no database or network access.

    result = price_quote(spec, rates, detected=..., holidays=..., now=...)

Order of operations (all money in integer paise):

 1. base       = lane setup (by layer count) + per-cm² rate × billed area × quantity
                 (quantity-break discount applies to the area part)
 2. surcharges = thickness %, 2 oz copper %, ENIG, mask/silk colour, small drills,
                 electrical test
 3. minimum order value: top up the cost if below the lane minimum
 4. markup %   applied to every line (customers see marked-up lines only)
 5. shipping   by delivery pincode zone and estimated parcel weight
 6. GST %      on goods + shipping
 7. total, price per board, dispatch dates for both lanes

Anything outside the rate card's size, layer, drill or quantity limits returns status
"manual" (no price). Thin traces only add a warning for the DFM engineer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from .ratecard import FINISHES, LANES, LAYER_KEYS, MASK_COLOURS, SILK_COLOURS, THICKNESSES, RateCardData

IST = ZoneInfo("Asia/Kolkata")


@dataclass(frozen=True)
class Spec:
    layers: int
    width_mm: float
    height_mm: float
    quantity: int
    thickness_mm: str = "1.6"
    copper_oz: int = 1
    finish: str = "HASL_LF"
    mask_colour: str = "green"
    silk_colour: str = "white"
    lane: str = "express"
    electrical_test: bool = True
    pincode: str | None = None

    def validate(self) -> None:
        problems = []
        if self.width_mm <= 0 or self.height_mm <= 0:
            problems.append("width and height must be positive")
        if self.quantity < 1:
            problems.append("quantity must be at least 1")
        if self.thickness_mm not in THICKNESSES:
            problems.append(f"thickness must be one of {', '.join(THICKNESSES)} mm")
        if self.copper_oz not in (1, 2):
            problems.append("copper must be 1 or 2 oz")
        if self.finish not in FINISHES:
            problems.append("unknown finish")
        if self.mask_colour not in MASK_COLOURS:
            problems.append("unknown mask colour")
        if self.silk_colour not in SILK_COLOURS:
            problems.append("unknown silkscreen colour")
        if self.lane not in LANES:
            problems.append("unknown lane")
        if self.pincode is not None and not (len(self.pincode) == 6 and self.pincode.isdigit() and self.pincode[0] != "0"):
            problems.append("pincode must be 6 digits")
        if problems:
            raise ValueError("; ".join(problems))


@dataclass(frozen=True)
class Detected:
    """Values measured from the customer's files (never from the browser)."""

    copper_layers: int | None = None
    width_mm: float | None = None
    height_mm: float | None = None
    min_drill_mm: float | None = None
    min_trace_mm: float | None = None


@dataclass
class Line:
    code: str
    label: str
    amount: int  # paise, customer price (marked up)
    cost: int  # paise, before markup (internal)


@dataclass
class QuoteResult:
    status: str  # "priced" | "manual"
    lane: str
    quantity: int
    manual_reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    goods_total: int = 0
    shipping: int | None = None
    shipping_zone: str | None = None
    taxable_value: int = 0
    gst_pct: float = 0
    gst: int = 0
    total: int = 0
    per_board: int = 0
    cost_total: int = 0  # internal: fab cost basis before markup
    area_cm2_per_board: float = 0
    billed_layers: int = 0
    weight_g: int = 0
    dispatch: dict[str, str] = field(default_factory=dict)  # lane -> ISO date
    rate_card_placeholder: bool = False

    def to_json(self, internal: bool = False) -> dict:
        d = asdict(self)
        if not internal:
            d.pop("cost_total")
            for line in d["lines"]:
                line.pop("cost")
        return d


def _paise(x: Decimal | float | int) -> int:
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def add_working_days(start: date, days: int, holidays: frozenset[date]) -> date:
    """The date `days` working days after `start` (Mon–Sat, excluding holidays)."""
    d = start
    left = days
    while left > 0:
        d += timedelta(days=1)
        if d.weekday() != 6 and d not in holidays:
            left -= 1
    return d


def dispatch_date(now: datetime, days: int, cutoff_hour: int, holidays: frozenset[date]) -> date:
    local = now.astimezone(IST)
    start = local.date()
    # Orders after the cutoff, or on a non-working day, start counting from the next working day.
    if local.hour >= cutoff_hour or start.weekday() == 6 or start in holidays:
        start = add_working_days(start, 1, holidays)
    return add_working_days(start, days, holidays)


def _fits(w: float, h: float, max_w: float, max_h: float) -> bool:
    a, b = sorted((w, h))
    c, d = sorted((max_w, max_h))
    return a <= c and b <= d


def shipping_for(pincode: str, weight_g: int, rates: RateCardData) -> tuple[int, str]:
    zone_key = rates.pincode_zones.get(pincode[:2], rates.pincode_zones["*"])
    zone = rates.shipping_zones[zone_key]
    extra_blocks = max(0, -(-weight_g // 500) - 1)  # ceil(weight/500) - 1
    return zone.base + extra_blocks * zone.per_500g, zone.label


def price_quote(
    spec: Spec,
    rates: RateCardData,
    detected: Detected | None = None,
    holidays: frozenset[date] = frozenset(),
    now: datetime | None = None,
) -> QuoteResult:
    spec.validate()
    now = now or datetime.now(tz=IST)
    det = detected or Detected()
    lim = rates.limits
    res = QuoteResult(status="priced", lane=spec.lane, quantity=spec.quantity, gst_pct=rates.gst_pct,
                      rate_card_placeholder=rates.is_placeholder)
    layer_key = str(spec.layers)

    # ---- dispatch dates (shown for both lanes, even for manual quotes) -----
    if layer_key in LAYER_KEYS:
        for lane in LANES:
            days = rates.lanes[lane].dispatch_days[layer_key]
            res.dispatch[lane] = dispatch_date(now, days, rates.cutoff_hour_ist, holidays).isoformat()

    # ---- billed size: never less than what the files measure ---------------
    w, h = spec.width_mm, spec.height_mm
    if det.width_mm and det.height_mm:
        dw, dh = sorted((det.width_mm, det.height_mm))
        sw, sh = sorted((w, h))
        if sw * sh < dw * dh * 0.98:
            res.warnings.append(
                f"The size you entered is smaller than your files ({det.width_mm} × {det.height_mm} mm). "
                "We've priced the measured size."
            )
            w, h = det.width_mm, det.height_mm
    area = Decimal(str(w)) * Decimal(str(h)) / 100  # cm² per board
    res.area_cm2_per_board = float(round(area, 2))
    res.billed_layers = spec.layers

    # ---- capability checks → manual quote -----------------------------------
    manual = res.manual_reasons
    if layer_key not in LAYER_KEYS:
        manual.append(f"{spec.layers}-layer boards need a manual quote.")
    else:
        if not _fits(w, h, lim.max_w_mm[layer_key], lim.max_h_mm[layer_key]):
            manual.append(
                f"{w:g} × {h:g} mm is larger than our instant-quote limit of "
                f"{lim.max_w_mm[layer_key]:g} × {lim.max_h_mm[layer_key]:g} mm for {spec.layers} layers."
            )
    if min(w, h) < lim.min_side_mm:
        manual.append(f"Boards smaller than {lim.min_side_mm:g} mm need panelising, so we'll quote that manually.")
    if spec.quantity > lim.max_quantity:
        manual.append(f"Quantities above {lim.max_quantity} are quoted manually for the best price.")
    if float(area) * spec.quantity / 10000 > lim.max_total_area_m2:
        manual.append(f"Orders over {lim.max_total_area_m2:g} m² of board are quoted manually.")
    if det.min_drill_mm is not None and det.min_drill_mm < lim.min_drill_mm:
        manual.append(f"Your smallest drill ({det.min_drill_mm} mm) is below our {lim.min_drill_mm} mm limit.")
    if det.min_trace_mm is not None and det.min_trace_mm < lim.min_trace_mm:
        # Advisory only: the smallest drawn width also catches copper-pour strokes and logos
        # (common in Eagle files), so an engineer confirms it during DFM review.
        res.warnings.append(
            f"Your files contain copper features {det.min_trace_mm} mm wide, below our {lim.min_trace_mm} mm standard. "
            "Our engineer will check this during DFM review and contact you if it affects your order."
        )
    if det.copper_layers and det.copper_layers > spec.layers:
        manual.append(
            f"Your files have {det.copper_layers} copper layers but {spec.layers} are selected. "
            "Choose the matching layer count or we'll review it manually."
        )
    elif det.copper_layers and det.copper_layers < spec.layers:
        res.warnings.append(f"Your files have {det.copper_layers} copper layers; you've selected {spec.layers}.")
    if manual:
        res.status = "manual"
        return res

    # ---- 1. base --------------------------------------------------------------
    lane = rates.lanes[spec.lane]
    qty = spec.quantity
    total_area = area * qty
    discount_pct = 0.0
    for min_q, pct in rates.quantity_breaks:
        if qty >= min_q:
            discount_pct = pct
    area_cost = Decimal(lane.per_cm2[layer_key]) * total_area * (1 - Decimal(str(discount_pct)) / 100)
    costs: list[tuple[str, str, Decimal]] = [
        ("setup", f"Setup & tooling ({spec.layers} layer{'s' if spec.layers > 1 else ''}, {lane.label})", Decimal(lane.setup[layer_key])),
        ("boards", f"Boards: {qty} × {res.area_cm2_per_board:g} cm²"
                   + (f" ({discount_pct:g}% quantity discount)" if discount_pct else ""), area_cost),
    ]
    base = sum(c for _, _, c in costs)

    # ---- 2. surcharges ----------------------------------------------------------
    tpct = Decimal(str(rates.thickness_pct[spec.thickness_mm]))
    if tpct:
        costs.append(("thickness", f"{spec.thickness_mm} mm thickness", base * tpct / 100))
    if spec.copper_oz == 2:
        costs.append(("copper", "2 oz copper", base * Decimal(str(rates.copper_2oz_pct)) / 100))
    if spec.finish == "ENIG":
        costs.append(("finish", "ENIG finish", Decimal(rates.enig_setup) + Decimal(rates.enig_per_cm2) * total_area))
    if rates.mask_colour_setup[spec.mask_colour]:
        costs.append(("mask", f"{spec.mask_colour.title()} solder mask", Decimal(rates.mask_colour_setup[spec.mask_colour])))
    if rates.silk_colour_setup[spec.silk_colour]:
        costs.append(("silk", f"{spec.silk_colour.title()} silkscreen", Decimal(rates.silk_colour_setup[spec.silk_colour])))
    if det.min_drill_mm is not None and det.min_drill_mm < rates.small_drill_threshold_mm:
        costs.append(("drill", f"Small drills (< {rates.small_drill_threshold_mm} mm)",
                      Decimal(rates.small_drill_setup) + base * Decimal(str(rates.small_drill_pct)) / 100))
    if spec.electrical_test:
        costs.append(("etest", "Electrical test (100%)", Decimal(rates.etest_setup) + Decimal(rates.etest_per_board) * qty))

    # ---- 3. minimum order value -----------------------------------------------------
    subtotal = sum(c for _, _, c in costs)
    if subtotal < lane.min_order_value:
        costs.append(("minimum", "Minimum order adjustment", Decimal(lane.min_order_value) - subtotal))

    # ---- 4. markup (folded into every line) ----------------------------------------
    m = 1 + Decimal(str(rates.markup_pct)) / 100
    for code, label, cost in costs:
        res.lines.append(Line(code=code, label=label, amount=_paise(cost * m), cost=_paise(cost)))
    res.goods_total = sum(l.amount for l in res.lines)
    res.cost_total = sum(l.cost for l in res.lines)

    # ---- 5. shipping ---------------------------------------------------------------------
    volume_cm3 = total_area * Decimal(spec.thickness_mm) / 10
    res.weight_g = _paise(volume_cm3 * Decimal(str(rates.board_density_g_cm3))) + rates.packaging_grams
    if spec.pincode:
        res.shipping, res.shipping_zone = shipping_for(spec.pincode, res.weight_g, rates)
    else:
        res.warnings.append("Enter your delivery pincode to include shipping.")

    # ---- 6–7. GST, totals ---------------------------------------------------------
    res.taxable_value = res.goods_total + (res.shipping or 0)
    res.gst = _paise(Decimal(res.taxable_value) * Decimal(str(rates.gst_pct)) / 100)
    res.total = res.taxable_value + res.gst
    res.per_board = _paise(Decimal(res.total) / qty)
    return res


def price_manual(
    spec: Spec,
    rates: RateCardData,
    goods_amount: int,
    label: str,
    dispatch_days: int,
    cost_estimate: int = 0,
    holidays: frozenset[date] = frozenset(),
    now: datetime | None = None,
) -> QuoteResult:
    """A staff-entered price (pre-GST, incl. markup) for a "manual quote needed" request.

    Shipping and GST are still calculated by the engine so checkout can re-price for any pincode.
    """
    spec.validate()
    now = now or datetime.now(tz=IST)
    res = QuoteResult(status="priced", lane=spec.lane, quantity=spec.quantity, gst_pct=rates.gst_pct,
                      rate_card_placeholder=rates.is_placeholder)
    res.lines = [Line(code="manual", label=label, amount=goods_amount, cost=cost_estimate)]
    res.goods_total = goods_amount
    res.cost_total = cost_estimate
    area = Decimal(str(spec.width_mm)) * Decimal(str(spec.height_mm)) / 100
    res.area_cm2_per_board = float(round(area, 2))
    res.billed_layers = spec.layers
    res.weight_g = _paise(area * spec.quantity * Decimal(spec.thickness_mm) / 10
                          * Decimal(str(rates.board_density_g_cm3))) + rates.packaging_grams
    d = dispatch_date(now, dispatch_days, rates.cutoff_hour_ist, holidays).isoformat()
    res.dispatch = {spec.lane: d}
    if spec.pincode:
        res.shipping, res.shipping_zone = shipping_for(spec.pincode, res.weight_g, rates)
    res.taxable_value = res.goods_total + (res.shipping or 0)
    res.gst = _paise(Decimal(res.taxable_value) * Decimal(str(rates.gst_pct)) / 100)
    res.total = res.taxable_value + res.gst
    res.per_board = _paise(Decimal(res.total) / spec.quantity)
    return res
