#!/usr/bin/env python
"""Appendix table: what ran, where and when, for every model on both boards (Markdown).

    PYTHONPATH=src python scripts/model_table.py [results/official]

Official set: from each model's results_*.json (the runs leaderboard.py merges) the OpenRouter
model id, the routing and reasoning arguments the adapter got, the run date and the serbeval
commit; from the run logs, every provider that actually served a request (the openrouter-chat
adapter logs "served by" the first time it sees a provider). Split runs keep one log per part
(<model>/pN.log), single runs one log next to the model directory (<model>.log).

v2: routing from scripts/pilot_passage.py, providers from the stored answers.
"""

import json
import re
import subprocess
import sys
from datetime import datetime
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pilot_passage import MODELS, NEW_MODELS, OPEN_MODELS

ROOT = Path(__file__).resolve().parent.parent
SERVED = re.compile(r"OpenRouter: \S+ served by ([^\r\n]+)")
LOCAL = ZoneInfo("Europe/Belgrade")  # where the runs were made; the docs use these dates


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


@cache
def trees() -> dict[str, str]:
    return dict(line.split() for line in git("log", "--format=%T %h", "HEAD").splitlines())


def public_commit(run_hash: str) -> str:
    """The run's commit in today's history.

    The 2026-10-13 rewrite (trailer removal) changed every earlier hash but kept every tree,
    so a run made before it is matched by tree.
    """
    if subprocess.run(["git", "merge-base", "--is-ancestor", run_hash, "HEAD"], cwd=ROOT,
                      capture_output=True).returncode == 0:
        return run_hash[:7]
    return trees().get(git("rev-parse", f"{run_hash}^{{tree}}"), f"{run_hash[:7]} (not in history)")


def routing(args: dict[str, str]) -> str:
    pins = [f"{k}={args[k]}" for k in ("provider", "quantizations") if k in args]
    return ", ".join(pins).replace("|", "\\|") or "—"  # bf16|fp16 would split the table cell


def reasoning(args: dict[str, str]) -> str:
    # openrouter-chat sends reasoning effort "none" unless told otherwise.
    value = args.get("reasoning", "off")
    return value + (", stop=off" if args.get("stop") == "off" else "")


def official(root: Path) -> None:
    print("## Official set v1.2\n")
    print("| Model (OpenRouter id) | Routing pin | Served by | Reasoning | Run date (CEST) | serbeval commit |")
    print("|---|---|---|---|---|---|")
    versions: set[str] = set()
    for model_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        runs = [json.loads(p.read_text(encoding="utf-8"))
                for p in sorted(model_dir.rglob("results_*.json"))]
        if not runs:
            continue
        args = {k: str(v) for k, v in runs[-1]["config"]["model_args"].items()}
        dates = sorted({datetime.fromtimestamp(r["date"], LOCAL).strftime("%Y-%m-%d") for r in runs})
        commits = sorted({public_commit(str(r["git_hash"])) for r in runs})
        versions.update(str(r.get("lm_eval_version")) for r in runs)
        logs = [*sorted(model_dir.glob("*.log")), root / f"{model_dir.name}.log"]
        served = sorted({m.strip() for log in logs if log.exists()
                         for m in SERVED.findall(log.read_text(encoding="utf-8", errors="replace"))})
        print(f"| `{args['model']}` | {routing(args)} | {', '.join(served) or '?'} | "
              f"{reasoning(args)} | {', '.join(dates)} | {', '.join(commits)} |")
    print(f"\nAll runs: lm-evaluation-harness {', '.join(sorted(versions))}, zero-shot, through "
          "OpenRouter with the `openrouter-chat` adapter. Reasoning \"off\" = effort `none`.")


def v2() -> None:
    print("\n## v2 passages (first run, 2026-10-22)\n")
    print("| Model (OpenRouter id) | Routing pin | Served by | Reasoning |")
    print("|---|---|---|---|")
    for model, args in sorted({**MODELS, **OPEN_MODELS, **NEW_MODELS}.items()):
        path = ROOT / "results" / "v2" / (model.replace("/", "_") + ".jsonl")
        if not path.exists():
            continue
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        served = sorted({str(r["provider"]) for r in rows if r.get("provider")})
        print(f"| `{model}` | {routing(args)} | {', '.join(served) or '?'} | {reasoning(args)} |")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    official(Path(args[0] if args else ROOT / "results" / "official"))
    v2()


if __name__ == "__main__":
    main()
