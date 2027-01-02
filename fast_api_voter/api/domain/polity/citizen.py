"""
api.domain.polity.citizen — the unified Citizen entity (Lot 2).

One entity, not separate Voter/Candidate/Party types (design doc §2.1):
role transitions in place as the simulation progresses. This module only
covers the entity shape and deterministic population generation; role
transitions themselves live in simple_rules.py (Lot 6).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

import numpy as np

from api.domain.polity.config import CitizensConfig
from api.domain.polity.press_story import NewsStory


ACTIVE, DISENGAGED, EXITED = "active", "disengaged", "exited"


class Role(str, Enum):
    ELECTOR = "electeur"
    CANDIDATE = "candidat"
    ELECTED = "elu"


class Office(str, Enum):
    NONE = "aucun"
    PRESIDENT = "president"
    DEPUTY = "depute"


_BETA_SPEC_RE = re.compile(r"^beta\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\)$")


def _parse_beta_params(spec: str) -> tuple[float, float]:
    match = _BETA_SPEC_RE.match(spec.strip())
    if not match:
        raise ValueError(f"unsupported distribution spec: {spec!r} (expected 'beta(a, b)')")
    return float(match.group(1)), float(match.group(2))


@dataclass
class Citizen:
    """design doc §2.2. `role`/`office`/`term_end_tick` resolve audit
    blocker A3 (an "élu" can be président or député — two different mandates).
    """

    citizen_id: int
    issue_positions: tuple[float, ...]
    issue_priorities: tuple[float, ...]
    blank_threshold: float
    ambition_score: float
    role: Role = Role.ELECTOR
    office: Office = Office.NONE
    term_end_tick: int | None = None
    party_affiliation: int | None = None
    # DEMARRAGE-polity-v0.md §3.1: unused in v0 (deviation is zero by
    # construction without an LLM) but added now to avoid a schema
    # migration when mandate limits (§6bis.1) and mandate deviation
    # (§7bis.5) activate in v4. In v0, revealed_position is always pinned
    # equal to pledged_platform the moment a candidacy is declared.
    mandates_served: int = 0
    # Of mandates_served, the terms won with less than half a term left (a snap win near the calendar's
    # next election): they do not count against the term limit (OBS-041, close to the US 22nd Amendment's
    # rule for a successor). mandates_served itself stays every presidency won, which is what "a former
    # officeholder" reads (declare_candidacy's keep_record).
    short_terms: int = 0
    # ADR-059: the president this citizen approved of at the last approval reading, whose bad results they discount until
    # the next one. None for those who did not approve, and while vote.blame_discount is 0.
    approved_president: int | None = None
    # ADR-049: whether their last presidential win came from outside a party nomination; cleared when a recall
    # calls a snap election.
    won_as_outsider: bool = False
    pledged_platform: tuple[float, ...] | None = None
    revealed_position: tuple[float, ...] | None = None
    # v4 Lot 2: same "add now to avoid a schema migration later" precedent as the
    # fields above. base_threshold is always set to a real drawn value by
    # generate_population; the 0.0 default only exists because five call sites
    # outside this module construct Citizen without it (Lot 4's awakening gate
    # tests must set it explicitly -- 0.0 means "always awake"). legitimacy_capital
    # stays unread until Lot 3's initial_legitimacy/update_legitimacy.
    base_threshold: float = 0.0
    legitimacy_capital: float = 0.0
    # v4 Lot 3: support(t) = (1-decay)*m needs m (mandate strength) to
    # survive independently of legitimacy_capital, which update_legitimacy
    # overwrites every tick. Set once at election by
    # _hold_presidential_election, read every tick thereafter -- never
    # drawn by generate_population, so no RNG-order change.
    mandate_strength: float = 0.0
    # v4 Lot 4 (§7bis.4b): officeholder-scoped, like legitimacy_capital/
    # mandate_strength -- reset to 0.0 at election so a re-elected incumbent
    # doesn't carry over a previous term's accumulated street pressure.
    # Never drawn by generate_population, deliberately unclamped.
    street_pressure: float = 0.0
    # v4 Lot 5 (§7bis.4a): officeholder-scoped petition state -- at most one
    # open petition per target (concurrent_allowed is TRANCHÉ false), so a
    # single nullable "opened_since" tick plus a signer set express it
    # exactly. Reset (including the cooldown) at election by
    # reset_petition_state, never at vacate_office -- a defeated incumbent's
    # stale petition state stays for post-mortem journal legibility, same
    # precedent as pledged_platform/revealed_position not being cleared on a
    # term-end vacate. frozenset() is a legal bare dataclass default (only
    # list/dict/set are rejected); every mutation is a rebind, never
    # in-place, so there is no aliasing hazard between citizens.
    petition_open_since_tick: int | None = None
    petition_signers: frozenset[int] = frozenset()
    petition_cooldown_until_tick: int | None = None
    press_ledger: tuple[tuple[int, int, float], ...] | None = None
    """ADR-046 step 5c: officeholder-scoped, like the petition state: the president's `press_story` figures this holding,
    one (tick, event_id, gap) per tick, oldest first. None unless `vote.press_journalist` is on, and cleared at seating."""
    press_figure: float | None = None
    """ADR-046 step 5c: the gap of the story the journalist last ran about this president, which stands until the next one:
    the ballot, the approval and the briefings read it. None unless `vote.press_journalist` is on, and cleared at seating."""
    press_news: NewsStory | None = None
    """The story the scripted editor last ran while this president sat (`vote.press_editor`), which stands until the next one:
    the winner of an election takes it over."""
    own_priorities: tuple[float, ...] | None = None
    """A press reader's own issue weights while a story has them weigh its issues more (`vote.press_attention`); None when
    `issue_priorities` are their own."""
    # v5 Lot 3 (§8): citizen-level, NOT officeholder-scoped -- unlike
    # street_pressure/legitimacy_capital/petition state, a citizen's own
    # residual awareness of a scandal or economic shock has no natural
    # attachment to whichever officeholder happens to be sitting, so it is
    # NEVER reset at _hold_presidential_election (contrast that function's
    # winner-reset block). Decays purely on events.salience_decay's own
    # schedule (accountability.update_event_salience). Never drawn by
    # generate_population, deliberately unclamped (same reasoning as
    # street_pressure/shock.py's x(t)).
    event_salience: float = 0.0
    # v6b Lot 2 (§6bis.3): sortition-chamber state -- deliberately NOT
    # Office/Role fields (a drawn citizen never holds an elected mandate;
    # see sortition_chamber.py's own docstring). sortition_seat_until_tick
    # is None when not currently seated; sortition_terms_served counts
    # PAST terms (incremented at seating time, not vacate time, mirroring
    # mandates_served's own "count at the start of the term" precedent).
    # Never drawn by generate_population.
    sortition_seat_until_tick: int | None = None
    sortition_terms_served: int = 0
    # v6b Lot 3 (§6bis.3, dt=11): a seated member's own currently-stated position,
    # distinct from issue_positions (the sincere anchor a sortition member never
    # campaigns to diverge from -- there is no pledged_platform to keep or break).
    # Set to issue_positions at each new seating (_run_sortition_rotation) -- a
    # fresh start every term, so a redrawn member (Lot 2's relaxed-pool fallback)
    # never inherits a previous, unrelated term's own drift. Never reset at vacate
    # (stale value has no live reader once sortition_seat_until_tick clears -- same
    # post-mortem-legibility precedent as pledged_platform/revealed_position).
    # Never drawn by generate_population.
    chamber_position: tuple[float, ...] | None = None
    # S4.3 (ADR-012): None while untracked -- dynamics.enabled / emotions.enabled off, the
    # shipped control arm -- so a static run's checkpoints and snapshots are unchanged.
    # latent_factors is where this citizen's two latent factors have moved to (their
    # starting values live in LatentStructure, regenerated from the seed); the three
    # emotions are each in [0, 1].
    latent_factors: tuple[float, ...] | None = None
    # ADR-035: where this citizen's views are drawn back to (Friedkin-Johnsen's anchor) when it is not the
    # one LatentStructure drew at the start: a newcomer's, set when a generation replaces their slot, or (ADR-032 D,
    # dynamics.anchor_follow > 0) a citizen's whose forum stance shift moved it. None for everyone else, whose
    # anchor is the structure's row for their id. So it marks a newcomer only while anchor_follow is 0.
    anchor_factors: tuple[float, ...] | None = None
    anger: float | None = None
    anxiety: float | None = None
    enthusiasm: float | None = None
    # ADR-021: None while untracked (emotions.disengage_anger 0), which reads as "active".
    engagement: str | None = None

    @property
    def engaged(self) -> bool:
        """Votes and signs petitions: neither disengaged nor exited."""
        return self.engagement in (None, ACTIVE)


# plan-distribution-positions-seeds.md, Phase 1 (2026-08-25): position_dist
# is uniform's only alternative, added because a maximally-dispersed
# population (uniform, independent per dimension) has no center of mass a
# single candidate can realistically be close to for a majority of voters —
# root cause of the Blank-wins-outright finding (THEORY.md §10.10). Chosen
# over a plain multi-modal mixture specifically because a mixture would
# presuppose the answer to the question design doc §14.2 says the meso view
# exists to *observe* (do parties converge to a Downsian center, or settle
# into Kollman-Miller-Page polarized equilibria?) — factor scores are drawn
# from a single, unimodal Gaussian, so nothing about the starting population
# forces either outcome; only the correlation structure between issues is
# imposed, addressing the independent-dimensions critique a plain Gaussian
# doesn't. N_FACTORS=2 is not an arbitrary tuning knob: it matches the
# "axe économique / axe sociétal" pair design doc §14.2 already names for
# the meso visualization.
_FACTOR_STRUCTURE_N_FACTORS = 2
_FACTOR_STRUCTURE_FACTOR_STD = 1.0
_FACTOR_STRUCTURE_LOADING_STD = 1.0
_FACTOR_STRUCTURE_NOISE_STD = 0.3

# citizens.orient_issues (ADR-055). Which ends go together is the owner's choice (30 December 2026), not a measured
# fact. One entry per latent axis, economy then society: issue number (agents.ISSUES) -> +1 when its high end belongs
# to the group, -1 when its low end does. Regions (12) and direct democracy (19) are in neither: they stay as drawn.
ISSUE_DIRECTIONS: tuple[dict[int, int], dict[int, int]] = (
    {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 9: 1, 10: 1, 11: 1, 17: 1, 18: 1},
    {5: 1, 6: -1, 7: 1, 8: 1, 13: 1, 14: -1, 15: -1, 16: 1},
)


@dataclass(frozen=True)
class LatentStructure:
    """A factor_structure population's latent model: position(i, j) =
    sigmoid(factors(i) . loadings(j) + residuals(i, j)). `anchors` are every citizen's
    initial factors, row i for citizen_id i. S4.3 moves the factors and keeps loadings and
    residuals, so a citizen's issues stay correlated the way they were drawn."""

    loadings: np.ndarray
    """(issue_count, 2)"""
    anchors: np.ndarray
    """(population_size, 2)"""
    residuals: np.ndarray
    """(population_size, issue_count)"""

    def positions(self, factors: np.ndarray, citizen_ids: Sequence[int] | None = None) -> np.ndarray:
        """Issue positions for factors of shape (population_size, 2), or of one row per citizen_id given."""
        raw = factors @ self.loadings.T + (self.residuals if citizen_ids is None else self.residuals[list(citizen_ids)])
        result: np.ndarray = 1.0 / (1.0 + np.exp(-raw))
        return result


def _orient(loadings: np.ndarray) -> None:
    """Put the larger of each grouped issue's two drawn loadings on its group's axis, pointing to the group's end, and
    the smaller one, sign as drawn, on the other. No magnitude changes, and two issues of one group are then within 90
    degrees of each other: whatever the seed, their latent correlation is never negative."""
    for axis, directions in enumerate(ISSUE_DIRECTIONS):
        for issue, direction in directions.items():
            small, big = sorted(loadings[issue], key=abs)
            loadings[issue, axis], loadings[issue, 1 - axis] = direction * abs(big), small


def _generate_latent_structure(rng: np.random.Generator, n: int, k: int, orient: bool) -> LatentStructure:
    loadings = rng.normal(0.0, _FACTOR_STRUCTURE_LOADING_STD, size=(k, _FACTOR_STRUCTURE_N_FACTORS))
    factors = rng.normal(0.0, _FACTOR_STRUCTURE_FACTOR_STD, size=(n, _FACTOR_STRUCTURE_N_FACTORS))
    noise = rng.normal(0.0, _FACTOR_STRUCTURE_NOISE_STD, size=(n, k))
    if orient:  # after every draw, so the stream is the same either way
        _orient(loadings)
    return LatentStructure(loadings=loadings, anchors=factors, residuals=noise)


def latent_structure(config: CitizensConfig, population_size: int, seed: int) -> LatentStructure:
    """The latent model generate_population drew its positions from, redrawn from the same
    seed: generate_population draws it first, so a fresh generator reproduces it exactly."""
    if config.position_dist != "factor_structure":
        raise ValueError(f"citizens.position_dist {config.position_dist!r} has no latent structure")
    return _generate_latent_structure(
        np.random.default_rng(seed), population_size, config.issue_count, config.orient_issues,
    )


def _generate_factor_structure_positions(rng: np.random.Generator, n: int, k: int, orient: bool = False) -> np.ndarray:
    """Low-rank factor model, sigmoid-squashed into (0, 1): position(i, j) =
    sigmoid(factors(i) . loadings(j) + noise(i, j)). loadings are drawn once
    per population (shared structure every citizen's positions are built
    from — this is what correlates the k issue dimensions, unlike uniform's
    independent per-dimension draw); factors and noise are drawn once per
    citizen. Calibrated (not guessed) against the shipped population_size=100/
    issue_count=20: 0/40 seeds ever let Blank win the two_round runoff, mean
    best-candidate population-wide acceptability 0.712 (stdev 0.054 across
    seeds — comparable in scale to uniform's own seed-to-seed variability,
    not artificially collapsed into a false consensus). Sigmoid, not clipping:
    compresses smoothly into the open interval, no artificial mass exactly at
    0 or 1 the way clipping a Gaussian would produce."""
    structure = _generate_latent_structure(rng, n, k, orient)
    return structure.positions(structure.anchors)


def generate_population(config: CitizensConfig, population_size: int, seed: int) -> list[Citizen]:
    """Deterministic population generation: the same (config, population_size,
    seed) always produces field-for-field identical citizens (Lot 2 test
    contract) — required for the end-to-end reproducibility test (Lot 8)."""
    if config.position_dist not in ("uniform", "factor_structure"):
        raise NotImplementedError(f"citizens.position_dist {config.position_dist!r} not supported in v0")
    if config.priority_dist != "dirichlet":
        raise NotImplementedError(f"citizens.priority_dist {config.priority_dist!r} not supported in v0")

    rng = np.random.default_rng(seed)
    n, k = population_size, config.issue_count

    # Fixed draw order is itself part of the determinism contract: changing
    # it changes every downstream value even at the same seed. The two
    # position_dist branches consume DIFFERENT quantities from rng
    # (factor_structure draws loadings + per-citizen factors + noise, not one
    # flat (n, k) array), so priorities/thresholds/ambitions genuinely differ
    # between position_dist choices at the same seed -- nothing in this
    # codebase requires cross-branch agreement, only that a fixed (config,
    # population_size, seed) always reproduces the same population, which
    # holds independently for each branch.
    if config.position_dist == "uniform":
        positions = rng.uniform(0.0, 1.0, size=(n, k))
    else:
        positions = _generate_factor_structure_positions(rng, n, k, config.orient_issues)
    priorities = rng.dirichlet(np.ones(k), size=n)
    blank_a, blank_b = _parse_beta_params(config.blank_threshold_dist)
    blank_thresholds = rng.beta(blank_a, blank_b, size=n)
    ambition_a, ambition_b = _parse_beta_params(config.ambition_dist)
    ambitions = rng.beta(ambition_a, ambition_b, size=n)
    # v4 Lot 2: appended LAST -- draw order before this point is unchanged, so
    # every pre-existing field stays field-for-field identical at a fixed seed.
    base_a, base_b = _parse_beta_params(config.base_threshold_dist)
    base_thresholds = rng.beta(base_a, base_b, size=n)

    return [
        Citizen(
            citizen_id=i,
            issue_positions=tuple(float(x) for x in positions[i]),
            issue_priorities=tuple(float(x) for x in priorities[i]),
            blank_threshold=float(blank_thresholds[i]),
            ambition_score=float(ambitions[i]),
            base_threshold=float(base_thresholds[i]),
        )
        for i in range(n)
    ]
