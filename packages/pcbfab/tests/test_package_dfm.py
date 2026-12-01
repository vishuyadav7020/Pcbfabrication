import json
import zipfile

import pytest

from pcbfab import estimate_cost, load_package, load_profile, plan_panel, run_dfm
from pcbfab.cli import main
from pcbfab.dfm import passed
from pcbfab.layers import Layer


def codes(findings):
    return {f.code for f in findings}


def test_load_package_summary(blinky):
    pkg = load_package(blinky)
    assert pkg.copper_layer_count == 2
    assert pkg.board_size_mm() == pytest.approx((50.0, 30.0))  # outline centre-line, not stroke
    assert pkg.min_trace_mm() == pytest.approx(0.25)
    assert pkg.min_drill_mm() == pytest.approx(0.4)
    assert pkg.hole_count() == 7
    assert pkg.has(Layer.OUTLINE) and pkg.has(Layer.TOP_SILK)


def test_load_from_zip(blinky, tmp_path):
    z = tmp_path / "fab.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in blinky.iterdir():
            zf.write(f, f.name)
        zf.writestr("blinky-job.gbrjob", "{}")
    pkg = load_package(z)
    assert pkg.copper_layer_count == 2
    assert "blinky-job.gbrjob" in pkg.ignored


def test_dfm_passes_prototype(blinky):
    findings = run_dfm(load_package(blinky), load_profile("prototype"))
    assert passed(findings), [f.to_dict() for f in findings]


def test_dfm_flags_fine_traces(blinky_fine):
    pkg = load_package(blinky_fine)
    assert "TRACE_WIDTH" in codes(run_dfm(pkg, load_profile("prototype")))
    assert "TRACE_WIDTH" not in codes(run_dfm(pkg, load_profile("advanced")))


def test_dfm_missing_outline_and_drill_too_small(blinky):
    (blinky / "blinky-Edge_Cuts.gbr").unlink()
    drl = blinky / "blinky-PTH.drl"
    drl.write_text(drl.read_text().replace("T2C0.400", "T2C0.150"))
    found = codes(run_dfm(load_package(blinky), load_profile("prototype")))
    assert {"NO_OUTLINE", "DRILL_SMALL"} <= found


def test_dfm_hole_outside_board(blinky):
    drl = blinky / "blinky-PTH.drl"
    drl.write_text(drl.read_text().replace("X45.000Y25.000", "X80.000Y25.000"))
    assert "DRILL_OUTSIDE" in codes(run_dfm(load_package(blinky), load_profile("prototype")))


def test_quote_scales_with_quantity_and_tier(blinky):
    pkg = load_package(blinky)
    proto = load_profile("prototype")
    q1 = estimate_cost(pkg, proto, quantity=1)
    assert q1.billed_quantity == proto.min_order_qty and q1.notes
    q100 = estimate_cost(pkg, proto, quantity=100)
    assert q100.unit_cost < q1.unit_cost
    assert estimate_cost(pkg, load_profile("advanced"), 10).total > estimate_cost(pkg, proto, 10).total
    assert estimate_cost(pkg, proto, 10, thickness_mm=1.7).notes


def test_panel_rotation_helps():
    plan = plan_panel(100, 40, panel_w=150, panel_h=250, rail_mm=5, spacing_mm=2)
    # unrotated: 1 col x 5 rows = 5; rotated (40x100): 3 cols x 2 rows = 6
    assert plan.rotated and plan.count == 6
    assert 0 < plan.utilization < 1


def test_panel_too_big():
    assert plan_panel(400, 400).count == 0


def test_custom_profile(tmp_path, blinky):
    p = tmp_path / "myfab.toml"
    p.write_text('name = "myfab"\nmin_trace_mm = 0.3\n')
    prof = load_profile(p)
    assert "TRACE_WIDTH" in codes(run_dfm(load_package(blinky), prof))
    p.write_text("bogus_key = 1\n")
    with pytest.raises(ValueError):
        load_profile(p)


def test_cli_end_to_end(blinky, blinky_fine, capsys):
    assert main(["inspect", str(blinky)]) == 0
    assert main(["dfm", str(blinky)]) == 0
    assert main(["dfm", str(blinky_fine)]) == 1
    capsys.readouterr()
    assert main(["dfm", str(blinky_fine), "-p", "advanced", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["passed"] is True
    assert main(["quote", str(blinky), "-q", "50"]) == 0
    assert main(["panel", str(blinky)]) == 0
    assert main(["panel", "--size", "20", "20", "--json"]) == 0
    assert main(["profiles"]) == 0
    assert main(["dfm", str(blinky), "-p", "nope"]) == 2
