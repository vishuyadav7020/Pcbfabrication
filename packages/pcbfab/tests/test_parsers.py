import pytest

from pcbfab.excellon import parse_excellon
from pcbfab.gerber import GerberError, parse_gerber
from pcbfab.layers import Layer, classify_filename

INCH_GERBER = """G04 inch test*
%FSLAX24Y24*%
%MOIN*%
%ADD10C,0.0100*%
%ADD11R,0.0600X0.0400*%
D10*
X0Y0D02*
X10000Y0D01*
D11*
X5000Y5000D03*
M02*
"""


def test_gerber_inch_units_and_bbox():
    g = parse_gerber(INCH_GERBER)
    assert g.units == "in"
    assert g.draws == 1 and g.flashes == 1
    assert g.min_draw_width_mm() == pytest.approx(0.254)
    # 1 inch line + half aperture each side
    assert g.bbox.width == pytest.approx(25.4 + 0.254)


def test_gerber_requires_m02():
    with pytest.raises(GerberError):
        parse_gerber("%FSLAX46Y46*%\n%MOMM*%\n")


def test_gerber_region_not_counted_as_trace():
    text = """%FSLAX46Y46*%
%MOMM*%
%ADD10C,0.05*%
D10*
G36*
X0Y0D02*
X1000000Y0D01*
X1000000Y1000000D01*
G37*
M02*
"""
    g = parse_gerber(text)
    assert g.regions == 1
    assert g.min_draw_width_mm() is None


def test_gerber_trailing_zero_omission():
    text = "%FSTAX24Y24*%\n%MOIN*%\n%ADD10C,0.01*%\nD10*\nX1Y1D03*\nM02*\n"
    g = parse_gerber(text)
    # "1" with trailing zeros omitted in 2.4 format → 10.0000 inch
    assert g.bbox.max_x == pytest.approx(10 * 25.4 + 0.127)


def test_excellon_metric_and_inch():
    d = parse_excellon("M48\nMETRIC\nT1C0.300\n%\nT1\nX1.0Y2.0\nX3.0Y4.0\nM30\n")
    assert d.min_drill_mm() == pytest.approx(0.3)
    assert len(d.hits) == 2
    d = parse_excellon("M48\nINCH\nT01C0.0200\n%\nT01\nX1.0Y1.0\nM30\n")
    assert d.hits[0].diameter == pytest.approx(0.508)
    assert d.hits[0].x == pytest.approx(25.4)


def test_excellon_npth_detection():
    d = parse_excellon("M48\n; TYPE=NON_PLATED\nMETRIC\nT1C3.2\n%\nT1\nX1.0Y1.0\nM30\n")
    assert d.plated is False


@pytest.mark.parametrize(
    "name,layer",
    [
        ("board.GTL", Layer.TOP_COPPER),
        ("board.GBL", Layer.BOTTOM_COPPER),
        ("board.G2", Layer.INNER_COPPER),
        ("board.GKO", Layer.OUTLINE),
        ("board-Edge_Cuts.gbr", Layer.OUTLINE),
        ("board-F_Cu.gbr", Layer.TOP_COPPER),
        ("board-In1_Cu.gbr", Layer.INNER_COPPER),
        ("board-B_Mask.gbr", Layer.BOTTOM_MASK),
        ("board-F_Silkscreen.gbr", Layer.TOP_SILK),
        ("board-NPTH.drl", Layer.DRILL_NPTH),
        ("board-PTH.drl", Layer.DRILL),
        ("board.XLN", Layer.DRILL),
        ("board-drill_map.gbr", Layer.UNKNOWN),
        ("board-job.gbrjob", Layer.UNKNOWN),
    ],
)
def test_classify_filename(name, layer):
    assert classify_filename(name) == layer


def test_rounded_outline_arcs_extend_bbox():
    # 20 x 10 mm board with a 2 mm-radius rounded top-right corner drawn as a CCW arc.
    text = """%FSLAX46Y46*%
%MOMM*%
%ADD10C,0.1*%
D10*
X0Y0D02*
G01X20000000Y0D01*
X20000000Y8000000D01*
G75*
G03X18000000Y10000000I-2000000J0D01*
G01X0Y10000000D01*
X0Y0D01*
M02*
"""
    g = parse_gerber(text)
    assert g.arcs == 1
    assert g.path_bbox.width == pytest.approx(20.0)
    assert g.path_bbox.height == pytest.approx(10.0)


def test_full_circle_outline():
    # circular board, radius 15 mm, drawn as one full CW arc
    text = """%FSLAX46Y46*%
%MOMM*%
%ADD10C,0.1*%
D10*
G75*
X15000000Y0D02*
G02X15000000Y0I-15000000J0D01*
M02*
"""
    g = parse_gerber(text)
    assert g.path_bbox.width == pytest.approx(30.0)
    assert g.path_bbox.height == pytest.approx(30.0)


@pytest.mark.parametrize(
    "name,layer",
    [
        ("Gerber_TopLayer.GTL", Layer.TOP_COPPER),          # EasyEDA
        ("Gerber_BoardOutlineLayer.GKO", Layer.OUTLINE),
        ("Drill_PTH_Through.DRL", Layer.DRILL),
        ("Drill_NPTH_Through.DRL", Layer.DRILL_NPTH),
        ("Gerber_TopSolderMaskLayer.GTS", Layer.TOP_MASK),
        ("Gerber_BottomSilkscreenLayer.GBO", Layer.BOTTOM_SILK),
        ("board.GM1", Layer.OUTLINE),                       # Altium
        ("board-RoundHoles.TXT", Layer.DRILL),
    ],
)
def test_classify_easyeda_altium(name, layer):
    assert classify_filename(name) == layer


def test_legacy_g70_inch_units():
    # Older Eagle/SparkFun exports: G70 instead of %MOIN*%
    g = parse_gerber("G75*\nG70*\n%FSLAX24Y24*%\n%ADD10C,0.0080*%\nD10*\nX0Y0D02*\nX10000Y0D01*\nM02*\n")
    assert g.units == "in"
    assert g.min_draw_width_mm() == pytest.approx(0.2032)
    assert g.path_bbox.width == pytest.approx(25.4)


def test_excellon_legacy_m72_inch():
    d = parse_excellon("%\nM48\nM72\nT01C0.0197\n%\nT01\nX7003Y2682\nM30\n")
    assert d.units == "in"
    assert d.hits[0].diameter == pytest.approx(0.5004, abs=1e-4)
    assert d.hits[0].x == pytest.approx(0.7003 * 25.4)


@pytest.mark.parametrize(
    "name,layer",
    [
        ("arduino-uno.cmp", Layer.TOP_COPPER),
        ("arduino-uno.sol", Layer.BOTTOM_COPPER),
        ("arduino-uno.stc", Layer.TOP_MASK),
        ("arduino-uno.sts", Layer.BOTTOM_MASK),
        ("arduino-uno.plc", Layer.TOP_SILK),
        ("arduino-uno.pls", Layer.BOTTOM_SILK),
        ("arduino-uno.drd", Layer.DRILL),
        ("arduino-uno.dri", Layer.UNKNOWN),
        ("core.MIL", Layer.OUTLINE),
    ],
)
def test_classify_eagle(name, layer):
    assert classify_filename(name) == layer
