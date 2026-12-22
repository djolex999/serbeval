"""The v2 runner: a lost answer is asked again, never stored as the model's answer."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "pilot_passage.py"
ITEMS = [{"id": "p1", "markup": "Ja {ne bih|nebih} išao."}, {"id": "p2", "markup": "Dobar dan."}]


@pytest.fixture
def runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("pilot_passage", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "OUT", tmp_path)
    monkeypatch.setattr(module, "MODELS", {"lab/m": {}})
    monkeypatch.setattr(module, "_items", lambda: ITEMS)
    return module


def _reply(text: str, finish: str = "stop") -> dict[str, Any]:
    return {"choices": [{"message": {"content": text}, "finish_reason": finish}]}


def test_empty_answers_are_asked_again_and_the_rest_kept(
    runner: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "lab_m.jsonl"
    path.write_text(json.dumps({"id": "p1", "raw": ""}) + "\n"
                    + json.dumps({"id": "p2", "raw": "Ispravljeno: Dobar dan."}) + "\n")
    sent: list[str] = []

    def post(_post: object, _url: str, payload: dict[str, Any], _headers: object) -> dict[str, Any]:
        sent.append(payload["messages"][0]["content"])
        return _reply("Ispravljeno: Ja ne bih išao.")

    monkeypatch.setattr(runner, "post_with_patience", post)
    runner._run_model("lab/m", ITEMS, "key")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(sent) == 1 and "nebih" in sent[0]
    assert sorted(r["id"] for r in rows) == ["p1", "p2"]
    assert all(r["raw"] for r in rows)


def test_the_finish_reason_is_recorded(
    runner: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "post_with_patience", lambda *a: _reply("", "length"))
    runner._run_model("lab/m", ITEMS[:1], "key")
    row = json.loads((tmp_path / "lab_m.jsonl").read_text())
    assert row["finish_reason"] == "length"


def test_a_missing_answer_counts_against_the_model(
    runner: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "lab_m.jsonl").write_text(
        json.dumps({"id": "p2", "raw": "Ispravljeno: Dobar dan."}) + "\n")
    runner.report()
    line = capsys.readouterr().out.splitlines()[-1]
    assert "| 1/2 |" in line and line.endswith("| 1 |")
