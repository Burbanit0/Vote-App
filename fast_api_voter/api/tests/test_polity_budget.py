"""ADR-053, PR 1 of docs/plan/polity/budget.md: the budget's money and its journal."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from api.domain.polity.agents import ISSUES
from api.domain.polity.budget import SPENDING_LINES, TAXATION, year_budget
from api.domain.polity.checkpoint import config_hash, load_checkpoint
from api.domain.polity.config import BudgetConfig, PolityConfig, PolityConfigError, load_config, validate_config
from api.domain.polity.profiles import PROFILE_VERSIONS, flagship_config
from api.domain.polity.run_polity_simulation import run_simulation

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
    "setting", ["committed_share", "tax_weight", "interest_rate", "interest_per_year_of_debt"],
)
def test_a_setting_outside_its_range_is_refused_on_load(setting: str, tmp_path: Path) -> None:
    import yaml

    raw = load_config().raw
    for wrong in (-0.1, 1.5):
        path = tmp_path / "polity.yaml"
        path.write_text(yaml.safe_dump({**raw, "budget": {**raw["budget"], setting: wrong}}), encoding="utf-8")
        with pytest.raises(PolityConfigError, match=setting):
            load_config(path)


def _config(tmp_path: Path, *, budget: bool, engine: str = "deterministic", years: int = 8, **settings: Any) -> PolityConfig:
    config = flagship_config(
        engine=engine, years=years, population=60, seats=10, seed=2, output_dir=tmp_path, max_batch_replays=0,
        provider=None, workers=1, profile="scenario",
    )
    return dataclasses.replace(config, budget=dataclasses.replace(config.budget, enabled=budget, **settings))


@pytest.mark.parametrize("profile", sorted(PROFILE_VERSIONS))
@pytest.mark.parametrize("engine", ["deterministic", "llm"])
def test_no_profile_turns_it_on(profile: str, engine: str, tmp_path: Path) -> None:
    config = flagship_config(
        engine=engine, years=2, population=50, seats=8, seed=1, output_dir=tmp_path, max_batch_replays=0,
        provider=None, workers=1, profile=profile,
    )
    assert not config.budget.enabled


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


def _run(config: PolityConfig, run_id: str = "r", **kwargs: Any) -> tuple[list[dict[str, Any]], dict[str, Any], str]:
    """(journal, checkpoint, snapshots) of one run."""
    directory = run_simulation(config, run_id=run_id, **kwargs).parent
    return (
        [json.loads(line) for line in (directory / "events.jsonl").read_text(encoding="utf-8").splitlines()],
        json.loads((directory / "checkpoint.json").read_text(encoding="utf-8")),
        (directory / "snapshots.jsonl").read_text(encoding="utf-8"),
    )


def _society(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The journal without the budget's records, and without the ids their lines shift."""
    return [{k: v for k, v in e.items() if k != "event_id"} for e in events if e["event_type"] != "budget_status"]


def test_on_the_society_is_the_same_and_the_books_are_the_formulas(tmp_path: Path) -> None:
    off_events, off_checkpoint, off_snapshots = _run(_config(tmp_path / "off", budget=False))
    on_events, on_checkpoint, on_snapshots = _run(_config(tmp_path / "on", budget=True))

    assert not any(e["event_type"] == "budget_status" for e in off_events)
    assert not {"budget_start", "debt"} & set(off_checkpoint["legislature"])
    assert _society(on_events) == _society(off_events)
    assert on_snapshots == off_snapshots
    books = on_checkpoint["legislature"]
    for checkpoint in (off_checkpoint, on_checkpoint):
        del checkpoint["config_hash"], checkpoint["next_event_id"]
    start, debt = books.pop("budget_start"), books.pop("debt")
    assert on_checkpoint == off_checkpoint

    ledger = [e for e in on_events if e["event_type"] == "budget_status"]
    policies = [e for e in on_events if e["event_type"] == "policy_status"]
    assert [e["tick"] for e in ledger] == [e["tick"] for e in policies] == list(range(0, 33, 4))  # the run's last tick opens a year too
    assert any(e["payload"]["policy"] != start for e in policies), "no law moved policy: nothing was tested"
    assert start == policies[0]["payload"]["policy"]
    owed = 0.0
    for entry, policy in zip(ledger, policies):
        expected = year_budget(policy["payload"]["policy"], start, owed, _PAGE)
        assert entry["payload"] == expected._asdict()
        owed = expected.debt
    assert debt == owed != 0.0


@pytest.mark.parametrize("crash_tick", [21, 24])
def test_a_resumed_run_keeps_its_books(crash_tick: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from api.domain.polity import run_polity_simulation as engine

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
    assert held is not None and held.budget_start is not None and held.debt != 0.0

    assert _run(config, resume=True) == whole
