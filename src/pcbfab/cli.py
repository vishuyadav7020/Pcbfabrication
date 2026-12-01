"""Command-line interface: `pcbfab inspect|dfm|quote|panel|profiles`."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .dfm import Severity, passed, run_dfm
from .package import load_package
from .panel import plan_panel
from .profiles import list_profiles, load_profile
from .quote import estimate_cost

_ICON = {Severity.ERROR: "✗", Severity.WARNING: "!", Severity.INFO: "i"}


def _fmt(v, unit="mm"):
    return "—" if v is None else f"{v:.3f} {unit}"


def cmd_inspect(a) -> int:
    pkg = load_package(a.package)
    if a.json:
        print(json.dumps(pkg.summary(), indent=2))
        return 0
    w, h = pkg.board_size_mm()
    print(f"Package : {pkg.source}")
    print(f"Board   : {w:.2f} x {h:.2f} mm")
    print(f"Copper  : {pkg.copper_layer_count} layer(s)")
    print(f"Trace   : min {_fmt(pkg.min_trace_mm())}")
    print(f"Drills  : {pkg.hole_count()} holes, {_fmt(pkg.min_drill_mm())} – {_fmt(pkg.max_drill_mm())}")
    print("Files   :")
    for f in pkg.files:
        flag = f"  ERROR: {f.error}" if f.error else ""
        print(f"  {f.layer.value:<14} {f.name}{flag}")
    for name in pkg.ignored:
        print(f"  {'(ignored)':<14} {name}")
    return 0


def cmd_dfm(a) -> int:
    pkg = load_package(a.package)
    prof = load_profile(a.profile)
    findings = run_dfm(pkg, prof)
    ok = passed(findings)
    if a.json:
        print(json.dumps({"profile": prof.name, "passed": ok, "findings": [f.to_dict() for f in findings]}, indent=2))
    else:
        print(f"DFM against '{prof.name}' ({prof.description})")
        if not findings:
            print("  no findings")
        for f in findings:
            where = f" [{f.file}]" if f.file else ""
            print(f"  {_ICON[f.severity]} {f.code:<14} {f.message}{where}")
        print("PASS" if ok else "FAIL")
    if not ok:
        return 1
    if a.strict and any(f.severity == Severity.WARNING for f in findings):
        return 2
    return 0


def cmd_quote(a) -> int:
    pkg = load_package(a.package)
    profiles = list_profiles() if a.profile == "all" else [a.profile]
    quotes = [estimate_cost(pkg, load_profile(p), a.qty, a.thickness) for p in profiles]
    if a.json:
        print(json.dumps([q.to_dict() for q in quotes], indent=2))
        return 0
    print(f"{'profile':<12}{'qty':>6}{'unit $':>10}{'total $':>11}{'days':>6}")
    for q in quotes:
        print(f"{q.profile:<12}{q.billed_quantity:>6}{q.unit_cost:>10.2f}{q.total:>11.2f}{q.lead_time_days:>6}")
        for n in q.notes:
            print(f"  note: {n}")
    print("Estimates only — confirm with the fab.")
    return 0


def cmd_panel(a) -> int:
    if a.package:
        w, h = load_package(a.package).board_size_mm()
    elif a.size:
        w, h = a.size
    else:
        print("give a package or --size W H", file=sys.stderr)
        return 2
    plan = plan_panel(w, h, a.panel[0], a.panel[1], a.rail, a.spacing, not a.no_rotate)
    if a.json:
        print(json.dumps(plan.to_dict(), indent=2))
        return 0
    print(f"Board {w:.2f} x {h:.2f} mm{' (rotated 90°)' if plan.rotated else ''}")
    print(f"Panel {plan.panel_w} x {plan.panel_h} mm, rails {plan.rail_mm} mm, gap {plan.spacing_mm} mm")
    print(f"Fits {plan.cols} x {plan.rows} = {plan.count} boards, {plan.utilization:.0%} utilization")
    if plan.count:
        print(plan.ascii())
    return 0


def cmd_profiles(a) -> int:
    for name in list_profiles():
        p = load_profile(name)
        print(f"{name:<12} {p.description}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="pcbfab", description="PCB fabrication package toolkit")
    ap.add_argument("--version", action="version", version=f"pcbfab {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("inspect", help="summarize a Gerber/drill package (dir or .zip)")
    s.add_argument("package")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_inspect)

    s = sub.add_parser("dfm", help="run DFM checks against a fab profile")
    s.add_argument("package")
    s.add_argument("-p", "--profile", default="prototype", help="profile name or path to .toml")
    s.add_argument("--strict", action="store_true", help="exit 2 on warnings")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_dfm)

    s = sub.add_parser("quote", help="estimate bare-board cost")
    s.add_argument("package")
    s.add_argument("-p", "--profile", default="all")
    s.add_argument("-q", "--qty", type=int, default=10)
    s.add_argument("-t", "--thickness", type=float, default=1.6)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_quote)

    s = sub.add_parser("panel", help="plan boards on a production panel")
    s.add_argument("package", nargs="?")
    s.add_argument("--size", type=float, nargs=2, metavar=("W", "H"))
    s.add_argument("--panel", type=float, nargs=2, default=(300.0, 250.0), metavar=("W", "H"))
    s.add_argument("--rail", type=float, default=5.0)
    s.add_argument("--spacing", type=float, default=2.0)
    s.add_argument("--no-rotate", action="store_true")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_panel)

    s = sub.add_parser("profiles", help="list bundled fab profiles")
    s.set_defaults(func=cmd_profiles)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
