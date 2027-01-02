"""api.domain.polity.legitimacy — §7's L(t): deterministic enclave #2 (§7.2).

```
L(t) = decay * L(t-1) + support(t) - ecart(t)
L0   = f(mandate strength)
```

support(t) := (1-decay)*m is the roadmap's own resolution of the design
doc's admitted gap (m = mandate_strength). f is the identity
(initial_legitimacy) -- the only choice under which update_legitimacy,
applied every tick with no special-casing (including the election tick
itself), keeps L(t) == m for a term with no petitions/mobilization/won
confidence votes: L(t-1)=m is already a fixed point of
L(t) = decay*L(t-1) + (1-decay)*m.

`m` is NOT fixed for the whole term as originally shipped (v4) -- §7.1's own
admitted gap ("support(t) reste a definir operationnellement ... bloquant
pour v4", shipped without it regardless) is closed as of 2026-09-11: a WON
confidence vote replaces the officeholder's own `mandate_strength` with that
vote's `keep_ratio` (run_polity_simulation.py's own accountability phase,
step 5), the freshest available measurement of the same quantity. `m` still
starts, and stays, exactly at the election-time value for any term with no
confidence vote -- this only ever revises it upward or downward toward a
demonstrated result, never invents one.

Maps onto §7bis.7's per-tick sequencing as steps 4 and 6 only:
1. mandate_deviation                            -- Lot 2
2. awakening gate -> pressure_action             -- Lot 4
3. aggregate petition_pressure/street_pressure   -- Lot 4/5
4. compose_ecart, then update_legitimacy         -- THIS LOT
5. petition signature threshold check            -- Lot 5
6. crosses_floor (§7.2 hard recall)              -- THIS LOT (floor half only;
                                                     Lot 5 adds the
                                                     floor-beats-petition
                                                     priority interaction)
7. representative sees street_pressure(t) next tick -- Lot 6

Since petition_pressure/street_pressure don't exist yet, this lot's only
call site passes literal 0.0 for both. ecart's third, optional term
(passive_erosion_weight * mandate_deviation) IS real this lot -- Lot 2's
mandate_deviation already exists, and the shipped default
(passive_erosion_weight: 0.0) keeps it inert either way.
"""
from __future__ import annotations

from collections.abc import Sequence

from api.domain.polity.citizen import Citizen
from api.domain.polity.config import LegitimacyConfig, VoteConfig
from api.domain.polity.press_story import NewsStory
from api.domain.polity.simple_rules import IncumbentRecord, PolicyRecord, ballot_ranks_above_blank, candidate_utility


def mandate_strength(ballots: list[list[str]], winner_label: str) -> float:
    """m: fraction of cast ballots ranking `winner_label` above blank --
    method-agnostic across all 13 RANKED_METHODS (run_simulation's own
    top-of-function guard already excludes score-based methods, whose
    ballots aren't list[str])."""
    if not ballots:
        raise ValueError("mandate_strength requires at least one ballot")
    above = sum(1 for ballot in ballots if ballot_ranks_above_blank(ballot, winner_label))
    return above / len(ballots)


def approval(
    citizens: Sequence[Citizen], president: Citizen, vote: VoteConfig, policy: PolicyRecord | None = None,
    *, press_gap: float = 0.0, press_seed: int = 0, story: NewsStory | None = None,
) -> float:
    """The share of `approvers`."""
    approving = approvers(citizens, president, vote, policy, press_gap=press_gap, press_seed=press_seed, story=story)
    return sum(approving) / len(citizens)


def approvers(
    citizens: Sequence[Citizen], president: Citizen, vote: VoteConfig, policy: PolicyRecord | None = None,
    *, press_gap: float = 0.0, press_seed: int = 0, story: NewsStory | None = None,
) -> list[bool]:
    """support(t) measured between elections, citizen by citizen: whether each one's utility ballot
    would rank the president above blank, judged on their conduct in office (the revealed
    position, not the pledge) and on the policy of their term. The record term is left
    out -- the record is 2L-1, and L is what this feeds. ADR-046: a reader of the press (`vote.press_reach`) also loses
    `press_weight` x `press_gap`, the president's pledge gap, which the caller computes,
    and judges the standing `story`."""
    judged = IncumbentRecord(
        citizen_id=president.citizen_id, party=president.party_affiliation, record=0.0, policy=policy,
        press_gap=press_gap, press_seed=press_seed, story=story,
    )
    return [
        candidate_utility(voter, president, vote, judged, platform=president.revealed_position) >= -voter.blank_threshold
        for voter in citizens
    ]


def initial_legitimacy(strength: float) -> float:
    """L0 = f(mandate strength); f = identity (see module docstring for why
    this is the only choice making L(t) == m the whole term). Kept a named
    function so a later revision can change f in one place."""
    return strength


def compose_ecart(
    petition_pressure: float,
    street_pressure: float,
    deviation: float,
    *,
    petition_weight: float,
    street_weight: float,
    passive_erosion_weight: float,
) -> float:
    """§7bis.6: ecart(t) = w_pet*petition_pressure + w_mob*street_pressure
    + passive_erosion_weight*deviation. Plain floats, not config objects --
    the three weights live in three different config sections
    (petition.weight_in_ecart, street_pressure.weight_in_ecart,
    legitimacy.passive_erosion_weight)."""
    return (
        petition_weight * petition_pressure
        + street_weight * street_pressure
        + passive_erosion_weight * deviation
    )


def support_strength(mandate: float, approval_share: float | None, config: LegitimacyConfig) -> float:
    """m for update_legitimacy: the mandate, blended with approval by `approval_weight`
    (0 is the mandate alone, as before approval existed)."""
    if approval_share is None:
        return mandate
    return (1.0 - config.approval_weight) * mandate + config.approval_weight * approval_share


def update_legitimacy(previous: float, strength: float, ecart: float, config: LegitimacyConfig) -> float:
    """L(t) = decay*L(t-1) + (1-decay)*m - ecart(t), clamped to [0, 1]; with `pressure_like_support`
    (ADR-025), L(t) = decay*L(t-1) + (1-decay)*(m - ecart(t)), so a steady pressure costs what it says."""
    pressure = (1.0 - config.decay) * ecart if config.pressure_like_support else ecart
    updated = config.decay * previous + (1.0 - config.decay) * strength - pressure
    return max(0.0, min(1.0, updated))


def crosses_floor(legitimacy: float, config: LegitimacyConfig) -> bool:
    """§7.2: strict `<` -- with recall_floor: 0.0 and update_legitimacy's
    [0,1] clamp, this provably never fires (the isolation switch the
    headline "flat at m" test uses to separate that claim from recall)."""
    return legitimacy < config.recall_floor
