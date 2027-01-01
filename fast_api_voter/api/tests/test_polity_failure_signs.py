"""scripts/polity_failure_signs.py on a hand-made run: who counts as unheard, resigned or satisfied."""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from polity_failure_signs import SIGNS, alarm_rule, read_signs, with_settings  # noqa: E402

from api.domain.polity.config import validate_config  # noqa: E402
from api.domain.polity.profiles import flagship_config  # noqa: E402


def _row(citizen: int, position: float, **extra: str) -> dict[str, object]:
    # the second issue is the citizen's main one: the first is there to be ignored
    return {"year": 22, "citizen_id": citizen, "issue_priorities": [0.2, 0.8], "issue_positions": [0.0, position], **extra}


def test_a_citizen_is_unheard_only_when_far_from_the_law_and_it_has_not_moved_toward_them() -> None:
    events = [{"tick": year * 4, "event_type": "policy_status", "citizen_id": None, "payload": {"policy": [0.9, law]}}
              for year, law in ((14, 0.3), (22, 0.5))]
    rows = [
        _row(0, 1.0),  # far, but the law came 0.2 closer: heard
        _row(1, 0.0, engagement="disengaged"),  # far and the law moved away: resigned
        _row(2, 0.55, engagement="exited"),  # close: satisfied silence
        _row(3, 0.0),  # unheard and still taking part
    ]

    signs = read_signs(events, rows, ticks_per_year=4)

    assert (signs["ignored"], signs["resigned"], signs["satisfied_silence"]) == (0.5, 0.25, 0.25)
    assert (signs["camp_changes"], signs["longest_hold"]) == (0, 0)


def test_turnover_alarms_on_its_own_threshold_and_the_others_on_the_healthy_tail() -> None:
    assert alarm_rule("camp_changes", [5.0, 6.0])(1) and not alarm_rule("camp_changes", [5.0, 6.0])(2)
    above = alarm_rule("ignored", [i / 100 for i in range(101)])
    assert above(0.96) and not above(0.95)


def test_turnover_counts_a_change_of_camp_and_the_longest_hold() -> None:
    def elected(tick: int, who: int) -> dict[str, object]:
        return {"tick": tick, "event_type": "elected", "citizen_id": who, "payload": {"office": "president"}}

    law = [{"tick": year * 4, "event_type": "policy_status", "citizen_id": None, "payload": {"policy": [0.9, 0.5]}} for year in (14, 22)]
    signs = read_signs([elected(0, 1), elected(20, 1), elected(40, 2), *law], [_row(0, 0.5)], ticks_per_year=4)

    assert (signs["camp_changes"], signs["longest_hold"]) == (1, 2)


def test_each_damage_changes_the_one_setting_the_document_names() -> None:
    config = flagship_config(engine="deterministic", years=30, population=100, seats=14, seed=1, output_dir=Path("unused"),
                             max_batch_replays=0, provider=None, workers=1, profile="scenario")
    radical, no_law, no_limit = (damage(config) for _, damage in SIGNS.values())

    assert (config.dynamics.radical_step, radical.dynamics.radical_step) == (0.5, 1.5)
    assert no_law.legislation.assembly_majority_ratio == 1.0
    assert (config.institutions.president_term_limit, no_limit.institutions.president_term_limit) == (2, None)


def test_settings_are_set_on_the_profile_before_the_damage(tmp_path: Path) -> None:
    config = flagship_config(engine="deterministic", years=1, population=20, seats=5, seed=1, output_dir=tmp_path,
                             max_batch_replays=0, provider=None, workers=1, profile="scenario")
    ruled = with_settings(config, ["legislation.coalition_discipline=true", "legislation.block_override_ratio=0.6667"])
    assert ruled.legislation.coalition_discipline is True
    assert ruled.legislation.block_override_ratio == 0.6667
    assert dataclasses.replace(ruled, legislation=config.legislation) == config  # nothing else moved
    validate_config(ruled)
    validate_config(SIGNS["2 main issue ignored"][1](ruled))  # the damage must not clash with the override
