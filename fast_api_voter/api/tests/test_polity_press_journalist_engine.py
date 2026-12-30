"""ADR-046 step 5c: the model journalist in the engine. It picks the story the vote, the approval and the briefings read."""
from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path
from typing import Any

import pytest

from api.domain.polity import run_polity_simulation as engine
from api.domain.polity.checkpoint import _citizen_from_dict, _citizen_to_dict
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import PolityConfig, PolityConfigError, load_config, validate_config
from api.domain.polity.journal import JournalEvent
from api.domain.polity.press_ledger import KIND_PLEDGE_GAP, Story, check_story
from api.domain.polity.simple_rules import declare_candidacy
from api.tests.test_polity_agents import _AgentFakeClient, _agent_run_config, _turn

_STORY = re.compile(r"^(\d+)\. tick (\d+): pledge gap ([\d.]+)$", re.MULTILINE)


def _journalist_config(tmp_path: Path, *, journalist: bool = True, press_weight: float = 10.0, crowd: bool = True) -> PolityConfig:
    config = _agent_run_config(tmp_path)
    return dataclasses.replace(
        config, llm=dataclasses.replace(config.llm, crowd=crowd), vote=dataclasses.replace(config.vote, press_reach=0.5, press_weight=press_weight, press_journalist=journalist),
        legitimacy=dataclasses.replace(config.legitimacy, approval_weight=0.5),  # the profiles' value: the approval feeds legitimacy
    )


class _Journalist(_AgentFakeClient):
    """A journalist that runs the story `pick` names from the numbered list; `says` writes its headline."""

    ghost = False  # name a story that is not on the list at the first attempt

    def __init__(self, pick: str = "largest") -> None:
        super().__init__()
        self.pick, self.offers = pick, []
        self.calls = 0

    def complete_json(self, **kwargs: Any) -> str:
        title = kwargs["json_schema"].get("title")
        if title == "LeaderTurn":  # a president who swings on issue 9 every tick, so the pledge gap differs from one tick to the next
            tick = int(re.match(r"Tick (\d+)", kwargs["user_prompt"]).group(1))  # type: ignore[union-attr]
            return json.dumps(_turn(positions=[{"dimension": 9, "target": float(tick % 2)}]))
        if title != "JournalistTurn":
            return str(super().complete_json(**kwargs))
        self.calls += 1
        stories = [(int(n), int(tick), float(gap)) for n, tick, gap in _STORY.findall(kwargs["user_prompt"])]
        self.offers.append(stories)
        n, _, gap = {"largest": lambda: max(stories, key=lambda s: s[2]), "newest": lambda: stories[-1], "oldest": lambda: stories[0]}[self.pick]()
        if self.ghost and "temperature" not in kwargs:
            n = 10**6
        return json.dumps({"story_id": n, "headline": self.says(gap, kwargs), "framing": "drift"})

    def says(self, gap: float, kwargs: dict[str, Any]) -> str:
        return f"The president is {gap:.3f} away from the pledge"


def _run(config: PolityConfig, client: _AgentFakeClient, run_id: str) -> list[dict[str, Any]]:
    journal = engine.run_simulation(config, run_id=run_id, llm_client=client)
    return [json.loads(line) for line in journal.read_text().splitlines()]


def _of(events: list[dict[str, Any]], event_type: str) -> list[dict[str, Any]]:
    return [e for e in events if e["event_type"] == event_type]


def test_the_journalist_ships_off_and_needs_readers_and_a_model(tmp_path: Path) -> None:
    assert load_config().vote.press_journalist is False
    on = _journalist_config(tmp_path)
    validate_config(on)
    with pytest.raises(PolityConfigError, match="press_journalist.*press_reach"):
        validate_config(dataclasses.replace(on, vote=dataclasses.replace(on.vote, press_reach=0.0)))
    with pytest.raises(PolityConfigError, match="press_journalist.*llm.enabled"):
        validate_config(dataclasses.replace(on, llm=dataclasses.replace(on.llm, enabled=False)))
    validate_config(dataclasses.replace(on, legitimacy=dataclasses.replace(on.legitimacy, approval_weight=0.0)))  # the ballot still reads it


def test_a_run_journals_the_stories_the_journalist_ran_and_each_one_is_in_the_journal(tmp_path: Path) -> None:
    client = _Journalist()
    events = _run(_journalist_config(tmp_path), client, "run")
    chosen, told = _of(events, "press_chosen"), _of(events, "press_story")
    assert chosen and client.calls == len(chosen)
    assert len(chosen) < len(told)  # a term's first story has nothing to choose from: no call
    journal = {e["event_id"]: JournalEvent(**e) for e in events}
    for e in chosen:
        p = e["payload"]
        check_story(Story(KIND_PLEDGE_GAP, p["story_tick"], (p["story_event_id"],), p["figure"]), journal)
        assert p["office"] == "president" and p["framing"] == "drift" and p["headline"].startswith("The president is")
        assert p["llm_fallback"] == 0 and e["codebook_version"]
        assert p["story_tick"] <= e["tick"]
    # it ran the largest gap of what it was offered (the fake's rule), never more than WINDOW stories back
    assert all(1 < len(offer) <= 8 for offer in client.offers)
    assert [e["payload"]["figure"] for e in chosen] == pytest.approx([max(g for _, _, g in offer) for offer in client.offers], abs=1e-3)  # the prompt shows three decimals


def test_the_journalist_runs_under_the_scenario_profiles_rule_crowd_too(tmp_path: Path) -> None:
    """llm.crowd false hands the accountability phase no crowd model; the journalist is an agent and takes the agents'."""
    client = _Journalist()
    events = _run(_journalist_config(tmp_path, crowd=False), client, "rule-crowd")
    assert _of(events, "press_chosen") and client.calls == len(_of(events, "press_chosen"))


def test_a_term_offers_its_own_stories_only(tmp_path: Path) -> None:
    client = _Journalist()
    events = _run(_journalist_config(tmp_path), client, "terms")
    elected = sorted(e["tick"] for e in _of(events, "elected"))
    for e in _of(events, "press_chosen"):
        seated = max(t for t in elected if t <= e["tick"])
        assert e["payload"]["story_tick"] >= seated  # never a story of the previous holding
    stories = sorted(e["tick"] for e in _of(events, "press_story"))
    assert [min(t for t in stories if t >= seated) for seated in elected] == elected  # a term's first story is the election tick's: the prompt's start tick is true


def test_the_ledger_keeps_the_terms_first_entry_and_the_last_window_only() -> None:
    from api.domain.polity.press_journalist import WINDOW, run_journalist

    config, president = load_config(), Citizen(citizen_id=1, issue_positions=(0.5,), issue_priorities=(1.0,), blank_threshold=0.5, ambition_score=0.5)
    for tick in range(40):
        run_journalist(president, config, tick, _Journalist(), gap=0.1 * (tick % 3), event_id=100 + tick)
    assert president.press_ledger is not None and len(president.press_ledger) == WINDOW + 1
    assert president.press_ledger[0][0] == 0 and [e[0] for e in president.press_ledger[1:]] == list(range(32, 40))


def test_off_changes_nothing_and_a_journalist_who_runs_the_newest_story_is_the_rule_only_press(tmp_path: Path) -> None:
    off = _run(_journalist_config(tmp_path / "off", journalist=False), _Journalist(), "off")
    newest = _run(_journalist_config(tmp_path / "newest", journalist=True), _Journalist("newest"), "newest")
    assert not _of(off, "press_chosen")

    def series(events: list[dict[str, Any]]) -> list[Any]:
        return [(e["tick"], e["payload"]) for e in events if e["event_type"] in ("legitimacy_updated", "elected", "press_story")]

    assert series(newest) == series(off)  # the approval is charged with the tick's own gap: the same press


def test_the_choice_moves_the_legitimacy_the_approval_feeds(tmp_path: Path) -> None:
    newest = _run(_journalist_config(tmp_path / "newest"), _Journalist("newest"), "newest")
    oldest = _run(_journalist_config(tmp_path / "oldest"), _Journalist("oldest"), "oldest")

    def legitimacy(events: list[dict[str, Any]]) -> list[Any]:
        return [(e["tick"], e["payload"]["legitimacy"]) for e in _of(events, "legitimacy_updated")]

    assert legitimacy(newest) != legitimacy(oldest)


def test_a_headline_with_an_invented_number_is_asked_again_and_a_call_that_never_answers_runs_the_ticks_own_story(tmp_path: Path) -> None:
    class Inventor(_Journalist):
        def says(self, gap: float, kwargs: dict[str, Any]) -> str:
            return "The gap is 99.9" if "temperature" not in kwargs else super().says(gap, kwargs)

    events = _run(_journalist_config(tmp_path / "retry"), Inventor(), "retry")
    chosen = _of(events, "press_chosen")
    assert chosen and all(e["payload"]["llm_fallback"] == 0 for e in chosen)  # the second attempt was clean
    assert all(e["payload"]["retry_sampling_varied"] == 1 for e in chosen)

    class Liar(_Journalist):
        def says(self, gap: float, kwargs: dict[str, Any]) -> str:
            return "The gap is 99.9"

    events = _run(_journalist_config(tmp_path / "liar"), Liar(), "liar")
    told = {e["tick"]: e["payload"]["gap"] for e in _of(events, "press_story")}
    chosen = _of(events, "press_chosen")
    assert chosen
    for e in chosen:
        p = e["payload"]
        assert p["llm_fallback"] == 1 and p["headline"] == "" and p["framing"] == ""
        assert p["story_tick"] == e["tick"] and p["figure"] == told[e["tick"]]  # this tick's own story


def test_a_story_that_is_not_on_the_list_is_asked_again(tmp_path: Path) -> None:
    class Ghost(_Journalist):
        ghost = True

    chosen = _of(_run(_journalist_config(tmp_path / "ghost"), Ghost(), "ghost"), "press_chosen")
    assert chosen and all(e["payload"]["llm_fallback"] == 0 and e["payload"]["retry_sampling_varied"] == 1 for e in chosen)


def test_the_ledger_survives_a_checkpoint_and_is_absent_from_one_while_unused() -> None:
    citizen = Citizen(citizen_id=1, issue_positions=(0.5,), issue_priorities=(1.0,), blank_threshold=0.5, ambition_score=0.5)
    assert "press_ledger" not in _citizen_to_dict(citizen)  # a run that never uses it checkpoints as before
    assert "press_figure" not in _citizen_to_dict(citizen)
    citizen.press_ledger, citizen.press_figure = ((3, 11, 0.125), (4, 15, 0.25)), 0.125
    restored = _citizen_from_dict(json.loads(json.dumps(_citizen_to_dict(citizen))))
    assert restored.press_ledger == ((3, 11, 0.125), (4, 15, 0.25)) and restored.press_figure == 0.125


def _president_and_voters() -> tuple[PolityConfig, Citizen, list[Citizen]]:
    base = load_config()
    config = dataclasses.replace(
        base, vote=dataclasses.replace(base.vote, press_reach=1.0, press_weight=10.0), legitimacy=dataclasses.replace(base.legitimacy, enabled=True),
    )
    president = Citizen(citizen_id=1, issue_positions=(0.5,), issue_priorities=(1.0,), blank_threshold=0.5, ambition_score=0.5,
                        pledged_platform=(0.2,), revealed_position=(0.5,))
    voters = [Citizen(citizen_id=10 + i, issue_positions=(0.5,), issue_priorities=(1.0,), blank_threshold=0.5, ambition_score=0.5) for i in range(4)]
    return config, president, [president, *voters]


def test_the_approval_and_the_ballot_read_the_story_that_ran_and_the_live_gap_without_one() -> None:
    config, president, citizens = _president_and_voters()
    live = engine._approval(citizens, president, config, None)
    judged = engine._judged_incumbent(citizens, 1, config)
    assert judged is not None and judged.press_gap == engine._live_gap(president, config) > 0
    president.press_figure = 0.0  # the story it ran was a small one
    assert engine._approval(citizens, president, config, None) > live
    president.press_figure = 0.4
    judged = engine._judged_incumbent(citizens, 1, config)
    assert judged is not None and judged.press_gap == 0.4


def test_a_president_who_stands_again_still_faces_the_story_that_ran() -> None:
    """declare_candidacy(keep_record=True) repledges the position held, so the live gap drops to 0; the published story does not."""
    config, president, citizens = _president_and_voters()
    president.mandates_served, president.press_figure = 1, 0.3
    declare_candidacy(president, keep_record=True)
    judged = engine._judged_incumbent(citizens, 1, config)
    assert engine._live_gap(president, config) == 0.0
    assert judged is not None and judged.press_gap == 0.3


def test_the_story_that_ran_stands_until_the_next_one_and_a_new_holding_starts_without_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every reader of a run (ballot, approval, refusal, briefings) gets the last figure journaled for that holding."""
    read: list[tuple[int, float]] = []
    real = engine._press_gap

    def spy(holder: Citizen, config: PolityConfig) -> float:
        gap = real(holder, config)
        if holder.press_figure is not None:
            read.append((holder.citizen_id, gap))
        else:
            assert holder.press_ledger is None  # no story yet in this holding
        return gap

    monkeypatch.setattr(engine, "_press_gap", spy)
    events = _run(_journalist_config(tmp_path), _Journalist("oldest"), "stands")
    ran = {(e["citizen_id"], e["payload"]["figure"]) for e in _of(events, "press_chosen")}
    first = {(e["citizen_id"], e["payload"]["gap"]) for e in _of(events, "press_story")}
    assert read and set(read) <= ran | first and set(read) & ran
