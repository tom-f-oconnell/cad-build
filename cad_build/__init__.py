"""Shared build tools for parametric build123d projects.

* ``python -m cad_build`` (:mod:`cad_build.stamp`): run a project's build only
  if its parameters, code or arguments changed since the last one that worked.
* :mod:`cad_build.params`: ``params.toml`` and ``--set section.key=value``.
* :mod:`cad_build.geom`: geometry helpers, and ``cached_part``.
* :mod:`cad_build.checks`: solid, overlap, mesh and overhang checks, and STL.
* :mod:`cad_build.threemf`: PrusaSlicer print plates.
* :mod:`cad_build.flat`: flat parts for a laser cutter, as solids and as SVG.
"""
