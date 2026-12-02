"""Placeholder 3D-printing rates (clearly fake). Kept import-free so ratecard.py can include them."""


def _r(rupees: float) -> int:
    return round(rupees * 100)


# Clearly FAKE numbers for development. Edit in Admin → Rate card.
PLACEHOLDER_PRINT3D: dict = {
    "technologies": {
        "fdm": {
            "label": "FDM (filament)",
            "setup": _r(150),
            "min_order_value": _r(300),
            "dispatch_days": 3,
            "build_mm": [250, 250, 250],
            "shell_fraction": 0.3,
            "support_pct": 10,
            "infill_options": [15, 20, 40, 60, 100],
            "layer_heights": {"0.12": 1.35, "0.2": 1.0, "0.28": 0.85},
            "materials": {
                "PLA": {"label": "PLA", "per_cm3": _r(6), "density": 1.24, "colours": ["black", "white", "grey", "red", "blue"]},
                "PETG": {"label": "PETG", "per_cm3": _r(7), "density": 1.27, "colours": ["black", "white", "clear"]},
                "ABS": {"label": "ABS", "per_cm3": _r(8), "density": 1.04, "colours": ["black", "white"]},
                "TPU": {"label": "TPU (flexible)", "per_cm3": _r(12), "density": 1.21, "colours": ["black"]},
            },
        },
        "resin": {
            "label": "Resin (SLA/MSLA)",
            "setup": _r(250),
            "min_order_value": _r(500),
            "dispatch_days": 4,
            "build_mm": [218, 123, 250],
            "support_pct": 20,
            "layer_heights": {"0.05": 1.0, "0.025": 1.5},
            "materials": {
                "standard": {"label": "Standard resin", "per_cm3": _r(18), "density": 1.15, "colours": ["grey", "white", "black", "clear"]},
                "tough": {"label": "Tough resin (ABS-like)", "per_cm3": _r(25), "density": 1.15, "colours": ["grey", "black"]},
                "flexible": {"label": "Flexible resin", "per_cm3": _r(30), "density": 1.10, "colours": ["black"]},
            },
        },
    },
    "finishes": {
        "standard": {"label": "Supports removed (standard)", "pct": 0},
        "sanded": {"label": "Sanded smooth", "pct": 25},
        "primed": {"label": "Sanded & primed, ready to paint", "pct": 45},
    },
    "quantity_breaks": [[5, 5], [10, 10], [25, 15], [50, 20]],
    "max_quantity": 500,
}
