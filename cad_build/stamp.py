"""Run a project's build only if something it depends on changed.

    python -m cad_build polemount.build --inputs params.toml polemount -- --no-previews

runs ``python -m polemount.build --no-previews``, then records a digest of the
inputs and arguments in ``out/.built``.  The next call with the same digest
only says that ``out/`` is up to date.  Contents are compared rather than file
times, so checking out another branch and coming back does not build again.

Nothing here imports build123d, which takes seconds to load.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def input_files(inputs) -> list[Path]:
    """The files among ``inputs``, and all ``*.py`` files below the folders.

    Missing files are left out: a project builds with its default parameters
    if there is no ``params.toml``.
    """
    files = []
    for item in map(Path, inputs):
        if item.is_dir():
            files += item.rglob("*.py")
        elif item.exists():
            files.append(item)
    return sorted(set(files))


def digest(module: str, inputs, args) -> str:
    """Hash of everything that decides what a build makes.

    Args:
        module: name of the module that builds
        inputs: files, and folders of Python code
        args: command line arguments for ``module``
    """
    h = hashlib.sha256(json.dumps([module, list(args), sys.version_info[:2]]).encode())
    for path in input_files(inputs):
        h.update(json.dumps([path.as_posix(), hashlib.sha256(path.read_bytes()).hexdigest()]).encode())
    return h.hexdigest()


def build(module: str, inputs, args=(), out: str | Path = "out") -> int:
    """Run ``python -m module args`` unless ``out`` already holds its result.

    The stamp is deleted first and written only if the build succeeds, so a
    build that failed or was interrupted runs again.  The digest is taken before
    building, so an edit made meanwhile also causes another build.

    Returns the exit status of the build, or 0 if there was nothing to do.
    """
    out = Path(out)
    stamp = out / ".built"
    current = digest(module, inputs, args)
    if stamp.exists() and stamp.read_text().strip() == current:
        print(f"{out}/ is up to date")
        return 0

    stamp.unlink(missing_ok=True)
    status = subprocess.run([sys.executable, "-m", module, *args]).returncode
    if status == 0:
        out.mkdir(parents=True, exist_ok=True)
        stamp.write_text(current + "\n")
    return status


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = []
    if "--" in argv:
        split = argv.index("--")
        argv, args = argv[:split], argv[split + 1 :]

    ap = argparse.ArgumentParser(
        prog="python -m cad_build",
        description="Run a build module if its inputs or arguments changed since it last succeeded.",
        epilog="Everything after -- is passed on to the module.",
    )
    ap.add_argument("module", help="module to run, e.g. polemount.build")
    ap.add_argument("--inputs", nargs="+", required=True, metavar="PATH", help="files, and folders of Python code, that the build depends on")
    ap.add_argument("--out", default="out", help="folder the module writes to (default: out)")
    opts = ap.parse_args(argv)
    return build(opts.module, opts.inputs, args, opts.out)
