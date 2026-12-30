"""run_polity_flagship.py's --threshold and --freeze-amendments (PLAN_BEYOND_CI W2.1/W2.2 item 3)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from api.domain.polity.config import validate_config
from api.domain.polity import profiles

def _config(tmp_path: Path, **overrides: Any) -> Any:
    return profiles.flagship_config(
        engine="llm", years=2, population=50, seats=8, seed=1, output_dir=tmp_path,
        max_batch_replays=0, provider=None, workers=1, profile="exploration", **overrides,
    )


def test_the_knobs_survive_the_exploration_profile_and_validate(tmp_path: Path) -> None:
    plain = _config(tmp_path)
    # The exploration profile turns amendments and regime acts on for the LLM engine...
    assert plain.agents.amendments and plain.regime.enabled
    assert plain.institutions.electoral_threshold == 0.05
    # ...and the experiment's overrides are applied after it, so they stick.
    arm = _config(tmp_path, threshold=0.03, freeze_amendments=True)
    assert arm.institutions.electoral_threshold == 0.03
    assert not arm.agents.amendments and not arm.regime.enabled and arm.constitution.referendum == "never"
    validate_config(arm)  # regime needs amendments: off together, so the config stays legal
    # Everything else is the profile's own.
    assert arm.agents.forum == plain.agents.forum and arm.parties == plain.parties


def test_without_the_knobs_nothing_changes(tmp_path: Path) -> None:
    assert _config(tmp_path, threshold=None, freeze_amendments=False) == _config(tmp_path)


def test_a_threshold_outside_the_articles_range_is_refused(tmp_path: Path) -> None:
    for bad in (3.0, -0.01, 0.2, float("nan")):
        with pytest.raises(ValueError, match="the article allows"):
            _config(tmp_path, threshold=bad)


def test_freezing_also_drops_scripted_amendments(tmp_path: Path) -> None:
    import dataclasses

    from api.domain.polity.config import ScriptedAmendment

    base = _config(tmp_path)
    scripted = dataclasses.replace(base, constitution=dataclasses.replace(
        base.constitution, scripted=(ScriptedAmendment(tick=40, article="institutions.electoral_threshold", value=0.07),),
    ))
    frozen = profiles.experiment_overrides(scripted, threshold=0.03, freeze_amendments=True)
    assert frozen.constitution.scripted == () and frozen.institutions.electoral_threshold == 0.03
    kept = profiles.experiment_overrides(scripted, threshold=0.03, freeze_amendments=False)
    assert len(kept.constitution.scripted) == 1  # without the freeze, a scripted amendment is the run's own
    assert (kept.agents.forward_stakes, kept.agents.ambition_goal) == (True, True)
    arm = profiles.experiment_overrides(base, threshold=None, freeze_amendments=False, without=["forward-stakes"])
    assert (arm.agents.forward_stakes, arm.agents.ambition_goal) == (False, True)  # OBS-048: one mechanism off
    with pytest.raises(ValueError, match="nothing to turn off"):  # frozen, there are no stakes to recount
        profiles.experiment_overrides(base, threshold=None, freeze_amendments=True, without=["forward-stakes"])
    with pytest.raises(ValueError, match="one of"):
        profiles.experiment_overrides(base, threshold=None, freeze_amendments=False, without=["forward_stakes"])


def test_without_the_forum_its_shifts_and_party_moves_go_too_and_the_config_validates(tmp_path: Path) -> None:
    base = profiles.flagship_config(
        engine="llm", years=2, population=50, seats=8, seed=1, output_dir=tmp_path,
        max_batch_replays=0, provider=None, workers=1, profile="scenario",
    )
    assert base.agents.forum and base.agents.stance_step > 0 and base.agents.party_moves
    arm = profiles.experiment_overrides(base, threshold=None, freeze_amendments=False, without=["forum"])
    assert (arm.agents.forum, arm.agents.stance_step, arm.agents.party_moves) == (False, 0.0, False)
    assert arm.agents.president and arm.agents.coalition  # OBS-068: only the forum goes
    validate_config(arm)
    with pytest.raises(ValueError, match="nothing to turn off -- it needs the forum"):
        profiles.experiment_overrides(arm, threshold=None, freeze_amendments=False, without=["forum"])
    import dataclasses

    anchored = dataclasses.replace(base, dynamics=dataclasses.replace(base.dynamics, anchor_follow=0.5, persuasion_step=0.1))
    validate_config(anchored)
    kept = profiles.experiment_overrides(anchored, threshold=None, freeze_amendments=False, without=["forum"])
    assert kept.dynamics.anchor_follow == 0.5  # ADR-043: the anchor follows persuasion too, which the forum ablation keeps
    validate_config(kept)
    silent = dataclasses.replace(anchored, dynamics=dataclasses.replace(anchored.dynamics, persuasion_step=0.0))
    dropped = profiles.experiment_overrides(silent, threshold=None, freeze_amendments=False, without=["forum"])
    assert dropped.dynamics.anchor_follow == 0.0  # nothing left for it to follow
    validate_config(dropped)


def test_the_sweep_takes_the_forum_arm(seed_sweep: Any) -> None:
    import argparse

    with pytest.raises(SystemExit) as parsed:  # the choice is checked as it is read, before --help exits cleanly
        seed_sweep.main(["--without", "forum", "--help"])
    assert parsed.value.code == 0

    flags = seed_sweep._run_flags(argparse.Namespace(engine="llm", profile="scenario", threshold=None, thinking_token_budget=None,
                                                     freeze_amendments=False, without=["forum"]))
    assert flags[-2:] == ["--without", "forum"]
    arms = seed_sweep._run_flags(argparse.Namespace(engine="llm", profile="scenario", threshold=None, thinking_token_budget=None,
                                                    freeze_amendments=False, without=[], stakeholders=10, told=True))
    assert arms[-3:] == ["--stakeholders", "10", "--told"]  # ADR-047's arms


def test_the_sweep_passes_the_arms_flags_and_one_directory_holds_one_arm(seed_sweep: Any, tmp_path: Path) -> None:
    import argparse

    sweep = seed_sweep
    args = argparse.Namespace(engine="llm", profile="exploration", threshold=0.03, thinking_token_budget=None, freeze_amendments=True, without=[])
    flags = sweep._run_flags(args)
    assert flags == ["--engine", "llm", "--profile", "exploration", "--threshold", "0.03", "--freeze-amendments"]
    arm = sweep._run_flags(argparse.Namespace(engine="llm", profile="exploration", threshold=None, thinking_token_budget=6144, freeze_amendments=False,
                                              without=["ambition-goal"]))
    assert arm == ["--engine", "llm", "--profile", "exploration", "--thinking-token-budget", "6144", "--without", "ambition-goal"]
    sweep._claim_output_dir(tmp_path, flags)
    sweep._claim_output_dir(tmp_path, flags)  # the same arm resumes
    with pytest.raises(SystemExit, match="use another --output-dir"):
        sweep._claim_output_dir(tmp_path, sweep._run_flags(argparse.Namespace(
            engine="llm", profile="exploration", threshold=0.05, thinking_token_budget=None, freeze_amendments=True, without=[])))



def test_the_scenario_profile_hands_the_crowd_to_the_rules_and_keeps_the_agents(tmp_path: Path) -> None:
    """plan-scenarios-v1 step 2."""
    def profiled(profile: str, engine: str = "llm") -> Any:
        return profiles.flagship_config(
            engine=engine, years=2, population=50, seats=8, seed=1, output_dir=tmp_path,
            max_batch_replays=0, provider=None, workers=1, profile=profile,
        )

    explored, scenario = profiled("exploration"), profiled("scenario")
    assert explored.llm.crowd and explored.agents.forum_size == 30 and explored.dynamics.drift_std == 0.0
    assert not scenario.llm.crowd and scenario.vote.mode == "utility"
    assert scenario.agents.forum_size == 10 and scenario.dynamics.drift_std == 0.18
    assert scenario.dynamics.radical_step == 0.5 and scenario.dynamics.anger_narrows_bound == 0.3 and explored.dynamics.radical_step == 0.0
    assert scenario.citizens.replacement_per_year == 0.03 and scenario.citizens.newcomer_spread == 0.35
    assert not scenario.citizens.static_population and explored.citizens.replacement_per_year == 0.0
    assert scenario.vote.economic_voting == 0.3 and explored.vote.economic_voting == 0.0 and scenario.events.scripted == ()  # ADR-038
    # ADR-039: the twin's indifference cost; the model engine keeps its own
    assert scenario.vote.turnout_cost == explored.vote.turnout_cost == profiles.LLM_TURNOUT_COST
    assert profiled("scenario", "deterministic").vote.turnout_cost == 0.02 and profiled("exploration", "deterministic").vote.turnout_cost == 0.0
    assert scenario.agents.president and scenario.agents.nominees and scenario.agents.forum and scenario.agents.coalition
    assert scenario.legitimacy == explored.legitimacy and scenario.emotions == explored.emotions
    validate_config(scenario)
    twin = profiled("scenario", engine="deterministic")
    assert not twin.llm.enabled and not twin.agents.president and twin.dynamics.drift_std == 0.18
    # ADR-046: the model journalist and its readers' reactions run where a model president does, never on the twin
    assert {name: getattr(scenario.vote, name) for name in profiles.PRESS} == profiles.PRESS and scenario.vote.press_editor == "journalist"
    assert not any(vote.press_editor or vote.press_reach for vote in (twin.vote, explored.vote))
    # ADR-048: the coalition rules run on the twin only, a model president is not told them
    assert twin.legislation.coalition_discipline and twin.legislation.block_override_ratio == 2 / 3
    assert scenario.legislation == explored.legislation and not scenario.legislation.coalition_discipline
    validate_config(twin)
    # ADR-043: persuasion stays off (no step adopted once its fault was fixed)
    assert scenario.dynamics.persuasion_step == twin.dynamics.persuasion_step == explored.dynamics.persuasion_step == 0.0
    validate_config(twin)
    assert tuple(profiles.PROFILES) == ("flagship", "exploration", "scenario")
    # A flag outranks the profile, and the contradiction is refused rather than rewritten.
    from api.domain.polity.config import PolityConfigError

    contradiction = profiles.flagship_config(
        engine="llm", years=2, population=50, seats=8, seed=1, output_dir=tmp_path,
        max_batch_replays=0, provider=None, workers=1, profile="scenario", vote_mode="llm",
    )
    assert contradiction.vote.mode == "llm"
    with pytest.raises(PolityConfigError, match="vote.mode: utility"):  # the crowd rule and the economic-voting rule both name it
        validate_config(contradiction)


def test_the_scenario_profile_is_a_command_line_choice(flagship: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    monkeypatch.setattr(flagship, "run_flagship", lambda **kwargs: seen.append(kwargs["profile"]))
    monkeypatch.setattr(flagship.signal, "signal", lambda *_: None)
    flagship.main(["--profile", "scenario", "--output-dir", str(tmp_path), "--years", "1", "--population", "10", "--seats", "3"])
    assert seen == ["scenario"]
