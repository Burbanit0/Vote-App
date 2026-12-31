"""A batch resumed in its folder never counts runs of two profile versions, or of other settings, together."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from api.domain.polity import profiles

RUN_ID = "sweep-1y-p30-seed1"
FLAGS = ["--engine", "deterministic", "--profile", "flagship"]


@pytest.fixture(scope="module")
def finished(seed_sweep: Any, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A real finished run in a sweep folder, so the recorded hash is the one a run writes."""
    out = tmp_path_factory.mktemp("sweep")
    seed_sweep._claim_output_dir(out, FLAGS)
    result = seed_sweep._run_one_seed(
        years=1, population=30, seed=1, repeat=1, seats=5, output_dir=out, max_batch_replays=2,
        resume_sweep=False, run_flags=FLAGS,
    )
    assert result.ok, result.detail
    return out


def _check(seed_sweep: Any, out: Path, *, seats: int = 5) -> None:
    seed_sweep._refuse_other_settings(
        years=1, population=30, seats=seats, output_dir=out, max_batch_replays=2, run_flags=FLAGS,
    )


def _metadata(out: Path) -> Path:
    return out / RUN_ID / "run" / RUN_ID / "run_metadata.json"


def _files(out: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in out.rglob("*") if p.is_file()}


def test_a_run_of_the_same_version_is_kept_and_not_run_again(seed_sweep: Any, finished: Path) -> None:
    _check(seed_sweep, finished)
    result = seed_sweep._run_one_seed(
        years=1, population=30, seed=1, repeat=1, seats=5, output_dir=finished, max_batch_replays=2,
        resume_sweep=True, run_flags=FLAGS,
    )
    assert result.ok and "skipped" in result.detail


def test_another_profile_version_is_refused_before_anything_runs_or_changes(
    seed_sweep: Any, finished: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ran = profiles.PROFILE_VERSIONS["flagship"]
    monkeypatch.setitem(profiles.PROFILE_VERSIONS, "flagship", ran + 1)
    before = _files(finished)
    with pytest.raises(SystemExit) as refusal:
        seed_sweep.main([
            "--engine", "deterministic", "--years", "1", "--population", "30", "--seats", "5", "--seeds", "2",
            "--output-dir", str(finished), "--resume-sweep",
        ])
    message = str(refusal.value)
    assert f"{RUN_ID}: profile flagship version {ran} " in message
    assert f"now profile flagship version {ran + 1}" in message
    assert "new --output-dir" in message
    assert "seed2:" not in message
    assert _files(finished) == before


def test_other_settings_under_the_same_version_are_refused(seed_sweep: Any, finished: Path) -> None:
    with pytest.raises(SystemExit, match="other settings"):
        _check(seed_sweep, finished, seats=7)


def test_a_run_that_died_before_its_first_checkpoint_holds_nothing_to_count(seed_sweep: Any, tmp_path: Path) -> None:
    run_dir = _metadata(tmp_path).parent
    run_dir.mkdir(parents=True)
    _metadata(tmp_path).write_text('{"config_hash": "other"}', encoding="utf-8")
    (run_dir / "digest.json").write_text('{"outcome": "crashed"}', encoding="utf-8")
    _check(seed_sweep, tmp_path)


def test_a_run_that_recorded_no_version_or_no_metadata_is_refused(seed_sweep: Any, finished: Path) -> None:
    path = _metadata(finished)
    recorded = path.read_text(encoding="utf-8")
    try:
        old = {k: v for k, v in json.loads(recorded).items() if k not in ("profile", "profile_version", "config_hash")}
        path.write_text(json.dumps(old), encoding="utf-8")
        with pytest.raises(SystemExit, match="no profile version recorded"):
            _check(seed_sweep, finished)
        path.write_text(recorded[:20], encoding="utf-8")
        with pytest.raises(SystemExit, match="no profile version recorded"):
            _check(seed_sweep, finished)
        custom = {**json.loads(recorded), "profile": "custom", "profile_version": 0, "config_hash": "hand-built"}
        path.write_text(json.dumps(custom), encoding="utf-8")
        with pytest.raises(SystemExit, match="profile custom version 0"):
            _check(seed_sweep, finished)
        path.unlink()
        with pytest.raises(SystemExit, match="no profile version recorded"):
            _check(seed_sweep, finished)
    finally:
        path.write_text(recorded, encoding="utf-8")
