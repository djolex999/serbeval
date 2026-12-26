"""The paid runner must not run a finished model again."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from leaderboard import GROUPS
from run_models import finished

TASKS = [f"{t}_official" for ts in GROUPS.values() for t in ts
         if not t.endswith(("_mined", "_synth"))]


def _write(root: Path, tasks: list[str]) -> None:
    (root / "lab_m").mkdir(exist_ok=True)
    (root / "lab_m" / "results_1.json").write_text(json.dumps({"results": {t: {} for t in tasks}}))


def test_a_model_is_finished_only_with_every_official_task(tmp_path: Path) -> None:
    assert not finished("lab/m", tmp_path)
    _write(tmp_path, TASKS[:-1])
    assert not finished("lab/m", tmp_path)
    _write(tmp_path, TASKS)
    assert finished("lab/m", tmp_path)
