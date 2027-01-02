"""scripts/check_observations.py repeats: a made-up answer that repeats one character is found."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_observations.py"
spec = importlib.util.spec_from_file_location("check_observations_repeats", SCRIPT)
assert spec is not None and spec.loader is not None
check = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = check  # dataclasses looks its module up there
spec.loader.exec_module(check)


def _log(run: Path, **call: str) -> Path:
    run.mkdir(parents=True)
    (run / "llm_calls.jsonl").write_text(json.dumps({"call_id": "made-up", **call}) + "\n", encoding="utf-8")
    return run


def test_a_made_up_answer_of_slashes_is_found(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _log(tmp_path / "seed1", content='{"vote": 1}', reasoning="Let me think " + "/" * 12)

    assert check.main(["repeats", str(tmp_path)]) == 1

    out = capsys.readouterr().out
    assert "call made-up" in out and "reasoning: '/' x 12" in out
    assert "1 logs, 1 calls, 1 with an answer or reasoning, 1 repeats" in out


def test_a_made_up_run_of_blank_lines_is_found(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _log(tmp_path / "seed1", content='{"vote": 1}', reasoning="Okay." + "\n" * 200)

    assert check.main(["repeats", str(tmp_path)]) == 1
    assert "reasoning: '\\n' x 200" in capsys.readouterr().out


def test_an_ordinary_answer_passes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _log(tmp_path / "seed1", content="{\n" + " " * 40 + '"vote": 1}', reasoning="/" * 11)

    assert check.main(["repeats", str(tmp_path)]) == 0
    assert "0 repeats of one character" in capsys.readouterr().out


def test_a_log_with_no_raw_answer_is_not_a_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run = _log(tmp_path / "seed1", kind="budget_probe")

    assert check.main(["repeats", str(run / "llm_calls.jsonl")]) == 2
    assert "no raw answer, not checked" in capsys.readouterr().out


@pytest.mark.parametrize("left_unread", ["silent log", "run with no call log", "mistyped root"])
def test_one_seed_left_unread_is_not_a_pass(tmp_path: Path, left_unread: str) -> None:
    roots = [_log(tmp_path / "seeds" / "seed1", content='{"vote": 1}').parent]
    if left_unread == "silent log":
        _log(tmp_path / "seeds" / "seed2", kind="budget_probe")
    elif left_unread == "run with no call log":
        (tmp_path / "seeds" / "seed2").mkdir()
        (tmp_path / "seeds" / "seed2" / "events.jsonl").write_text("", encoding="utf-8")
    else:
        roots.append(tmp_path / "sedes")

    assert check.main(["repeats", *map(str, roots)]) == 2
