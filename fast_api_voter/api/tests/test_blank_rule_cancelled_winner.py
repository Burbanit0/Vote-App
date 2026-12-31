"""A winner the blank rule cancels is named by none of the Laboratoire's workers.

Two candidates at the same far corner: about 43% of the voters cast blank, Blank
wins under some methods, and the two names tie under others.
"""
import pytest

from api.domain.election import workers
from api.domain.election._electorate import _apply_rule_to_entry
from api.engine.utils.blank_vote_rules import BlankVoteRule


def _payload(rule: str) -> dict:
    return {
        "candidates": [{"name": "Alice", "x": 1, "y": 1}, {"name": "Bob", "x": 1, "y": 1}],
        "num_voters": 100,
        "ideology":   "random",
        "seed":       42,
        "blank_vote": {"enabled": True, "rule": rule},
    }


def _cancels(rule: str, winner: str) -> bool:
    """What each rule does here. No route passes majority_required its duel share."""
    return rule == "threshold_30" or (rule == "symbolic" and winner == "Blank")


@pytest.mark.parametrize("rule", [r.value for r in BlankVoteRule])
def test_divergence(rule):
    body, _ = workers._divergence_worker(_payload(rule))
    methods = body["with_blank"]["methods"].values()
    assert any(md["winner"] == "Blank" for md in methods)
    for md in methods:
        cancelled = _cancels(rule, md["winner"])
        assert md["winner_after_rule"] == (None if cancelled else md["winner"])
        if cancelled:
            # The draw that gave the win is not told: nobody was elected.
            assert all(d["place"] != "winner" for d in md["lot_draws"] or [])
    if rule in ("competitive", "majority_required"):
        assert any(md["lot_draws"] for md in methods)


@pytest.mark.parametrize("rule, first_blank_cell", [
    ("symbolic", None), ("competitive", "Blank"),
    ("threshold_30", None), ("majority_required", "Blank"),
])
def test_combined_effects(rule, first_blank_cell):
    body, _ = workers._combined_effects_worker(_payload(rule))
    cells = {(c["blank"], c["campaign"], c["information_model"]): c
             for c in body["combinations"]}
    assert cells[(True, False, False)]["plurality_winner"] == first_blank_cell
    assert cells[(False, False, False)]["plurality_winner"] in ("Alice", "Bob")


@pytest.mark.parametrize("rule", [r.value for r in BlankVoteRule])
def test_campaign_sensitivity(rule):
    body, _ = workers._campaign_sensitivity_worker(_payload(rule))
    for method, stability in body["method_stability"].items():
        last = body["snapshots"][-1]["methods"][method]
        cancelled = _cancels(rule, last["winner"])
        assert last["blank_triggered"] is (cancelled or (
            rule == "competitive" and last["winner"] == "Blank"))
        assert stability["final_winner"] == (None if cancelled else last["winner"])


def test_a_cancelled_winner_keeps_the_runoff_draw_only():
    runoff = {"tied": ["Bob", "Carol"], "picked": "Bob", "place": "runoff"}
    win = {"tied": ["Alice", "Bob"], "picked": "Alice", "place": "winner"}
    entry = {"winner": "Alice", "lot_draws": [runoff, win]}
    _apply_rule_to_entry(entry, 0.4, BlankVoteRule.THRESHOLD_30)
    assert entry["lot_draws"] == [runoff]

    entry = {"winner": "Alice", "lot_draws": [win]}
    _apply_rule_to_entry(entry, 0.2, BlankVoteRule.THRESHOLD_30)
    assert entry["winner_after_rule"] == "Alice" and entry["lot_draws"] == [win]
