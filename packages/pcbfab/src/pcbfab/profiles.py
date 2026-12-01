"""Fab-house capability profiles (TOML). Bundled ones live in ./profiles/."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields
from importlib import resources
from pathlib import Path


@dataclass
class FabProfile:
    name: str
    description: str = ""
    max_layers: int = 2
    min_trace_mm: float = 0.15
    min_space_mm: float = 0.15
    min_drill_mm: float = 0.3
    max_drill_mm: float = 6.3
    min_annular_ring_mm: float = 0.15
    min_board_mm: float = 5.0
    max_board_w_mm: float = 400.0
    max_board_h_mm: float = 500.0
    board_thicknesses_mm: list[float] = field(default_factory=lambda: [1.6])
    requires_outline: bool = True
    requires_mask: bool = True
    requires_silk: bool = False
    # pricing model (USD)
    setup_cost: float = 5.0
    cost_per_cm2_per_layer: float = 0.01
    cost_per_hole: float = 0.0005
    min_order_qty: int = 5
    lead_time_days: int = 5


def _bundled_dir():
    return resources.files("pcbfab") / "profiles"


def list_profiles() -> list[str]:
    return sorted(p.name[:-5] for p in _bundled_dir().iterdir() if p.name.endswith(".toml"))


def load_profile(name_or_path: str | Path) -> FabProfile:
    p = Path(name_or_path)
    if p.suffix == ".toml" and p.exists():
        data = tomllib.loads(p.read_text())
    else:
        res = _bundled_dir() / f"{name_or_path}.toml"
        if not res.is_file():
            raise KeyError(f"unknown profile {name_or_path!r}; available: {', '.join(list_profiles())}")
        data = tomllib.loads(res.read_text())
    known = {f.name for f in fields(FabProfile)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"unknown profile keys: {sorted(unknown)}")
    data.setdefault("name", p.stem)
    return FabProfile(**data)
