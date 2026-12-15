"""Parameters as nested dataclasses, loaded from ``params.toml``.

A project subclasses :class:`ParamSet` with one dataclass per ``[section]``::

    @dataclass
    class Pole:
        diameter: float = 25.0

    @dataclass
    class Params(ParamSet):
        pole: Pole = field(default_factory=Pole)

        def validate(self):
            in_range("pole.diameter", self.pole.diameter, 10.0, 60.0)
            return self

    p = Params.load("params.toml", ["pole.diameter=32"])
"""

from __future__ import annotations

import dataclasses
import tomllib
from pathlib import Path


def in_range(name: str, value, low, high) -> None:
    """Raise ValueError unless ``low <= value <= high``."""
    if not (low <= value <= high):
        raise ValueError(f"{name} = {value} is outside the supported range {low}..{high}")


class ParamSet:
    """Base class for a dataclass whose fields are dataclasses of plain values."""

    def validate(self):
        """Raise ValueError for unusable values; returns self."""
        return self

    def set(self, dotted: str, value) -> None:
        """Apply one ``section.key=value`` override, converted to the type of the default."""
        section, _, key = dotted.partition(".")
        if not key or not hasattr(self, section):
            raise KeyError(f"unknown parameter '{dotted}' (expected section.key)")
        target = getattr(self, section)
        if not hasattr(target, key):
            raise KeyError(f"unknown parameter '{dotted}'")
        current = getattr(target, key)
        if isinstance(current, bool):
            parsed = str(value).strip().lower() in ("1", "true", "yes", "on")
        elif isinstance(current, int):
            parsed = int(float(value))
        else:
            parsed = type(current)(value)
        setattr(target, key, parsed)

    def as_dict(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def load(cls, path: str | Path | None = None, overrides=None):
        """Defaults, then ``params.toml`` (if given), then ``section.key=value`` overrides."""
        p = cls()
        if path is not None:
            for section, values in tomllib.loads(Path(path).read_text()).items():
                if not isinstance(values, dict):
                    raise KeyError(f"top-level key '{section}' must be a [section]")
                for key, value in values.items():
                    p.set(f"{section}.{key}", value)
        for item in overrides or []:
            dotted, sep, value = item.partition("=")
            if not sep:
                raise ValueError(f"override '{item}' is not of the form section.key=value")
            p.set(dotted.strip(), value.strip())
        return p.validate()
