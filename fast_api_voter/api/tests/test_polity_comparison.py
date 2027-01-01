"""--compare (ADR-057): the two sides of a rule-against-model comparison of the scenario profile."""
from __future__ import annotations

import dataclasses
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import run_polity_flagship  # noqa: E402
from polity_initiatives import read_initiatives  # noqa: E402

from api.domain.polity.config import PolityConfig, validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402
from api.domain.polity.run_polity_simulation import run_simulation  # noqa: E402

WANTED = {
    "vote.press_editor": "the owner's choice: the model side keeps its journalist, the rule side has the watchdog script",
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
    "agents.forum": "a model turn, kept on in a comparison (the owner's choice)",
    "agents.stance_step": "goes with the forum",
    "campaign.salience_step": "only a model nominee campaigns",
    "campaign.max_reached": "only a model nominee campaigns",
    "campaign.outsiders": "only a model nominee campaigns (ADR-056)",
    # not agreed by the owner: an open question (ADR-057, "The budget")
    **dict.fromkeys(("budget.enabled", "budget.interest_covered", "budget.cut_reaction", "budget.cohabitation_block"),
                    "the config refuses a budget with a model; the owner has not decided what a comparison does"),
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
    assert config.citizens.orient_issues  # ADR-055: the same society is drawn on both sides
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


def _answer(node: dict[str, Any], defs: dict[str, Any]) -> Any:
    """The emptiest answer a schema accepts: null where it may, the first choice, an empty list, "-"."""
    if "$ref" in node:
        return _answer(defs[node["$ref"].split("/")[-1]], defs)
    if "enum" in node or "const" in node:
        return node["enum"][0] if "enum" in node else node["const"]
    if "anyOf" in node:
        options = [o for o in node["anyOf"] if o.get("type") != "null"]
        return None if len(options) < len(node["anyOf"]) else _answer(options[0], defs)
    if node["type"] == "object":
        return {name: _answer(field, defs) for name, field in node["properties"].items()}
    return {"array": [], "string": "-", "integer": node.get("minimum", 0), "number": node.get("minimum", 0)}[node["type"]]


class _SilentModel:
    """Every agent answers with nothing to do, but a nominee campaigns and the president proposes a bill; the journalist
    takes the first story offered."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def count_prompt_tokens(self, **kwargs: Any) -> int:
        return 100

    def complete_json(self, **kwargs: Any) -> str:
        schema, prompt = kwargs["json_schema"], kwargs["user_prompt"]
        self.prompts.append(prompt)
        answer = _answer(schema, schema.get("$defs", {}))
        if "campaign" in answer:
            answer["campaign"] = {"issue": 0, "audience": "base"}
        if "bill" in answer:
            answer["bill"] = [{"dimension": 0, "target": 1}]
        if "story_id" in answer:
            answer["story_id"] = int(re.findall(r"^(\d+)", prompt, re.MULTILINE)[0])
        return json.dumps(answer)


def test_the_model_side_runs_and_its_agents_read_the_blank_return(tmp_path: Path) -> None:
    config = flagship_config(
        engine="llm", years=8, population=100, seats=15, seed=1, output_dir=tmp_path, max_batch_replays=2,
        provider=None, workers=1, profile="scenario", compare=True,
    )
    model = _SilentModel()
    journal = run_simulation(config, run_id="ai", llm_client=model)
    events = [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]
    assert not [e for e in events if e["payload"].get("llm_fallback")]
    assert [e for e in events if e["event_type"] == "press_news"]
    # ADR-057: the returners are counted, and the leaders' record of public events shows the count
    assert [e for e in events if e["event_type"] == "elected" and e["payload"].get("returned_blank")]
    assert [prompt for prompt in model.prompts if '"returned_blank"' in prompt]
    # the reader on a journal the engine wrote, so a renamed event field fails here
    report = read_initiatives(journal.parent)
    assert (report["side"], report["comparison_setup"], report["failed_turns"]) == ("model", True, 0)
    assert report["initiatives"]["campaigns"] and report["impossible"] == {}
    assert report["initiatives"]["bills_proposed"] and report["initiatives"]["coalition_answers"]
