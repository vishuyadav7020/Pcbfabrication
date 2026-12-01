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
