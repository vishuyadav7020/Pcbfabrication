"""Rate card schema, validation and the placeholder seed values.

A rate card is stored as JSON on a versioned RateCard document. All money is
in paise (integer). Percentages are plain numbers (18 means 18%).
Editing rates creates a new version; saved quotes keep the version they used.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

LAYER_KEYS = ("1", "2", "4", "6")
THICKNESSES = ("0.8", "1.0", "1.2", "1.6", "2.0")
MASK_COLOURS = ("green", "black", "blue", "red", "white")
SILK_COLOURS = ("white", "black")
FINISHES = ("HASL_LF", "ENIG")
LANES = ("express", "economy")


class RateCardInvalid(ValueError):
    pass


@dataclass(frozen=True)
class LaneRates:
    label: str
    setup: dict[str, int]  # per layer count, paise
    per_cm2: dict[str, int]  # per layer count, paise per cm² of board
    dispatch_days: dict[str, int]  # working days per layer count
    min_order_value: int  # paise, before markup


@dataclass(frozen=True)
class ShippingZone:
    label: str
    base: int  # paise, first 500 g
    per_500g: int  # paise, each extra 500 g


@dataclass(frozen=True)
class Limits:
    """Anything outside these needs a manual quote."""

    max_w_mm: dict[str, float]
    max_h_mm: dict[str, float]
    min_side_mm: float
    min_drill_mm: float
    min_trace_mm: float
    max_quantity: int
    max_total_area_m2: float


@dataclass(frozen=True)
class RateCardData:
    lanes: dict[str, LaneRates]
    thickness_pct: dict[str, float]
    copper_2oz_pct: float
    enig_setup: int
    enig_per_cm2: int
    mask_colour_setup: dict[str, int]
    silk_colour_setup: dict[str, int]
    small_drill_threshold_mm: float
    small_drill_setup: int
    small_drill_pct: float
    etest_setup: int
    etest_per_board: int
    quantity_breaks: list[tuple[int, float]]  # (min quantity, discount % on area cost)
    markup_pct: float
    gst_pct: float
    shipping_zones: dict[str, ShippingZone]
    pincode_zones: dict[str, str]  # 2-digit pincode prefix -> zone key; "*" = default
    packaging_grams: int
    board_density_g_cm3: float
    cutoff_hour_ist: int  # orders after this hour count from the next working day
    limits: Limits
    is_placeholder: bool = False
    notes: str = ""

    def to_json(self) -> dict:
        d = asdict(self)
        d["quantity_breaks"] = [list(b) for b in self.quantity_breaks]
        return d


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise RateCardInvalid(msg)


def _int_map(d: Any, keys: tuple[str, ...], name: str) -> dict[str, int]:
    _require(isinstance(d, dict), f"{name} must be an object")
    out = {}
    for k in keys:
        _require(k in d, f"{name} is missing '{k}'")
        _require(isinstance(d[k], int) and d[k] >= 0, f"{name}.{k} must be a non-negative integer (paise)")
        out[k] = d[k]
    return out


def _num(v: Any, name: str, lo: float = 0, hi: float = 1e12) -> float:
    _require(isinstance(v, (int, float)) and not isinstance(v, bool), f"{name} must be a number")
    _require(lo <= v <= hi, f"{name} must be between {lo} and {hi}")
    return v


def parse_rate_card(raw: dict) -> RateCardData:
    """Validate a rate card dict (e.g. from the admin editor). Raises RateCardInvalid."""
    _require(isinstance(raw, dict), "rate card must be an object")
    lanes = {}
    for lane in LANES:
        _require(lane in raw.get("lanes", {}), f"lanes.{lane} is missing")
        lr = raw["lanes"][lane]
        lanes[lane] = LaneRates(
            label=str(lr.get("label", lane.title())),
            setup=_int_map(lr.get("setup"), LAYER_KEYS, f"lanes.{lane}.setup"),
            per_cm2=_int_map(lr.get("per_cm2"), LAYER_KEYS, f"lanes.{lane}.per_cm2"),
            dispatch_days=_int_map(lr.get("dispatch_days"), LAYER_KEYS, f"lanes.{lane}.dispatch_days"),
            min_order_value=int(_num(lr.get("min_order_value"), f"lanes.{lane}.min_order_value")),
        )
    zones = {
        k: ShippingZone(label=str(z.get("label", k)), base=int(_num(z.get("base"), f"zone {k}.base")),
                        per_500g=int(_num(z.get("per_500g"), f"zone {k}.per_500g")))
        for k, z in raw.get("shipping_zones", {}).items()
    }
    _require(bool(zones), "shipping_zones must not be empty")
    pz = raw.get("pincode_zones", {})
    _require("*" in pz, "pincode_zones needs a '*' default")
    for prefix, zone in pz.items():
        _require(zone in zones, f"pincode_zones.{prefix} refers to unknown zone '{zone}'")
    breaks = sorted((int(q), float(p)) for q, p in raw.get("quantity_breaks", []))
    for q, p in breaks:
        _require(q >= 1 and 0 <= p < 100, "quantity_breaks entries must be [min_qty >= 1, discount 0-99]")
    lim = raw.get("limits", {})
    limits = Limits(
        max_w_mm={k: _num(v, f"limits.max_w_mm.{k}") for k, v in lim.get("max_w_mm", {}).items()},
        max_h_mm={k: _num(v, f"limits.max_h_mm.{k}") for k, v in lim.get("max_h_mm", {}).items()},
        min_side_mm=_num(lim.get("min_side_mm"), "limits.min_side_mm"),
        min_drill_mm=_num(lim.get("min_drill_mm"), "limits.min_drill_mm"),
        min_trace_mm=_num(lim.get("min_trace_mm"), "limits.min_trace_mm"),
        max_quantity=int(_num(lim.get("max_quantity"), "limits.max_quantity", 1)),
        max_total_area_m2=_num(lim.get("max_total_area_m2"), "limits.max_total_area_m2"),
    )
    for k in LAYER_KEYS:
        _require(k in limits.max_w_mm and k in limits.max_h_mm, f"limits need max_w_mm/max_h_mm for {k} layers")
    return RateCardData(
        lanes=lanes,
        thickness_pct={k: _num(raw["thickness_pct"][k], f"thickness_pct.{k}", 0, 500) for k in THICKNESSES},
        copper_2oz_pct=_num(raw.get("copper_2oz_pct"), "copper_2oz_pct", 0, 500),
        enig_setup=int(_num(raw.get("enig_setup"), "enig_setup")),
        enig_per_cm2=int(_num(raw.get("enig_per_cm2"), "enig_per_cm2")),
        mask_colour_setup=_int_map(raw.get("mask_colour_setup"), MASK_COLOURS, "mask_colour_setup"),
        silk_colour_setup=_int_map(raw.get("silk_colour_setup"), SILK_COLOURS, "silk_colour_setup"),
        small_drill_threshold_mm=_num(raw.get("small_drill_threshold_mm"), "small_drill_threshold_mm", 0, 2),
        small_drill_setup=int(_num(raw.get("small_drill_setup"), "small_drill_setup")),
        small_drill_pct=_num(raw.get("small_drill_pct"), "small_drill_pct", 0, 500),
        etest_setup=int(_num(raw.get("etest_setup"), "etest_setup")),
        etest_per_board=int(_num(raw.get("etest_per_board"), "etest_per_board")),
        quantity_breaks=breaks,
        markup_pct=_num(raw.get("markup_pct"), "markup_pct", 0, 500),
        gst_pct=_num(raw.get("gst_pct"), "gst_pct", 0, 50),
        shipping_zones=zones,
        pincode_zones=dict(pz),
        packaging_grams=int(_num(raw.get("packaging_grams"), "packaging_grams")),
        board_density_g_cm3=_num(raw.get("board_density_g_cm3"), "board_density_g_cm3", 0.5, 5),
        cutoff_hour_ist=int(_num(raw.get("cutoff_hour_ist"), "cutoff_hour_ist", 0, 23)),
        limits=limits,
        is_placeholder=bool(raw.get("is_placeholder", False)),
        notes=str(raw.get("notes", "")),
    )


def _r(rupees: float) -> int:
    return round(rupees * 100)


# Clearly FAKE numbers for development. Replace with real rates in the admin.
PLACEHOLDER_RATE_CARD: dict = {
    "is_placeholder": True,
    "notes": "PLACEHOLDER rates for development only. Replace before taking real orders.",
    "lanes": {
        "express": {
            "label": "Express (India)",
            "setup": {"1": _r(900), "2": _r(1200), "4": _r(3500), "6": _r(6500)},
            "per_cm2": {"1": _r(0.90), "2": _r(1.20), "4": _r(3.00), "6": _r(4.80)},
            "dispatch_days": {"1": 3, "2": 4, "4": 6, "6": 8},
            "min_order_value": _r(1500),
        },
        "economy": {
            "label": "Economy (overseas)",
            "setup": {"1": _r(300), "2": _r(400), "4": _r(1800), "6": _r(3500)},
            "per_cm2": {"1": _r(0.40), "2": _r(0.55), "4": _r(1.60), "6": _r(2.60)},
            "dispatch_days": {"1": 10, "2": 10, "4": 12, "6": 15},
            "min_order_value": _r(600),
        },
    },
    "thickness_pct": {"0.8": 10, "1.0": 5, "1.2": 0, "1.6": 0, "2.0": 15},
    "copper_2oz_pct": 30,
    "enig_setup": _r(800),
    "enig_per_cm2": _r(0.35),
    "mask_colour_setup": {"green": 0, "black": _r(300), "blue": _r(300), "red": _r(300), "white": _r(400)},
    "silk_colour_setup": {"white": 0, "black": _r(150)},
    "small_drill_threshold_mm": 0.3,
    "small_drill_setup": _r(500),
    "small_drill_pct": 15,
    "etest_setup": _r(250),
    "etest_per_board": _r(4),
    "quantity_breaks": [[50, 5], [100, 10], [250, 15], [500, 20]],
    "markup_pct": 20,
    "gst_pct": 18,
    "shipping_zones": {
        "ncr": {"label": "Delhi NCR", "base": _r(60), "per_500g": _r(25)},
        "north": {"label": "North India", "base": _r(90), "per_500g": _r(40)},
        "rest": {"label": "Rest of India", "base": _r(120), "per_500g": _r(55)},
        "ne": {"label": "North-East, J&K, islands", "base": _r(180), "per_500g": _r(80)},
    },
    "pincode_zones": {
        "*": "rest",
        "11": "ncr", "12": "ncr", "20": "ncr",
        "13": "north", "14": "north", "15": "north", "16": "north", "17": "north",
        "30": "north", "31": "north", "32": "north", "33": "north", "34": "north",
        "18": "ne", "19": "ne", "74": "ne", "78": "ne", "79": "ne",
    },
    "packaging_grams": 150,
    "board_density_g_cm3": 1.85,
    "cutoff_hour_ist": 14,
    "limits": {
        "max_w_mm": {"1": 400, "2": 400, "4": 300, "6": 300},
        "max_h_mm": {"1": 500, "2": 500, "4": 400, "6": 400},
        "min_side_mm": 6,
        "min_drill_mm": 0.2,
        "min_trace_mm": 0.127,
        "max_quantity": 5000,
        "max_total_area_m2": 10,
    },
}


# The same rate card also carries the 3D printing section (validated in print3d.py).
from .print3d_rates import PLACEHOLDER_PRINT3D  # noqa: E402

PLACEHOLDER_RATE_CARD["print3d"] = PLACEHOLDER_PRINT3D
