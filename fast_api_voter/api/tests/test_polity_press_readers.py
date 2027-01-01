"""ADR-046, press-news-attention.md: what a scripted editor's story does to its readers."""
from __future__ import annotations

import dataclasses
import json
import types
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from api.domain.polity import run_polity_simulation as sim
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import PolityConfig, PolityConfigError, validate_config
from api.domain.polity.journal import JournalEvent
from api.domain.polity.newsroom import Newsroom
from api.domain.polity.parties import Party
from api.domain.polity.press_story import BILL, PLEDGE, SCANDAL, NewsStory
from api.domain.polity.profiles import flagship_config
from api.domain.polity.simple_rules import (
    GoverningRecord, IncumbentRecord, PolicyRecord, _party_utilities, _retrospective_term, reads_press,
)

SIZES: dict[str, Any] = {"press_judgement": 4.0, "press_attention": 0.05, "press_scandal": 0.05, "press_opinion": 0.1}


def _config(out: Path, years: int = 6, **vote: Any) -> PolityConfig:
    config = flagship_config(
        engine="deterministic", years=years, population=60, seats=9, seed=3, output_dir=out, max_batch_replays=0,
        provider=None, workers=1, profile="scenario",
    )
    config = dataclasses.replace(config, vote=dataclasses.replace(config.vote, **vote))
    validate_config(config)
    return config


def _events(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def _citizen(cid: int, positions: tuple[float, ...], **fields: Any) -> Citizen:
    n = len(positions)
    return Citizen(**{  # type: ignore[arg-type]
        "citizen_id": cid, "issue_positions": positions, "issue_priorities": (1 / n,) * n, "blank_threshold": 0.3,
        "ambition_score": 0.0, "party_affiliation": None, **fields,
    })


def _ids(reads: bool, count: int = 1) -> list[int]:
    return [cid for cid in range(200) if reads_press(7, cid, 0.5) == reads][:count]


def _bill(**fields: Any) -> NewsStory:
    return NewsStory(**{"kind": BILL, "tick": 1, "issues": (0,), "then": (0.5, 0.5), "now": (0.7, 0.5), "president": 900, "bill_id": 1, **fields})


@pytest.fixture
def vote(tmp_path: Path) -> Any:
    return dataclasses.replace(
        _config(tmp_path).vote, approval=0.0, policy_retrospection=0.0, economic_voting=0.0, partisanship=0.0,
        press_reach=0.5, press_editor="law_reporter", press_judgement=4.0, press_scandal=0.05,
    )


def test_a_reader_judges_the_president_by_their_own_views(vote: Any) -> None:
    reader, other = _ids(True)[0], _ids(False)[0]
    president = _citizen(900, (0.5, 0.5))
    judged = IncumbentRecord(citizen_id=900, party=None, record=0.0, press_seed=7, story=_bill())

    def term(cid: int, view: float, record: IncumbentRecord = judged) -> float:
        return _retrospective_term(_citizen(cid, (view, 0.5)), president, vote, record)

    assert term(reader, 0.9) == pytest.approx(4 * 0.2 * 0.5 ** 0.5)
    assert term(reader, 0.1) == pytest.approx(-4 * 0.2 * 0.5 ** 0.5)
    assert term(other, 0.9) == 0.0
    # another president's bill, or the government's, says nothing about this one
    assert term(reader, 0.9, dataclasses.replace(judged, story=_bill(president=901))) == 0.0
    assert term(reader, 0.9, dataclasses.replace(judged, story=_bill(president=None, parties=(1,)))) == 0.0


def test_the_attention_a_story_draws_does_not_count_twice_in_the_judgement(vote: Any) -> None:
    president = _citizen(900, (0.5, 0.5))
    judged = IncumbentRecord(citizen_id=900, party=None, record=0.0, press_seed=7, story=_bill())
    plain = _citizen(_ids(True)[0], (0.9, 0.5))
    drawn = dataclasses.replace(plain, issue_priorities=(0.9, 0.1), own_priorities=(0.5, 0.5))
    assert _retrospective_term(drawn, president, vote, judged) == _retrospective_term(plain, president, vote, judged)


def test_a_scandal_costs_the_president_half_with_their_own_party(vote: Any) -> None:
    reader = _ids(True)[0]
    president = _citizen(900, (0.5, 0.5), party_affiliation=2)
    judged = IncumbentRecord(citizen_id=900, party=2, record=0.0, press_seed=7, story=NewsStory(kind=SCANDAL, tick=1, president=900))
    assert _retrospective_term(_citizen(reader, (0.5, 0.5), party_affiliation=1), president, vote, judged) == -0.05
    assert _retrospective_term(_citizen(reader, (0.5, 0.5), party_affiliation=2), president, vote, judged) == -0.025
    assert _retrospective_term(_citizen(_ids(False)[0], (0.5, 0.5)), president, vote, judged) == 0.0


def test_the_presidents_party_inherits_their_bill_and_not_their_scandal(vote: Any) -> None:
    reader = _citizen(_ids(True)[0], (0.9, 0.5), party_affiliation=1)
    president, heir = _citizen(900, (0.5, 0.5), party_affiliation=2), _citizen(901, (0.5, 0.5), party_affiliation=2)
    judged = IncumbentRecord(citizen_id=900, party=2, record=0.0, press_seed=7, story=_bill())
    own = _retrospective_term(reader, president, vote, judged)
    assert own > 0 and _retrospective_term(reader, heir, vote, judged) == pytest.approx(vote.approval_party_carryover * own)
    scandal = dataclasses.replace(judged, story=NewsStory(kind=SCANDAL, tick=1, president=900))
    assert _retrospective_term(reader, president, vote, scandal) == -0.05 and _retrospective_term(reader, heir, vote, scandal) == 0.0


def test_the_government_answers_for_its_own_bill_at_the_legislative_vote(vote: Any) -> None:
    parties = [Party(party_id=p, platform=(0.5, 0.5)) for p in (0, 1, 2)]
    governing = GoverningRecord(
        parties=frozenset({0, 1}), policy=PolicyRecord(then=(), now=()), story=_bill(president=None, parties=(1,)), vote=vote, press_seed=7,
    )
    reader, other = (_citizen(_ids(reads)[0], (0.9, 0.5)) for reads in (True, False))
    told = _party_utilities(reader, parties, governing, 0.0)
    assert told[1] > told[0] == told[2]
    assert len(set(_party_utilities(other, parties, governing, 0.0).values())) == 1


def _journal(*events: tuple[str, dict[str, Any]]) -> Newsroom:
    newsroom = Newsroom()
    for i, (kind, payload) in enumerate(events):
        newsroom.observe(JournalEvent(run_id="r", event_id=i, tick=5, event_type=kind, payload=payload))
    return newsroom


BILL_EVENT = ("bill_proposed", {
    "bill_id": 4, "agenda_setter": "president", "proposer": 900, "dimensions": [1], "status_quo": [0.5], "proposal": [0.7],
})


def test_the_editors_choices() -> None:
    policy = (0.5,) * 20
    president = _citizen(900, policy, pledged_platform=policy, revealed_position=(0.9, *policy[1:]))

    def kind(newsroom: Newsroom, editor: str) -> str | None:
        story = newsroom.edition(editor, president, policy, 6, 7)
        return None if story is None else story.kind

    assert kind(_journal(), "law_reporter") == PLEDGE
    assert _journal().edition("watchdog", dataclasses.replace(president, revealed_position=policy), policy, 6, 7) is None
    assert kind(_journal(BILL_EVENT), "law_reporter") == BILL
    assert kind(_journal(BILL_EVENT), "watchdog") == PLEDGE
    assert kind(_journal(BILL_EVENT, ("bill_blocked", {"bill_id": 4})), "watchdog") == BILL
    scandal = ("scandal_occurred", {"target": 900})
    assert kind(_journal(BILL_EVENT, ("petition_launched", {}), scandal), "watchdog") == SCANDAL
    assert kind(_journal(BILL_EVENT, scandal), "law_reporter") == BILL
    assert kind(_journal(BILL_EVENT, scandal, ("press_news", {"kind": SCANDAL})), "watchdog") == PLEDGE  # told once
    assert kind(_journal(BILL_EVENT, ("elected", {})), "law_reporter") == PLEDGE  # a new term


def test_a_placebo_keeps_the_change_and_moves_it_to_another_issue() -> None:
    policy = (0.5,) * 20
    story = _journal(BILL_EVENT).edition("placebo", _citizen(900, policy), policy, 6, 7)
    later = _journal(BILL_EVENT).edition("placebo", _citizen(900, policy), policy, 9, 7)
    assert story is not None and story == later and story.bill_id == 4 and story.then == policy
    (issue,) = story.issues
    assert issue != 1 and story.now[issue] == pytest.approx(0.7)


def test_the_government_s_bill_names_the_parties_that_governed() -> None:
    kind, payload = BILL_EVENT
    newsroom = _journal(("coalition_formed", {"coalition": [2, 3]}), (kind, {**payload, "agenda_setter": "government", "proposer": 3}))
    story = newsroom.edition("law_reporter", _citizen(900, (0.5,) * 20), (0.5,) * 20, 6, 7)
    assert story is not None and story.president is None and story.parties == (2, 3)


def test_a_partner_that_left_over_a_bill_does_not_answer_for_it() -> None:
    kind, payload = BILL_EVENT
    newsroom = _journal(
        ("coalition_formed", {"coalition": [2, 3]}), (kind, {**payload, "agenda_setter": "government", "proposer": 2}),
        ("coalition_ruptured", {"bill_id": 4, "leavers": [3], "issues": [1]}),
    )
    story = newsroom.edition("law_reporter", _citizen(900, (0.5,) * 20), (0.5,) * 20, 6, 7)
    assert story is not None and story.parties == (2,)


def test_a_partner_leaving_over_another_bill_still_answers_for_this_one() -> None:
    kind, payload = BILL_EVENT
    government = (kind, {**payload, "agenda_setter": "government", "proposer": 2})
    ruptured = ("coalition_ruptured", {"bill_id": 3, "leavers": [3], "issues": [1]})
    holder, policy = _citizen(900, (0.5,) * 20), (0.5,) * 20
    story = _journal(("coalition_formed", {"coalition": [2, 3]}), government, ruptured).edition("law_reporter", holder, policy, 6, 7)
    assert story is not None and story.parties == (2, 3)
    assert _journal(ruptured).edition("law_reporter", holder, policy, 6, 7) is None
    told_nothing = _journal(BILL_EVENT, ("press_news", {"kind": SCANDAL}))
    told_nothing.observe(JournalEvent(run_id="r", event_id=9, tick=6, event_type="press_news", payload={"kind": BILL, "bill_id": 4}))
    assert told_nothing.told == {4}
    # a government that failed to form leaves the proposer alone behind the bill, and a scandal about nobody is no news
    alone = _journal(("coalition_formed", {"coalition": [2, 3]}), ("coalition_failed", {}), government, ("scandal_occurred", {"target": None}))
    story = alone.edition("watchdog", holder, policy, 6, 7)
    assert story is not None and story.kind == BILL and story.parties == (2,)


def test_a_run_with_no_journal_yet_has_no_news(tmp_path: Path) -> None:
    newsroom = Newsroom()
    newsroom.replay(tmp_path / "events.jsonl")
    assert newsroom.bill is None and not newsroom.fresh


def test_with_no_president_there_is_no_edition(tmp_path: Path) -> None:
    config = _config(tmp_path, press_reach=0.5, press_editor="law_reporter", **SIZES)
    reader = _citizen(_ids(True)[0], (0.5, 0.5), issue_priorities=(0.9, 0.1), own_priorities=(0.5, 0.5))
    context = types.SimpleNamespace(config=config, newsroom=_journal(BILL_EVENT), journal=None)
    sim._phase_press(context, types.SimpleNamespace(citizens=[reader], legislature=None))  # type: ignore[arg-type]
    assert reader.issue_priorities == (0.5, 0.5) and reader.own_priorities is None  # the last story's attention ends with it


def test_a_placebo_never_draws_an_issue_of_the_bill() -> None:
    two = ("bill_proposed", {**BILL_EVENT[1], "dimensions": [1, 2], "status_quo": [0.5, 0.5], "proposal": [0.7, 0.3]})
    for seed in range(60):
        story = _journal(two).edition("placebo", _citizen(900, (0.5,) * 20), (0.5,) * 20, 6, seed)
        assert story is not None and not {1, 2} & set(story.issues)


def test_the_standing_story_outlives_a_president_who_was_recalled() -> None:
    story = _bill(president=None, parties=(1,))
    gone = _citizen(5, (0.5, 0.5), press_news=story)
    stale = _citizen(4, (0.5, 0.5), press_news=_bill(president=4))
    assert sim._standing_story([stale, gone], 5) is story
    assert sim._standing_story([stale, gone], None) is None
    seated = _citizen(6, (0.5, 0.5), office=sim.Office.PRESIDENT)
    assert sim._standing_story([stale, gone, seated], 5) is None


def test_an_issue_the_reader_is_too_far_on_does_not_move_with_its_neighbour(tmp_path: Path) -> None:
    config = _config(tmp_path)
    structure = sim.latent_structure(config.citizens, 60, 3)
    citizen = sim.generate_population(config.citizens, 60, 3)[0]
    before = citizen.issue_positions
    stated = [min(1.0, before[i] + 0.1) for i in (0, 1)]
    sim.move_toward([(citizen, np.array([1.0, 0.0]))], structure, [0, 1], stated, 0.5)
    assert citizen.issue_positions[1] == pytest.approx(before[1])
    assert before[0] < citizen.issue_positions[0] <= stated[0]


def test_at_zero_the_editor_changes_nothing(tmp_path: Path) -> None:
    def rest(name: str, **vote: Any) -> list[tuple[Any, ...]]:
        events = _events(sim.run_simulation(_config(tmp_path, **vote), run_id=name))
        return [
            (e["tick"], e["event_type"], e["citizen_id"], e["payload"]) for e in events if e["event_type"] not in ("press_news", "press_story")
        ]

    assert rest("off") == rest("zero", press_reach=0.5, press_editor="law_reporter")


def test_the_standing_story_reaches_the_approval_and_every_vote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path, press_reach=0.5, press_editor="law_reporter", **SIZES)
    presidential, legislative, held = sim._presidential_ballots, sim._hold_legislative_election, sim._phase_press
    election = sim._hold_presidential_election
    standing: list[Any] = [None]
    judged: dict[str, list[Any]] = {"president": [], "government": [], "winner": []}

    def press(context: Any, state: Any) -> None:
        held(context, state)
        standing[0] = next((c.press_news for c in state.citizens if c.office == sim.Office.PRESIDENT), None)

    def ballots(citizens: Any, nominees: Any, cfg: Any, journal: Any, tick: int, client: Any, incumbent: Any, why: Any) -> Any:
        if incumbent is not None:
            judged["president"].append((incumbent.story, standing[0]))
        return presidential(citizens, nominees, cfg, journal, tick, client, incumbent, why)

    def assembly(*args: Any, governing: Any = None, **kwargs: Any) -> Any:
        if governing is not None:
            judged["government"].append((governing.story, standing[0]))
        return legislative(*args, governing=governing, **kwargs)

    def seated(citizens: Any, *args: Any, **kwargs: Any) -> Any:
        outcome = election(citizens, *args, **kwargs)
        winner = next((c for c in citizens if c.office == sim.Office.PRESIDENT), None)
        if winner is not None and standing[0] is not None:
            judged["winner"].append((winner.press_news, standing[0]))
        return outcome

    monkeypatch.setattr(sim, "_hold_presidential_election", seated)
    monkeypatch.setattr(sim, "_presidential_ballots", ballots)
    monkeypatch.setattr(sim, "_hold_legislative_election", assembly)
    monkeypatch.setattr(sim, "TICK_PHASES", tuple(press if phase is held else phase for phase in sim.TICK_PHASES))
    sim.run_simulation(config, run_id="votes")
    for vote, seen in judged.items():
        assert any(story is not None for story, _ in seen), vote
        assert all(story is stands for story, stands in seen), vote  # the story of the last edition, which the winner takes over

    citizens = [_citizen(cid, (0.5, 0.5)) for cid in range(20)]
    president = _citizen(900, (0.5, 0.5), revealed_position=(0.5, 0.5), press_news=NewsStory(kind=SCANDAL, tick=1, president=900))
    harsh = dataclasses.replace(config, vote=dataclasses.replace(config.vote, press_scandal=5.0))
    readers = sum(reads_press(3, c.citizen_id, 0.5) for c in citizens)
    assert sim._approval(citizens, president, harsh, None) == pytest.approx(1 - readers / 20)
    assert sim._approval(citizens, dataclasses.replace(president, press_news=None), harsh, None) == 1.0


def test_each_tick_a_story_touches_its_readers_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path, press_reach=0.5, press_editor="law_reporter", **SIZES)
    real, first_runs, closer = sim._phase_press, 0, 0.0

    def checked(context: Any, state: Any) -> None:
        nonlocal first_runs, closer
        own = {c.citizen_id: c.own_priorities or c.issue_priorities for c in state.citizens}
        views = {c.citizen_id: np.array(c.issue_positions) for c in state.citizens}
        told = set(context.newsroom.told)
        real(context, state)
        holder = next((c for c in state.citizens if c.office == sim.Office.PRESIDENT), None)
        story = holder.press_news if holder is not None else None
        first = story is not None and story.bill_id not in told
        first_runs += first
        for citizen in state.citizens:
            now = np.array(citizen.issue_positions)
            before = views[citizen.citizen_id]
            if story is None or citizen is holder or not reads_press(3, citizen.citizen_id, 0.5):
                assert citizen.issue_priorities == own[citizen.citizen_id] and citizen.own_priorities is None
                assert (now == before).all()
                continue
            assert citizen.own_priorities == own[citizen.citizen_id] and sum(citizen.issue_priorities) == pytest.approx(1.0)
            assert first or (now == before).all()  # the same bill run again moves nobody twice
            for issue in story.issues:
                assert citizen.issue_priorities[issue] > citizen.own_priorities[issue]
                gap, left = story.now[issue] - before[issue], story.now[issue] - now[issue]
                closer += abs(gap) - abs(left)
                assert gap * left >= -1e-12 and abs(left) <= abs(gap) + 1e-12  # toward the bill, never past it
            for issue in story.issues:
                if abs(story.now[issue] - before[issue]) >= sim.OPEN_WITHIN:
                    assert now[issue] == pytest.approx(before[issue])

    monkeypatch.setattr(sim, "TICK_PHASES", tuple(checked if phase is real else phase for phase in sim.TICK_PHASES))
    sim.run_simulation(config, run_id="readers")
    assert first_runs > 1 and closer > 0.1


def test_a_crashed_run_resumes_to_the_same_journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _config(tmp_path, press_reach=0.5, press_editor="watchdog", **SIZES)
    whole = sim.run_simulation(config, run_id="whole")
    real = sim._run_accountability_phase

    def crash(citizens: Any, config: Any, journal: Any, tick: int, *args: Any, **kwargs: Any) -> Any:
        if tick == 14:
            raise RuntimeError("crash")
        return real(citizens, config, journal, tick, *args, **kwargs)

    monkeypatch.setattr(sim, "_run_accountability_phase", crash)
    with pytest.raises(RuntimeError, match="crash"):
        sim.run_simulation(config, run_id="crashed")
    monkeypatch.setattr(sim, "_run_accountability_phase", real)
    resumed = sim.run_simulation(config, run_id="crashed", resume=True)
    assert resumed.read_text().replace('"crashed"', '"whole"') == whole.read_text()


@pytest.mark.parametrize("vote, message", [
    ({"press_reach": 0.5, "press_editor": "tabloid"}, "must be one of"),
    ({"press_editor": "watchdog"}, "requires 'vote.press_reach'"),
    ({"press_reach": 0.5, "press_judgement": 1.0}, "require 'vote.press_editor'"),
    ({"press_reach": 0.5, "press_editor": "watchdog", "press_scandal": float("inf")}, "finite"),
])
def test_a_setting_that_would_do_nothing_is_refused(tmp_path: Path, vote: dict[str, Any], message: str) -> None:
    with pytest.raises(PolityConfigError, match=message):
        _config(tmp_path, **vote)


def test_attention_and_opinion_name_what_they_cannot_run_with(tmp_path: Path) -> None:
    config = _config(tmp_path, press_reach=0.5, press_editor="watchdog", **SIZES)
    with pytest.raises(PolityConfigError, match="campaign"):
        validate_config(dataclasses.replace(config, campaign=dataclasses.replace(config.campaign, salience_step=0.1, max_reached=5)))
    with pytest.raises(PolityConfigError, match="dynamics"):
        validate_config(dataclasses.replace(config, dynamics=dataclasses.replace(config.dynamics, enabled=False)))
