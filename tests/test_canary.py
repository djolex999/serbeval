from pathlib import Path

from serbeval import CANARY

ROOT = Path(__file__).resolve().parent.parent


def test_readme_carries_the_canary_verbatim() -> None:
    assert CANARY in (ROOT / "README.md").read_text(encoding="utf-8")


def test_hf_card_is_built_with_the_canary() -> None:
    builder = (ROOT / "scripts" / "build_hf_dataset.py").read_text(encoding="utf-8")
    assert "from serbeval import CANARY" in builder
    assert "> {CANARY}" in builder
