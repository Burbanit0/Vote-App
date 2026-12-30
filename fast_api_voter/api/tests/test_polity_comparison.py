"""--compare (ADR-057): the two sides of a rule-against-model comparison of the scenario profile."""
from __future__ import annotations

import dataclasses
import json
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import run_polity_flagship  # noqa: E402

from api.domain.polity.config import PolityConfig, validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402

WANTED = {
    "vote.press_editor": "a model picks the story on one side, the watchdog script on the other",
    "llm.enabled": "the engine switch",
    "llm.max_batch_replays": "the engine switch: a rule run has no batch to replay",
    "agents.president": "the model plays the leaders",
    "agents.nominees": "the model plays the leaders",
    "agents.coalition": "the model plays the leaders",
    "agents.amendments": "the model side is free to change the rules",
    "agents.amendment_stakes": "shown to a president who may change the rules",
    "regime.enabled": "the model side is free to refuse to leave",
    "agents.party_moves": "the model side is free to change the parties",
    "parties.birth_enabled": "the model side is free to change the parties",
    "parties.death_enabled": "the model side is free to change the parties",
    "agents.forum": "a model turn (the launcher's --without forum turns it off)",
    "agents.stance_step": "goes with the forum",
    "campaign.salience_step": "only a model nominee campaigns",
    "campaign.max_reached": "only a model nominee campaigns",
    "campaign.outsiders": "only a model nominee campaigns (ADR-056)",
}
"""Every setting that may differ between the two sides, and why. A setting that starts to differ fails the test below
until it is made equal in `profiles.comparison_config` or listed here."""


def _config(engine: str, *, profile: str = "scenario", compare: bool = True) -> PolityConfig:
    config = flagship_config(
        engine=engine, years=30, population=100, seats=15, seed=42, output_dir=Path("x"), max_batch_replays=2,
        provider=None, workers=1, profile=profile, compare=compare,
    )
    validate_config(config)
    return config


def _flat(value: Any, prefix: str = "") -> Iterator[tuple[str, Any]]:
    if dataclasses.is_dataclass(value):
        for field in dataclasses.fields(value):
            yield from _flat(getattr(value, field.name), f"{prefix}{field.name}.")
    else:
        yield prefix[:-1], value


def test_only_the_wanted_settings_differ_between_the_two_sides() -> None:
    rule, model = dict(_flat(_config("deterministic"))), dict(_flat(_config("llm")))
    assert {name for name in rule if rule[name] != model[name]} == set(WANTED)


@pytest.mark.parametrize(("engine", "editor"), [("deterministic", "watchdog"), ("llm", "journalist")])
def test_both_sides_take_the_same_voting_coalition_and_press_settings(engine: str, editor: str) -> None:
    config = _config(engine)
    vote = config.vote
    assert (vote.turnout_cost, vote.habitual_abstention, vote.blank_return_gave_up, vote.blank_return_left) == (0.02, 0, 0.25, 0.25)
    assert (config.legislation.coalition_discipline, config.legislation.block_override_ratio) == (False, 0)
    assert (vote.press_reach, vote.press_judgement, vote.press_scandal, vote.press_opinion) == (0.5, 4.0, 0.05, 0.1)
    assert vote.press_editor == editor
    assert config.run.run_label == "compare-30y-p100"
    assert (config.run.profile, config.run.profile_version) == ("scenario", _config(engine, compare=False).run.profile_version)


@pytest.mark.parametrize("profile", ["flagship", "exploration"])
def test_compare_is_the_scenario_profile_only(profile: str) -> None:
    with pytest.raises(ValueError, match="--profile scenario"):
        _config("deterministic", profile=profile)


def test_the_launcher_runs_the_rule_side_and_records_that_it_did(tmp_path: Path) -> None:
    run_polity_flagship.main([
        "--profile", "scenario", "--compare", "--years", "8", "--population", "100", "--seats", "15", "--seed", "1",
        "--output-dir", str(tmp_path), "--run-id", "rule",
    ])
    run_dir = tmp_path / "rule" / "run" / "rule"
    metadata = json.loads((run_dir / "run_metadata.json").read_text(encoding="utf-8"))
    assert metadata["config_overrides"]["run.run_label"] == "compare-8y-p100"
    events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines()]
    stories = Counter(e["payload"]["kind"] for e in events if e["event_type"] == "press_news")
    # the script does in a rule run what it is here for: it runs bills and other news, a president who never drifts aside
    assert stories["bill"] and set(stories) - {"bill"}
