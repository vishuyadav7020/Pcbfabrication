"""What each service is called and how its specs read, for quotes, orders, admin and CSV."""

from __future__ import annotations

SERVICE_LABELS = {"pcb": "PCB fabrication", "print3d": "3D printing"}
TECH_LABELS = {"fdm": "FDM", "resin": "Resin"}
FINISH_LABELS = {"HASL_LF": "HASL lead-free", "ENIG": "ENIG"}
PRINT_FINISH_LABELS = {"standard": "Standard", "sanded": "Sanded", "primed": "Sanded & primed"}
MATERIAL_LABELS = {"standard": "Standard resin", "tough": "Tough resin", "flexible": "Flexible resin", "TPU": "TPU (flexible)"}


def material_label(key: str) -> str:
    return MATERIAL_LABELS.get(key, key)


def service_of(spec: dict) -> str:
    return "print3d" if "technology" in spec else "pcb"


def dispatch_key(spec: dict) -> str:
    """Key of QuoteResult.dispatch for this spec (PCB: lane; 3D: technology)."""
    return spec["technology"] if service_of(spec) == "print3d" else spec["lane"]


def title(spec: dict, analysis: dict | None = None) -> str:
    if service_of(spec) == "print3d":
        size = ""
        if analysis and analysis.get("x_mm") is not None:
            size = f" · {analysis['x_mm']:g} × {analysis['y_mm']:g} × {analysis['z_mm']:g} mm"
        return f"3D print · {TECH_LABELS.get(spec['technology'], spec['technology'])} · {material_label(spec.get('material', ''))}{size} · qty {spec.get('quantity')}"
    return f"PCB · {spec.get('layers')}L · {spec.get('width_mm')} × {spec.get('height_mm')} mm · qty {spec.get('quantity')}"


def summary(spec: dict, analysis: dict | None = None) -> list[list[str]]:
    """[label, value] rows describing the spec, for any page."""
    if service_of(spec) == "print3d":
        rows = [
            ["Service", "3D printing"],
            ["Technology", "FDM (filament)" if spec["technology"] == "fdm" else "Resin (SLA/MSLA)"],
            ["Material", material_label(str(spec.get("material")))],
            ["Colour", str(spec.get("colour", "")).capitalize()],
            ["Layer height", f"{spec.get('layer_height')} mm"],
        ]
        if spec["technology"] == "fdm":
            rows.append(["Infill", f"{spec.get('infill')}%"])
        rows.append(["Finish", PRINT_FINISH_LABELS.get(spec.get("finish", ""), str(spec.get("finish", "")))])
        if analysis and analysis.get("x_mm") is not None:
            rows.append(["Part size", f"{analysis['x_mm']:g} × {analysis['y_mm']:g} × {analysis['z_mm']:g} mm"])
            rows.append(["Part volume", f"{analysis['volume_cm3']:g} cm³"])
        rows.append(["Quantity", str(spec.get("quantity"))])
        return rows
    return [
        ["Service", "PCB fabrication"],
        ["Board", f"{spec.get('layers')} layers · {spec.get('width_mm')} × {spec.get('height_mm')} mm"],
        ["Build", f"{spec.get('thickness_mm')} mm · {spec.get('copper_oz')} oz · {FINISH_LABELS.get(spec.get('finish', ''), spec.get('finish', ''))}"],
        ["Colours", f"{str(spec.get('mask_colour', '')).capitalize()} mask · {spec.get('silk_colour', '')} silkscreen"],
        ["Electrical test", "Yes" if spec.get("electrical_test") else "No"],
        ["Lane", "Express (India)" if spec.get("lane") == "express" else "Economy (overseas)"],
        ["Quantity", str(spec.get("quantity"))],
    ]
