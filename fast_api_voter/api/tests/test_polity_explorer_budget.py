"""The budget in the run explorer's data (ADR-053): run_macro's books and votes, and the bankruptcy ending."""
from __future__ import annotations

import dataclasses
import json

import pytest

from api.domain.polity.budget import LINES
from api.domain.polity.explorer_workers import ExplorerContext, list_polity_runs, polity_run_overview
from api.domain.polity.profiles import flagship_config
from api.domain.polity.run_catalog import DEFAULT_RUN_ROOT, RunCache, RunRoot
from api.domain.polity.run_macro import build_macro
from api.domain.polity.run_explorer import RunView
from api.domain.polity.run_polity_simulation import run_simulation
from api.schemas.polity import PolityRunList, PolityRunOverview

_IN_DEBT = 5
"""test_polity_budget's seed: this 60-citizen society goes into debt."""


@pytest.fixture(scope="module")
def context(tmp_path_factory: pytest.TempPathFactory) -> ExplorerContext:
    root = tmp_path_factory.mktemp("budget")
    config = flagship_config(
        engine="deterministic", years=8, population=60, seats=10, seed=_IN_DEBT, output_dir=root, max_batch_replays=0,
        provider=None, workers=1, profile="scenario",
    )
    for name, settings in (("a-budget", {}), ("b-bankrupt", {"bankruptcy_debt": 0.02})):
        run_simulation(dataclasses.replace(config, budget=dataclasses.replace(config.budget, enabled=True, **settings)), run_id=name)
    return ExplorerContext(roots=(RunRoot(label="r", path=root),), max_journal_bytes=10**9, cache=RunCache(2))


def _overviews(context: ExplorerContext) -> dict[str, PolityRunOverview]:
    listed, _ = list_polity_runs(context)
    return {
        run.relative_path: PolityRunOverview.model_validate(polity_run_overview(context, run.key)[0])
        for run in PolityRunList.model_validate(listed).runs
    }


def test_each_year_has_its_books_and_the_vote_says_what_it_would_move(context: ExplorerContext) -> None:
    budget = _overviews(context)["a-budget"].budget
    assert budget is not None and budget.ended is None
    assert budget.lines == list(LINES) and budget.ceiling == 5.0
    assert [b.year for b in budget.books] == list(range(9))
    assert [b.tick for b in budget.books] == [year * 4 for year in range(9)]
    journal = next(context.roots[0].path.glob("a-budget/events.jsonl")).read_text(encoding="utf-8").splitlines()
    booked = [e["payload"] for e in map(json.loads, journal) if e["event_type"] == "budget_status"]
    assert [b.model_dump(include={"spending", "revenue", "interest", "debt"}) for b in budget.books] == booked
    assert budget.books[-1].interest > 0, "this society is in debt, so it pays interest"
    opening = budget.books[0]
    assert (opening.spending, opening.revenue, opening.debt) == (1.0, 1.0, 0.0)
    assert budget.votes, "an assembly and a president are elected within eight years"
    for vote in budget.votes:
        assert vote.tick == (vote.year - 1) * 4
        before, after = budget.books[vote.year - 1], budget.books[vote.year]
        moved = {m.issue: m.after for m in vote.moves} if vote.passed and not vote.blocked else {}
        assert after.levels == [moved.get(issue, level) for issue, level in zip(budget.lines, before.levels)]


def test_a_bankrupt_society_is_said_to_have_ended_in_the_list_and_in_the_run(context: ExplorerContext) -> None:
    listed = {run["relative_path"]: run for run in list_polity_runs(context)[0]["runs"]}
    assert (listed["a-budget"]["ended"], listed["b-bankrupt"]["ended"]) == (None, "bankruptcy")
    assert listed["b-bankrupt"]["ticks_reached"] < listed["b-bankrupt"]["ticks_planned"]
    budget = _overviews(context)["b-bankrupt"].budget
    assert budget is not None and budget.ended is not None
    assert budget.ended.debt > budget.ended.ceiling == budget.ceiling == 0.02
    assert budget.ended.year == budget.books[-1].year and budget.ended.tick == budget.books[-1].tick


def test_a_run_without_a_budget_has_none() -> None:
    view = RunView.load(next(DEFAULT_RUN_ROOT.rglob("events.jsonl")).parent)
    assert build_macro(view.events, 40, view.last_tick).budget is None
