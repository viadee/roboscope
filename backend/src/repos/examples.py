"""The example tests of a distribution.

An update is a new release extracted over the old folder. So the packages bring the
examples as `examples_dist/`, never as `examples/`: that folder belongs to the user,
who edits and records in it (`flows/recording.robot` is even the recorder's default).
"""

import shutil
from pathlib import Path

INSTALLATION = Path(__file__).resolve().parents[2]


def place_examples(root: Path = INSTALLATION) -> Path:
    """The folder of the example tests; created from the package if there is none yet."""
    target, shipped = root / "examples", root / "examples_dist"
    if not target.exists() and shipped.is_dir():
        part = root / "examples.part"  # an interrupted copy must not pass for the folder
        shutil.rmtree(part, ignore_errors=True)
        shutil.copytree(shipped, part)
        part.rename(target)
    return target / "tests"
