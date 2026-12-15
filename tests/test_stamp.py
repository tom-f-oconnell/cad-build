import sys

import pytest

from cad_build import stamp

# A stand-in for a project: counts its builds in out/, and fails if told to.
BUILD = """
import pathlib, sys
from . import code
out = pathlib.Path("out")
out.mkdir(exist_ok=True)
log = out / "log"
log.write_text((log.read_text() if log.exists() else "") + repr(sys.argv[1:]) + "\\n")
sys.exit(3 if "--fail" in sys.argv else 0)
"""


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "proj").mkdir()
    (tmp_path / "proj" / "__init__.py").write_text("")
    (tmp_path / "proj" / "code.py").write_text("x = 1\n")
    (tmp_path / "proj" / "build.py").write_text(BUILD)
    (tmp_path / "params.toml").write_text("[a]\nb = 1\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def run(*args):
    return stamp.main(["proj.build", "--inputs", "params.toml", "proj", "--", *args])


def builds(project):
    log = project / "out" / "log"
    return log.read_text().splitlines() if log.exists() else []


def test_builds_once_until_something_changes(project):
    assert run() == 0
    assert run() == 0
    assert len(builds(project)) == 1

    (project / "params.toml").write_text("[a]\nb = 2\n")
    run()
    run()
    assert len(builds(project)) == 2

    (project / "proj" / "code.py").write_text("x = 2\n")
    run()
    run()
    assert len(builds(project)) == 3

    (project / "proj" / "new.py").write_text("")
    run()
    assert len(builds(project)) == 4


def test_arguments_are_passed_on_and_compared(project):
    run()
    run("--set", "a.name=two words")
    run("--set", "a.name=two words")
    assert builds(project) == ["[]", "['--set', 'a.name=two words']"]
    run()
    assert len(builds(project)) == 3


def test_touching_a_file_does_not_build(project):
    run()
    text = (project / "params.toml").read_text()
    (project / "params.toml").write_text("something else")
    (project / "params.toml").write_text(text)
    run()
    assert len(builds(project)) == 1


def test_failed_build_runs_again(project):
    run()
    assert run("--fail") == 3
    assert run("--fail") == 3
    assert len(builds(project)) == 3
    # the files of the first build may have been overwritten
    run()
    assert len(builds(project)) == 4


def test_deleting_the_output_builds_again(project):
    run()
    (project / "out" / ".built").unlink()
    run()
    assert len(builds(project)) == 2


def test_missing_params_file_is_fine(project):
    (project / "params.toml").unlink()
    assert run() == 0
    (project / "params.toml").write_text("")
    assert run() == 0
    assert len(builds(project)) == 2


def test_stamp_does_not_load_build123d():
    import subprocess

    code = "import sys, cad_build.stamp; sys.exit('build123d' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
