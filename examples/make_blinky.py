"""Generate a tiny synthetic 2-layer fab package (50 x 30 mm) in KiCad naming.

    python examples/make_blinky.py [outdir]

The output is used by the README walkthrough and the test-suite.
"""

from __future__ import annotations

import sys
from pathlib import Path

W, H = 50.0, 30.0
HEADER = "G04 pcbfab example*\n%FSLAX46Y46*%\n%MOMM*%\n"


def c(v: float) -> str:
    return str(round(v * 1_000_000))


def gerber(function: str, body: str, apertures: str) -> str:
    return f"{HEADER}%TF.FileFunction,{function}*%\n{apertures}{body}M02*\n"


def outline() -> str:
    pts = [(0, 0), (W, 0), (W, H), (0, H), (0, 0)]
    body = "D10*\n" + f"X{c(0)}Y{c(0)}D02*\n"
    body += "".join(f"X{c(x)}Y{c(y)}D01*\n" for x, y in pts[1:])
    return gerber("Profile,NP", body, "%ADD10C,0.100000*%\n")


PADS = [(10, 10), (10, 20), (25, 15), (40, 10), (40, 20)]


def copper(side: str, trace_mm: float) -> str:
    aps = f"%ADD10C,{trace_mm:.6f}*%\n%ADD11C,1.600000*%\n%ADD12R,1.500000X1.000000*%\n"
    body = "D11*\n" + "".join(f"X{c(x)}Y{c(y)}D03*\n" for x, y in PADS)
    body += "D12*\n" + f"X{c(30)}Y{c(5)}D03*\nX{c(33)}Y{c(5)}D03*\n"
    body += "D10*\n"
    for (x1, y1), (x2, y2) in zip(PADS, PADS[1:]):
        body += f"X{c(x1)}Y{c(y1)}D02*\nX{c(x2)}Y{c(y2)}D01*\n"
    fn = "Copper,L1,Top" if side == "F" else "Copper,L2,Bot"
    return gerber(fn, body, aps)


def mask(side: str) -> str:
    aps = "%ADD10C,1.700000*%\n"
    body = "D10*\n" + "".join(f"X{c(x)}Y{c(y)}D03*\n" for x, y in PADS)
    return gerber(f"Soldermask,{'Top' if side == 'F' else 'Bot'}", body, aps)


def silk() -> str:
    aps = "%ADD10C,0.150000*%\n"
    body = "D10*\n" + f"X{c(5)}Y{c(25)}D02*\nX{c(15)}Y{c(25)}D01*\n"
    return gerber("Legend,Top", body, aps)


def drill() -> str:
    lines = [
        "M48",
        "; DRILL file pcbfab example",
        "; FORMAT={-:-/ absolute / metric / decimal}",
        "; #@! TF.FileFunction,Plated,1,2,PTH",
        "; TYPE=PLATED",
        "METRIC",
        "T1C0.800",
        "T2C0.400",
        "%",
        "G90",
        "G05",
        "T1",
    ]
    lines += [f"X{x:.3f}Y{y:.3f}" for x, y in PADS]
    lines += ["T2", "X20.000Y5.000", "X45.000Y25.000", "M30"]
    return "\n".join(lines) + "\n"


def write(outdir: Path, trace_mm: float = 0.25) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    files = {
        "blinky-F_Cu.gbr": copper("F", trace_mm),
        "blinky-B_Cu.gbr": copper("B", trace_mm),
        "blinky-F_Mask.gbr": mask("F"),
        "blinky-B_Mask.gbr": mask("B"),
        "blinky-F_Silkscreen.gbr": silk(),
        "blinky-Edge_Cuts.gbr": outline(),
        "blinky-PTH.drl": drill(),
    }
    for name, text in files.items():
        (outdir / name).write_text(text)
    return outdir


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "blinky"
    print(f"wrote {write(out)}")
