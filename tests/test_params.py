from dataclasses import dataclass, field

import pytest

from cad_build.params import ParamSet, in_range


@dataclass
class Pole:
    diameter: float = 25.0
    fingers: int = 6
    ribbed: bool = True
    name: str = "pole"


@dataclass
class Params(ParamSet):
    pole: Pole = field(default_factory=Pole)

    def validate(self):
        in_range("pole.diameter", self.pole.diameter, 10.0, 60.0)
        return self


def test_file_then_overrides(tmp_path):
    f = tmp_path / "params.toml"
    f.write_text("[pole]\ndiameter = 30\nfingers = 8\nribbed = false\n")
    p = Params.load(f, ["pole.diameter=32", "pole.name = my pole "])
    assert p.as_dict() == {"pole": {"diameter": 32.0, "fingers": 8, "ribbed": False, "name": "my pole"}}
    assert isinstance(p.pole.diameter, float) and isinstance(p.pole.fingers, int)
    assert Params.load() == Params()


def test_bools_from_the_command_line():
    assert Params.load(None, ["pole.ribbed=no"]).pole.ribbed is False
    assert Params.load(None, ["pole.ribbed=yes"]).pole.ribbed is True


@pytest.mark.parametrize("override", ["pole.radius=5", "nonsense=1", "other.diameter=5", "pole.diameter", "pole.diameter=wide"])
def test_unknown_or_malformed_overrides(override):
    with pytest.raises((KeyError, ValueError)):
        Params.load(None, [override])


def test_out_of_range_and_top_level_keys(tmp_path):
    with pytest.raises(ValueError, match="pole.diameter = 5.0 is outside"):
        Params.load(None, ["pole.diameter=5"])
    f = tmp_path / "params.toml"
    f.write_text("diameter = 30\n")
    with pytest.raises(KeyError, match="must be a"):
        Params.load(f)
