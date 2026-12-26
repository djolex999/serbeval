"""Per-word v2 scores: inflected forms of one word are one word, whatever the script."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from v2_words import per_word, word


@pytest.mark.parametrize("gold, key", [
    ("kontakt telefonu", "kontakt"),
    ("Контакт особа", "kontakt"),
    ("spomen-ploču", "spomen-"),
    ("naučnofantastične", "naučnofantastični"),
    ("Ni sa kim", "ni s kim"),
    ("ne možemo", "ne može"),
    ("ne bih", "ne bi"),
    ("Bez obzira", "bez obzira"),
])
def test_forms_of_one_word_share_a_key(gold: str, key: str) -> None:
    assert word(gold) == key


def test_each_word_counts_once() -> None:
    # Seven misses on one word weigh as much as one hit on another.
    hits = [("kontakt", False)] * 7 + [("iako", True)]
    assert per_word(hits) == pytest.approx(0.5)
