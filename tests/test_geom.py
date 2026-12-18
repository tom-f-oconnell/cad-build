import math
import zipfile
from collections import namedtuple
from dataclasses import astuple, dataclass

import pytest

from cad_build import checks, threemf
from cad_build.geom import (
    arc_pts, bent_rod, box, cached_part, cyl_x, cyl_y, cyl_z, hex_x, hex_y, hex_z, prism_xy, prism_xz, prism_yz, revolve_rz, rod, teardrop_x, to_print,
)

Placed = namedtuple("Placed", "name shape")


def extent(shape):
    bb = shape.bounding_box()
    return pytest.approx((bb.min.X, bb.max.X, bb.min.Y, bb.max.Y, bb.min.Z, bb.max.Z), abs=1e-4)


def test_extrusions_land_where_they_say():
    tri = [(0, 0), (2, 0), (0, 5)]
    assert extent(box(0, 1, 2, 4, -3, 6)) == (0, 1, 2, 4, -3, 6)
    assert extent(prism_xy(tri, 7, 9)) == (0, 2, 0, 5, 7, 9)
    assert extent(prism_xz(tri, 7, 9)) == (0, 2, 7, 9, 0, 5)
    assert extent(prism_yz(tri, 7, 9)) == (7, 9, 0, 2, 0, 5)
    assert extent(cyl_x(1, 2, 5, y=10, z=20)) == (2, 5, 9, 11, 19, 21)
    assert extent(cyl_y(1, 2, 5, x=10, z=20)) == (9, 11, 2, 5, 19, 21)
    assert extent(cyl_z(1, 2, 5, x=10, y=20)) == (9, 11, 19, 21, 2, 5)


def test_hexagons_are_measured_across_flats():
    area = math.sqrt(3) / 2 * 10**2
    for h in (hex_x(10, 0, 3), hex_y(10, 0, 3), hex_z(10, 0, 3)):
        assert h.volume == pytest.approx(3 * area)


def test_revolve_and_teardrop():
    ring = [(5, 0), (7, 0), (7, 2), (5, 2)]
    assert revolve_rz(ring).volume == pytest.approx(math.pi * (49 - 25) * 2)
    assert revolve_rz(ring, 90).volume == pytest.approx(math.pi * (49 - 25) * 2 / 4)
    assert teardrop_x(2, 0, 4).bounding_box().max.Z == pytest.approx(2 * math.sqrt(2))
    assert teardrop_x(2, 0, 4, peak=-1).bounding_box().min.Z == pytest.approx(-2 * math.sqrt(2))
    assert arc_pts(1, 1, 2, 0, 90, 3)[-1] == pytest.approx((1, 3))


@pytest.mark.parametrize("make", [lambda: box(1, 0, 0, 1, 0, 1), lambda: cyl_z(1, 2, 2), lambda: prism_xy([(0, 0), (1, 0), (0, 1)], 1, 0)])
def test_empty_solids_are_refused(make):
    with pytest.raises(ValueError, match="empty"):
        make()


def test_to_print():
    bb = to_print(box(5, 15, 0, 4, 0, 2), up=(-1, 0, 0)).bounding_box()
    assert (bb.min.Z, bb.max.Z) == pytest.approx((0, 10))
    assert bb.center().X == pytest.approx(0) and bb.center().Y == pytest.approx(0)


def test_cached_part_builds_once_per_parameters():
    @dataclass
    class P:
        a: float

    calls = []

    @cached_part(key=astuple)
    def part(p, side=1):
        calls.append((p.a, side))
        return box(0, p.a, 0, 1, 0, side)

    first = part(P(2.0))
    assert part(P(2.0), side=1) is not first
    assert part(P(2.0), 1).volume == pytest.approx(2)
    assert part(P(3.0)).volume == pytest.approx(3)
    assert part(P(2.0), 2).volume == pytest.approx(4)
    assert calls == [(2.0, 1), (3.0, 1), (2.0, 2)]


def test_checks_find_problems():
    a, b = box(0, 2, 0, 2, 0, 2), box(1, 3, 0, 2, 0, 2)
    assert checks.solid_problems(a) == []
    assert checks.solid_problems(a + box(5, 6, 0, 1, 0, 1)) == ["2 separate solids instead of 1"]
    assert checks.overlap_volume(a, b) == pytest.approx(4)
    assert checks.overlap_volume(a, box(2, 3, 0, 2, 0, 2)) == 0
    assert checks.interferences([Placed("a", a), Placed("b", b)]) == [("a", "b", pytest.approx(4))]
    assert checks.interferences([Placed("a", a), Placed("b", b)], skip=[("b", "a")]) == []
    table = box(0, 2, 0, 2, 0, 8) + box(0, 12, 0, 2, 8, 10)
    o = checks.overhangs(table)
    assert (o.bed_area, o.roof_area, o.steep_area) == pytest.approx((4, 20, 0))


def test_stl_and_3mf(tmp_path):
    shape = cyl_z(3, 0, 5) - cyl_z(1, -1, 6)
    v, t = checks.print_mesh(shape)
    assert checks.edge_counts(t) == (0, 0)
    assert checks.mesh_volume(v, t) == pytest.approx(shape.volume, rel=0.01)
    checks.write_stl(tmp_path / "a.stl", v, t, header="test")
    raw = (tmp_path / "a.stl").read_bytes()
    assert raw[:80] == b"test".ljust(80) and len(raw) == 84 + 50 * len(t)
    back = checks.welded(*checks.read_stl(tmp_path / "a.stl"), tolerance=1e-4)
    assert checks.mesh_volume(*back) == pytest.approx(checks.mesh_volume(v, t), rel=1e-4)

    path = threemf.write(tmp_path / "p" / "a.3mf", [threemf.PlateObject("a & b", v, t, [(10, 10), (30, 10)], {"brim_width": "3"})])
    with zipfile.ZipFile(path) as z:
        model = z.read("3D/3dmodel.model").decode()
        config = z.read("Metadata/Slic3r_PE_model.config").decode()
    assert model.count("<item ") == 2 and model.count("<object ") == 1
    assert "a &amp; b" in config and "brim_width" in config


def test_rod_goes_from_one_point_to_the_other():
    assert extent(rod((1, 2, 3), (1, 2, 13), 0.5)) == (0.5, 1.5, 1.5, 2.5, 3, 13)
    assert extent(rod((0, 0, 0), (-10, 0, 0), 2)) == (-10, 0, -2, 2, -2, 2)
    slanted = rod((0, 0, 0), (30, 40, 0), 1)
    assert slanted.volume == pytest.approx(math.pi * 50, rel=1e-6)


def test_bent_rod_is_separate_pieces_with_balls_at_the_bends():
    bar = bent_rod([(0, 0, 0), (0, 0, 10), (20, 0, 10), (20, 0, 10.5)], 1.0)
    assert len(bar.solids()) == 3 + 2
    assert extent(bar) == (-1, 21, -1, 1, 0, 11)
    assert len(bent_rod([(0, 0, 0), (5, 0, 0)], 1.0).solids()) == 1
