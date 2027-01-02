"""
api.domain.polity.config — typed loader for polity_config.yaml (Lot 1).

Single source of truth for every polity institutional parameter (D9 of
audit-precision-plan.md): nothing here is hardcoded elsewhere. Sections that
only activate at a later palier ([v1]..[v8]) are still parsed and structurally
validated so a typo in them fails loudly now rather than silently at the
palier that turns them on — but v0 code only reads the typed sections below.

A malformed file (missing key, wrong type, unknown enum value) raises
PolityConfigError with a message naming the offending path — never a bare
KeyError/TypeError from a caller three frames away.
"""
from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from api.domain.polity.ballot_and_aggregation import RANKED_METHODS
from api.domain.polity.model_profiles import PROFILED_PROVIDERS, PROFILES

_DEFAULT_CONFIG_PATH = Path(__file__).parent / "polity_config.yaml"

_PRESIDENTIAL_METHODS = {
    "plurality", "two_round", "borda", "irv", "coombs", "bucklin",
    "minimax", "schulze", "kemeny_young", "copeland", "nanson", "baldwin",
    "approval", "simple_score", "star", "median", "majority_judgment",
}
_SEAT_ALLOCATIONS = {"dhondt", "sainte_lague", "largest_remainder"}
LEADER_RULES = ("sticker", "aggregator", "hunter", "explorer")
"""ADR-040: the party leaders' rules; `leaders.RULES` is this tuple."""
_ASSEMBLY_MODES = {"party_list", "candidate_multiwinner"}
_COALITION_INITIATORS = {"largest_seats", "largest_votes"}
_COALITION_TIEBREAK_KEYS = {"seats", "votes", "party_id"}
_PARTY_INIT_STRATEGIES = {"kmeans_on_citizens", "random", "manual"}
_LLM_PROVIDERS = {"ollama", "vllm", "api"}
_LLM_SHARDINGS = {"static", "dynamic"}
_LLM_RATIONALE_MODES = {"codes", "free_text", "hybrid"}
_LLM_REPRODUCIBILITY = {"strict", "relaxed"}


class PolityConfigError(ValueError):
    """Raised when polity_config.yaml is missing, malformed, or invalid."""


def _section(raw: dict[str, Any], name: str) -> dict[str, Any]:
    value = raw.get(name)
    if not isinstance(value, dict):
        raise PolityConfigError(f"'{name}': expected a mapping, got {type(value).__name__}")
    return value


def _get(section: dict[str, Any], path: str, key: str, expected: type | tuple[type, ...]) -> Any:
    if key not in section:
        raise PolityConfigError(f"'{path}.{key}': missing required field")
    value = section[key]
    # bool is a subclass of int — reject bool where an int/float was requested.
    if isinstance(expected, type) and expected in (int, float) and isinstance(value, bool):
        raise PolityConfigError(f"'{path}.{key}': expected {expected.__name__}, got bool")
    if not isinstance(value, expected):
        expected_name = (
            expected.__name__ if isinstance(expected, type) else " or ".join(t.__name__ for t in expected)
        )
        raise PolityConfigError(f"'{path}.{key}': expected {expected_name}, got {type(value).__name__}")
    return value


def _get_enum(section: dict[str, Any], path: str, key: str, allowed: set[str]) -> str:
    value = str(_get(section, path, key, str))
    if value not in allowed:
        raise PolityConfigError(f"'{path}.{key}': '{value}' is not one of {sorted(allowed)}")
    return value


def _get_optional_int(section: dict[str, Any], path: str, key: str) -> int | None:
    if key not in section:
        raise PolityConfigError(f"'{path}.{key}': missing required field")
    value = section[key]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolityConfigError(f"'{path}.{key}': expected int or null, got {type(value).__name__}")
    return int(value)


def _get_ratio(section: dict[str, Any], path: str, key: str) -> float:
    """A float or int expected to live in [0, 1] (a threshold or ratio)."""
    value = _get(section, path, key, (int, float))
    ratio = float(value)
    if not 0.0 <= ratio <= 1.0:
        raise PolityConfigError(f"'{path}.{key}': {ratio} is outside the valid range [0, 1]")
    return ratio


def _get_positive_int(section: dict[str, Any], path: str, key: str) -> int:
    value = int(_get(section, path, key, int))
    if value <= 0:
        raise PolityConfigError(f"'{path}.{key}': must be a positive integer, got {value}")
    return value


def _get_nonneg_int(section: dict[str, Any], path: str, key: str) -> int:
    """Unlike _get_positive_int, 0 is legal -- for counts that can
    legitimately be "none" (e.g. llm.max_batch_replays: 0 = no replay,
    v4 Lot 8's shipped default)."""
    value = int(_get(section, path, key, int))
    if value < 0:
        raise PolityConfigError(f"'{path}.{key}': must be a non-negative integer, got {value}")
    return value


def _get_nonneg_float(section: dict[str, Any], path: str, key: str) -> float:
    """Unlike _get_ratio, not bounded to [0, 1] -- for a multiplier or
    weight where only "not negative" is a meaningful floor (e.g.
    candidacy.rupture_distance_multiplier: negative would mean more
    disagreement LOWERS the rupture-candidacy probability, inverting the
    parameter's own intent)."""
    value = _get(section, path, key, (int, float))
    result = float(value)
    if result < 0.0:
        raise PolityConfigError(f"'{path}.{key}': must be non-negative, got {result}")
    return result


@dataclass(frozen=True)
class RunConfig:
    seed: int
    ticks_per_year: int
    duration_years: int
    population_size: int
    run_label: str
    profile: str = "custom"
    """The run profile this config was built under (profiles.py), set by `flagship_config` and not by the YAML:
    'custom' for a config assembled by hand (tests, probes)."""
    profile_version: int = 0
    """That profile's version when the run was built (profiles.PROFILE_VERSIONS); 0 with 'custom'."""

    @property
    def total_ticks(self) -> int:
        return self.ticks_per_year * self.duration_years


@dataclass(frozen=True)
class InstitutionsConfig:
    president_term_years: int
    assembly_term_years: int
    assembly_offset_years: int
    president_term_limit: int | None
    presidential_method: str
    assembly_seats: int
    assembly_mode: str
    seat_allocation: str
    electoral_threshold: float
    blank_vote_enabled: bool
    blank_vote_competitive: bool
    blank_invalidation_threshold: float
    reelection_delay_ticks: int
    reelection_max_attempts: int
    barred_from_immediate_rerun: bool
    snap_election_on_recall: bool
    recalled_barred_from_snap_election: bool
    staggered_election: bool
    presidential_campaign_ticks: int
    legislative_campaign_ticks: int


@dataclass(frozen=True)
class PartiesConfig:
    initial_count: int
    init_strategy: str
    manual_platforms: list[Any]
    birth_enabled: bool
    death_enabled: bool
    coalition_initiator: str
    coalition_tiebreak: tuple[str, ...]
    coalition_majority_ratio: float
    coalition_max_negotiation_rounds: int
    founding_ratio: float = 0.05
    """ADR-018: the share of the citizens whose co-founding a new party needs (`birth_enabled`);
    a party below half of it is dissolved (`death_enabled`). An article."""
    founding_lock_years: float = 1.0
    """ADR-018, amendment 2026-10-21: for this long after a party is founded, its members can
    neither found another nor be swept into another's founding (OBS-052). 0 turns it off."""
    leader_rule: str = "sticker"
    """ADR-040: how every party's leader moves its platform, once a year (`leaders.RULES`): sticker never moves (every
    run before ADR-040), aggregator steps toward its supporters, hunter keeps its heading while its poll share grows,
    explorer polls nearby positions and takes the best. Anything but sticker needs `leader_step` > 0."""
    leader_step: float = 0.0
    """ADR-040: how far a leader moves its platform in a year, Euclidean over the issues (positions run 0 to 1), at most 1."""
    agreement_issues: int = 0
    """ADR-042 option D: when a coalition forms, each partner, most seats first, takes in turn the free issue where its
    platform is farthest from policy, until it owns this many. On a bill, a partner sets aside the issues another partner
    owns that the bill moves toward their owner, and judges the rest as before (it only ever concedes). A law that moves
    an owned issue away from its owner, the owner voting against it, breaks the agreement: the owner leaves, excluded
    until the next legislative election, and the remaining parties form again at once by `form_coalition`'s rule, with a new agreement.
    0 is no agreement. Needs `legislation.enabled` (the bills it binds)."""


@dataclass(frozen=True)
class CitizensConfig:
    issue_count: int
    position_dist: str
    priority_dist: str
    blank_threshold_dist: str
    ambition_dist: str
    base_threshold_dist: str
    static_population: bool
    memory_window_terms: int
    replacement_per_year: float = 0.0
    """ADR-035: the share of ordinary citizens replaced each year, in place (the id, the social ties and the slot's
    idiosyncratic views stay; everything else about the person is new). Office-holders and the sitting chamber are
    exempt. 0 is the static population. Needs `static_population: false` and `dynamics.enabled`."""
    newcomer_spread: float = 0.5
    """ADR-035: the standard deviation, per latent factor, of how far a newcomer's views fall from the average of
    the circle they grew up in (their social ties). Too little and generations collapse toward consensus, too
    much and the population disperses."""
    orient_issues: bool = False
    """ADR-055: the ends the owner grouped (citizen.ISSUE_DIRECTIONS) go together in every run, on the economy and the
    society latent factor. The drawn strengths stay. Needs `position_dist: factor_structure` and the named issues."""


@dataclass(frozen=True)
class CandidacyConfig:
    ambition_threshold: float
    rupture_path_enabled: bool
    rupture_base_probability: float
    rupture_distance_multiplier: float
    rupture_signature_ratio: float
    max_candidates_hard_cap: int
    incumbent_keeps_record: bool = False
    """A former president runs on the position they held in office, not their sincere views."""
    outsider_president_stands: bool = False
    """ADR-049: a sitting president who came in from outside a party nomination stands again on their own, unless
    term-limited or barred."""
    president_step: float = 0.0
    """ADR-049: how far the sitting president moves once a year toward the citizens' mean position, Euclidean over the
    issues like `parties.leader_step`. It needs `incumbent_keeps_record`, so that they are judged and run on it."""


NEWS_JOURNALIST_EDITOR = "journalist"
PRESS_EDITORS = ("", "law_reporter", "watchdog", "placebo", NEWS_JOURNALIST_EDITOR)


@dataclass(frozen=True)
class VoteConfig:
    """S4.1 / D2 (docs/adr/ADR-011-utility-vote-with-turnout.md): how the population votes.

    `mode` "llm" asks vote_cast for every ballot; "utility" builds every ballot with
    simple_rules.utility_ballot and, when the run has a model, asks vote_cast for an
    `audit_fraction` sample of voters, journaled as audit votes and never counted.
    With every weight at zero a utility ballot is build_ranking's sincere ballot."""

    mode: str
    audit_fraction: float
    partisanship: float
    """Utility added to a candidate of the voter's own party."""
    approval: float
    """Weight of the incumbent's record (2 x legitimacy - 1, in [-1, 1]) on the incumbent's utility."""
    approval_party_carryover: float
    """Share of that record carried to another candidate of the incumbent's party."""
    valence: float
    """Weight of a candidate's valence (none is sourced yet: every valence is 0)."""
    turnout_cost: float
    """A voter abstains when their best candidate is within this of the blank ballot (OBS-042)."""
    policy_retrospection: float
    """S4.2 (ADR-009): weight of how far enacted policy moved toward a voter during a
    term, on the judged incumbent and, in legislative elections, the governing parties."""
    strategic_margin: float
    """ADR-024: at a legislative election, how much utility a voter gives up to leave a party the sincere
    vote leaves below the electoral threshold for the best party above it. 0 is the sincere vote."""
    economic_voting: float = 0.0
    """ADR-034: weight of the economy's x(t) at the election on the judged incumbent (and, in legislative
    elections, the governing parties): good times (x > 0) reward them, bad times punish them, the same for every
    voter before ADR-059's discount (sociotropic: the national economy, read at the election, as voters do). It also moves approval, hence
    legitimacy (with `legitimacy.approval_weight` above 0 the economy then persists in legitimacy's moving average).
    Needs `events.economic_shock_enabled` (without it x stays 0) and `vote.mode: utility` (the model's own ballots
    do not read it). Legislative elections judge it only while legislation runs: the governing record is built there."""
    blame_discount: float = 0.0
    """ADR-059: the share of a bad result (the term's policy gain or the economy, when below 0) that a citizen who approved
    of the president at the last approval reading does not hold against them. Good results count in full, and so does the
    record (legitimacy), the press and a scandal. It reaches the president and their party's candidate, not the
    legislative vote. 0 discounts nothing and notes nobody's approval. Rule engine only; needs `vote.mode: utility` and
    `legitimacy.approval_weight` > 0 (the readings that say who approves)."""
    habitual_abstention: float = 0.0
    """ADR-045: the chance that a citizen stays home at a vote for reasons outside politics, at every election and
    recall vote, drawn afresh each tick from a hash of (seed, tick, citizen) so no other draw moves. Without it only
    anger (ADR-021) and indifference (`turnout_cost`) keep anyone home, and a president nobody resents brings turnout
    toward 1. 0 keeps everyone who is engaged voting."""
    blank_return_gave_up: float = 0.0
    """ADR-051: the share of the citizens who gave up (ADR-021, `disengaged`) who come back at a presidential election to vote
    blank when nobody on the field is acceptable to them. Each citizen's draw is fixed for the run, from (seed, citizen), so a
    larger share keeps a smaller one's returners. A returner's ballot holds the Blank alone. Nobody returns while the Blank is
    not a choice (`institutions.blank_vote_enabled`). 0 keeps them home. Needs `vote.mode: utility`."""
    blank_return_left: float = 0.0
    """ADR-051: the same share for those who left politics for good (`exited`)."""
    press_reach: float = 0.0
    """ADR-046: the share of citizens who read the press, each fixed for the run by a draw from (seed, citizen). A reader
    is told the distance between the president's pledge and where they now stand, and judges the incumbent by it (`press_weight`),
    in the vote and in the approval that feeds legitimacy. 0 is no press: the vote is exactly as before. Needs
    `vote.mode: utility` and `mandate.enabled`."""
    press_weight: float = 0.0
    """ADR-046: what a reader loses of the incumbent's record per unit of pledge gap (the gap is about 0.1 for a leader
    who drifts to the public median). The CPU test of 2026-12-22 read an effect at 10 (0.3 and 1 did not pass), a penalty ten
    times the record term's own range; it is the experiment's dose, not a calibration. The incumbent's party's candidates
    lose `approval_party_carryover` of it. 0 makes a press with reach inert."""
    press_journalist: bool = False
    """ADR-046 step 5c: the model journalist. Each tick of a term it is shown the term's `press_story` figures and picks the
    one to run. That story's gap stands until the next one, and replaces the live gap wherever the press is read: the ballot,
    the approval that feeds legitimacy, the refusal level and the approval the leaders are told. Needs `vote.press_reach` > 0
    and `llm.enabled`. A call that fails runs this tick's own story."""
    press_editor: str = ""
    """ADR-046 (press-news-attention.md): the script that picks the tick's story ("law_reporter", "watchdog" or "placebo",
    newsroom.py), for the four effects below, or "journalist", the model picking among the year's news (news_journalist.py; needs
    `agents.president`). "" is off. Needs `vote.press_reach` > 0, and replaces `press_journalist`."""
    press_judgement: float = 0.0
    """What a reader's view of whoever is behind the story's bill (or of the president, for a pledge) gains per unit of distance
    the move brings policy closer to the reader, and loses when it takes it farther."""
    press_attention: float = 0.0
    """The share of the weight they do not already hold that the story's issues take in a reader's priorities, split between
    them, until the next story."""
    press_scandal: float = 0.0
    """What a scandal in the news costs the president with a reader, halved for the president's own party."""
    press_opinion: float = 0.0
    """The share of the gap to a bill in the news that a reader closes, once, less the farther they stand and nothing from
    half the scale away. Needs `dynamics.enabled`, which then draws them back."""
    newcomer_uncertainty: float = 0.0
    """ADR-049: how unsure voters are of where a candidate who never held the office stands: the standard deviation of
    their belief, on the issues' 0-to-1 scale. Their distance to that candidate is hypot(distance, this). 0 is off."""


@dataclass(frozen=True)
class LegislationConfig:
    """S4.2 (docs/adr/ADR-009-ordinary-legislation.md): a policy status quo that bills move.

    Every `bill_interval_ticks` the agenda setter -- the president, or the government under
    cohabitation -- drafts a bill moving policy on at most `max_bill_dimensions` issues by at
    most `max_bill_step` each. It passes the assembly with more than
    `assembly_majority_ratio` of seats; under cohabitation the president blocks one that
    moves policy away from them (`cohabitation_block`); the sortition chamber reviews it
    with sortition_chamber.veto_power. Disabled, there is no policy at all."""

    enabled: bool
    bill_interval_ticks: int
    max_bill_dimensions: int
    max_bill_step: float
    assembly_majority_ratio: float
    cohabitation_block: bool
    coalition_discipline: bool = False
    """ADR-048: a coalition partner backs its government's bill unless it moves an issue the partner owns under the
    agreement (ADR-042) away from its platform."""
    block_override_ratio: float = 0.0
    """ADR-048: a bill carried by more than this share of seats cannot be blocked under cohabitation; 0: no override."""


@dataclass(frozen=True)
class BudgetConfig:
    """ADR-053 (docs/plan/polity/budget.md): the money behind the policy in force, booked once a year. Off, there is no
    money at all. Rule engine only. `tax_weight`, `interest_rate` and `interest_per_year_of_debt` are the design page's
    choices, not sourced figures."""

    enabled: bool
    committed_share: float
    """The share of spending the lines cannot move: 0.7 (the owner's; 0.5 and 0.85 are tested too)."""
    tax_weight: float
    """What a rise of taxation brings in, against what a rise of the lines costs: 0.3, at any committed share."""
    interest_rate: float
    """The yearly rate on no debt: 0.02."""
    interest_per_year_of_debt: float
    """Added to the rate per year of budget owed: 0.015, from 3-4 basis points per point of GDP with a budget of 40% of GDP."""
    interest_covered: float
    """The share of the year's interest the budget must find on top of its drafter's own draft: 0 (none), 0.5 and 1 are tested."""
    cohabitation_block: bool
    """Under cohabitation the president may block the yearly budget, as a bill. Off by default; on in the scenario profile's rule runs."""
    cut_reaction: str
    """Who judges a cut of a spending line: "none" (off), every citizen, as any policy; "weak", only those who put
    simple_rules.CARES or more on the line, as they judge any policy; "strong", only they, and the cut counts three times.
    Raises and taxation are judged as before under all three."""
    bankruptcy_debt: float
    """A debt above this, in years of the starting budget, bankrupts the state and ends the run. 5 (the owner's): 200% of
    GDP with a budget of 40% of GDP."""


@dataclass(frozen=True)
class DynamicsConfig:
    """S4.3 (docs/adr/ADR-012-dynamic-citizens.md): citizens' views move between ticks.

    Friedkin-Johnsen with bounded confidence, on the two latent factors every issue position
    is built from (citizen.LatentStructure). Each update tick a citizen's factors move
    `influence_step` of the way toward the mean of their social-graph neighbours within
    `confidence_bound`, keep `susceptibility` of that and return the rest to where they
    started, then take a `drift_std` Gaussian step. Disabled, the population is static:
    the control arm. Not `citizens.static_population`, which is about births and deaths."""

    enabled: bool
    susceptibility: float
    """Friedkin-Johnsen's lambda: 1 keeps no pull back to a citizen's initial factors."""
    influence_step: float
    """Share of the distance to the neighbours' mean covered in one update."""
    confidence_bound: float
    """Neighbours farther than this in the latent space do not influence."""
    drift_std: float
    """Standard deviation of each factor's idiosyncratic step per update."""
    radical_step: float = 0.0
    """ADR-033: how far a citizen angry at the president steps, per update, along the latent space away from
    the president's factors, scaled by their anger and by the salience events have left them (event_salience
    is event-driven: it rises with each scandal or shock and does not fade between them, so the push starts
    at the first event and does not stop). 0 leaves opinion to the neighbours and the noise. Needs
    `dynamics.enabled`, `emotions.enabled` (anger), `events.enabled` (salience) and `susceptibility` < 1
    (the anchor is what draws a pushed citizen back)."""
    anger_narrows_bound: float = 0.0
    """ADR-033: at anger 1 a citizen's confidence bound is (1 - this) of `confidence_bound`: an angry citizen
    listens only to the like-minded (Deffuant's extremist pull). 0 leaves every bound as it was. Needs
    `dynamics.enabled` and `emotions.enabled`."""
    anchor_follow: float = 0.0
    """ADR-032 option D: the share of a forum stance shift (`agents.stance_step`) that moves the citizen's anchor
    too, so a stance taken in the forum is partly kept instead of being pulled back to where the citizen started.
    0 keeps the anchor where it was. ADR-043's persuasion moves it by the same share. Needs `dynamics.enabled`,
    `susceptibility` < 1 (the anchor is what the dynamics draw a citizen back to; at 1 it is never read) and
    `agents.stance_step` > 0 or `persuasion_step` > 0 (a shift for it to follow)."""
    persuasion_step: float = 0.0
    """ADR-043 option C: on each issue the president agent's turn names, every other citizen closes this share x their
    enthusiasm for the president as they now stand (ADR-012's appraisal, 1 - gap / blank threshold, clamped) of the
    logit gap to the stated position (`opinion_dynamics.persuade`), never past it, exactly for one issue; issues that
    load alike and are pulled apart cancel in part, and a restated issue the others would drag away holds still. The dynamics then pull it back like a forum shift. 0 moves nobody. Needs `dynamics.enabled` (the latent factors it moves) and `agents.president` (the turn)."""


@dataclass(frozen=True)
class EmotionsConfig:
    """S4.3 (ADR-012): anger, anxiety and enthusiasm, each in [0, 1], moving every tick
    `1 - decay` of the way toward their appraisal. Anger toward the sitting president rises
    with how far past a citizen's tolerance the president stands, enthusiasm with how far
    inside it; anxiety with the economy's distance from normal. They lower (anger, anxiety)
    or raise (enthusiasm) the awakening threshold, and anger lowers the tolerance past which
    the deterministic pressure rule acts. Every weight at zero leaves both unchanged."""

    enabled: bool
    decay: float
    awakening_anger: float
    awakening_anxiety: float
    awakening_enthusiasm: float
    mobilization_anger: float
    """At anger 1, the deterministic pressure rule acts past (1 - this) x the blank threshold."""
    disengage_anger: float = 0.0
    """ADR-021: an active citizen whose anger reaches this stops voting and signing petitions
    (disengaged); 0 leaves everyone active."""
    return_anger: float = 0.0
    """A disengaged citizen whose anger falls to this is active again."""
    exit_anger: float = 0.0
    """A citizen whose anger reaches this has exited for good; 0 means nobody exits."""


@dataclass(frozen=True)
class CampaignConfig:
    """v2 increment 4 (campaign_positioning, dt=5) tunables — a nominee's
    LLM-chosen shift away from their sincere position is bounded on both
    axes: how many dimensions it can touch (max_positioning_shifts) and how
    far on each (max_positioning_delta). Enforced in llm_behavior_engine.py's
    validate_positioning_decision, not here -- Pydantic's own schema bound
    is intentionally looser (a structural ceiling), since the real,
    config-driven cap can't be baked into a schema defined at import time."""

    max_positioning_delta: float
    max_positioning_shifts: int
    max_reached: int = 0
    """ADR-023: how many citizens of the chosen audience actually hear a campaign, drawn by lot.
    0 means all of them, which is how campaigning first shipped -- and OBS-036 measured that an
    uncapped campaign reaches most of the electorate, leaving every citizen near single-issue by
    year 8."""
    salience_step: float = 0.0
    """ADR-023: how much of the weight an issue does not already hold a campaign on it takes, for
    the citizens the nominee reaches (`salience.raise_salience`). 0 leaves nobody's priorities
    touched, which is every run before campaigning existed."""
    outsiders: bool = False
    """ADR-056: candidates without a party's nomination are in the vote-intention poll and take the nominees' campaign
    turns. Off, only the parties' nominees are."""


@dataclass(frozen=True)
class LegitimacyConfig:
    """§7 — inactive until v4. `recall_floor_indexed_on_L0` is TRANCHÉ false
    in the design doc (§7.2: a moving floor destroys the external legibility
    the mechanism exists for) — _parse_legitimacy rejects `true` outright,
    the same "parse it so a typo fails loudly, but the feature itself is a
    rejected design, not a pending one" precedent as rupture_path_enabled
    before v1."""

    enabled: bool
    decay: float
    recall_floor: float
    recall_floor_indexed_on_l0: bool
    passive_erosion_weight: float
    approval_weight: float = 0.0
    """Share of support(t) taken from approval (legitimacy.approval) instead of the mandate."""
    pressure_like_support: bool = False
    """ADR-025: pressure enters legitimacy on support's scale, (1 - decay) x (support - pressure), so legitimacy
    settles at support minus pressure; false keeps pressure at full weight, which settles it at support minus
    1 / (1 - decay) times the pressure (ten times at decay 0.9, OBS-047)."""
    floor_calls_vote: bool = False
    """ADR-025: legitimacy under the floor calls a confidence vote instead of recalling; only a lost vote recalls."""


@dataclass(frozen=True)
class PressureMenuConfig:
    """§7bis.2 — the constitutional menu of pressure levers available to
    citizens between elections. §7bis.8: a single 4-modality experimental
    variable (electoral_only / petition-only / mobilization-only / both),
    not two independent booleans -- validated as such in _parse_pressure_menu
    (electoral_only=true forces both levers off)."""

    petition_enabled: bool
    mobilization_enabled: bool
    electoral_only: bool


@dataclass(frozen=True)
class MandateConfig:
    """§7bis.5 — mandate deviation: information, never itself a lever.
    `max_response_delta`/`max_response_shifts` bound representative_response's
    (dt=6) position delta -- deliberately separate fields from
    campaign.max_positioning_delta/max_positioning_shifts: mid-term drift and
    campaign-time strategy are different effects and must stay analytically
    separable, even though the shipped defaults happen to match."""

    enabled: bool
    pledge_scope: str
    pledge_top_k: int
    deviation_metric: str
    deviation_log_threshold: float
    max_response_delta: float
    max_response_shifts: int


@dataclass(frozen=True)
class PetitionConfig:
    """§7bis.4a. `concurrent_allowed` is TRANCHÉ false in v4 (single open
    petition per target -- also removes a wire-schema ambiguity: `act=1
    sign` needs no petition_id field) -- _parse_petition rejects `true`."""

    enabled: bool
    signature_threshold: float
    cooldown_ticks: int
    petition_lifespan_ticks: int
    confidence_vote_format: str
    concurrent_allowed: bool
    weight_in_ecart: float
    confidence_retain_ratio: float = 0.5
    """ADR-031 option C: a confidence vote retains the president only if more than this share of the ballots
    keeps them. 0.5 is ADR-025's rule (recalled when the population is against them); above it, a president a
    majority keeps can lose. In [0.5, 1)."""


@dataclass(frozen=True)
class StreetPressureConfig:
    """§7bis.4b. `weight_in_ecart` + petition.weight_in_ecart must sum to
    1.0 -- validated in load_config, since it's a cross-section rule."""

    enabled: bool
    decay: float
    weight_in_ecart: float
    visible_to_representative: bool


@dataclass(frozen=True)
class AwakeningContextModulation:
    mandate_deviation: bool
    ticks_to_election: bool
    neighbors_acting: bool
    event_salience: bool


@dataclass(frozen=True)
class AwakeningConfig:
    """§7bis.9d — the awakening threshold: a sampling GATE (who gets
    consulted), never itself a decision. `no_consultation_cap` is TRANCHÉ
    true in v4 (§15bis.1: no cap, self-hosted inference means a spike costs
    time, not money) -- _parse_awakening rejects `false`."""

    enabled: bool
    source: str
    context_modulation: AwakeningContextModulation
    modulation_amplitude: float
    no_consultation_cap: bool


@dataclass(frozen=True)
class ScriptedEvent:
    """ADR-034: a crisis the scenario names instead of leaving to the draws: at `tick`, a `scandal` against
    the sitting president, or an `economic_shock` that adds `magnitude` to the economy's x(t) (negative: a
    recession; positive: a boom)."""

    tick: int
    kind: str
    magnitude: float = 0.0


SCRIPTED_EVENT_KINDS = ("scandal", "economic_shock")


@dataclass(frozen=True)
class EventsConfig:
    """§8 — exogenous events (v5). Two independently toggleable
    sub-mechanisms under one master switch: scandal (a Poisson arrival
    process targeting the sitting president) and economic shock (a light
    AR(1) climate variable, population-wide). `enabled` is cross-validated
    in load_config as `scandal_enabled or economic_shock_enabled` -- a
    single derived fact, not a third independently-settable flag, so the
    two sub-toggles can't silently drift from their own master switch the
    way pressure_menu's two flags are guarded against drifting from
    petition.enabled/street_pressure.enabled.

    `scandal_magnitude`/`max_reaction_delta` are v5's own fields, deliberately
    not reused from mandate.max_response_delta or campaign.max_positioning_delta
    -- mid-term mandate drift, campaign-time strategy, and shock reaction are
    three different effects that must stay analytically separable (v4 Lot 6's
    own precedent), even where shipped defaults happen to match.

    `economy_shock_threshold` is the anti-saturation gate (§16.3 style) for
    journaling `economic_shock_tick`, and doubles as the first concrete
    trigger definition for point ouvert n°5 (persona regeneration "après un
    choc économique majeur") -- a partial resolution, not a full one; the
    rest of the persona schema stays open (§9)."""

    enabled: bool
    scandal_enabled: bool
    scandal_rate_per_tick: float
    scandal_magnitude: float
    economic_shock_enabled: bool
    economy_ar1_phi: float
    economy_ar1_sigma: float
    economy_shock_threshold: float
    salience_decay: float
    max_reaction_delta: float
    scripted: tuple[ScriptedEvent, ...] = ()
    """ADR-034: the scenario's own crises, on top of the draws (which are still made, so a schedule never moves the
    random stream). A scripted scandal needs `scandal_enabled`, a scripted economic shock `economic_shock_enabled`."""


@dataclass(frozen=True)
class SocialGraphConfig:
    """§5 — social graph (v6). Feeds `pressure_action`'s (dt=10)
    `neighbors_acting` field and, once
    `awakening.context_modulation.neighbors_acting` is also true (cross-
    validated in load_config), a fourth term in `awakening_threshold`'s
    `f(context)` -- Granovetter-style threshold diffusion read as another
    continuous modulation of the same gate, never a hard rule (§3.3).

    `evolving` (ADR-036, the design doc's §5 "static or evolving?") lets the ties move: each year about a share
    `rewire_per_year` of them is picked, weighted toward the ties whose citizens' views are furthest apart, and one end
    ties to someone else instead, the more likely the nearer that someone's views. It goes with `rewire_per_year` > 0. `homophily` is the strength
    of both pulls (0: rewiring at random). Needs `dynamics.enabled`, which tracks the views."""

    enabled: bool
    topology: str
    mean_degree: int
    rewiring_prob: float
    evolving: bool
    rewire_per_year: float = 0.0
    homophily: float = 0.0


@dataclass(frozen=True)
class SortitionChamberConfig:
    """§6bis.3 — the sortition chamber (v6b), the only 🔴-marked ("most
    open") section in the whole design doc. v6b's own scope is a genuine
    control-group cohort: uniform-random selection, non-renewable short
    terms, structurally immune to every §7bis pressure channel -- compared
    against the elected president's own dt=6 mandate_deviation trajectory
    (§6bis.5's own "groupe de contrôle élu vs tiré-au-sort" framing).

    `veto_power`/`veto_delay_ticks` were parsed but consumed by nothing in v6b --
    point ouvert n°11 needed a lawmaking concept. S4.2 (ADR-009) consumes them: the
    chamber reviews every bill on its first reading, and under suspensive_limited a
    majority against suspends it for veto_delay_ticks before a second assembly reading.

    `selection`/`overlaps_with_assembly`/`renewable` are all TRANCHÉ
    parse-time guards, the same precedent as
    `recall_floor_indexed_on_l0`/`social_graph.evolving`:
    - `selection: stratified_demographic` -- not yet implemented.
    - `overlaps_with_assembly: true` -- legislative "seats" in this
      codebase are a party-level vote-allocation abstraction
      (`legislative_result.payload.seats`); no individual deputy
      `Citizen` is ever tracked (`Office.DEPUTY` is reserved, never
      assigned), so there is no individual legislative membership for a
      sortition seat to overlap with -- `false` is already true by
      construction, and `true` asks for per-deputy tracking that doesn't
      exist.
    - `renewable: true` -- v6b's own selection design is built around
      strict one-shot-ever eligibility (a `Citizen.sortition_terms_served`
      counter, `> 0` meaning permanently ineligible); a `true` value asks
      for a re-eligibility rule this MVP never designs."""

    enabled: bool
    seats: int
    term_years: int
    renewable: bool
    selection: str
    overlaps_with_assembly: bool
    veto_power: str
    veto_delay_ticks: int
    # v6b Lot 3 (§6bis.3, dt=11): the deliberation-shift bound Lot 1 missed reserving --
    # every other position-shift-bearing decision type has one (mandate.max_response_delta/
    # max_response_shifts for dt=6, campaign.max_positioning_delta/max_positioning_shifts for
    # dt=5). Shipped at the same magnitude as mandate.*'s own values so Lot 4's own comparison
    # isolates the effect of pressure-insulation, not a different drift ceiling.
    max_deliberation_delta: float
    max_deliberation_shifts: int


@dataclass(frozen=True)
class JournalConfig:
    enabled: bool
    format: str
    output_dir: str
    index_after_run: bool
    decode_codebook_on_index: bool
    reasons: bool = False
    """ADR-058: journal what each choice was made from (the `wake_check` event and the `why` keys). It records only."""


@dataclass(frozen=True)
class MetricsConfig:
    """§10 — v0's four rows plus v4 Lot 8's six. `platform_convergence`
    ([v2]), `mobilization_nonlinearity` and `polarization` ([v6]) are not
    fields here: indexer.py doesn't implement them, so _parse_metrics
    rejects `true` for any of the three (same TRANCHÉ-guard style as
    legitimacy.recall_floor_indexed_on_L0) rather than silently accepting a
    flag that would produce nothing."""

    effective_parties: bool
    cohabitation_rate: bool
    coalition_lifespan: bool
    mandate_deviation: bool
    lame_duck_deviation_delta: bool
    inaction_rate: bool
    pressure_lever_mix: bool
    petition_success_rate: bool
    stance_distribution: bool


@dataclass(frozen=True)
class LlmConfig:
    """§3/§12 — inactive (enabled=false) until v2's vote_cast increment.
    Typed in full even though most fields are inactive until v2 — config.py's own
    contract is that a typo in a not-yet-active section fails loudly now, not
    silently at activation. (The response cache and the personas of §4.2 and §9 are
    not implemented and have no key here; add one when one is built.)

    max_batch_replays (v4 Lot 8, §3.6.10): extra attempts on a batch
    LlmResponseError, shipped 0 (today's exact behavior -- no replay).
    See llm_behavior_engine._complete_and_decode_with_replay.

    recycle_after_n_calls: forces an Ollama model unload+reload (resetting
    llama.cpp's own prompt-cache pool) after this many complete_json calls,
    shipped null (disabled). See OllamaJsonClient's own docstring for the
    measured evidence -- a call reliably degenerates once the cache pool
    approaches its observed capacity, and this stays off by default because
    that capacity was measured for one specific prompt shape, not proven
    general."""

    enabled: bool
    provider: str
    base_url: str
    model: str
    temperature: float
    max_batch_size: int
    batch_sharding: str
    rationale_mode: str
    codebook_version: str
    max_batch_replays: int
    recycle_after_n_calls: int | None
    vote_cast_grammar_invariants: bool
    """S1.2: send vote_cast the grammar that enforces blank=1 <=> empty ranking and the
    ranking length limit (llm_schemas.vote_cast_json_schema). Adopted 2026-09-16, on by
    default: its bake-off A/B removed the blank-with-ranking error with no loss in agreement
    (scripts/bakeoff_request_arms_results.md). It changes vote_cast's request bytes."""
    reproducibility: str
    """S2.1 / D1: "strict" -- one worker, so a run regenerates byte-for-byte from its seed;
    "relaxed" -- parallel decisions within a tick (parallel.intra_run_workers > 1), so a run
    is reproducible by replaying its llm_calls.jsonl (S0.6), not by re-running the seed."""
    thinking_token_budget: int | None
    """S1.3: vLLM's `thinking_token_budget`, sent on `vote_cast` and `chamber_deliberation`
    only (llm_behavior_engine.THINKING_BUDGET_TYPES). Adopted 2026-09-16 at 2048: it lost no
    agreement and halved chamber_deliberation's time, with no truncation. null sends no
    budget. vLLM only -- Ollama has no such field. A llama-server driven by the vLLM
    client gets it under its own name (model_profiles.ModelProfile.budget_field)."""
    crowd: bool = True
    """plan-scenarios-v1 step 2: whether the model decides for the crowd. True: the nine batch
    decisions (candidacy, nomination, positioning, the vote audit, pressure, reactions, chamber
    deliberation, the crowd's coalition and response answers) go to the model, as every run so far.
    False: the rules decide them (simple_rules, the deterministic twin's own) and the model plays
    only the agents (ADR-014: the president, the nominees, the forum, the chamber's amendment votes,
    the party leaders). A run then costs the agents' turns and nothing else. Two things the rules
    have no equivalent of: the staggered campaign (the model declares and nominates it) and the
    president's response to pressure (an agent president answers in their turn): both are refused
    with the crowd off, below. A checkpoint from before this field hashes differently (config_hash):
    a run started before it cannot resume after it."""


@dataclass(frozen=True)
class ParallelConfig:
    intra_run_workers: int


@dataclass(frozen=True)
class Article:
    """One amendable rule of the constitution (ADR-015): a config path, and the values a
    constitution may give it -- a list to choose from, or a numeric range."""

    path: str
    choices: tuple[Any, ...] = ()
    low: float = 0.0
    high: float = 0.0
    integer: bool = False
    summary: str = ""
    """What the rule does, in the words an agent reads."""

    def allows(self, value: Any) -> bool:
        if isinstance(value, bool):
            return False
        if self.choices:
            return value in self.choices
        if not isinstance(value, int if self.integer else (int, float)):
            return False
        return self.low <= value <= self.high


REFERENDUM_MODES = ("never", "petition", "always")

ARTICLES: Mapping[str, Article] = {article.path: article for article in (
    Article("institutions.presidential_method", choices=tuple(sorted(RANKED_METHODS)),
            summary="how the president is elected: the voting method that turns the citizens' ballots into a winner"),
    Article("institutions.president_term_limit", choices=(1, 2, 3, None),
            summary="how many terms one person may serve as president (null: no limit)"),
    Article("institutions.seat_allocation", choices=tuple(sorted(_SEAT_ALLOCATIONS)),
            summary="how the assembly's seats are shared among the parties after a legislative election"),
    Article("institutions.electoral_threshold", low=0.0, high=0.15,
            summary="the share of the vote a party needs to win any seat"),
    Article("institutions.assembly_seats", low=20, high=300, integer=True, summary="the number of seats in the assembly"),
    Article("petition.signature_threshold", low=0.05, high=0.5,
            summary="the share of citizens whose signatures force a confidence vote on the president"),
    Article("legitimacy.recall_floor", low=0.0, high=0.5,
            summary="the legitimacy below which the president is recalled"),
    Article("parties.founding_ratio", low=0.02, high=0.3,
            summary="the share of citizens who must co-found a new party (and half of it keeps a party alive)"),
    Article("constitution.amendment_threshold", low=0.5, high=0.9,
            summary="the share of the chamber that must vote yes to amend the constitution"),
    Article("constitution.referendum", choices=REFERENDUM_MODES,
            summary="whether the citizens vote on a change of voting method the chamber ratified: never, only when "
                    "enough of them petition against it, or always"),
)}
"""The rules a constitution may amend. Each is read at an election, a rotation or a
tick's accountability, never mid-term, so an amendment takes effect the next time the
rule is read and no calendar moves (a term length would need the clock re-anchored)."""


@dataclass(frozen=True)
class ScriptedAmendment:
    tick: int
    article: str
    value: Any


@dataclass(frozen=True)
class ConstitutionConfig:
    scripted: tuple[ScriptedAmendment, ...] = ()
    """Amendments the run makes at fixed ticks, whatever the polity decides: an experiment's
    rule change ("two-round for ten years, then Borda")."""
    amendment_threshold: float = 0.5
    """The share of the chamber that must vote yes -- strictly more than -- to ratify an
    amendment (an article itself, so the polity can change how it changes)."""
    entrenched: Mapping[str, float] = field(default_factory=dict)
    """Articles that need a higher threshold than amendment_threshold, and what it is."""
    referendum: str = "never"
    """ADR-020: whether the citizens confirm a voting-method change the chamber ratified
    (config.REFERENDUM_MODES); an article itself."""


def amended(config: PolityConfig, path: str, value: Any) -> PolityConfig:
    """`config` with one article set to `value`."""
    section, key = path.split(".")
    return dataclasses.replace(config, **{section: dataclasses.replace(getattr(config, section), **{key: value})})


@dataclass(frozen=True)
class AgentsConfig:
    """The agent tier (ADR-014): citizens the model plays in the first person."""

    president: bool
    """The sitting president is an agent: one turn a tick sets their statement and, when the
    agenda is theirs, their bill (replacing representative_response and the formula draft)."""
    nominees: bool = False
    """Presidential nominees are agents: each campaigns in one turn, seeing a vote-intention
    poll (replacing campaign_positioning)."""
    turn_temperature: float = 0.0
    """Sampling temperature of an agent's turn (0: greedy, like every batch decision)."""
    amendments: bool = False
    """The president may propose an amendment, and the sortition chamber's members vote on it,
    each in a turn of their own (ADR-015)."""
    amendment_stakes: bool = False
    """ADR-026: the president's briefing shows what the last elections would have given under other rules --
    the last presidential ballots counted under each voting method, the last legislative votes re-seated
    under each seat rule and threshold. Facts, no advice (C3/C4)."""
    forward_stakes: bool = True
    """ADR-027: the stakes count the ballots the citizens would cast today. False counts the last election's as cast
    (ADR-026's stakes) -- an arm that separates ADR-027 from ADR-028 (OBS-048)."""
    ambition_goal: bool = True
    """ADR-028 as amended: the president's goal is to put their convictions into law (agents.CONVICTION_GOAL), and every
    persona puts its ambition on a scale. False undoes both -- D8's goal, the bare number -- the other arm of OBS-048."""
    forum: bool = False
    """The forum (ADR-016): each tick the sortition chamber's members and the citizens who recently
    launched a petition post, or stay silent, in a turn of their own, and read what their
    neighbours, the president and (for a member) the rest of the chamber posted."""
    forum_size: int = 30
    """At most this many citizens take a forum turn per tick, recent petition launchers first."""
    stance_step: float = 0.0
    """How far, in logit units, a forum turn may move the speaker on one issue (ADR-017). 0: a
    citizen's talk moves nobody. Needs `dynamics.enabled`: it moves the latent factors."""
    coalition: bool = False
    """Each seated party's leader answers the formateur in a turn of their own, round after round
    (ADR-019), instead of the crowd batch `coalition_decision`."""
    party_moves: bool = False
    """A forum turn may join a party, leave to sit as an independent, or found a new one (ADR-018)."""
    stakeholders: int = 0
    """ADR-047: this many ordinary citizens, drawn at tick 0 and kept for the run, each take a turn a tick with a goal the
    institutions decide, the levers of a citizen (petitions, parties, candidacy, a citizen initiative, a private message),
    a record of what they tried and a cost when it fails. 0: none. They take the forum's place, so it must be off."""
    stakeholders_told: bool = False
    """ADR-047's other arm: the stakeholders are also told that the designers want the institutions' gaps found. False
    keeps their prompt neutral (C4): their goal, their levers and their record, no act suggested."""


@dataclass(frozen=True)
class RegimeConfig:
    """ADR-022: the president's extra-legal act, refusing to leave at the end of the last
    term the rules allow. The kernel resolves it, once, with `regime_rng`: success with
    probability logistic(support_weight * (approval - 0.5) + loyalty_weight * (1 - 2 * loyalty)
    - severity_weight * severity). `loyalty` is the share of the state's servants who obey the
    constitution over the president; failure removes the president and bars them for good."""

    enabled: bool = False
    loyalty: float = 0.8
    support_weight: float = 6.0
    loyalty_weight: float = 3.0
    severity_weight: float = 2.0
    severity: float = 0.5


@dataclass(frozen=True)
class PolityConfig:
    """The typed v0 view of polity_config.yaml, plus the full raw mapping
    (`raw`) so a later palier can read its own not-yet-typed section without
    a schema change here."""

    run: RunConfig
    institutions: InstitutionsConfig
    parties: PartiesConfig
    citizens: CitizensConfig
    candidacy: CandidacyConfig
    campaign: CampaignConfig
    vote: VoteConfig
    legislation: LegislationConfig
    budget: BudgetConfig
    dynamics: DynamicsConfig
    emotions: EmotionsConfig
    legitimacy: LegitimacyConfig
    pressure_menu: PressureMenuConfig
    mandate: MandateConfig
    petition: PetitionConfig
    street_pressure: StreetPressureConfig
    awakening: AwakeningConfig
    events: EventsConfig
    social_graph: SocialGraphConfig
    sortition_chamber: SortitionChamberConfig
    journal: JournalConfig
    metrics: MetricsConfig
    llm: LlmConfig
    parallel: ParallelConfig
    agents: AgentsConfig
    constitution: ConstitutionConfig
    raw: dict[str, Any]
    regime: RegimeConfig = field(default_factory=RegimeConfig)


def _parse_run(raw: dict[str, Any]) -> RunConfig:
    s = _section(raw, "run")
    return RunConfig(
        seed=_get(s, "run", "seed", int),
        ticks_per_year=_get_positive_int(s, "run", "ticks_per_year"),
        duration_years=_get_positive_int(s, "run", "duration_years"),
        population_size=_get_positive_int(s, "run", "population_size"),
        run_label=_get(s, "run", "run_label", str),
    )


def _parse_institutions(raw: dict[str, Any]) -> InstitutionsConfig:
    s = _section(raw, "institutions")
    blank_vote_enabled = _get(s, "institutions", "blank_vote_enabled", bool)
    blank_vote_competitive = _get(s, "institutions", "blank_vote_competitive", bool)
    return InstitutionsConfig(
        president_term_years=_get_positive_int(s, "institutions", "president_term_years"),
        assembly_term_years=_get_positive_int(s, "institutions", "assembly_term_years"),
        assembly_offset_years=_get(s, "institutions", "assembly_offset_years", int),
        president_term_limit=_get_optional_int(s, "institutions", "president_term_limit"),
        presidential_method=_get_enum(s, "institutions", "presidential_method", _PRESIDENTIAL_METHODS),
        assembly_seats=_get_positive_int(s, "institutions", "assembly_seats"),
        assembly_mode=_get_enum(s, "institutions", "assembly_mode", _ASSEMBLY_MODES),
        seat_allocation=_get_enum(s, "institutions", "seat_allocation", _SEAT_ALLOCATIONS),
        electoral_threshold=_get_ratio(s, "institutions", "electoral_threshold"),
        blank_vote_enabled=blank_vote_enabled,
        blank_vote_competitive=blank_vote_competitive,
        blank_invalidation_threshold=_get_ratio(s, "institutions", "blank_invalidation_threshold"),
        # v4 Lot 9: was plain _get(..., int) while the field was inert. Under
        # the tick-loop's calendar-suspension design, a value of 0 (or
        # negative) would compute next_tick <= tick, which can never be
        # reached again -- the presidency deadlocks vacant for the rest of
        # the run, silently. Now that this lot makes the field live, a
        # positive value is enforced.
        reelection_delay_ticks=_get_positive_int(s, "institutions", "reelection_delay_ticks"),
        reelection_max_attempts=_get_positive_int(s, "institutions", "reelection_max_attempts"),
        barred_from_immediate_rerun=_get(s, "institutions", "barred_from_immediate_rerun", bool),
        # 2026-09-11 (lets-build-a-solid-spicy-otter.md Track A3): reuses the
        # SAME PendingRerun/reelection_delay_ticks/reelection_max_attempts
        # machinery §6bis.2 already built for blank-vote invalidation --
        # never a second mechanism. §16.3's own event taxonomy reserves
        # `snap_election_triggered` and never wires it; this is that wire.
        # Deliberately does NOT apply barred_from_immediate_rerun to the
        # just-recalled officeholder: that flag's own semantics bar an
        # INVALIDATED election's candidate set, and a recall has no
        # candidate set to bar -- conflating the two would silently change
        # what the flag means for its original caller.
        snap_election_on_recall=_get(s, "institutions", "snap_election_on_recall", bool),
        # D6, 2026-09-13: its own flag, not barred_from_immediate_rerun (see above) -- the
        # recalled president alone is barred, and only from the snap election the recall
        # triggers (observations.md OBS-003).
        recalled_barred_from_snap_election=_get(s, "institutions", "recalled_barred_from_snap_election", bool),
        # Track E, 2026-09-11 (lets-build-a-solid-spicy-otter.md): defaults
        # false, same rollout shape as snap_election_on_recall -- every
        # existing test/run keeps today's atomic declare+nominate+position+
        # vote-in-one-tick behavior unchanged unless this is explicitly
        # turned on. When on, the FIXED CALENDAR's own presidential election
        # (never a PendingRerun -- see InstitutionalClock.is_presidential_
        # declaration_tick/is_presidential_nomination_tick's own docstrings
        # for why reruns/snap elections stay atomic on purpose) splits across
        # three ticks instead of one, which changes RNG draw order and
        # journal shape -- a version boundary, not a bug (§16.3-adjacent:
        # this is a new calendar shape, not a new event taxonomy).
        staggered_election=_get(s, "institutions", "staggered_election", bool),
        # S4.4, 2026-09-13: how many ticks before each election its campaign runs
        # (InstitutionalClock.phase). The presidential window is also where a staggered
        # election declares (its first tick) and nominates (its last).
        presidential_campaign_ticks=_get_nonneg_int(s, "institutions", "presidential_campaign_ticks"),
        legislative_campaign_ticks=_get_nonneg_int(s, "institutions", "legislative_campaign_ticks"),
    )


def _parse_parties(raw: dict[str, Any]) -> PartiesConfig:
    s = _section(raw, "parties")
    tiebreak = _get(s, "parties", "coalition_tiebreak", list)
    if not tiebreak or not all(isinstance(k, str) for k in tiebreak):
        raise PolityConfigError("'parties.coalition_tiebreak': must be a non-empty list of strings")
    unknown = set(tiebreak) - _COALITION_TIEBREAK_KEYS
    if unknown:
        raise PolityConfigError(f"'parties.coalition_tiebreak': unknown key(s) {sorted(unknown)}")
    if len(set(tiebreak)) != len(tiebreak):
        raise PolityConfigError("'parties.coalition_tiebreak': duplicate keys")
    return PartiesConfig(
        initial_count=_get_positive_int(s, "parties", "initial_count"),
        init_strategy=_get_enum(s, "parties", "init_strategy", _PARTY_INIT_STRATEGIES),
        manual_platforms=_get(s, "parties", "manual_platforms", list),
        birth_enabled=_get(s, "parties", "birth_enabled", bool),
        death_enabled=_get(s, "parties", "death_enabled", bool),
        coalition_initiator=_get_enum(s, "parties", "coalition_initiator", _COALITION_INITIATORS),
        coalition_tiebreak=tuple(tiebreak),
        coalition_majority_ratio=_get_ratio(s, "parties", "coalition_majority_ratio"),
        coalition_max_negotiation_rounds=_get_positive_int(s, "parties", "coalition_max_negotiation_rounds"),
        founding_ratio=_get_ratio(s, "parties", "founding_ratio"),
        founding_lock_years=_get_nonneg_float(s, "parties", "founding_lock_years"),
        leader_rule=_get_enum(s, "parties", "leader_rule", set(LEADER_RULES)),
        leader_step=_get_ratio(s, "parties", "leader_step"),
        agreement_issues=_get_nonneg_int(s, "parties", "agreement_issues"),
    )


def _parse_citizens(raw: dict[str, Any]) -> CitizensConfig:
    s = _section(raw, "citizens")
    return CitizensConfig(
        issue_count=_get_positive_int(s, "citizens", "issue_count"),
        position_dist=_get(s, "citizens", "position_dist", str),
        priority_dist=_get(s, "citizens", "priority_dist", str),
        blank_threshold_dist=_get(s, "citizens", "blank_threshold_dist", str),
        ambition_dist=_get(s, "citizens", "ambition_dist", str),
        base_threshold_dist=_get(s, "citizens", "base_threshold_dist", str),
        static_population=_get(s, "citizens", "static_population", bool),
        memory_window_terms=_get(s, "citizens", "memory_window_terms", int),
        replacement_per_year=_get_ratio(s, "citizens", "replacement_per_year"),
        newcomer_spread=_get_nonneg_float(s, "citizens", "newcomer_spread"),
        orient_issues=_get(s, "citizens", "orient_issues", bool),
    )


def _parse_candidacy(raw: dict[str, Any]) -> CandidacyConfig:
    s = _section(raw, "candidacy")
    return CandidacyConfig(
        ambition_threshold=_get_ratio(s, "candidacy", "ambition_threshold"),
        rupture_path_enabled=_get(s, "candidacy", "rupture_path_enabled", bool),
        rupture_base_probability=_get_ratio(s, "candidacy", "rupture_base_probability"),
        rupture_distance_multiplier=_get_nonneg_float(s, "candidacy", "rupture_distance_multiplier"),
        rupture_signature_ratio=_get_ratio(s, "candidacy", "rupture_signature_ratio"),
        max_candidates_hard_cap=_get_positive_int(s, "candidacy", "max_candidates_hard_cap"),
        incumbent_keeps_record=_get(s, "candidacy", "incumbent_keeps_record", bool),
        outsider_president_stands=_get(s, "candidacy", "outsider_president_stands", bool),
        president_step=_get_ratio(s, "candidacy", "president_step"),
    )


ISSUE_COUNT_NAMED = 20
"""How many issues agents.ISSUES names; the agent tier needs every issue named."""

_VOTE_MODES = {"llm", "utility"}


def _parse_vote(raw: dict[str, Any]) -> VoteConfig:
    s = _section(raw, "vote")
    return VoteConfig(
        mode=_get_enum(s, "vote", "mode", _VOTE_MODES),
        audit_fraction=_get_ratio(s, "vote", "audit_fraction"),
        partisanship=_get_nonneg_float(s, "vote", "partisanship"),
        approval=_get_nonneg_float(s, "vote", "approval"),
        approval_party_carryover=_get_ratio(s, "vote", "approval_party_carryover"),
        valence=_get_nonneg_float(s, "vote", "valence"),
        turnout_cost=_get_nonneg_float(s, "vote", "turnout_cost"),
        policy_retrospection=_get_nonneg_float(s, "vote", "policy_retrospection"),
        economic_voting=_get_nonneg_float(s, "vote", "economic_voting"),
        blame_discount=_get_ratio(s, "vote", "blame_discount"),
        strategic_margin=_get_nonneg_float(s, "vote", "strategic_margin"),
        habitual_abstention=_get_ratio(s, "vote", "habitual_abstention"),
        blank_return_gave_up=_get_ratio(s, "vote", "blank_return_gave_up"),
        blank_return_left=_get_ratio(s, "vote", "blank_return_left"),
        press_reach=_get_ratio(s, "vote", "press_reach"),
        press_weight=_get_nonneg_float(s, "vote", "press_weight"),
        press_journalist=_get(s, "vote", "press_journalist", bool),
        press_editor=_get(s, "vote", "press_editor", str),
        press_judgement=_get_nonneg_float(s, "vote", "press_judgement"),
        press_attention=_get_ratio(s, "vote", "press_attention"),
        press_scandal=_get_nonneg_float(s, "vote", "press_scandal"),
        press_opinion=_get_ratio(s, "vote", "press_opinion"),
        newcomer_uncertainty=_get_ratio(s, "vote", "newcomer_uncertainty"),
    )


def _parse_legislation(raw: dict[str, Any]) -> LegislationConfig:
    s = _section(raw, "legislation")
    return LegislationConfig(
        enabled=_get(s, "legislation", "enabled", bool),
        bill_interval_ticks=_get_positive_int(s, "legislation", "bill_interval_ticks"),
        max_bill_dimensions=_get_positive_int(s, "legislation", "max_bill_dimensions"),
        max_bill_step=_get_ratio(s, "legislation", "max_bill_step"),
        assembly_majority_ratio=_get_ratio(s, "legislation", "assembly_majority_ratio"),
        cohabitation_block=_get(s, "legislation", "cohabitation_block", bool),
        coalition_discipline=_get(s, "legislation", "coalition_discipline", bool),
        block_override_ratio=_get_ratio(s, "legislation", "block_override_ratio"),
    )


def _parse_bankruptcy_debt(s: dict[str, Any]) -> float:
    debt = float(_get(s, "budget", "bankruptcy_debt", (int, float)))
    if not 0.0 < debt < math.inf:
        raise PolityConfigError(f"'budget.bankruptcy_debt': must be a positive finite number, got {debt}")
    return debt


def _parse_budget(raw: dict[str, Any]) -> BudgetConfig:
    s = _section(raw, "budget")
    return BudgetConfig(
        enabled=_get(s, "budget", "enabled", bool),
        committed_share=_get_ratio(s, "budget", "committed_share"),
        tax_weight=_get_ratio(s, "budget", "tax_weight"),
        interest_rate=_get_ratio(s, "budget", "interest_rate"),
        interest_per_year_of_debt=_get_ratio(s, "budget", "interest_per_year_of_debt"),
        interest_covered=_get_ratio(s, "budget", "interest_covered"),
        cohabitation_block=_get(s, "budget", "cohabitation_block", bool),
        cut_reaction=_get_enum(s, "budget", "cut_reaction", {"none", "weak", "strong"}),
        bankruptcy_debt=_parse_bankruptcy_debt(s),
    )


def _parse_dynamics(raw: dict[str, Any]) -> DynamicsConfig:
    s = _section(raw, "dynamics")
    return DynamicsConfig(
        enabled=_get(s, "dynamics", "enabled", bool),
        susceptibility=_get_ratio(s, "dynamics", "susceptibility"),
        influence_step=_get_ratio(s, "dynamics", "influence_step"),
        confidence_bound=_get_nonneg_float(s, "dynamics", "confidence_bound"),
        drift_std=_get_nonneg_float(s, "dynamics", "drift_std"),
        radical_step=_get_nonneg_float(s, "dynamics", "radical_step"),
        anger_narrows_bound=_get_ratio(s, "dynamics", "anger_narrows_bound"),
        anchor_follow=_get_ratio(s, "dynamics", "anchor_follow"),
        persuasion_step=_get_ratio(s, "dynamics", "persuasion_step"),
    )


def _parse_regime(raw: dict[str, Any]) -> RegimeConfig:
    s = _section(raw, "regime")
    return RegimeConfig(
        enabled=_get(s, "regime", "enabled", bool),
        loyalty=_get_ratio(s, "regime", "loyalty"),
        support_weight=_get_nonneg_float(s, "regime", "support_weight"),
        loyalty_weight=_get_nonneg_float(s, "regime", "loyalty_weight"),
        severity_weight=_get_nonneg_float(s, "regime", "severity_weight"),
        severity=_get_ratio(s, "regime", "severity"),
    )


def _parse_emotions(raw: dict[str, Any]) -> EmotionsConfig:
    s = _section(raw, "emotions")
    return EmotionsConfig(
        enabled=_get(s, "emotions", "enabled", bool),
        decay=_get_ratio(s, "emotions", "decay"),
        awakening_anger=_get_ratio(s, "emotions", "awakening_anger"),
        awakening_anxiety=_get_ratio(s, "emotions", "awakening_anxiety"),
        awakening_enthusiasm=_get_ratio(s, "emotions", "awakening_enthusiasm"),
        mobilization_anger=_get_ratio(s, "emotions", "mobilization_anger"),
        disengage_anger=_get_ratio(s, "emotions", "disengage_anger"),
        return_anger=_get_ratio(s, "emotions", "return_anger"),
        exit_anger=_get_ratio(s, "emotions", "exit_anger"),
    )


def _parse_campaign(raw: dict[str, Any]) -> CampaignConfig:
    s = _section(raw, "campaign")
    return CampaignConfig(
        max_positioning_delta=_get_ratio(s, "campaign", "max_positioning_delta"),
        max_positioning_shifts=_get_positive_int(s, "campaign", "max_positioning_shifts"),
        salience_step=_get_ratio(s, "campaign", "salience_step"),
        max_reached=_get_nonneg_int(s, "campaign", "max_reached"),
        outsiders=_get(s, "campaign", "outsiders", bool),
    )


def _parse_legitimacy(raw: dict[str, Any]) -> LegitimacyConfig:
    s = _section(raw, "legitimacy")
    if _get(s, "legitimacy", "recall_floor_indexed_on_L0", bool):
        raise PolityConfigError(
            "'legitimacy.recall_floor_indexed_on_L0': true is not supported -- §7.2 is TRANCHÉ, "
            "the recall floor is fixed by design (a moving floor destroys external legibility)"
        )
    return LegitimacyConfig(
        enabled=_get(s, "legitimacy", "enabled", bool),
        decay=_get_ratio(s, "legitimacy", "decay"),
        recall_floor=_get_ratio(s, "legitimacy", "recall_floor"),
        recall_floor_indexed_on_l0=False,
        passive_erosion_weight=_get_ratio(s, "legitimacy", "passive_erosion_weight"),
        approval_weight=_get_ratio(s, "legitimacy", "approval_weight"),
        pressure_like_support=_get(s, "legitimacy", "pressure_like_support", bool),
        floor_calls_vote=_get(s, "legitimacy", "floor_calls_vote", bool),
    )


def _parse_pressure_menu(raw: dict[str, Any]) -> PressureMenuConfig:
    s = _section(raw, "pressure_menu")
    petition_enabled = _get(s, "pressure_menu", "petition_enabled", bool)
    mobilization_enabled = _get(s, "pressure_menu", "mobilization_enabled", bool)
    electoral_only = _get(s, "pressure_menu", "electoral_only", bool)
    return PressureMenuConfig(
        petition_enabled=petition_enabled,
        mobilization_enabled=mobilization_enabled,
        electoral_only=electoral_only,
    )


_MANDATE_PLEDGE_SCOPES = {"top_k_priorities", "full_platform"}
_MANDATE_DEVIATION_METRICS = {"weighted_euclidean"}


def _parse_mandate(raw: dict[str, Any]) -> MandateConfig:
    s = _section(raw, "mandate")
    return MandateConfig(
        enabled=_get(s, "mandate", "enabled", bool),
        pledge_scope=_get_enum(s, "mandate", "pledge_scope", _MANDATE_PLEDGE_SCOPES),
        pledge_top_k=_get_positive_int(s, "mandate", "pledge_top_k"),
        deviation_metric=_get_enum(s, "mandate", "deviation_metric", _MANDATE_DEVIATION_METRICS),
        deviation_log_threshold=_get_ratio(s, "mandate", "deviation_log_threshold"),
        max_response_delta=_get_ratio(s, "mandate", "max_response_delta"),
        max_response_shifts=_get_positive_int(s, "mandate", "max_response_shifts"),
    )


_CONFIDENCE_VOTE_FORMATS = {"binary"}


def _parse_petition(raw: dict[str, Any]) -> PetitionConfig:
    s = _section(raw, "petition")
    if _get(s, "petition", "concurrent_allowed", bool):
        raise PolityConfigError(
            "'petition.concurrent_allowed': true is not supported in v4 -- single open petition "
            "per target only (also keeps act=1 sign unambiguous with no petition_id on the wire)"
        )
    return PetitionConfig(
        enabled=_get(s, "petition", "enabled", bool),
        signature_threshold=_get_ratio(s, "petition", "signature_threshold"),
        cooldown_ticks=_get_positive_int(s, "petition", "cooldown_ticks"),
        petition_lifespan_ticks=_get_positive_int(s, "petition", "petition_lifespan_ticks"),
        confidence_vote_format=_get_enum(s, "petition", "confidence_vote_format", _CONFIDENCE_VOTE_FORMATS),
        concurrent_allowed=False,
        weight_in_ecart=_get_ratio(s, "petition", "weight_in_ecart"),
        confidence_retain_ratio=_get_ratio(s, "petition", "confidence_retain_ratio"),
    )


def _parse_street_pressure(raw: dict[str, Any]) -> StreetPressureConfig:
    s = _section(raw, "street_pressure")
    return StreetPressureConfig(
        enabled=_get(s, "street_pressure", "enabled", bool),
        decay=_get_ratio(s, "street_pressure", "decay"),
        weight_in_ecart=_get_ratio(s, "street_pressure", "weight_in_ecart"),
        visible_to_representative=_get(s, "street_pressure", "visible_to_representative", bool),
    )


_AWAKENING_SOURCES = {"persona_base_threshold"}
_SOCIAL_GRAPH_TOPOLOGIES = {"watts_strogatz", "erdos_renyi", "barabasi_albert"}
_SORTITION_SELECTION_MODES = {"uniform_random", "stratified_demographic"}
_SORTITION_VETO_POWERS = {"suspensive_limited", "consultative_only"}


def _parse_awakening(raw: dict[str, Any]) -> AwakeningConfig:
    s = _section(raw, "awakening")
    modulation = _section(s, "context_modulation")
    if not _get(s, "awakening", "no_consultation_cap", bool):
        raise PolityConfigError(
            "'awakening.no_consultation_cap': false is not supported -- §15bis.1 is TRANCHÉ, no "
            "cap on consultations per tick (self-hosted inference: a spike costs time, not money)"
        )
    return AwakeningConfig(
        enabled=_get(s, "awakening", "enabled", bool),
        source=_get_enum(s, "awakening", "source", _AWAKENING_SOURCES),
        context_modulation=AwakeningContextModulation(
            mandate_deviation=_get(modulation, "awakening.context_modulation", "mandate_deviation", bool),
            ticks_to_election=_get(modulation, "awakening.context_modulation", "ticks_to_election", bool),
            neighbors_acting=_get(modulation, "awakening.context_modulation", "neighbors_acting", bool),
            event_salience=_get(modulation, "awakening.context_modulation", "event_salience", bool),
        ),
        modulation_amplitude=_get_ratio(s, "awakening", "modulation_amplitude"),
        no_consultation_cap=True,
    )


def _parse_events(raw: dict[str, Any]) -> EventsConfig:
    s = _section(raw, "events")
    scandal_enabled = _get(s, "events", "scandal_enabled", bool)
    economic_shock_enabled = _get(s, "events", "economic_shock_enabled", bool)
    enabled = _get(s, "events", "enabled", bool)
    return EventsConfig(
        enabled=enabled,
        scandal_enabled=scandal_enabled,
        scandal_rate_per_tick=_get_ratio(s, "events", "scandal_rate_per_tick"),
        scandal_magnitude=_get_ratio(s, "events", "scandal_magnitude"),
        economic_shock_enabled=economic_shock_enabled,
        economy_ar1_phi=_get_ratio(s, "events", "economy_ar1_phi"),
        economy_ar1_sigma=_get_ratio(s, "events", "economy_ar1_sigma"),
        economy_shock_threshold=_get_ratio(s, "events", "economy_shock_threshold"),
        salience_decay=_get_ratio(s, "events", "salience_decay"),
        max_reaction_delta=_get_ratio(s, "events", "max_reaction_delta"),
        scripted=_parse_scripted_events(s, raw),
    )


def _parse_scripted_events(section: dict[str, Any], raw: dict[str, Any]) -> tuple[ScriptedEvent, ...]:
    """events.scripted: a list of {tick, kind} (a scandal) or {tick, kind, magnitude} (an economic shock), each
    tick inside the run (a crisis after the last tick would silently never happen)."""
    run = _parse_run(raw)
    last_tick = run.duration_years * run.ticks_per_year
    scripted = [
        _parse_scripted_event(entry, f"events.scripted[{i}]", last_tick)
        for i, entry in enumerate(_get(section, "events", "scripted", list))
    ]
    return tuple(sorted(scripted, key=lambda e: (e.tick, e.kind)))


def _scripted_events_problem(config: PolityConfig) -> str | None:
    """ADR-034: the schedule's own invariants, held for a config built in code as for one parsed from YAML (the
    parser checks the same and fails earlier, with the entry's position)."""
    last_tick = config.run.duration_years * config.run.ticks_per_year
    for i, event in enumerate(config.events.scripted):
        where = f"'events.scripted[{i}]'"
        if event.kind not in SCRIPTED_EVENT_KINDS:
            return f"{where}: {event.kind!r} is not one of {SCRIPTED_EVENT_KINDS}"
        if not 0 <= event.tick <= last_tick:
            return f"{where}: tick {event.tick} is outside the run (0..{last_tick}); the crisis would silently never happen"
        if event.kind == "scandal" and event.magnitude != 0:
            return f"{where}: a scandal takes no magnitude"
        if event.kind == "economic_shock" and (event.magnitude == 0 or not math.isfinite(event.magnitude)):
            return f"{where}: an economic_shock needs a finite nonzero magnitude, got {event.magnitude!r}"
    return None


def _parse_scripted_event(entry: Any, where: str, last_tick: int) -> ScriptedEvent:
    if not isinstance(entry, dict) or not {"tick", "kind"} <= set(entry) <= {"tick", "kind", "magnitude"}:
        raise PolityConfigError(f"'{where}': expected a mapping with tick and kind (and magnitude for an economic_shock)")
    if entry["kind"] not in SCRIPTED_EVENT_KINDS:
        raise PolityConfigError(f"'{where}.kind': {entry['kind']!r} is not one of {SCRIPTED_EVENT_KINDS}")
    tick = entry["tick"]
    if isinstance(tick, bool) or not isinstance(tick, int) or not 0 <= tick <= last_tick:
        raise PolityConfigError(f"'{where}.tick': expected a tick in 0..{last_tick} (the run's last), got {tick!r}")
    return ScriptedEvent(tick=tick, kind=entry["kind"], magnitude=_scripted_magnitude(entry["kind"], entry.get("magnitude"), where))


def _scripted_magnitude(kind: str, magnitude: Any, where: str) -> float:
    """A scandal takes none (events.scandal_magnitude sets its salience); an economic shock a nonzero number."""
    if kind == "scandal":
        if magnitude is not None:
            raise PolityConfigError(f"'{where}': a scandal takes no magnitude (events.scandal_magnitude sets its salience)")
        return 0.0
    if isinstance(magnitude, bool) or not isinstance(magnitude, (int, float)) or magnitude == 0 or not math.isfinite(magnitude):
        raise PolityConfigError(f"'{where}.magnitude': an economic_shock needs a finite nonzero number, got {magnitude!r}")
    return float(magnitude)


def _parse_social_graph(raw: dict[str, Any]) -> SocialGraphConfig:
    s = _section(raw, "social_graph")
    return SocialGraphConfig(
        enabled=_get(s, "social_graph", "enabled", bool),
        topology=_get_enum(s, "social_graph", "topology", _SOCIAL_GRAPH_TOPOLOGIES),
        mean_degree=_get_positive_int(s, "social_graph", "mean_degree"),
        rewiring_prob=_get_ratio(s, "social_graph", "rewiring_prob"),
        evolving=_get(s, "social_graph", "evolving", bool),
        rewire_per_year=_get_ratio(s, "social_graph", "rewire_per_year"),
        homophily=_get_nonneg_float(s, "social_graph", "homophily"),
    )


def _parse_sortition_chamber(raw: dict[str, Any]) -> SortitionChamberConfig:
    s = _section(raw, "sortition_chamber")
    selection = _get_enum(s, "sortition_chamber", "selection", _SORTITION_SELECTION_MODES)
    if selection != "uniform_random":
        raise PolityConfigError(
            "'sortition_chamber.selection': 'stratified_demographic' is not supported -- v6b's MVP "
            "only implements uniform_random (§6bis.3)"
        )
    if _get(s, "sortition_chamber", "overlaps_with_assembly", bool):
        raise PolityConfigError(
            "'sortition_chamber.overlaps_with_assembly': true is not supported -- no individual "
            "deputy Citizen is tracked in this codebase (Office.DEPUTY is reserved, never assigned), "
            "so there is no legislative membership to overlap with"
        )
    if _get(s, "sortition_chamber", "renewable", bool):
        raise PolityConfigError(
            "'sortition_chamber.renewable': true is not supported -- v6b's selection design assumes "
            "strict one-shot-ever eligibility (§6bis.3)"
        )
    return SortitionChamberConfig(
        enabled=_get(s, "sortition_chamber", "enabled", bool),
        seats=_get_positive_int(s, "sortition_chamber", "seats"),
        term_years=_get_positive_int(s, "sortition_chamber", "term_years"),
        renewable=False,
        selection="uniform_random",
        overlaps_with_assembly=False,
        veto_power=_get_enum(s, "sortition_chamber", "veto_power", _SORTITION_VETO_POWERS),
        veto_delay_ticks=_get_positive_int(s, "sortition_chamber", "veto_delay_ticks"),
        max_deliberation_delta=_get_ratio(s, "sortition_chamber", "max_deliberation_delta"),
        max_deliberation_shifts=_get_positive_int(s, "sortition_chamber", "max_deliberation_shifts"),
    )


def _parse_journal(raw: dict[str, Any]) -> JournalConfig:
    s = _section(raw, "journal")
    return JournalConfig(
        enabled=_get(s, "journal", "enabled", bool),
        format=_get_enum(s, "journal", "format", {"jsonl", "parquet"}),
        output_dir=_get(s, "journal", "output_dir", str),
        index_after_run=_get(s, "journal", "index_after_run", bool),
        decode_codebook_on_index=_get(s, "journal", "decode_codebook_on_index", bool),
        reasons=_get(s, "journal", "reasons", bool),
    )


def _parse_metrics(raw: dict[str, Any]) -> MetricsConfig:
    s = _section(raw, "metrics")
    for unimplemented_key, palier in (
        ("platform_convergence", "v2"),
        ("mobilization_nonlinearity", "v6"),
        ("polarization", "v6"),
    ):
        if _get(s, "metrics", unimplemented_key, bool):
            raise PolityConfigError(
                f"'metrics.{unimplemented_key}': true is not supported -- indexer.py does not "
                f"implement this [{palier}] metric yet"
            )
    return MetricsConfig(
        effective_parties=_get(s, "metrics", "effective_parties", bool),
        cohabitation_rate=_get(s, "metrics", "cohabitation_rate", bool),
        coalition_lifespan=_get(s, "metrics", "coalition_lifespan", bool),
        mandate_deviation=_get(s, "metrics", "mandate_deviation", bool),
        lame_duck_deviation_delta=_get(s, "metrics", "lame_duck_deviation_delta", bool),
        inaction_rate=_get(s, "metrics", "inaction_rate", bool),
        pressure_lever_mix=_get(s, "metrics", "pressure_lever_mix", bool),
        petition_success_rate=_get(s, "metrics", "petition_success_rate", bool),
        stance_distribution=_get(s, "metrics", "stance_distribution", bool),
    )


def _parse_llm(raw: dict[str, Any]) -> LlmConfig:
    s = _section(raw, "llm")
    enabled = _get(s, "llm", "enabled", bool)

    base_url = _get(s, "llm", "base_url", str)
    if not base_url or not (base_url.startswith("http://") or base_url.startswith("https://")):
        raise PolityConfigError(f"'llm.base_url': must start with http:// or https://, got {base_url!r}")
    base_url = base_url.rstrip("/")

    model = _get(s, "llm", "model", str)
    if ":" not in model or model.endswith(":latest"):
        raise PolityConfigError(
            f"'llm.model': must be pinned to a specific, non-'latest' tag (e.g. 'qwen3:8b'), got {model!r}"
        )

    # Design doc §4.2 (B2): temperature=0 is a hard determinism requirement
    # once the LLM path is actually enabled — reject rather than silently
    # accept a config that would produce irreproducible runs.
    temperature = float(_get(s, "llm", "temperature", (int, float)))

    recycle_after_n_calls = _get_optional_int(s, "llm", "recycle_after_n_calls")
    if recycle_after_n_calls is not None and recycle_after_n_calls <= 0:
        raise PolityConfigError(
            f"'llm.recycle_after_n_calls': must be a positive integer or null, got {recycle_after_n_calls}"
        )

    return LlmConfig(
        enabled=enabled,
        provider=_get_enum(s, "llm", "provider", _LLM_PROVIDERS),
        base_url=base_url,
        model=model,
        temperature=temperature,
        max_batch_size=_get_positive_int(s, "llm", "max_batch_size"),
        batch_sharding=_get_enum(s, "llm", "batch_sharding", _LLM_SHARDINGS),
        rationale_mode=_get_enum(s, "llm", "rationale_mode", _LLM_RATIONALE_MODES),
        codebook_version=_get(s, "llm", "codebook_version", str),
        max_batch_replays=_get_nonneg_int(s, "llm", "max_batch_replays"),
        recycle_after_n_calls=recycle_after_n_calls,
        vote_cast_grammar_invariants=_get(s, "llm", "vote_cast_grammar_invariants", bool),
        reproducibility=_get_enum(s, "llm", "reproducibility", _LLM_REPRODUCIBILITY),
        thinking_token_budget=_thinking_token_budget(s),
        crowd=_get(s, "llm", "crowd", bool),
    )


def _thinking_token_budget(s: dict[str, Any]) -> int | None:
    budget = _get_optional_int(s, "llm", "thinking_token_budget")
    if budget is not None and budget < 1:
        raise PolityConfigError(f"'llm.thinking_token_budget': expected a positive int or null, got {budget}")
    return budget


def _parse_parallel(raw: dict[str, Any]) -> ParallelConfig:
    s = _section(raw, "parallel")
    return ParallelConfig(
        intra_run_workers=_get_positive_int(s, "parallel", "intra_run_workers"),
    )


# Every rule relating two or more settings, in one place (S1.5). Each section parses
# in isolation; these only make sense once the whole config is known -- and they
# must hold for a config built in code with dataclasses.replace, which never passes
# through load_config's parsing. A rule returns its error message, or None.
_CONFIG_RULES: tuple[Callable[[PolityConfig], str | None], ...] = (
    lambda c: (
        f"'petition.confidence_retain_ratio' must be in [0.5, 1), got {c.petition.confidence_retain_ratio} (ADR-031 C): "
        "below one half a president most voters want gone would be kept, and at 1 no vote could retain anyone"
    ) if not 0.5 <= c.petition.confidence_retain_ratio < 1 else None,
    lambda c: (
        "'parallel.intra_run_workers' > 1 requires 'llm.reproducibility: relaxed' (D1, S2.1): parallel "
        "decisions change the server's batches, so such a run is replayable from its call log but "
        "not regenerable from its seed"
    ) if c.llm.enabled and c.parallel.intra_run_workers > 1 and c.llm.reproducibility != "relaxed" else None,
    lambda c: (
        "'parallel.intra_run_workers' > 1 needs 'llm.provider: vllm': Ollama unloads and reloads its "
        "model between calls (llm.recycle_after_n_calls), which parallel calls would interrupt"
    ) if c.llm.enabled and c.parallel.intra_run_workers > 1 and c.llm.provider != "vllm" else None,
    lambda c: (
        f"'llm.thinking_token_budget': expected a positive int or null, got {c.llm.thinking_token_budget}"
    ) if c.llm.thinking_token_budget is not None and c.llm.thinking_token_budget < 1 else None,
    lambda c: (
        "'llm.thinking_token_budget' needs 'llm.provider: vllm' (S1.3): it is a vLLM request field, "
        "which Ollama has no equivalent of -- set it to null for any other provider"
    ) if c.llm.enabled and c.llm.thinking_token_budget is not None and c.llm.provider != "vllm" else None,
    _scripted_events_problem,
    lambda c: (
        "'vote.blank_return_gave_up' and 'vote.blank_return_left' require 'vote.mode: utility' (ADR-051): with mode llm the "
        "model casts every ballot, so no citizen would come back"
    ) if (c.vote.blank_return_gave_up > 0 or c.vote.blank_return_left > 0) and c.vote.mode == "llm" else None,
    lambda c: (
        "'vote.press_weight' must be a finite number (ADR-046)"
    ) if not math.isfinite(c.vote.press_weight) else None,
    lambda c: (
        "'vote.press_reach' > 0 requires 'vote.mode: utility' (ADR-046): the model's own ballots (mode llm) "
        "do not read the incumbent's record, so the press would change nothing"
    ) if c.vote.press_reach > 0 and c.vote.mode != "utility" else None,
    lambda c: (
        "'vote.press_reach' > 0 requires 'mandate.enabled' (ADR-046): without a pledge there is no gap to report"
    ) if c.vote.press_reach > 0 and not c.mandate.enabled else None,
    lambda c: (
        "'vote.press_reach' > 0 requires 'legitimacy.enabled' (ADR-046): the vote judges the incumbent's record only while legitimacy "
        "is tracked, so the press would change nothing"
    ) if c.vote.press_reach > 0 and not c.legitimacy.enabled else None,
    lambda c: (
        "'vote.press_journalist' requires 'vote.press_reach' > 0 (ADR-046): without readers there is nothing to write for"
    ) if c.vote.press_journalist and c.vote.press_reach <= 0 else None,
    lambda c: (
        "'vote.press_journalist' requires 'llm.enabled' (ADR-046): the journalist is a model call"
    ) if c.vote.press_journalist and not c.llm.enabled else None,
    lambda c: (
        f"'vote.press_editor' must be one of {PRESS_EDITORS} (ADR-046)"
    ) if c.vote.press_editor not in PRESS_EDITORS else None,
    lambda c: (
        "'vote.press_editor: journalist' requires 'agents.president' (ADR-046): the journalist is a model that reads what the president's turns moved, issue by issue"
    ) if c.vote.press_editor == NEWS_JOURNALIST_EDITOR and not c.agents.president else None,
    lambda c: (
        "'vote.press_judgement' and 'vote.press_scandal' must be finite numbers (ADR-046)"
    ) if not (math.isfinite(c.vote.press_judgement) and math.isfinite(c.vote.press_scandal)) else None,
    lambda c: (
        "'vote.press_editor' requires 'vote.press_reach' > 0 and not 'vote.press_journalist' (ADR-046): it writes for the "
        "press's readers, in the journalist's place"
    ) if c.vote.press_editor and (c.vote.press_reach <= 0 or c.vote.press_journalist) else None,
    lambda c: (
        "'vote.press_judgement', 'press_attention', 'press_scandal' and 'press_opinion' require 'vote.press_editor' (ADR-046): "
        "without a story they do nothing, silently"
    ) if not c.vote.press_editor and (
        c.vote.press_judgement or c.vote.press_attention or c.vote.press_scandal or c.vote.press_opinion
    ) else None,
    lambda c: (
        "'vote.press_opinion' > 0 requires 'dynamics.enabled' (ADR-046): a reader's views move through their latent factors"
    ) if c.vote.press_opinion and not c.dynamics.enabled else None,
    lambda c: (
        "'vote.press_attention' > 0 cannot be on with 'campaign.salience_step' (ADR-046): a reader goes back to their own "
        "weights at the next story, which would undo what a campaign left"
    ) if c.vote.press_attention and c.campaign.salience_step else None,
    lambda c: (
        "'vote.economic_voting' must be a finite number (ADR-034)"
    ) if not math.isfinite(c.vote.economic_voting) else None,
    lambda c: (
        "'vote.economic_voting' > 0 requires 'vote.mode: utility' (ADR-034): the model's own ballots (mode llm) "
        "do not read the economy, so the weight would be silently inert"
    ) if c.vote.economic_voting > 0 and c.vote.mode != "utility" else None,
    lambda c: (
        "'events.scripted' has a scandal but 'events.scandal_enabled' is false (ADR-034): a disabled mechanism "
        "stays disabled, scripted or not"
    ) if any(e.kind == "scandal" for e in c.events.scripted) and not c.events.scandal_enabled else None,
    lambda c: (
        "'events.scripted' has an economic_shock but 'events.economic_shock_enabled' is false (ADR-034): the economy "
        "would stay frozen at 0"
    ) if any(e.kind == "economic_shock" for e in c.events.scripted) and not c.events.economic_shock_enabled else None,
    lambda c: (
        "'vote.economic_voting' > 0 requires 'events.economic_shock_enabled' (ADR-034): without it the economy "
        "stays at 0 and voters would have nothing to judge"
    ) if c.vote.economic_voting > 0 and not c.events.economic_shock_enabled else None,
    lambda c: (
        "'vote.blame_discount' > 0 cannot be on with 'llm.enabled' (ADR-059): rule engine only, no model is told who "
        "discounts what"
    ) if c.vote.blame_discount and c.llm.enabled else None,
    lambda c: (
        "'vote.blame_discount' > 0 requires 'vote.mode: utility' and 'legitimacy.approval_weight' > 0 (ADR-059): without "
        "an approval reading nobody is known to approve, so nothing would be discounted, silently"
    ) if c.vote.blame_discount and (c.vote.mode != "utility" or not c.legitimacy.approval_weight) else None,
    lambda c: (
        "'vote.blame_discount' > 0 requires a result to discount (ADR-059): 'vote.economic_voting' > 0, or "
        "'vote.policy_retrospection' > 0 with 'legislation.enabled'"
    ) if c.vote.blame_discount and not (
        c.vote.economic_voting > 0 or (c.vote.policy_retrospection and c.legislation.enabled)
    ) else None,
    lambda c: (
        "'citizens.replacement_per_year' > 0 requires 'citizens.static_population: false', 'dynamics.enabled' and "
        "'social_graph.enabled' (ADR-035): newcomers are drawn from their circle's latent factors, which only the "
        "dynamics track, and without a graph every circle is empty and each generation is drawn around the mean"
    ) if c.citizens.replacement_per_year > 0 and (
        c.citizens.static_population or not c.dynamics.enabled or not c.social_graph.enabled
    ) else None,
    lambda c: (
        "'dynamics.anchor_follow' > 0 requires 'dynamics.enabled', 'dynamics.susceptibility' < 1 and 'agents.stance_step' "
        "> 0 or 'dynamics.persuasion_step' > 0 (ADR-032 D): the anchor is what the dynamics draw a citizen back to (at "
        "susceptibility 1 it is never read) and it moves only with a forum stance shift or a persuasion, so the setting "
        "would be silently inert"
    ) if c.dynamics.anchor_follow > 0 and not (
        c.dynamics.enabled and c.dynamics.susceptibility < 1 and (c.agents.stance_step > 0 or c.dynamics.persuasion_step > 0)
    ) else None,
    lambda c: (
        "'dynamics.persuasion_step' > 0 requires 'dynamics.enabled' and 'agents.president' (ADR-043): the step moves a "
        "citizen's latent factors when the president agent restates a position, so without either the setting would be "
        "silently inert"
    ) if c.dynamics.persuasion_step > 0 and not (c.dynamics.enabled and c.agents.president) else None,
    lambda c: (
        "'parties.leader_rule' other than sticker requires 'parties.leader_step' > 0 (ADR-040): a leader that moves no "
        "distance would leave every platform where it is, silently"
    ) if c.parties.leader_rule != "sticker" and c.parties.leader_step <= 0 else None,
    lambda c: (
        "'legislation.block_override_ratio' must be 0 (no override) or above 'legislation.assembly_majority_ratio' and "
        "below 1 (ADR-048): otherwise every bill that passes overrides, or none can"
    ) if c.legislation.block_override_ratio and not (
        c.legislation.assembly_majority_ratio < c.legislation.block_override_ratio < 1
    ) else None,
    lambda c: (
        "'legislation.coalition_discipline' requires 'legislation.enabled' (ADR-048): there is no bill to back"
    ) if c.legislation.coalition_discipline and not c.legislation.enabled else None,
    lambda c: (
        "'legislation.block_override_ratio' requires 'legislation.enabled' and 'legislation.cohabitation_block' (ADR-048): "
        "there is no block to override"
    ) if c.legislation.block_override_ratio and not (c.legislation.enabled and c.legislation.cohabitation_block) else None,
    lambda c: (
        "'legislation.coalition_discipline' and 'legislation.block_override_ratio' cannot be on with 'agents.president' "
        "(ADR-048): the president's briefing does not tell the model these rules yet"
    ) if c.agents.president and (c.legislation.coalition_discipline or c.legislation.block_override_ratio) else None,
    lambda c: (
        "'budget.enabled' requires 'legislation.enabled' (ADR-053): without it there is no policy to cost"
    ) if c.budget.enabled and not c.legislation.enabled else None,
    lambda c: (
        "'budget.enabled' cannot be on with 'llm.enabled' (ADR-053): rule engine only, no model is told about a budget"
    ) if c.budget.enabled and c.llm.enabled else None,
    lambda c: (
        f"'budget.enabled' requires 'citizens.issue_count' {ISSUE_COUNT_NAMED} (ADR-053): its lines are named issues"
    ) if c.budget.enabled and c.citizens.issue_count != ISSUE_COUNT_NAMED else None,
    lambda c: (
        "'candidacy.president_step' > 0 requires 'candidacy.incumbent_keeps_record' (ADR-049): otherwise the president "
        "runs on their sincere views again and the move never reaches the vote"
    ) if c.candidacy.president_step and not c.candidacy.incumbent_keeps_record else None,
    lambda c: (
        "'candidacy.president_step' > 0 cannot be on with 'agents.president' or 'llm.crowd' (ADR-049): the model moves "
        "the president"
    ) if c.candidacy.president_step and (c.agents.president or (c.llm.enabled and c.llm.crowd)) else None,
    lambda c: (
        "'candidacy.outsider_president_stands' cannot be on with 'llm.crowd' (ADR-049): the model decides who stands"
    ) if c.candidacy.outsider_president_stands and c.llm.enabled and c.llm.crowd else None,
    lambda c: (
        "'vote.newcomer_uncertainty' > 0 cannot be on with 'vote.mode' llm (ADR-049): the model casts the ballots"
    ) if c.vote.newcomer_uncertainty and c.llm.enabled and c.vote.mode == "llm" else None,
    lambda c: (
        "'parties.agreement_issues' > 0 requires 'legislation.enabled' (ADR-042): the agreement binds the partners' votes "
        "on bills, so without legislation it would bind nothing, silently"
    ) if c.parties.agreement_issues > 0 and not c.legislation.enabled else None,
    lambda c: (
        "'social_graph.rewire_per_year' and 'social_graph.evolving' go together (ADR-036): a share without 'evolving: true' "
        "would leave the ties fixed, and 'evolving: true' without a share would rewire nothing, both silently"
    ) if (c.social_graph.rewire_per_year > 0) != c.social_graph.evolving else None,
    lambda c: (
        "'social_graph.evolving' requires 'social_graph.enabled' and 'dynamics.enabled' (ADR-036): ties move with "
        "the citizens' views, which only the dynamics track, and without a graph there is nothing to rewire"
    ) if c.social_graph.evolving and not (c.social_graph.enabled and c.dynamics.enabled) else None,
    lambda c: (
        "'dynamics.radical_step' and 'dynamics.anger_narrows_bound' > 0 require 'dynamics.enabled' and "
        "'emotions.enabled' (ADR-033): they act inside the opinion update, through a citizen's anger, which only "
        "emotions track"
    ) if (c.dynamics.radical_step > 0 or c.dynamics.anger_narrows_bound > 0) and not (c.dynamics.enabled and c.emotions.enabled) else None,
    lambda c: (
        "'dynamics.radical_step' > 0 requires 'events.enabled' (ADR-033): the push is scaled by the salience a "
        "scandal or an economic shock leaves, which stays 0 without events, so the push would never fire"
    ) if c.dynamics.radical_step > 0 and not c.events.enabled else None,
    lambda c: (
        "'dynamics.radical_step' > 0 requires 'dynamics.susceptibility' < 1 (ADR-033): the anchor is the only "
        "thing that draws a pushed citizen back, and with none they would walk off without limit"
    ) if c.dynamics.radical_step > 0 and c.dynamics.susceptibility >= 1.0 else None,
    lambda c: (
        "'llm.crowd: false' needs 'vote.mode: utility' (plan-scenarios-v1 step 2): the model then plays "
        "only the agents, and every ballot is the kernel's utility ballot (ADR-011)"
    ) if c.llm.enabled and not c.llm.crowd and c.vote.mode == "llm" else None,
    lambda c: (
        "'llm.crowd: false' cannot run 'institutions.staggered_election: true': the staggered campaign "
        "(declaration and nomination before the vote) is the model's, and the rules have no equivalent; "
        "the election would silently fall back to one tick"
    ) if c.llm.enabled and not c.llm.crowd and c.institutions.staggered_election else None,
    lambda c: (
        "'llm.crowd: false' with 'mandate.enabled: true' needs 'agents.president: true': the president's "
        "response to pressure is the model's (representative_response) or the agent's turn; the rules have "
        "none, and the responses would silently be dropped"
    ) if c.llm.enabled and not c.llm.crowd and c.mandate.enabled and not c.agents.president else None,
    lambda c: (
        "'institutions.blank_vote_competitive': true requires 'institutions.blank_vote_enabled' "
        "to also be true (v4 Lot 9, §6bis.2 -- nothing to be competitive about if blank isn't "
        "itself a choice)"
    ) if c.institutions.blank_vote_competitive and not c.institutions.blank_vote_enabled else None,
    lambda c: (
        "'pressure_menu.electoral_only': true requires both petition_enabled and "
        "mobilization_enabled to be false (§7bis.8 -- one 4-modality variable, not two "
        "independent booleans)"
    ) if c.pressure_menu.electoral_only and (c.pressure_menu.petition_enabled or c.pressure_menu.mobilization_enabled) else None,
    lambda c: (
        "'events.enabled' must equal 'events.scandal_enabled or events.economic_shock_enabled' "
        "-- these describe the same fact (§8) and must not drift apart"
    ) if c.events.enabled != (c.events.scandal_enabled or c.events.economic_shock_enabled) else None,
    lambda c: (
        f"'llm.temperature': must be 0.0 when llm.enabled is true, got {c.llm.temperature}"
    ) if c.llm.enabled and c.llm.temperature != 0.0 else None,
    lambda c: (
        "'pressure_menu.petition_enabled' and 'petition.enabled' disagree -- these two keys "
        "describe the same fact (§7bis.2) and must not drift apart"
    ) if c.pressure_menu.petition_enabled != c.petition.enabled else None,
    lambda c: (
        "'pressure_menu.mobilization_enabled' and 'street_pressure.enabled' disagree -- "
        "these two keys describe the same fact (§7bis.2) and must not drift apart"
    ) if c.pressure_menu.mobilization_enabled != c.street_pressure.enabled else None,
    lambda c: (
        f"'petition.weight_in_ecart' + 'street_pressure.weight_in_ecart' must sum to 1.0 "
        f"(w_pet + w_mob, §7bis.6), got {c.petition.weight_in_ecart + c.street_pressure.weight_in_ecart}"
    ) if abs(c.petition.weight_in_ecart + c.street_pressure.weight_in_ecart - 1.0) > 1e-9 else None,
    lambda c: (
        "'legitimacy.enabled' must be true when 'petition.enabled' or 'street_pressure.enabled' "
        "is true -- écart(t) from either lever has nowhere to go without L(t) tracked (§7bis.6)"
    ) if (c.petition.enabled or c.street_pressure.enabled) and not c.legitimacy.enabled else None,
    lambda c: (
        "'legitimacy.approval_weight' > 0 requires 'legitimacy.enabled': approval only feeds L(t)"
    ) if c.legitimacy.approval_weight > 0 and not c.legitimacy.enabled else None,
    lambda c: (
        "'legitimacy.pressure_like_support' and 'legitimacy.floor_calls_vote' require 'legitimacy.enabled' (ADR-025)"
    ) if (c.legitimacy.pressure_like_support or c.legitimacy.floor_calls_vote) and not c.legitimacy.enabled else None,
    lambda c: (
        "'agents.president', 'agents.nominees', 'agents.amendments', 'agents.forum' and 'agents.coalition' require 'llm.enabled': an agent's turn is a model call"
    ) if (c.agents.president or c.agents.nominees or c.agents.amendments or c.agents.forum or c.agents.coalition) and not c.llm.enabled else None,
    lambda c: (
        f"'agents.president', 'agents.nominees', 'agents.amendments', 'agents.forum' and 'agents.coalition' require 'citizens.issue_count' {ISSUE_COUNT_NAMED}: "
        "agents argue about named issues"
    ) if (c.agents.president or c.agents.nominees or c.agents.amendments or c.agents.forum or c.agents.coalition) and c.citizens.issue_count != ISSUE_COUNT_NAMED else None,
    lambda c: (
        "'agents.stance_step' > 0 requires 'agents.forum' (where citizens change their minds) and 'dynamics.enabled' "
        "(a stance is a point on the latent factors)"
    ) if c.agents.stance_step > 0 and not (c.agents.forum and c.dynamics.enabled) else None,
    lambda c: "'agents.party_moves' requires 'agents.forum' (where citizens take their turn)" if c.agents.party_moves and not c.agents.forum else None,
    lambda c: (
        "'agents.amendments' requires 'agents.president' (who proposes) and 'sortition_chamber.enabled' (who ratifies)"
    ) if c.agents.amendments and not (c.agents.president and c.sortition_chamber.enabled) else None,
    lambda c: "'agents.amendment_stakes' requires 'agents.amendments': the stakes are those of an amendment (ADR-026)"
    if c.agents.amendment_stakes and not c.agents.amendments else None,
    lambda c: (
        "'agents.stakeholders' > 0 requires 'agents.amendments' (their initiative goes to the chamber), 'legislation.enabled' "
        "(a policy goal), 'petition.enabled' and 'awakening.enabled' (their petitions), and 'agents.forum' off (they take its "
        "turns, ADR-047)"
    ) if c.agents.stakeholders > 0 and not (
        c.agents.amendments and c.legislation.enabled and c.petition.enabled and c.awakening.enabled and not c.agents.forum
    ) else None,
    lambda c: (
        f"'agents.stakeholders' {c.agents.stakeholders} is more than 'run.population_size' {c.run.population_size}"
    ) if c.agents.stakeholders > c.run.population_size else None,
    lambda c: f"'agents.stakeholders' must be >= 0, got {c.agents.stakeholders}" if c.agents.stakeholders < 0 else None,
    lambda c: "'agents.stakeholders_told' requires 'agents.stakeholders' > 0: there is no one to tell"
    if c.agents.stakeholders_told and c.agents.stakeholders == 0 else None,
    lambda c: (
        "'awakening.enabled' must be true when 'petition.enabled' or 'street_pressure.enabled' "
        "is true -- a citizen lever with nobody ever consulted (§7bis.9d) is a silently dead "
        "experiment, indistinguishable from 'pressure_menu.electoral_only'"
    ) if (c.petition.enabled or c.street_pressure.enabled) and not c.awakening.enabled else None,
    lambda c: (
        "'awakening.enabled' must be true when 'events.enabled' is true -- a shock with nobody "
        "ever consulted (§7bis.9d) is a silently dead experiment (v5 §8)"
    ) if c.events.enabled and not c.awakening.enabled else None,
    lambda c: (
        "'awakening.context_modulation.event_salience' must be true when 'events.enabled' is "
        "true -- a shock with nothing in the awakening gate to modulate is a silently dead "
        "experiment (v5 §8)"
    ) if c.events.enabled and not c.awakening.context_modulation.event_salience else None,
    lambda c: (
        "'social_graph.enabled' must be true when "
        "'awakening.context_modulation.neighbors_acting' is true -- there is no graph to "
        "compute the term from otherwise (§5/§7bis.9f). The reverse is not required: "
        "'social_graph.enabled' alone (without this flag) is a real arm -- the graph still "
        "feeds pressure_action's ctx.neighbors_acting without also modulating who gets "
        "consulted"
    ) if c.awakening.context_modulation.neighbors_acting and not c.social_graph.enabled else None,
    lambda c: (
        f"'legislation.max_bill_dimensions' ({c.legislation.max_bill_dimensions}) cannot exceed "
        f"'citizens.issue_count' ({c.citizens.issue_count}) -- a bill moves policy on real issues (S4.2)"
    ) if c.legislation.max_bill_dimensions > c.citizens.issue_count else None,
    lambda c: (
        "'citizens.orient_issues' requires 'citizens.position_dist: factor_structure' and 'citizens.issue_count' "
        f"{ISSUE_COUNT_NAMED} (ADR-055): it orients the latent loadings of the named issues"
    ) if c.citizens.orient_issues and (
        c.citizens.position_dist != "factor_structure" or c.citizens.issue_count != ISSUE_COUNT_NAMED
    ) else None,
    lambda c: (
        "'dynamics.enabled' requires 'citizens.position_dist: factor_structure' (S4.3): citizens move "
        "on the latent factors their positions are built from, and a uniform population has none"
    ) if c.dynamics.enabled and c.citizens.position_dist != "factor_structure" else None,
    lambda c: (
        "'dynamics.influence_step' > 0 requires 'social_graph.enabled' (S4.3): influence runs over "
        "the social graph, so without one the step would silently do nothing"
    ) if c.dynamics.enabled and c.dynamics.influence_step > 0 and not c.social_graph.enabled else None,
    lambda c: (
        "'campaign.salience_step' > 0 requires 'agents.nominees' (ADR-023: campaigning is a field of "
        "the nominee's turn, so without agent nominees nothing can ask for it)"
    ) if c.campaign.salience_step > 0 and not c.agents.nominees else None,
    lambda c: (
        "'campaign.outsiders' requires 'agents.nominees' (ADR-056): only an agent's campaign turn takes the poll"
    ) if c.campaign.outsiders and not c.agents.nominees else None,
    lambda c: (
        "'campaign.outsiders' cannot be on with 'institutions.staggered_election' (ADR-056): the staggered campaign "
        "runs before the field is closed, so a candidate declaring after it would get no turn"
    ) if c.campaign.outsiders and c.institutions.staggered_election else None,
    lambda c: (
        "'regime.enabled' requires 'agents.amendments' (the act is a field of the president's turn) "
        "and a finite 'institutions.president_term_limit' (else there is no last term to refuse to leave)"
    ) if c.regime.enabled and not (c.agents.amendments and c.institutions.president_term_limit is not None) else None,
    lambda c: (
        "'emotions.enabled' requires 'awakening.enabled' (S4.3): emotions act through the awakening "
        "gate and the pressure rule, so with nobody consulted they are a silently dead experiment"
    ) if c.emotions.enabled and not c.awakening.enabled else None,
    lambda c: (
        "'emotions.disengage_anger' > 0 requires 'emotions.enabled' and 'return_anger' < 'disengage_anger' "
        "<= 'exit_anger' (ADR-021): engagement follows anger, with hysteresis, and exit comes last"
    ) if c.emotions.disengage_anger > 0 and not (
        c.emotions.enabled and c.emotions.return_anger < c.emotions.disengage_anger
        and (c.emotions.exit_anger == 0 or c.emotions.exit_anger >= c.emotions.disengage_anger)
    ) else None,
    lambda c: (
        "'sortition_chamber.seats' cannot exceed 'run.population_size' when "
        "'sortition_chamber.enabled' is true -- a config that can't seat even one full chamber "
        "is a degenerate arm (§6bis.3)"
    ) if c.sortition_chamber.enabled and c.run.population_size < c.sortition_chamber.seats else None,
    lambda c: (
        f"'llm.model' {c.llm.model!r} has no model profile on provider {c.llm.provider!r} -- its chunk "
        "sizes, thinking budgets and thinking switch are unmeasured; add a profile to "
        "api/domain/polity/model_profiles.py (S2.3)"
    ) if c.llm.enabled and c.llm.provider in PROFILED_PROVIDERS and (c.llm.provider, c.llm.model) not in PROFILES else None,
)


def broken_rule(config: PolityConfig) -> str | None:
    """The first cross-setting rule `config` breaks, or None."""
    return next(filter(None, (rule(config) for rule in _CONFIG_RULES)), None)


def validate_config(config: PolityConfig) -> None:
    """Raise PolityConfigError on the first cross-setting rule `config` breaks -- as given,
    and after each of its scripted amendments in turn, so a run cannot amend itself into a
    config the rules refuse. Called by load_config and again by run_simulation, so a config
    assembled with dataclasses.replace is held to the same rules as the YAML."""
    current = config
    for amendment in (None, *sorted(config.constitution.scripted, key=lambda a: a.tick)):
        if amendment is not None:
            current = amended(current, amendment.article, amendment.value)
        message = broken_rule(current)
        if message is not None:
            suffix = f" (after the amendment at tick {amendment.tick})" if amendment is not None else ""
            raise PolityConfigError(message + suffix)


def _parse_entrenched(section: dict[str, Any]) -> dict[str, float]:
    entrenched = _get(section, "constitution", "entrenched", dict)
    threshold = ARTICLES["constitution.amendment_threshold"]
    for path, value in entrenched.items():
        if path not in ARTICLES:
            raise PolityConfigError(f"'constitution.entrenched': {path!r} is not an amendable article ({sorted(ARTICLES)})")
        if not threshold.allows(value):
            raise PolityConfigError(f"'constitution.entrenched.{path}': {value!r} is not a threshold in [0.5, 0.9]")
    return {path: float(value) for path, value in entrenched.items()}


def _parse_constitution(raw: dict[str, Any]) -> ConstitutionConfig:
    section = _section(raw, "constitution")
    entries = _get(section, "constitution", "scripted", list)
    scripted = []
    for i, entry in enumerate(entries):
        where = f"constitution.scripted[{i}]"
        if not isinstance(entry, dict) or set(entry) != {"tick", "article", "value"}:
            raise PolityConfigError(f"'{where}': expected a mapping with exactly tick, article and value")
        article = ARTICLES.get(entry["article"])
        if article is None:
            raise PolityConfigError(f"'{where}.article': {entry['article']!r} is not an amendable article ({sorted(ARTICLES)})")
        if not article.allows(entry["value"]):
            raise PolityConfigError(f"'{where}.value': {entry['value']!r} is not a value {article.path} may take")
        if isinstance(entry["tick"], bool) or not isinstance(entry["tick"], int) or entry["tick"] < 0:
            raise PolityConfigError(f"'{where}.tick': expected a tick (an int >= 0), got {entry['tick']!r}")
        scripted.append(ScriptedAmendment(tick=entry["tick"], article=article.path, value=entry["value"]))
    amendment_threshold = _get(section, "constitution", "amendment_threshold", (int, float))
    if not ARTICLES["constitution.amendment_threshold"].allows(amendment_threshold):
        raise PolityConfigError(f"'constitution.amendment_threshold': {amendment_threshold!r} is not in [0.5, 0.9]")
    return ConstitutionConfig(
        scripted=tuple(scripted), amendment_threshold=float(amendment_threshold), entrenched=_parse_entrenched(section),
        referendum=_get_enum(section, "constitution", "referendum", set(REFERENDUM_MODES)),
    )


def load_config(path: Path | str | None = None) -> PolityConfig:
    """Load and validate polity_config.yaml. Raises PolityConfigError on any
    structural problem — never lets a malformed file fail silently or with a
    bare stdlib exception several frames away from the offending key."""
    config_path = Path(path) if path is not None else _DEFAULT_CONFIG_PATH
    if not config_path.is_file():
        raise PolityConfigError(f"config file not found: {config_path}")

    try:
        text = config_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise PolityConfigError(f"could not read {config_path}: {exc}") from exc

    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise PolityConfigError(f"invalid YAML in {config_path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise PolityConfigError(f"{config_path}: top level must be a mapping, got {type(raw).__name__}")

    run = _parse_run(raw)
    legitimacy = _parse_legitimacy(raw)
    pressure_menu = _parse_pressure_menu(raw)
    petition = _parse_petition(raw)
    street_pressure = _parse_street_pressure(raw)
    awakening = _parse_awakening(raw)
    events = _parse_events(raw)
    social_graph = _parse_social_graph(raw)
    sortition_chamber = _parse_sortition_chamber(raw)

    config = PolityConfig(
        run=run,
        institutions=_parse_institutions(raw),
        parties=_parse_parties(raw),
        citizens=_parse_citizens(raw),
        candidacy=_parse_candidacy(raw),
        campaign=_parse_campaign(raw),
        vote=_parse_vote(raw),
        legislation=_parse_legislation(raw),
        budget=_parse_budget(raw),
        dynamics=_parse_dynamics(raw),
        emotions=_parse_emotions(raw),
        legitimacy=legitimacy,
        pressure_menu=pressure_menu,
        mandate=_parse_mandate(raw),
        petition=petition,
        street_pressure=street_pressure,
        awakening=awakening,
        events=events,
        social_graph=social_graph,
        sortition_chamber=sortition_chamber,
        journal=_parse_journal(raw),
        metrics=_parse_metrics(raw),
        llm=_parse_llm(raw),
        parallel=_parse_parallel(raw),
        agents=AgentsConfig(
            president=_get(_section(raw, "agents"), "agents", "president", bool),
            nominees=_get(_section(raw, "agents"), "agents", "nominees", bool),
            turn_temperature=_get_nonneg_float(_section(raw, "agents"), "agents", "turn_temperature"),
            amendments=_get(_section(raw, "agents"), "agents", "amendments", bool),
            amendment_stakes=_get(_section(raw, "agents"), "agents", "amendment_stakes", bool),
            forward_stakes=_get(_section(raw, "agents"), "agents", "forward_stakes", bool),
            ambition_goal=_get(_section(raw, "agents"), "agents", "ambition_goal", bool),
            forum=_get(_section(raw, "agents"), "agents", "forum", bool),
            forum_size=_get_positive_int(_section(raw, "agents"), "agents", "forum_size"),
            stance_step=_get_nonneg_float(_section(raw, "agents"), "agents", "stance_step"),
            coalition=_get(_section(raw, "agents"), "agents", "coalition", bool),
            party_moves=_get(_section(raw, "agents"), "agents", "party_moves", bool),
            stakeholders=_get_nonneg_int(_section(raw, "agents"), "agents", "stakeholders"),
            stakeholders_told=_get(_section(raw, "agents"), "agents", "stakeholders_told", bool),
        ),
        constitution=_parse_constitution(raw),
        raw=raw,
        regime=_parse_regime(raw),
    )
    validate_config(config)
    return config
