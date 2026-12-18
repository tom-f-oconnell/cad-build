"""Small geometry helpers on top of build123d (algebra mode).

Every helper takes explicit world coordinates so that part code reads like a
dimensioned drawing and never depends on implicit workplane orientation.
"""

from __future__ import annotations

import copy
import functools
import inspect
import math

from build123d import Align, Axis, Box, Compound, Cylinder, Location, Plane, Polygon, Pos, Rot, Sphere, extrude, revolve

Pt = tuple[float, float]


def cached_part(key):
    """Decorator: build a part once per set of parameters, return a copy each call.

    The plate layout, the checks and several pictures all want the same parts,
    and each takes seconds of booleans to build.  Every call gets its own deep
    copy, because OpenCascade keeps the mesh on a shape once it has been meshed:
    a shared shape would carry the fine mesh of an STL export into a coarse
    picture.

    Args:
        key: function from the first argument of the part function to something
            hashable that covers all of its parameters, e.g.
            ``dataclasses.astuple``.  Other arguments must be hashable.
    """

    def decorate(build):
        sig = inspect.signature(build)
        built = {}

        @functools.wraps(build)
        def wrapper(first, *args, **kwargs):
            bound = sig.bind(first, *args, **kwargs)
            bound.apply_defaults()
            k = (key(first), tuple(bound.arguments.values())[1:])
            if k not in built:
                built[k] = build(first, *args, **kwargs)
            return copy.deepcopy(built[k])

        return wrapper

    return decorate


def reframe(obj, x_dir, z_dir):
    """Re-express a solid built in XY/+Z in a frame with the given axes."""
    return Plane(origin=(0, 0, 0), x_dir=x_dir, z_dir=z_dir).location * obj


def polygon(pts: list[Pt]):
    return Polygon(*pts, align=None)


# ----------------------------------------------------------------------
# Sketches and polygons, extruded along one axis
# ----------------------------------------------------------------------
def sketch_xy(sketch, z0: float, z1: float):
    """A build123d sketch in (x, y), extruded from z0 to z1."""
    if z1 <= z0:
        raise ValueError(f"empty extrusion {z0}..{z1}")
    return Pos(0, 0, z0) * extrude(sketch, z1 - z0, dir=(0, 0, 1))


def sketch_xz(sketch, y0: float, y1: float):
    """A sketch whose local (x, y) mean world (x, z), extruded y0..y1."""
    return reframe(sketch_xy(sketch, -y1, -y0), (1, 0, 0), (0, -1, 0))


def sketch_yz(sketch, x0: float, x1: float):
    """A sketch whose local (x, y) mean world (y, z), extruded x0..x1."""
    return reframe(sketch_xy(sketch, x0, x1), (0, 1, 0), (1, 0, 0))


def prism_xy(pts: list[Pt], z0: float, z1: float):
    """Polygon given as (x, y) points, extruded from z0 to z1."""
    return sketch_xy(polygon(pts), z0, z1)


def prism_xz(pts: list[Pt], y0: float, y1: float):
    """Polygon given as (x, z) points, extruded from y0 to y1."""
    return sketch_xz(polygon(pts), y0, y1)


def prism_yz(pts: list[Pt], x0: float, x1: float):
    """Polygon given as (y, z) points, extruded from x0 to x1."""
    return sketch_yz(polygon(pts), x0, x1)


# ----------------------------------------------------------------------
# Solids
# ----------------------------------------------------------------------
def box(x0, x1, y0, y1, z0, z1):
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        raise ValueError(f"empty box {(x0, x1, y0, y1, z0, z1)}")
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl_z(r, z0, z1, x=0.0, y=0.0):
    if z1 <= z0 or r <= 0:
        raise ValueError(f"empty cylinder r={r} {z0}..{z1}")
    return Pos(x, y, (z0 + z1) / 2) * Cylinder(r, z1 - z0)


def cyl_x(r, x0, x1, y=0.0, z=0.0):
    return Pos(0, y, z) * reframe(cyl_z(r, x0, x1), (0, 1, 0), (1, 0, 0))


def cyl_y(r, y0, y1, x=0.0, z=0.0):
    return Pos(x, 0, z) * reframe(cyl_z(r, -y1, -y0), (1, 0, 0), (0, -1, 0))


def hexagon(af, u=0.0, v=0.0) -> list[Pt]:
    """Corners of a hexagon with flats ``af`` apart (a pair of them along v)."""
    r = af / math.sqrt(3)
    return [(u + r * math.cos(math.radians(30 + 60 * i)), v + r * math.sin(math.radians(30 + 60 * i))) for i in range(6)]


def hex_x(af, x0, x1, y=0.0, z=0.0):
    """Hexagonal prism along X (for nut and bolt-head pockets), flats ``af`` apart."""
    return prism_yz(hexagon(af, y, z), x0, x1)


def hex_y(af, y0, y1, x=0.0, z=0.0):
    """Hexagonal prism along Y, flats ``af`` apart."""
    return prism_xz(hexagon(af, x, z), y0, y1)


def hex_z(af, z0, z1, x=0.0, y=0.0):
    """Hexagonal prism along Z, flats ``af`` apart."""
    return prism_xy(hexagon(af, x, y), z0, z1)


def revolve_rz(profile_rz: list[Pt], arc_deg: float = 360.0, start_deg: float = 0.0):
    """Revolve a closed (radius, z) profile about +Z over ``arc_deg`` degrees."""
    part = revolve(Plane.XZ * polygon(profile_rz), Axis.Z, arc_deg)
    if start_deg:
        part = Rot(0, 0, start_deg) * part
    return part


def teardrop_x(r, x0, x1, y=0.0, z=0.0, peak=1.0):
    """Hole along X whose roof is a 45 degree peak, so it prints lying down.

    ``peak`` is +1 when the printer's "up" is +Z for this hole, -1 for -Z.
    """
    k = r / math.sqrt(2)
    roof = prism_yz([(y + k, z + peak * k), (y, z + peak * r * math.sqrt(2)), (y - k, z + peak * k)], x0, x1)
    return cyl_x(r, x0, x1, y, z) + roof


def rod(a, b, r):
    """Round bar of radius ``r`` from point ``a`` to point ``b``, in any direction."""
    d = tuple(q - p for p, q in zip(a, b))
    return Plane(origin=tuple(a), z_dir=d) * Cylinder(r, math.dist(a, b), align=(Align.CENTER, Align.CENTER, Align.MIN))


def bent_rod(points, r):
    """Round bar through ``points`` in straight pieces, with a ball at each bend: a tube or a wire, drawn simply.

    The pieces are separate solids in one compound, not fused: a bar that
    comes back on itself, or several that touch, cannot fail to fuse."""
    points = [tuple(p) for p in points]
    return Compound(children=[rod(a, b, r) for a, b in zip(points, points[1:])] + [Pos(*p) * Sphere(r) for p in points[1:-1]])


def arc_pts(cx, cy, r, a0, a1, n=None) -> list[Pt]:
    """Points on a circle, angles in degrees measured CCW from +x."""
    if n is None:
        n = max(4, int(abs(a1 - a0) / 0.5) + 1)
    return [
        (cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1))))
        for i in range(n)
    ]


# ----------------------------------------------------------------------
def to_print(part, up, about_z_deg: float = 0.0):
    """Turn ``part`` so the world direction ``up`` points to +Z, rest it on
    z=0 and centre it on the origin in x/y."""
    up = tuple(float(u) for u in up)
    # any x_dir perpendicular to up
    n = math.sqrt(sum(u * u for u in up))
    up = tuple(u / n for u in up)
    cand = (1.0, 0.0, 0.0) if abs(up[0]) < 0.9 else (0.0, 1.0, 0.0)
    dot = sum(a * b for a, b in zip(cand, up))
    xd = tuple(a - dot * b for a, b in zip(cand, up))
    plane = Plane(origin=(0, 0, 0), x_dir=xd, z_dir=up)
    local = plane.to_local_coords(part)
    if about_z_deg:
        local = Rot(0, 0, about_z_deg) * local
    bb = local.bounding_box()
    return Location((-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z)) * local
