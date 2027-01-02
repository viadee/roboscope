"""An update must not overwrite what the user recorded or edited in `examples/`."""

from pathlib import Path

import pytest

from src.repos.examples import place_examples

ROOT = Path(__file__).resolve().parents[3]
RECORDING = Path("tests/flows/recording.robot")


def ship(root: Path, text: str) -> None:
    file = root / "examples_dist" / RECORDING
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


def test_the_first_start_creates_the_examples(tmp_path):
    ship(tmp_path, "shipped")
    (tmp_path / "examples.part").mkdir()  # left by an interrupted start
    assert place_examples(tmp_path) == tmp_path / "examples" / "tests"
    assert (tmp_path / "examples" / RECORDING).read_text() == "shipped"
    assert not (tmp_path / "examples.part").exists()


def test_an_update_keeps_the_users_files(tmp_path):
    ship(tmp_path, "0.18.5")
    place_examples(tmp_path)
    (tmp_path / "examples" / RECORDING).write_text("my recording")
    ship(tmp_path, "0.18.6")
    place_examples(tmp_path)
    assert (tmp_path / "examples" / RECORDING).read_text() == "my recording"


def test_a_checkout_uses_its_own_examples(tmp_path):
    assert place_examples(tmp_path) == tmp_path / "examples" / "tests"
    assert not (tmp_path / "examples").exists()


@pytest.mark.parametrize(
    "script", ["build-windows.ps1", "build-mac-and-linux.sh", "build-online-mac-and-linux.sh"]
)
def test_no_package_contains_the_users_folder(script):
    text = (ROOT / "scripts" / script).read_text(encoding="utf-8")
    assert "examples_dist" in text
    assert '$DIST/examples"' not in text and '$DIST "examples"' not in text
