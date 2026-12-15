# cad-build

Build tools shared by parametric [build123d](https://github.com/gumyr/build123d)
projects that keep their dimensions in a `params.toml` and write STL, STEP and
PrusaSlicer files to `out/`:
[pet-running-wheel](https://github.com/tom-f-oconnell/pet-running-wheel),
[phone-pole-mount](https://github.com/tom-f-oconnell/phone-pole-mount) and
mixing-olfactometer. Pictures come from
[cad-render](https://github.com/tom-f-oconnell/cad-render).

## Use

Add it to a project's `requirements.txt`, pinned to a tag:

```
cad-build @ git+https://github.com/tom-f-oconnell/cad-build@v0.1.0
```

**Build only when something changed.** In a project's `Makefile`:

```make
build: venv/.ready
	@venv/bin/python -m cad_build myproject.build --inputs params.toml requirements.txt myproject -- $(ARGS)
```

This runs `python -m myproject.build $(ARGS)`, unless the contents of the
inputs (files, and folders of Python code) and the arguments are the same as
for the last build that succeeded. Delete `out/` to force a build.

**Parts of a build**, to import:

| Module | What it has |
|---|---|
| `cad_build.params` | `ParamSet`: nested dataclasses loaded from `params.toml`, with `--set section.key=value` overrides |
| `cad_build.geom` | Solids given by world coordinates (`box`, `cyl_x`, `prism_yz`, `hex_z`...), `to_print`, and `cached_part`, which builds a part once per set of parameters within a build |
| `cad_build.checks` | Overlaps between parts, watertight meshes, overhangs, STL |
| `cad_build.threemf` | Print plates that PrusaSlicer opens with every part in place |

## Development

```sh
python3 -m venv venv
venv/bin/pip install -r requirements.txt -e .
venv/bin/python -m pytest
```

`requirements.txt` pins the same CAD stack as the projects above. After a
change, tag a new version, then update the tag in their `requirements.txt`.
