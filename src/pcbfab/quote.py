"""A transparent, deliberately simple bare-board cost model.

    total = setup + qty * (area_cm2 * layers * rate + holes * hole_rate)
              * volume_discount * thickness_factor

It is meant for comparing options (layer count, quantity, fab tier), not for
replacing a real quote.
"""

from __future__ import annotations

from dataclasses import dataclass

from .package import FabPackage
from .profiles import FabProfile


@dataclass
class Quote:
    profile: str
    quantity: int
    billed_quantity: int
    area_cm2: float
    layers: int
    holes: int
    unit_cost: float
    setup_cost: float
    total: float
    lead_time_days: int
    notes: list[str]

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def _volume_discount(qty: int) -> float:
    for threshold, factor in ((1000, 0.55), (500, 0.65), (100, 0.8), (50, 0.9)):
        if qty >= threshold:
            return factor
    return 1.0


def estimate_cost(
    pkg: FabPackage,
    prof: FabProfile,
    quantity: int = 10,
    thickness_mm: float = 1.6,
) -> Quote:
    if quantity < 1:
        raise ValueError("quantity must be >= 1")
    notes: list[str] = []
    w, h = pkg.board_size_mm()
    area_cm2 = (w * h) / 100.0
    layers = max(pkg.copper_layer_count, 1)
    # 1-layer boards are typically priced as 2-layer
    billed_layers = max(layers, 2)
    holes = pkg.hole_count()
    billed_qty = max(quantity, prof.min_order_qty)
    if billed_qty != quantity:
        notes.append(f"minimum order quantity is {prof.min_order_qty}")

    thickness_factor = 1.0
    if thickness_mm not in prof.board_thicknesses_mm:
        notes.append(f"{thickness_mm} mm is non-standard for {prof.name}; +25%")
        thickness_factor = 1.25

    raw_unit = area_cm2 * billed_layers * prof.cost_per_cm2_per_layer + holes * prof.cost_per_hole
    unit = raw_unit * _volume_discount(billed_qty) * thickness_factor
    total = prof.setup_cost + unit * billed_qty
    return Quote(
        profile=prof.name,
        quantity=quantity,
        billed_quantity=billed_qty,
        area_cm2=round(area_cm2, 2),
        layers=layers,
        holes=holes,
        unit_cost=round(unit, 4),
        setup_cost=prof.setup_cost,
        total=round(total, 2),
        lead_time_days=prof.lead_time_days,
        notes=notes,
    )
