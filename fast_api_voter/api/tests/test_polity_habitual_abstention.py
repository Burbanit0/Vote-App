"""ADR-045: some citizens stay home at a vote for reasons outside politics."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from api.domain.polity.citizen import generate_population
from api.domain.polity.config import PolityConfigError, load_config
from api.domain.polity.run_polity_simulation import run_simulation, stays_home
from api.tests.polity_golden import golden_config


def _with(config: Any, share: float) -> Any:
    return dataclasses.replace(config, vote=dataclasses.replace(config.vote, habitual_abstention=share))


def test_the_setting_ships_off_and_is_a_share(tmp_path: Path) -> None:
    config = load_config()
    assert config.vote.habitual_abstention == 0.0
    raw = json.loads(json.dumps(config.raw))
    raw["vote"]["habitual_abstention"] = 1.5
    (tmp_path / "c.yaml").write_text(yaml.safe_dump(raw))
    with pytest.raises(PolityConfigError, match="habitual_abstention"):
        load_config(tmp_path / "c.yaml")


def test_the_share_kept_home_is_the_setting_the_same_at_every_vote_of_a_tick_and_new_each_tick() -> None:
    off = load_config()
    config = _with(off, 0.2)
    citizens = generate_population(config.citizens, 500, seed=1)
    home = {tick: {c.citizen_id for c in citizens if stays_home(c, config, tick)} for tick in range(20)}
    share = sum(map(len, home.values())) / (500 * 20)
    assert share == pytest.approx(0.2, abs=0.01)
    assert home[3] == {c.citizen_id for c in citizens if stays_home(c, config, 3)}  # every vote of the tick, every replay
    assert home[3] != home[4]
    assert not any(stays_home(c, off, t) for c in citizens for t in range(5))  # 0: nobody


def _abstained(tmp_path: Path, share: float) -> list[int]:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(config, run=dataclasses.replace(config.run, duration_years=2))
    journal = run_simulation(_with(config, share), run_id="habit")
    events = [json.loads(line) for line in journal.read_text().splitlines()]
    return [e["payload"].get("abstained", 0) for e in events if e["event_type"] in ("elected", "legislative_result")]


def test_a_run_keeps_more_citizens_home_with_the_setting_on(tmp_path: Path) -> None:
    off, on = _abstained(tmp_path / "off", 0.0), _abstained(tmp_path / "on", 0.3)
    assert len(off) == len(on) and on
    assert sum(on) > sum(off)
