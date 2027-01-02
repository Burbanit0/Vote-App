"""ADR-046: the model journalist that picks among the year's real news (`vote.press_editor: journalist`)."""
from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path
from typing import Any

import pytest

from api.domain.polity import run_polity_simulation as sim
from api.domain.polity.config import PolityConfig, PolityConfigError, validate_config
from api.domain.polity.events import OMIT
from api.domain.polity.news_journalist import menu, news_system_prompt, news_user_prompt, run_news_journalist
from api.domain.polity.newsroom import CONFIDENCE, PETITION, RUPTURE
from api.domain.polity.press_story import BILL, PLEDGE, SCANDAL, NewsStory
from api.tests.test_polity_agents import _agent_run_config, _AgentFakeClient
from api.tests.test_polity_press_readers import BILL_EVENT, _citizen, _journal

POLICY = (0.5,) * 20
HOLDER = _citizen(900, POLICY, pledged_platform=POLICY, revealed_position=(0.9, *POLICY[1:]))


def _config(out: Path, **vote: Any) -> PolityConfig:
    config = _agent_run_config(out)
    config = dataclasses.replace(
        config, vote=dataclasses.replace(config.vote, press_reach=0.5, press_editor="journalist", press_judgement=4.0, press_scandal=0.05, **vote),
    )
    validate_config(config)
    return config


class _Editor(_AgentFakeClient):
    """Runs the first story on the list; `ghost` names one that is not there: once ("once") or always ("always")."""

    def __init__(self, ghost: str = "") -> None:
        super().__init__()
        self.ghost, self.prompts = ghost, []

    def complete_json(self, **kwargs: Any) -> str:
        if kwargs["json_schema"].get("title") != "NewsTurn":
            return str(super().complete_json(**kwargs))
        self.prompts.append(kwargs["user_prompt"])
        ghost = self.ghost == "always" or (self.ghost == "once" and "temperature" not in kwargs)
        return json.dumps({"story_id": 999 if ghost else 1, "headline": "What happened " + "x" * 200})


def _news(config: PolityConfig, client: Any, run_id: str = "r") -> list[dict[str, Any]]:
    path = sim.run_simulation(config, run_id=run_id, llm_client=client)
    return [e for e in map(json.loads, path.read_text().splitlines()) if e["event_type"] == "press_news"]


def test_the_menu_holds_the_years_news_and_what_became_of_it() -> None:
    moved = ("agent_turn", {"role": "president", "shifts": [{"dimension": 0, "delta": 0.4}]})
    newsroom = _journal(
        moved, BILL_EVENT, ("bill_voted", {"bill_id": 4, "passed": 0, "yes_seats": 48, "no_seats": 52}),
        ("bill_proposed", {**BILL_EVENT[1], "bill_id": 5, "agenda_setter": "government", "proposer": 2}), ("bill_blocked", {"bill_id": 5}),
        ("bill_proposed", {**BILL_EVENT[1], "bill_id": 6}), ("bill_reviewed", {"bill_id": 6, "veto": 1, "yes": 4, "no": 11}),
        ("bill_proposed", {**BILL_EVENT[1], "bill_id": 7}), ("bill_enacted", {"bill_id": 7}), ("bill_proposed", {**BILL_EVENT[1], "bill_id": 8}),
        ("scandal_occurred", {"target": 900}), ("petition_launched", {}),
        ("petition_expired", {"signed_ratio": 0.12, "signature_threshold": 0.4}), ("confidence_vote_result", {"retained": True, "keep_ratio": 0.52}), ("coalition_ruptured", {"bill_id": 5, "leavers": [2, 3], "issues": [1]}),
    )
    news = menu(newsroom, HOLDER, POLICY, 6, year=4, seed=7)
    assert sorted(n.story.kind for n in news) == sorted([BILL] * 5 + [SCANDAL, PETITION, PETITION, CONFIDENCE, RUPTURE, PLEDGE])
    text = news_user_prompt(news, 6)
    for fact in (
        "A bill of the president: public spending from 0.50 to 0.70 (0 is a lean state, 1 is large public services); the assembly rejects it, 52 seats to 48",
        "A bill of the government", "the president blocks it", "sends it back, 11 votes to 4", "it becomes law", "it has not been voted yet",
        "A scandal touches the president", "signed by 12% of citizens; 40% were needed", "The president survives a confidence vote, with 52% for keeping them", "Party 2 and party 3 leave the government",
        "tick 5: The president now stands at 0.90 on taxation (0 is low taxes, 1 is high taxes); the pledge was 0.50",
    ):
        assert fact in text
    assert news == menu(newsroom, HOLDER, POLICY, 6, year=4, seed=7)  # the order is the seed's
    assert {n.story.kind for n in menu(newsroom, HOLDER, POLICY, 9, year=4, seed=7)} == {PETITION, CONFIDENCE}  # out an edition later, gone an edition later
    assert not menu(newsroom, HOLDER, POLICY, 10, year=4, seed=7)  # a year later it is all old, the gap from the pledge included
    nominee = ("agent_turn", {"role": "nominee", "shifts": [{"dimension": 0, "delta": 0.4}]})
    assert _journal(nominee).moved == {} and _journal(moved, ("elected", {})).moved == {}
    assert not menu(_journal(BILL_EVENT, ("elected", {})), dataclasses.replace(HOLDER, revealed_position=POLICY), POLICY, 6, year=4, seed=7)


@pytest.mark.parametrize(("before", "over"), [((), "a law"), ((("budget_proposed", {"bill_id": 5}), ("elected", {})), "the budget")])
def test_a_party_that_left_over_the_budget_is_not_told_as_leaving_over_a_law(before: tuple[Any, ...], over: str) -> None:
    newsroom = _journal(*before, ("coalition_ruptured", {"bill_id": 5, "leavers": [2], "issues": [1]}))
    assert [line for _, _, line in newsroom.happened] == [f"Party 2 leaves the government over {over}"]


def test_what_happens_after_the_edition_is_new_to_the_next_one(tmp_path: Path) -> None:
    newsroom = _journal(("scandal_occurred", {"target": 900}), ("petition_launched", {}), ("confidence_vote_result", {"retained": True, "keep_ratio": 0.52}))
    dates = {n.story.kind: (n.story.tick, n.tick) for n in menu(newsroom, HOLDER, POLICY, 6, year=4, seed=7)}
    assert dates == {SCANDAL: (5, 5), PETITION: (5, 6), CONFIDENCE: (5, 6)}  # the journal keeps the day it happened
    assert {n.story.kind for n in menu(newsroom, HOLDER, POLICY, 9, year=4, seed=7)} == {PETITION, CONFIDENCE}  # as many editions as any other news
    path = sim.run_simulation(_config(tmp_path), run_id="r", llm_client=_Editor())
    late: dict[str, set[bool]] = {}
    out: set[int] = set()
    for event in map(json.loads, path.read_text().splitlines()):
        if event["event_type"] == "press_news":
            out.add(event["tick"])
        elif event["event_type"] in ("petition_launched", "petition_expired", "confidence_vote_result", "bill_proposed", "bill_voted", "bill_enacted", "agent_turn"):
            late.setdefault(event["event_type"], set()).add(event["tick"] in out)
    assert late.pop("petition_launched") == {True} and late.pop("petition_expired", {True}) == late.pop("confidence_vote_result", {True}) == {True}
    assert late and all(after == {False} for after in late.values())  # the order of the tick's phases that the date relies on


def test_the_pledge_story_is_the_years_furthest_move_dated_when_it_was_made() -> None:
    newsroom = _journal(("elected", {}))
    newsroom.moved = {0: 5, 1: 9}
    both = dataclasses.replace(HOLDER, revealed_position=(0.9, 0.78, *POLICY[2:]))
    (first,), (later,) = (menu(newsroom, both, POLICY, tick, year=4, seed=7) for tick in (8, 10))
    assert (first.story.issues, first.story.tick, first.tick) == ((0,), 5, 5)
    assert (later.story.issues, later.story.tick, later.tick) == ((1,), 9, 9)  # the larger gap is a year old, it hides no newer one
    back = dataclasses.replace(HOLDER, revealed_position=(0.503, *POLICY[1:]))
    assert not menu(newsroom, back, POLICY, 8, year=4, seed=7)  # shown as 0.50 against 0.50: no news


def test_no_rule_tells_the_journalist_which_story_to_run(tmp_path: Path) -> None:
    prompt = news_system_prompt(_config(tmp_path))
    assert "your own editorial judgement" in prompt and "It owes nothing to the president, the parties or the citizens' chamber" in prompt
    assert not re.search(r"largest|newest|latest|most important|must run", prompt)


def test_a_run_journals_what_the_journalist_ran_and_was_offered(tmp_path: Path) -> None:
    client = _Editor()
    config = _config(tmp_path)
    news = _news(config, client)
    asked = [e for e in news if "llm_call_id" in e["payload"]]
    assert asked and len(asked) == len(client.prompts)
    for event in news:
        payload = event["payload"]
        assert payload["kind"] in payload["offered"] or not payload["offered"]
        assert (event["codebook_version"] != "") == (event in asked) == (len(payload["offered"]) > 1)
        assert len(payload["headline"]) <= 140
    assert all(e["payload"]["kind"] == e["payload"]["offered"][0] for e in asked)  # the fake runs the first one
    assert {BILL, PLEDGE} <= {kind for e in news for kind in e["payload"]["offered"]}


def test_an_answer_off_the_list_is_asked_again_then_the_newest_story_runs(tmp_path: Path) -> None:
    once = _news(_config(tmp_path), _Editor("once"), "once")
    assert any(e["payload"].get("retry_sampling_varied") for e in once) and not any(e["payload"].get("llm_fallback") for e in once)
    always = [e["payload"] for e in _news(_config(tmp_path), _Editor("always"), "always") if "llm_call_id" in e["payload"] or e["payload"].get("llm_fallback")]
    assert always and all(p["llm_fallback"] == 1 and p["headline"] == "" and p["kind"] in p["offered"] for p in always)


def test_without_an_answer_the_newest_story_runs_wherever_it_is_listed(tmp_path: Path) -> None:
    config = _config(tmp_path)
    newsroom = _journal(BILL_EVENT, ("petition_launched", {}), ("scandal_occurred", {"target": 900}))
    newsroom.happened = [(story, 6 if story.kind == PETITION else at, line) for story, at, line in newsroom.happened]
    editions = [run_news_journalist(newsroom, HOLDER, POLICY, tick, config, _Editor("always")) for tick in (6, 7, 8)]
    assert any(e.offered[0] != PETITION for e in editions if e)  # so not simply the first on the list
    assert [e.story.kind for e in editions if e] == [PETITION] * 3


def test_in_a_year_without_news_the_terms_last_story_stands(tmp_path: Path) -> None:
    config = _config(tmp_path)
    quiet = dataclasses.replace(HOLDER, revealed_position=POLICY, press_news=NewsStory(kind=SCANDAL, tick=5, president=900))
    edition = run_news_journalist(_journal(("elected", {})), quiet, POLICY, 12, config, _Editor())
    assert edition is not None and edition.story is quiet.press_news and edition.offered == [] and edition.provenance is OMIT
    stale = dataclasses.replace(quiet, press_news=NewsStory(kind=SCANDAL, tick=4, president=900))  # the last president's term
    assert run_news_journalist(_journal(("elected", {})), stale, POLICY, 12, config, _Editor()) is None


def test_a_resumed_run_offers_the_same_news(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = _news(_config(tmp_path), _Editor(), "whole")
    real = sim._run_accountability_phase

    def crash(citizens: Any, config: Any, journal: Any, tick: int, *args: Any, **kwargs: Any) -> Any:
        if tick == 9:
            raise RuntimeError("crash")
        return real(citizens, config, journal, tick, *args, **kwargs)

    monkeypatch.setattr(sim, "_run_accountability_phase", crash)
    with pytest.raises(RuntimeError, match="crash"):
        sim.run_simulation(_config(tmp_path), run_id="crashed", llm_client=_Editor())
    monkeypatch.setattr(sim, "_run_accountability_phase", real)
    path = sim.run_simulation(_config(tmp_path), run_id="crashed", llm_client=_Editor(), resume=True)
    again = [e for e in map(json.loads, path.read_text().splitlines()) if e["event_type"] == "press_news"]
    assert [(e["tick"], e["payload"]) for e in again] == [(e["tick"], e["payload"]) for e in whole]


def test_the_journalist_needs_a_model_president(tmp_path: Path) -> None:
    config = _config(tmp_path)
    with pytest.raises(PolityConfigError, match="journalist.*agents.president"):
        validate_config(dataclasses.replace(config, agents=dataclasses.replace(config.agents, president=False, nominees=False)))
