import math
import xml.etree.ElementTree as ET

import pytest

from cad_build.flat import Flat

SVG = "{http://www.w3.org/2000/svg}"


def plate():
    return Flat("lid", -50, 50, -30, 30, 3.0, z=40.0, holes=[(0, 0, 3.5), (-40, 20, 6.0)], slots=[(10, 30, -20, -10)], note="3 mm sheet")


def test_solid_is_where_it_says_with_its_openings():
    f = plate()
    b = f.solid().bounding_box()
    assert (b.min.X, b.max.X, b.min.Y, b.max.Y, b.min.Z, b.max.Z) == pytest.approx((-50, 50, -30, 30, 40, 43), abs=1e-6)
    area = 100 * 60 - math.pi * (3.5**2 + 6.0**2) / 4 - 20 * 10
    assert f.solid().volume == pytest.approx(area * 3.0, rel=1e-6)
    assert Flat("plain", 0, 10, 0, 5, 2.0).solid().volume == pytest.approx(100.0)


def test_moved_takes_its_openings_along():
    f = plate().moved(dx=5, dy=-2, dz=1)
    assert (f.x0, f.x1, f.y0, f.y1, f.z) == (-45, 55, -32, 28, 41.0)
    assert f.holes[0] == (5, -2, 3.5) and f.slots == [(15, 35, -22, -12)] and f.note == "3 mm sheet"
    assert f.solid().volume == pytest.approx(plate().solid().volume)


def test_svg_is_full_size_with_y_up(tmp_path):
    f = plate()
    path = f.write(tmp_path / "laser")
    assert path == tmp_path / "laser" / "lid.svg"
    root = ET.parse(path).getroot()
    assert root.get("width") == "100.000mm" and root.get("height") == "60.000mm" and root.get("viewBox") == "0 0 100.000 60.000"
    circles, rects = root.findall(f"{SVG}circle"), root.findall(f"{SVG}rect")
    assert len(circles) == 2 and len(rects) == 2  # the outline, and the opening
    # the hole at (-40, 20) is 10 from the left edge, and 10 from the top, since SVG counts y downwards
    assert [(float(c.get("cx")), float(c.get("cy")), float(c.get("r"))) for c in circles] == [(50, 30, 1.75), (10, 10, 3)]
    assert (float(rects[1].get("x")), float(rects[1].get("y")), float(rects[1].get("width")), float(rects[1].get("height"))) == (60, 40, 20, 10)
    assert all(e.get("stroke") == "#ff0000" and e.get("fill") == "none" for e in circles + rects)


def test_fits_a_bed_either_way_round():
    f = plate()  # 100 x 60
    assert f.fits(100, 60) and f.fits(60, 100) and f.fits(600, 400)
    assert f.fits(99, 200)  # turned
    assert not f.fits(99, 99) and not f.fits(100, 59)


def test_notices_openings_that_are_too_close():
    f = Flat("x", 0, 50, 0, 30, 3.0, holes=[(10, 10, 6), (16.5, 10, 6), (49, 15, 3)], slots=[(20, 30, 5, 12)])
    text = " ".join(f.problems())
    assert "hole of 6 at (10.0, 10.0) and hole of 6 at (16.5, 10.0)" in text  # 0.5 mm between them
    assert "hole of 3 at (49.0, 15.0) is within 0.8 mm of the edge" in text
    assert "hole of 6 at (16.5, 10.0) and opening at (25.0, 8.5)" in text  # 0.5 mm from the opening's side
    # two holes on a diagonal are judged by their centres, not by the boxes around them
    assert Flat("y", 0, 50, 0, 30, 3.0, holes=[(10, 10, 6), (15, 15, 6)]).problems() == []
    assert Flat("z", 0, 50, 0, 30, 3.0, holes=[(10, 10, 6), (20, 10, 6)], slots=[(30, 40, 5, 12)]).problems() == []
    assert Flat("w", 0, 50, 0, 30, 3.0, holes=[(10, 10, 6), (16.5, 10, 6)]).problems(web=0.4) == []
