"""ADR-053, docs/plan/polity/budget.md: the budget's money, its journal and the yearly vote."""
from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from api.domain.polity.agents import ISSUES
from api.domain.polity import run_polity_simulation as engine
from api.domain.polity.budget import CUT_WEIGHTS, LINES, SPENDING_LINES, TAXATION, draft_budget, year_budget
from api.domain.polity.checkpoint import config_hash, load_checkpoint
from api.domain.polity.citizen import Office
from api.domain.polity.explorer_workers import (
    ExplorerContext, list_polity_runs, polity_citizen, polity_run_frames, polity_run_overview, polity_run_record,
)
from api.domain.polity.config import BudgetConfig, PolityConfig, PolityConfigError, load_config, validate_config
from api.domain.polity.indexer import index_events
from api.domain.polity.journal_invariants import check_journal
from api.domain.polity.legislation import Legislature
from api.domain.polity.parties import Party
from api.domain.polity.profiles import PROFILE_VERSIONS, flagship_config
from api.domain.polity.run_catalog import RunCache, RunRoot, load_run
from api.domain.polity.run_digest import build_digest
from api.domain.polity.run_polity_simulation import run_simulation
from api.domain.polity.simple_rules import CARES, PolicyRecord, policy_gain

_PAGE = load_config().budget


def _books(rise: float = 0.0, tax_rise: float = 0.0, debt: float = 0.0, **settings: Any) -> Any:
    start = (0.5,) * len(ISSUES)
    policy = list(start)
    for d in SPENDING_LINES:
        policy[d] += rise
    policy[TAXATION] += tax_rise
    return year_budget(policy, start, debt, dataclasses.replace(_PAGE, **settings))


def test_the_lines_are_the_pages_five_and_taxation() -> None:
    assert ISSUES[TAXATION].name == "taxation"
    assert [ISSUES[d].name for d in SPENDING_LINES] == ["public spending", "welfare", "healthcare", "education", "defence"]


def test_the_shipped_settings() -> None:
    assert _PAGE == BudgetConfig(
        enabled=False, committed_share=0.7, tax_weight=0.3, interest_rate=0.02, interest_per_year_of_debt=0.015,
        interest_covered=0.0, cohabitation_block=False, cut_reaction="none", bankruptcy_debt=5.0,
    )


def test_a_run_starts_balanced() -> None:
    books = _books()
    assert (books.spending, books.revenue, books.interest, books.debt) == (1.0, 1.0, 0.0, 0.0)


def test_all_five_lines_up_a_tenth_adds_six_percent_of_spending_at_seventy_committed() -> None:
    books = _books(rise=0.1)
    assert (books.spending, books.revenue, books.debt) == pytest.approx((1.06, 1.0, 0.06))
    assert _books(rise=0.1, committed_share=0.85).spending == pytest.approx(1.03)
    assert _books(rise=0.1, committed_share=0.5).spending == pytest.approx(1.10)


def test_taxation_counts_as_much_as_the_lines_at_seventy_and_does_not_move_with_the_committed_share() -> None:
    assert _books(rise=0.1, tax_rise=0.1).debt == pytest.approx(0.0)
    assert _books(tax_rise=0.1, committed_share=0.85).revenue == pytest.approx(1.06)


def test_only_the_average_of_the_five_lines_counts() -> None:
    start = (0.5,) * len(ISSUES)
    one = [v + 0.5 * (d == SPENDING_LINES[0]) for d, v in enumerate(start)]
    assert year_budget(one, start, 0.0, _PAGE).spending == pytest.approx(1.06)
    other = [v + 0.3 * (d not in (*SPENDING_LINES, TAXATION)) for d, v in enumerate(start)]
    assert year_budget(other, start, 0.0, _PAGE).debt == 0.0


def test_interest_grows_with_the_debt_and_savings_earn_and_cost_nothing() -> None:
    one, two = _books(debt=1.0), _books(debt=2.0)
    assert (one.interest, one.debt) == pytest.approx((0.035, 1.035))
    assert two.interest == pytest.approx(0.10)  # 5% of 2: dearer per unit, not only more of it
    saved = _books(debt=-1.0)
    assert (saved.interest, saved.debt) == (0.0, -1.0)
    assert _books(tax_rise=0.1).debt == pytest.approx(-0.06)


@pytest.mark.parametrize(
    "setting", ["committed_share", "tax_weight", "interest_rate", "interest_per_year_of_debt", "interest_covered"],
)
def test_a_setting_outside_its_range_is_refused_on_load(setting: str, tmp_path: Path) -> None:
    import yaml

    raw = load_config().raw
    for wrong in (-0.1, 1.5):
        path = tmp_path / "polity.yaml"
        path.write_text(yaml.safe_dump({**raw, "budget": {**raw["budget"], setting: wrong}}), encoding="utf-8")
        with pytest.raises(PolityConfigError, match=setting):
            load_config(path)


_IN_DEBT = 5
"""A seed whose 60-citizen society goes into debt, more at year 5 than at year 4, so the runs here exercise interest and
the ending. Under version 21's drawn issues, seed 1 only ever runs a surplus."""


def _config(
    tmp_path: Path, *, budget: bool, engine: str = "deterministic", years: int = 8, seed: int = _IN_DEBT, **settings: Any,
) -> PolityConfig:
    config = flagship_config(
        engine=engine, years=years, population=60, seats=10, seed=seed, output_dir=tmp_path, max_batch_replays=0,
        provider=None, workers=1, profile="scenario",
    )
    # the config file's settings, not the profile's: a test names what it turns on
    return dataclasses.replace(config, budget=dataclasses.replace(load_config().budget, enabled=budget, **settings))


@pytest.mark.parametrize("profile", sorted(PROFILE_VERSIONS))
@pytest.mark.parametrize("engine", ["deterministic", "llm"])
def test_only_the_scenario_profiles_rule_runs_turn_it_on(profile: str, engine: str, tmp_path: Path) -> None:
    config = flagship_config(
        engine=engine, years=2, population=50, seats=8, seed=1, output_dir=tmp_path, max_batch_replays=0,
        provider=None, workers=1, profile=profile,
    )
    budget = config.budget
    on = (profile, engine) == ("scenario", "deterministic")  # half-weak with the president's block (budget-test.md)
    assert (budget.enabled, budget.interest_covered, budget.cut_reaction, budget.cohabitation_block) == (
        (True, 0.5, "weak", True) if on else (False, 0.0, "none", False))
    validate_config(config)


def test_it_is_refused_with_a_model_engine_without_legislation_and_without_the_named_issues(tmp_path: Path) -> None:
    with pytest.raises(PolityConfigError, match="rule engine only"):
        validate_config(_config(tmp_path, budget=True, engine="llm"))
    validate_config(_config(tmp_path, budget=False, engine="llm"))
    config = load_config()
    with pytest.raises(PolityConfigError, match="'legislation.enabled'"):
        validate_config(dataclasses.replace(config, budget=dataclasses.replace(config.budget, enabled=True)))
    on = _config(tmp_path, budget=True)
    with pytest.raises(PolityConfigError, match="'citizens.issue_count' 20"):
        validate_config(dataclasses.replace(on, citizens=dataclasses.replace(on.citizens, issue_count=2)))


def test_off_its_settings_leave_the_config_hash_alone(tmp_path: Path) -> None:
    off = _config(tmp_path, budget=False)
    assert config_hash(off) == config_hash(_config(tmp_path, budget=False, committed_share=0.5))
    assert config_hash(off) != config_hash(_config(tmp_path, budget=True))
    assert config_hash(_config(tmp_path, budget=True)) != config_hash(_config(tmp_path, budget=True, committed_share=0.5))


def test_with_the_budget_on_no_reaction_is_left_out_of_the_hash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """So a budget run begun before the setting still resumes."""
    real, hashed = json.dumps, []
    monkeypatch.setattr(json, "dumps", lambda payload, **kwargs: hashed.append(payload) or real(payload, **kwargs))
    for reaction in ("none", "weak"):
        config_hash(_config(tmp_path, budget=True, cut_reaction=reaction))
    assert [payload["budget"].get("cut_reaction") for payload in hashed] == [None, "weak"]


def _run(config: PolityConfig, run_id: str = "r", **kwargs: Any) -> tuple[list[dict[str, Any]], dict[str, Any], str]:
    """(journal, checkpoint, snapshots) of one run."""
    directory = run_simulation(config, run_id=run_id, **kwargs).parent
    return (
        [json.loads(line) for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()],
        json.loads((directory / "checkpoint.json").read_text(encoding="utf-8")),
        (directory / "snapshots.jsonl").read_text(encoding="utf-8"),
    )


def _of(events: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [e for e in events if e["event_type"] == kind]


def _passed_cuts(events: list[dict[str, Any]]) -> list[int]:
    """The ticks of the budgets that passed and lowered a spending line."""
    passed = {e["payload"]["bill_id"] for e in _of(events, "budget_voted") if e["payload"]["passed"]}
    return [
        e["tick"] for e in _of(events, "budget_proposed") if e["payload"]["bill_id"] in passed and any(
            new < old for d, old, new in zip(e["payload"]["dimensions"], e["payload"]["status_quo"], e["payload"]["proposal"])
            if d in SPENDING_LINES)
    ]


def test_off_no_budget_is_voted_and_ordinary_bills_move_the_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def never(*_: Any) -> None:
        raise AssertionError("a budget was voted with the budget off")

    monkeypatch.setattr(engine, "_vote_budget", never)
    events, checkpoint, _ = _run(_config(tmp_path, budget=False))
    assert not [e for e in events if e["event_type"].startswith("budget_")]
    assert not {"budget_start", "debt"} & set(checkpoint["legislature"])
    assert any(set(e["payload"]["dimensions"]) & set(LINES) for e in _of(events, "bill_proposed"))


@pytest.mark.parametrize("covered", [0.0, 0.5, 1.0])
def test_on_one_budget_a_year_is_voted_the_lines_move_only_with_it_and_the_books_follow(covered: float, tmp_path: Path) -> None:
    events, checkpoint, _ = _run(_config(tmp_path, budget=True, interest_covered=covered))
    proposed, voted = _of(events, "budget_proposed"), _of(events, "budget_voted")
    assert [(e["tick"], e["payload"]["bill_id"]) for e in proposed] == [(e["tick"], e["payload"]["bill_id"]) for e in voted]
    ticks = [e["tick"] for e in proposed]
    assert ticks == sorted(set(ticks)) and set(ticks) <= set(range(0, 32, 4))  # never the closing tick's year
    assert len(ticks) >= 6 and any(e["payload"]["passed"] for e in voted)
    assert [e["tick"] for e in _of(events, "budget_status")] == list(range(0, 33, 4))  # booked every year, the last tick's too
    assert max(e["payload"]["debt"] for e in _of(events, "budget_status")) > 0  # or there is no interest to check
    assert _passed_cuts(events)  # and a budget that lowers a spending line passes

    budgets = {e["payload"]["bill_id"] for e in proposed}
    bills = _of(events, "bill_proposed")
    assert bills and not budgets & {e["payload"]["bill_id"] for e in bills}
    assert not any(set(e["payload"]["dimensions"]) & set(LINES) for e in bills)
    assert not budgets & {e["payload"]["bill_id"] for e in _of(events, "bill_reviewed")}  # the chamber reads no budget

    start = checkpoint["legislature"]["budget_start"]
    policy, owed, proposals = list(start), 0.0, {}
    for event in events:
        kind, payload = event["event_type"], event["payload"]
        if kind == "policy_status":
            assert payload["policy"] == policy
        elif kind == "budget_status":
            expected = year_budget(policy, start, owed, _PAGE)
            assert payload == expected._asdict()
            owed = expected.debt
        elif kind == "budget_proposed":
            assert set(payload["dimensions"]) <= set(LINES)
            assert all(abs(new - old) <= 0.1 + 1e-12 for new, old in zip(payload["proposal"], payload["status_quo"]))
            proposals[payload["bill_id"]] = payload
        elif (kind == "budget_voted" and payload["passed"]) or kind == "bill_enacted":
            law = proposals[payload["bill_id"]] if kind == "budget_voted" else {
                "dimensions": payload["dimensions"], "proposal": payload["new_values"]}
            for d, value in zip(law["dimensions"], law["proposal"]):
                policy[d] = value
    assert checkpoint["legislature"]["debt"] == owed != 0.0
    assert checkpoint["legislature"]["policy"] == policy


def test_a_budget_that_fails_leaves_last_years_lines(tmp_path: Path) -> None:
    config = _config(tmp_path, budget=True)
    nothing_passes = dataclasses.replace(config.legislation, assembly_majority_ratio=1.0, block_override_ratio=0.0)
    events, checkpoint, _ = _run(dataclasses.replace(config, legislation=nothing_passes))
    voted = _of(events, "budget_voted")
    assert voted and not any(e["payload"]["passed"] for e in voted)
    start = checkpoint["legislature"]["budget_start"]
    assert [checkpoint["legislature"]["policy"][d] for d in LINES] == [start[d] for d in LINES]
    assert [e["payload"] for e in _of(events, "budget_status")][-1] == {"spending": 1.0, "revenue": 1.0, "interest": 0.0, "debt": 0.0}


def _vote(
    *, aim: float = 0.9, coalition: tuple[int, ...] = (0,), agreement: dict[int, int] | None = None, debt: float = 0.0,
    **settings: Any,
) -> tuple[Legislature, list[Any]]:
    """One budget vote, from a policy at 0.5: party 0 (8 seats of 12) wants `aim` everywhere, party 1 (4 seats) and the
    president want 0. The president's party is outside the coalition (cohabitation), so party 0 drafts."""
    config = load_config()
    config = dataclasses.replace(
        config,
        legislation=dataclasses.replace(config.legislation, block_override_ratio=settings.pop("override", 0.0)),
        budget=dataclasses.replace(config.budget, enabled=True, **settings),
    )
    written: list[Any] = []
    journal = SimpleNamespace(write_event=lambda *, tick, event, citizen_id=None: written.append(event))
    n = len(ISSUES)
    parties = [Party(party_id=0, platform=(aim,) * n), Party(party_id=1, platform=(0.0,) * n)]
    president = SimpleNamespace(citizen_id=7, party_affiliation=2, revealed_position=(0.0,) * n, issue_priorities=(1 / n,) * n)
    legislature = Legislature(
        policy=(0.5,) * n, seats={0: 8, 1: 4}, votes={0: 0.6, 1: 0.4}, coalition=coalition, agreement=agreement,
        budget_start=(0.5,) * n, debt=debt,
    )
    engine._vote_budget(
        SimpleNamespace(config=config, journal=journal, tick=4), SimpleNamespace(parties=parties), legislature, president,  # type: ignore[arg-type]
    )
    return legislature, written


@pytest.mark.parametrize(
    ("settings", "outcome", "enacted"),
    [
        ({}, {}, True),
        ({"cohabitation_block": True}, {"blocked": 1}, False),
        ({"cohabitation_block": True, "override": 0.6}, {"overridden": 1}, True),
    ],
)
def test_the_president_blocks_a_budget_only_when_the_setting_says_so(
    settings: dict[str, Any], outcome: dict[str, int], enacted: bool
) -> None:
    legislature, written = _vote(**settings)
    proposed, voted = written
    assert (proposed.agenda_setter, proposed.proposer, proposed.dimensions) == ("government", 0, sorted(LINES))
    assert proposed.proposal == pytest.approx([0.6] * len(LINES))  # every line, a step each, and no other issue
    assert voted.payload() == {"bill_id": 1, "yes_seats": 8, "no_seats": 4, "yes_parties": [0], "passed": 1, **outcome}
    assert legislature.policy == tuple(0.6 if enacted and d in LINES else 0.5 for d in range(len(ISSUES)))


def test_a_partner_leaves_when_a_budget_passes_against_a_line_it_owns() -> None:
    welfare = next(d for d, issue in enumerate(ISSUES) if issue.name == "welfare")
    legislature, written = _vote(coalition=(0, 1), agreement={welfare: 1})
    assert [event.EVENT_TYPE for event in written][:3] == ["budget_proposed", "budget_voted", "coalition_ruptured"]
    assert written[2].leavers == [1] and legislature.coalition == (0,)


def test_a_drafter_already_at_its_aim_still_puts_the_unchanged_budget_to_a_vote() -> None:
    legislature, (proposed, voted) = _vote(aim=0.5)
    assert proposed.dimensions == [] and proposed.proposal == []
    assert (voted.passed, legislature.policy) == (0, (0.5,) * len(ISSUES))


_PUBLIC_SPENDING, _WELFARE = SPENDING_LINES[0], SPENDING_LINES[1]


def _balance(lines: list[float] | tuple[float, ...]) -> float:
    """Taxes minus spending of a budget, from the 0.5 everywhere the vote above starts at."""
    books = year_budget(lines, (0.5,) * len(ISSUES), 0.0, _PAGE)
    return float(books.revenue - books.spending)


def _proposed(proposed: Any) -> list[float]:
    values = dict(zip(proposed.dimensions, proposed.proposal))
    return [values.get(d, 0.5) for d in range(len(ISSUES))]


@pytest.mark.parametrize("covered", [0.0, 0.5, 1.0])
def test_none_half_or_all_of_the_interest_is_found_on_top_of_the_drafters_own_draft(covered: float) -> None:
    interest = 0.035  # on a year of budget of debt
    _, (own, _voted) = _vote(debt=1.0, interest_covered=0.0)
    _, (proposed, _voted) = _vote(debt=1.0, interest_covered=covered)
    assert _balance(_proposed(proposed)) - _balance(_proposed(own)) == pytest.approx(covered * interest)
    assert _balance(_proposed(own)) == pytest.approx(0.0)  # the draft itself: every line up a step
    assert proposed.payload().get("unmet") is None


@pytest.mark.parametrize("debt", [0.0, -1.0])
def test_without_debt_there_is_nothing_to_cover(debt: float) -> None:
    _, none = _vote(debt=debt, interest_covered=0.0)
    _, everything = _vote(debt=debt, interest_covered=1.0)
    assert [event.payload() for event in everything] == [event.payload() for event in none]


def test_what_the_lines_cannot_find_in_one_budget_is_journaled_and_borrowed() -> None:
    _, (proposed, _voted) = _vote(debt=10.0, interest_covered=1.0)  # interest 1.7 years of budget
    assert proposed.dimensions == sorted(LINES) and proposed.proposal == pytest.approx([0.6] + [0.4] * 5)
    # taxation stays where the draft already put it, at its step up; the five lines go from a step up to a step down
    assert proposed.unmet == pytest.approx(1.7 - 0.12)


def test_no_line_is_pushed_outside_zero_and_one() -> None:
    low = tuple(0.95 if d == TAXATION else 0.05 for d in range(len(ISSUES)))
    budget, unmet = draft_budget(low, low, (1.0,) * len(ISSUES), 1.0, 0.1, _PAGE)
    assert [budget[d] for d in LINES] == [1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    assert unmet == pytest.approx(1.0 - 0.05 * 0.6 - 5 * 0.05 * 0.12)


def _cuts(aim: dict[int, float], weights: dict[int, float], need: float) -> dict[int, float]:
    """What covering `need` moves on top of the draft, from 0.5 everywhere."""
    policy = (0.5,) * len(ISSUES)
    target = tuple(aim.get(d, 0.5) for d in range(len(ISSUES)))
    weighed = tuple(weights.get(d, 1.0) for d in range(len(ISSUES)))
    drafted, _ = draft_budget(policy, target, weighed, 0.0, 0.1, _PAGE)
    covered, _ = draft_budget(policy, target, weighed, need, 0.1, _PAGE)
    return {d: round(covered[d] - drafted[d], 9) for d in LINES if covered[d] != drafted[d]}


def test_among_lines_weighed_alike_the_move_the_programme_is_closest_to_wanting_comes_first() -> None:
    # A programme that wants a little less welfare, the same taxes and more of every other line. Welfare is cut first (its
    # draft already went to 0.45, so 0.05 is left: 0.006 of money); then taxation, which it is indifferent to; then public
    # spending, the line it wants raised least.
    aim = {d: 0.8 for d in SPENDING_LINES} | {_WELFARE: 0.45, _PUBLIC_SPENDING: 0.55}
    assert _cuts(aim, {}, 0.006) == {_WELFARE: -0.05}
    assert _cuts(aim, {}, 0.018) == {_WELFARE: -0.05, TAXATION: 0.02}
    assert _cuts(aim, {}, 0.078) == {_WELFARE: -0.05, TAXATION: 0.1, _PUBLIC_SPENDING: -0.1}
    # A programme that wants higher taxes finds the money there first; one that wants them no higher, last.
    assert _cuts({TAXATION: 0.55}, {}, 0.03) == {TAXATION: 0.05}
    assert list(_cuts({TAXATION: 0.45}, {}, 0.012)) == [_PUBLIC_SPENDING]  # all else tied: the lower issue


def test_a_drafter_that_weighs_the_lines_cuts_the_one_it_weighs_least_whatever_its_programme_wants() -> None:
    aim = {_WELFARE: 0.3, _PUBLIC_SPENDING: 0.9}
    assert list(_cuts(aim, {_PUBLIC_SPENDING: 0.0}, 0.006)) == [_PUBLIC_SPENDING]


@pytest.mark.parametrize("crash_tick", [21, 24])
def test_a_resumed_run_keeps_its_books_and_its_budgets(crash_tick: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = _run(_config(tmp_path / "whole", budget=True))
    real = engine._phase_legislation

    def crash(context: Any, state: Any) -> None:
        real(context, state)
        if context.tick == crash_tick:  # tick 24 has already booked its year: the resume must not book it twice
            raise KeyboardInterrupt

    config = _config(tmp_path / "cut", budget=True)
    phases = tuple(crash if phase is real else phase for phase in engine.TICK_PHASES)
    with monkeypatch.context() as patched:
        patched.setattr(engine, "TICK_PHASES", phases)
        with pytest.raises(KeyboardInterrupt):
            run_simulation(config, run_id="r")
    held = load_checkpoint(tmp_path / "cut" / "r" / "checkpoint.json").state.legislature
    assert held is not None and held.budget_start is not None and held.debt > 0.0

    assert _run(config, resume=True) == whole


@pytest.mark.behavior("ELE-02")
def test_a_debt_above_the_ceiling_ends_the_society_and_a_debt_at_it_does_not(tmp_path: Path) -> None:
    whole, _, _ = _run(_config(tmp_path / "whole", budget=True))
    debts = {e["tick"]: e["payload"]["debt"] for e in _of(whole, "budget_status")}
    assert not _of(whole, "society_ended") and 0.0 < debts[16] < debts[20] < _PAGE.bankruptcy_debt

    at, _, _ = _run(_config(tmp_path / "at", budget=True, bankruptcy_debt=debts[16]))
    assert [(e["tick"], e["payload"]["year"]) for e in _of(at, "society_ended")] == [(20, 5)]  # not at 16: not above it

    config = _config(tmp_path / "above", budget=True, bankruptcy_debt=math.nextafter(debts[16], 0.0))
    ended = _run(config)
    events, checkpoint, snapshots = ended
    last = events[-1]
    assert (last["event_type"], last["tick"], last["citizen_id"]) == ("society_ended", 16, None)
    assert last["payload"] == {
        "year": 4, "cause": "bankruptcy", "debt": debts[16], "ceiling": config.budget.bankruptcy_debt,
    }
    assert events[:-1] == whole[: len(events) - 1]  # the same society up to its last books
    assert events[-2]["event_type"] == "budget_status" and checkpoint["tick"] == 16
    assert {json.loads(line)["year"] for line in snapshots.splitlines()} == set(range(5))
    assert _run(config, resume=True) == ended  # a resume of an ended run runs no further tick

    # what reads a run
    journal = tmp_path / "above" / "r" / "events.jsonl"
    assert check_journal(events, config) == []
    later = {**next(e for e in whole if e["event_type"] == "elected" and e["tick"] > 16), "event_id": len(events)}
    assert [v.behavior for v in check_journal([*events, later], config)] == ["ELE-02"]
    digest = build_digest(journal, config, run_id="r", outcome="completed", resume=False)
    assert digest["ended"] == {"tick": 16, **last["payload"]}
    assert digest["ticks"]["last_tick_journaled"] == 16 < digest["ticks"]["planned_total"]
    assert all(term["end_tick"] <= 16 for term in digest["terms"])
    assert digest["trajectory"]["yearly"]["pressure"][-1] is None
    assert index_events(events, config).total_ticks == 16
    loaded = load_run(journal.parent)
    assert loaded.view.last_tick == 16 and loaded.record()

    explorer = ExplorerContext(roots=(RunRoot("t", tmp_path / "above"),), max_journal_bytes=64_000_000, cache=RunCache(1))
    listed, status = list_polity_runs(explorer)
    run = listed["runs"][0]
    assert (status, run["ticks_reached"], run["ticks_planned"]) == (200, 16, 32)
    assert polity_run_overview(explorer, run["key"])[1] == 200
    assert polity_run_frames(explorer, run["key"], 0, None)[1] == 200
    assert polity_run_record(explorer, run["key"])[1] == 200
    assert polity_citizen(explorer, run["key"], 0)[1] == 200


def test_a_crash_on_the_ending_tick_resumes_to_the_same_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = _run(_config(tmp_path / "whole", budget=True, bankruptcy_debt=0.1))
    end = whole[0][-1]
    assert end["event_type"] == "society_ended"
    real = engine._phase_legislation

    def crash(context: Any, state: Any) -> None:
        real(context, state)
        if context.tick == end["tick"]:
            raise KeyboardInterrupt

    config = _config(tmp_path / "cut", budget=True, bankruptcy_debt=0.1)
    with monkeypatch.context() as patched:
        patched.setattr(engine, "TICK_PHASES", tuple(crash if phase is real else phase for phase in engine.TICK_PHASES))
        with pytest.raises(KeyboardInterrupt):
            run_simulation(config, run_id="r")
    assert _run(config, resume=True) == whole


def test_without_a_budget_the_ceiling_ends_nothing(tmp_path: Path) -> None:
    assert _run(_config(tmp_path / "a", budget=False, years=2)) == _run(
        _config(tmp_path / "b", budget=False, years=2, bankruptcy_debt=-1.0)
    )


@pytest.mark.parametrize("wrong", [0, -5.0, float("inf"), float("nan")])
def test_a_ceiling_that_is_not_a_positive_number_is_refused_on_load(wrong: float, tmp_path: Path) -> None:
    import yaml

    raw = load_config().raw
    path = tmp_path / "polity.yaml"
    path.write_text(yaml.safe_dump({**raw, "budget": {**raw["budget"], "bankruptcy_debt": wrong}}), encoding="utf-8")
    with pytest.raises(PolityConfigError, match="bankruptcy_debt"):
        load_config(path)


# ── who reacts to a cut ──


_EDUCATION = SPENDING_LINES[3]


def _moved(changes: dict[int, float]) -> tuple[float, ...]:
    return tuple(changes.get(d, 0.5) for d in range(len(ISSUES)))


def _voter(wants: dict[int, float], weighs: dict[int, float]) -> Any:
    """A citizen at 0.5 everywhere but `wants`, weighing each issue 0.05 but `weighs`."""
    return SimpleNamespace(issue_positions=_moved(wants), issue_priorities=tuple(weighs.get(d, 0.05) for d in range(len(ISSUES))))


def _gain(voter: Any, now: dict[int, float], weight: float | None = None) -> float:
    """How the voter judges the move from 0.5 everywhere to `now`; `weight` None is no reaction rule."""
    record = PolicyRecord(then=_moved({}), now=_moved(now))
    if weight is not None:
        record = dataclasses.replace(record, cut_lines=SPENDING_LINES, cut_weight=weight)
    return policy_gain(voter, record)


_CUT_AND_RAISE = {_WELFARE: 0.4, _PUBLIC_SPENDING: 0.6, TAXATION: 0.4}
"""Welfare cut, public spending raised, taxation lowered (no cut of a spending line)."""
_REST = {_PUBLIC_SPENDING: 0.6, TAXATION: 0.4}
"""The same without the cut."""


@pytest.mark.parametrize("wants", [0.9, 0.1])
def test_a_citizen_who_does_not_care_ignores_the_cut_and_judges_the_rest_as_before(wants: float) -> None:
    voter = _voter({_WELFARE: wants, _PUBLIC_SPENDING: 0.9, TAXATION: 0.2}, {_WELFARE: 0.099})
    today = _gain(voter, _CUT_AND_RAISE)
    assert today != _gain(voter, _REST)  # they do judge it, a little, with no reaction rule
    assert _gain(voter, _CUT_AND_RAISE, CUT_WEIGHTS["weak"]) == _gain(voter, _CUT_AND_RAISE, CUT_WEIGHTS["strong"])
    assert _gain(voter, _CUT_AND_RAISE, CUT_WEIGHTS["strong"]) == _gain(voter, _REST)


@pytest.mark.parametrize("wants", [0.9, 0.1])
def test_a_citizen_who_cares_judges_the_cut_as_before_when_weak_and_three_times_when_strong(wants: float) -> None:
    voter = _voter({_WELFARE: wants, _PUBLIC_SPENDING: 0.9}, {_WELFARE: CARES})  # exactly 0.10 cares
    today, rest = _gain(voter, _CUT_AND_RAISE), _gain(voter, _REST)
    assert (today < rest) if wants > 0.5 else (today > rest)  # those who wanted more lose, the others gain
    assert _gain(voter, _CUT_AND_RAISE, CUT_WEIGHTS["weak"]) == pytest.approx(today)
    assert _gain(voter, _CUT_AND_RAISE, CUT_WEIGHTS["strong"]) == pytest.approx(rest + 3 * (today - rest))


def test_of_two_cuts_only_the_one_the_citizen_cares_about_is_judged() -> None:
    voter = _voter({_WELFARE: 0.9, _EDUCATION: 0.9}, {_WELFARE: 0.2, _EDUCATION: 0.01})
    both = {_WELFARE: 0.4, _EDUCATION: 0.4}
    assert _gain(voter, both, CUT_WEIGHTS["weak"]) == pytest.approx(_gain(voter, {_WELFARE: 0.4}))
    assert _gain(voter, both, CUT_WEIGHTS["strong"]) == pytest.approx(3 * _gain(voter, {_WELFARE: 0.4}))


@pytest.mark.parametrize("now", [{_WELFARE: 0.6, _EDUCATION: 0.7}, {TAXATION: 0.4}, {TAXATION: 0.6}])
def test_raises_and_taxation_are_judged_as_before(now: dict[int, float]) -> None:
    voter = _voter({_WELFARE: 0.9, TAXATION: 0.1}, {})  # cares about no line
    assert _gain(voter, now, CUT_WEIGHTS["strong"]) == pytest.approx(_gain(voter, now))
    assert _gain(voter, now) != 0.0


@pytest.mark.parametrize(("reaction", "weight"), [("none", None), ("weak", 1.0), ("strong", 3.0)])
def test_both_judged_records_carry_the_reaction_and_only_while_a_budget_runs(reaction: str, weight: float | None) -> None:
    config = load_config()
    config = dataclasses.replace(config, budget=dataclasses.replace(config.budget, cut_reaction=reaction))
    president = SimpleNamespace(citizen_id=1, office=Office.PRESIDENT, party_affiliation=0, press_news=None)
    for start in (_moved({}), None):
        legislature = Legislature(
            policy=_moved(_CUT_AND_RAISE), policy_at_term_start=_moved({}), policy_at_assembly_start=_moved({}),
            budget_start=start,
        )
        governing = engine._governing_record([president], legislature, config=config)  # type: ignore[list-item]
        term = engine._term_policy_record(legislature, config)
        assert governing is not None and term is not None
        expected = (SPENDING_LINES, weight) if start is not None and weight is not None else ((), 1.0)
        for record in (term, governing.policy):
            assert (record.cut_lines, record.cut_weight) == expected


def test_the_reaction_moves_approval_and_the_assembly_vote(tmp_path: Path) -> None:
    """Seed 5 cuts lines from its first year, so the three settings meet cuts at every judgement after it."""
    runs = {}
    for reaction in ("none", "weak", "strong"):
        events, _, _ = _run(_config(tmp_path / reaction, budget=True, cut_reaction=reaction))
        runs[reaction] = {
            "approval": [e["payload"]["approval"] for e in _of(events, "legitimacy_updated")],
            "assembly": [e["payload"]["votes"] for e in _of(events, "legislative_result")],
            "opening": [e for e in events if e["tick"] == 0],
        }
    for reaction in ("weak", "strong"):
        assert runs[reaction]["opening"] == runs["none"]["opening"]  # nothing is judged before a cut
        assert runs[reaction]["approval"] != runs["none"]["approval"]
    assert runs["weak"]["approval"] != runs["strong"]["approval"]
    assert runs["strong"]["assembly"] != runs["none"]["assembly"]


def test_an_unknown_reaction_is_refused_on_load(tmp_path: Path) -> None:
    import yaml

    raw = load_config().raw
    path = tmp_path / "polity.yaml"
    path.write_text(yaml.safe_dump({**raw, "budget": {**raw["budget"], "cut_reaction": "loud"}}), encoding="utf-8")
    with pytest.raises(PolityConfigError, match="cut_reaction"):
        load_config(path)
