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

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import polity_compare_read  # noqa: E402
import run_polity_flagship  # noqa: E402
from polity_initiatives import read_initiatives  # noqa: E402

from api.domain.polity import random_leaders  # noqa: E402
from api.domain.polity.agents import ISSUES  # noqa: E402
from api.domain.polity.config import ARTICLES, PolityConfig, validate_config  # noqa: E402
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


def _config(engine: str, *, profile: str = "scenario", compare: bool = True, random_leaders: bool = False) -> PolityConfig:
    config = flagship_config(
        engine=engine, years=30, population=100, seats=15, seed=42, output_dir=Path("x"), max_batch_replays=2,
        provider=None, workers=1, profile=profile, compare=compare, random_leaders=random_leaders,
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


# the third arm (first-comparison.md): leaders who choose at random


def test_the_random_leaders_have_every_setting_of_the_model_side() -> None:
    model, drawn = dict(_flat(_config("llm"))), dict(_flat(_config("llm", random_leaders=True)))
    assert {name for name in model if model[name] != drawn[name]} == {"run.run_label"}
    assert drawn["run.run_label"] == "compare-random-30y-p100"


@pytest.mark.parametrize("flags", [["--engine", "llm"], ["--compare"], ["--compare", "--engine", "llm", "--replay-calls-from", "x"]])
def test_random_leaders_are_refused_outside_a_comparison_s_model_side(flags: list[str]) -> None:
    with pytest.raises(SystemExit):
        run_polity_flagship.main(["--profile", "scenario", "--random-leaders", *flags])


def test_a_random_leader_is_never_asked_for_what_the_kernel_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(random_leaders, "PARTY_MOVE", 1.0)
    roll = "- party 0 (40% of citizens): x\n- party 1 (60% of citizens): y"
    stand = "{} of the 100 citizens stand nearer to your positions than to their own party's platform, you included; founding a party needs 10."

    def moves(own: str, backing: int) -> set[tuple[str, int]]:
        drawn = (random_leaders._party_move(np.random.default_rng(i), f"a member of {own}.", f"{roll}\n{stand.format(backing)}")
                 for i in range(200))
        return {(m["party_move"], m["party_id"]) for m in drawn}

    assert moves("party 0", 9) == {("join", 1), ("leave", -1)}
    assert moves("no party", 10) == {("join", 0), ("join", 1), ("found", -1)}
    shown = "".join(f"- {path}: {json.dumps(1 if 'term_limit' in path else 0.05)} (amending it\n" for path in ARTICLES)
    drawn = [random_leaders._amendment(np.random.default_rng(i), shown, regime=True) for i in range(500)]
    assert {a["article"] for a in drawn} == set(ARTICLES)
    assert all(ARTICLES[a["article"]].allows(a["value"]) for a in drawn)
    assert not [a for a in drawn if a["value"] in (None, 0.05) or (a["article"].endswith("term_limit") and a["value"] == 1)]
    with pytest.raises(ValueError, match="--stakeholders"):
        flagship_config(
            engine="llm", years=30, population=100, seats=15, seed=42, output_dir=Path("x"), max_batch_replays=2,
            provider=None, workers=1, profile="scenario", compare=True, random_leaders=True, stakeholders=5,
        )


def test_a_random_leader_acts_at_the_recorded_shares_and_a_retry_draws_again() -> None:
    client = random_leaders.RandomLeaders(1)

    def ask(title: str, fields: dict[str, Any], user: str, **extra: Any) -> dict[str, Any]:
        schema = {"title": title, "properties": fields}
        return json.loads(client.complete_json(system_prompt="s", user_prompt=user, json_schema=schema, max_tokens=1, **extra))

    for title, field, share in (("LeaderCoalitionTurn", "join", random_leaders.JOIN), ("AmendmentBallot", "vote", random_leaders.CHAMBER_YES)):
        said = [ask(title, {field: {"type": "string", "enum": ["yes", "no"]}}, f"Tick {t}.")[field] for t in range(4000)]
        assert said.count("yes") / len(said) == pytest.approx(share, abs=0.03)
    assert (random_leaders.JOIN, random_leaders.CHAMBER_YES) == (168 / 374, 176 / 555)
    table = "issue | policy now | you state\n" + "\n".join(f"{d} x | 0.50 | 0.50" for d in range(len(ISSUES)))
    turns = [ask("LeaderTurn", {"positions": {}}, f"Tick {t}. The agenda is yours.\n{table}") for t in range(2000)]
    for key, recorded in (("positions", random_leaders.PRESIDENT_MOVES), ("bill", random_leaders.BILL_ISSUES)):
        moved = Counter(len(turn[key]) for turn in turns)
        assert [moved[n] / len(turns) for n in range(len(recorded))] == pytest.approx([n / sum(recorded) for n in recorded], abs=0.04)
    join = {"join": {"type": "string", "enum": ["yes", "no"]}}
    assert {ask("LeaderCoalitionTurn", join, "Tick 1.", seed=s, temperature=0.5)["join"] for s in range(40)} == {"yes", "no"}


def test_a_random_leader_stays_when_no_party_move_is_open_and_refuses_a_turn_it_has_no_draw_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(random_leaders, "PARTY_MOVE", 1.0)
    assert random_leaders._party_move(np.random.default_rng(0), "a member of no party.", "")["party_move"] == "none"
    with pytest.raises(ValueError, match="no random answer to a StakeholderTurn"):
        random_leaders.RandomLeaders(1).complete_json(
            system_prompt="s", user_prompt="u", json_schema={"title": "StakeholderTurn", "properties": {}}, max_tokens=1,
        )


def _arm(tmp_path: Path, name: str, seed: int, *flags: str) -> Path:
    run_polity_flagship.main([
        "--profile", "scenario", "--compare", "--years", "8", "--population", "100", "--seats", "15", "--seed", str(seed),
        "--output-dir", str(tmp_path / name), "--run-id", f"s{seed}", *flags,
    ])
    return tmp_path / name / f"s{seed}" / "run" / f"s{seed}"


def test_the_third_arm_runs_without_a_model_and_the_reading_script_reads_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    drawn = [_arm(tmp_path, "random", seed, "--engine", "llm", "--random-leaders") for seed in (1, 2, 3)]
    for seed in (1, 2, 3):
        _arm(tmp_path, "rule", seed)
    again = _arm(tmp_path, "again", 1, "--engine", "llm", "--random-leaders")
    assert (again / "events.jsonl").read_bytes() == (drawn[0] / "events.jsonl").read_bytes()
    assert not (drawn[0] / "llm_prompts.jsonl").exists()
    metadata = json.loads((drawn[0] / "run_metadata.json").read_text(encoding="utf-8"))
    assert metadata["llm_client_injected"] == "RandomLeaders"
    report = read_initiatives(drawn[0])
    assert (report["side"], report["failed_turns"], report["impossible"]) == ("random", 0, {})
    acts = report["initiatives"]
    assert acts["campaigns"] and acts["bills_proposed"] and {row["outcome"] for row in acts["coalition_answers"]} == {"accepted", "refused"}

    # the script on three small societies a side, its seeds and sizes brought down to them
    for name, value in (("FIRST_SEED", 1), ("RULE_RUNS", 3), ("LAST_TICK", 32)):
        monkeypatch.setattr(polity_compare_read, name, value)
    # with replacement: the groups of 5 and 10 are larger than the three runs
    monkeypatch.setattr(polity_compare_read, "groups_of", lambda size: np.random.default_rng(0).integers(3, size=(50, size)))
    monkeypatch.setattr(polity_compare_read, "comparable", lambda run, side: run["ai"] == (side != "rule"))
    rule, random = str(tmp_path / "rule"), str(tmp_path / "random")
    monkeypatch.setattr(sys, "argv", ["read", rule, "--random", random])
    capsys.readouterr()
    polity_compare_read.main()
    before = capsys.readouterr().out
    assert "random runs: 3." in before and "random leaders against the rule" in before and "0 failed turns" in before
    # the random runs standing in for the model's: against themselves no reading may come out higher or lower
    monkeypatch.setattr(sys, "argv", ["read", rule, random, "--ai-runs", "3", "--random", random])
    polity_compare_read.main()
    against_chance = capsys.readouterr().out.split("the model against leaders who choose at random")[1]
    assert "3 model runs against 3 random runs" in against_chance
    assert not re.search(r"\| (higher|lower)", against_chance)


@pytest.mark.parametrize(("label", "ai", "sides"), [
    ("compare-30y-p100", False, ["rule"]), ("compare-30y-p100", True, ["model"]), ("compare-random-30y-p100", True, ["random"]),
])
def test_a_run_can_stand_for_one_arm_only(label: str, ai: bool, sides: list[str]) -> None:
    run = {"done": True, "clean": True, "label": label, "seats": 15, "forum": ai, "ai": ai}
    assert [side for side in ("rule", "model", "random") if polity_compare_read.comparable(run, side)] == sides
