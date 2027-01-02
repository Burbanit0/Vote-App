"""
api.domain.polity.simple_rules — the v0/v1 deterministic decision baseline
(Lot 6, resolves audit blocker A5; rupture path added for v1).

Three rules, each isolated and independently testable, matching
DEMARRAGE-polity-v0.md §2 and audit-precision-plan.md A5:

1. Vote: nearest candidate by issue-priority-weighted distance; blank if
   even the nearest candidate is farther than the voter's own tolerance.
2. Candidacy: `decide_candidacy` is design doc §2.4's dominant path
   (ambition-score threshold), used to filter party nominees. The rare
   "candidature de rupture" path (§2.4) is a separate function,
   `attempt_rupture_candidacy` — independent of perceived support by
   design, so it does not reuse `decide_candidacy` at all.
3. Coalition: nearest-ideological-neighbour aggregation until a majority of
   seats is reached, with every tiebreak explicit (DEMARRAGE §4) — a bare
   max()/min() on insertion order would make the byte-for-byte
   reproducibility test (Lot 8) depend on an implementation accident.
4. Pressure action (v4 Lot 4/5): `deterministic_pressure_action` is dt=10's
   §11.4 baseline, this module's first codebook.py consumer -- a simple,
   mechanical rule (like every rule above), not an attempt at realism;
   Lot 7's LLM is what replaces it behind config.llm.enabled. `v4 Lot 5`
   adds `build_confidence_ballot`, the deterministic per-citizen rule
   behind the binary confidence vote (§7bis.4a) -- deliberately NOT
   replaced by the LLM even when config.llm.enabled is true (§7bis.4a
   keeps it inside ballot_and_aggregation.py as bf=4 on vote_cast, never
   its own decision type; the roadmap's own top-level resolution).

This module is deliberately what llm_behavior_engine.py replaces in v2 — it
also stays on afterwards as the baseline against which the LLM's effect is
measured (§11.1 of the design doc): in v0/v1, mandate deviation is zero by
construction, since a candidate's revealed_position never diverges from
their pledged_platform.
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

import numpy as np

from api.domain.polity.citizen import Citizen, Office, Role
from api.domain.polity.codebook import EventType, PressureAct
from api.domain.polity.config import CandidacyConfig, EventsConfig, PartiesConfig, PressureMenuConfig, VoteConfig
from api.domain.polity.parties import Party
from api.domain.polity.press_story import SCANDAL, NewsStory

CANDIDATE_LABEL_PREFIX = "citizen_"
BLANK_LABEL = "Blank"


def candidate_label(citizen: Citizen) -> str:
    return f"{CANDIDATE_LABEL_PREFIX}{citizen.citizen_id}"


def citizen_id_from_label(label: str) -> int:
    return int(label[len(CANDIDATE_LABEL_PREFIX):])


# ── 1. Vote rule ──────────────────────────────────────────────────────────

def weighted_distance(voter: Citizen, platform: tuple[float, ...], priorities: tuple[float, ...] | None = None) -> float:
    """Euclidean distance weighted by the voter's own issue_priorities —
    positions live in [0, 1] per dimension and priorities sum to 1, so the
    result stays in [0, 1], comparable to blank_threshold.

    Public since v4 Lot 8, not just an internal build_ranking helper
    anymore: cast_votes's own prompt builder (llm_behavior_engine.py)
    precomputes this same per-voter-per-candidate distance and hands it to
    the model, rather than asking the LLM to derive it from 20-dimensional
    raw position/priority vectors -- a live acceptance run found the model
    could not reliably do that arithmetic itself and collapsed to voting
    blank for essentially the whole electorate. Importing this function
    directly (instead of a second implementation) is what makes the LLM
    path's notion of "acceptable" provably identical to the deterministic
    path's."""
    return math.sqrt(
        sum(
            weight * (voter_x - platform_x) ** 2
            for voter_x, platform_x, weight in zip(
                voter.issue_positions, platform, voter.issue_priorities if priorities is None else priorities
            )
        )
    )


def _candidate_platform(candidate: Citizen) -> tuple[float, ...]:
    if candidate.pledged_platform is None:
        raise ValueError(f"citizen {candidate.citizen_id} has not declared a candidacy")
    return candidate.pledged_platform


def build_ranking(
    voter: Citizen, candidates: list[Citizen], blank_label: str = BLANK_LABEL
) -> list[str]:
    """A sincere ranking for `voter` over `candidates`, blank spliced in.

    Mirrors simulation_metrics._insert_blank, with distance standing in for
    utility (lower is better instead of higher): candidates within the
    voter's blank_threshold are ranked above blank in ascending-distance
    order, candidates beyond it below. Ties in distance are broken by the
    lowest citizen_id — an explicit, deterministic tiebreak, never
    insertion order.
    """
    ranked = sorted(
        candidates,
        key=lambda c: (weighted_distance(voter, _candidate_platform(c)), c.citizen_id),
    )
    names = [candidate_label(c) for c in ranked]
    within_tolerance = sum(
        1 for c in ranked if weighted_distance(voter, _candidate_platform(c)) <= voter.blank_threshold
    )
    return names[:within_tolerance] + [blank_label] + names[within_tolerance:]


@dataclass(frozen=True)
class IncumbentRecord:
    """The president an election judges (S4.1's retrospective vote): the holder whose
    term ends at this election, or the one a snap election replaces."""

    citizen_id: int
    party: int | None
    record: float
    """2 x legitimacy - 1, clamped to [-1, 1]: -1 for a president with no legitimacy left, +1 for one who kept it all."""
    policy: PolicyRecord | None = None
    """S4.2: the policy the president's term presided over, while legislation runs."""
    press_gap: float = 0.0
    """ADR-046: the distance between the president's pledge and where they now stand (the full-platform
    `unified_mandate_deviation`), set only while `vote.press_reach` is above 0. The press tells its readers."""
    press_seed: int = 0
    """ADR-046: the run's seed, from which each citizen's reading of the press is drawn."""
    story: NewsStory | None = None
    """The story standing about this president, for its readers to judge (`_story_term`)."""


def incumbent_record(citizen: Citizen) -> IncumbentRecord:
    return IncumbentRecord(
        citizen_id=citizen.citizen_id, party=citizen.party_affiliation,
        record=max(-1.0, min(1.0, 2 * citizen.legitimacy_capital - 1)),
    )


def _partisan_term(voter: Citizen, candidate: Citizen, vote: VoteConfig) -> float:
    same_party = candidate.party_affiliation is not None and candidate.party_affiliation == voter.party_affiliation
    return vote.partisanship if same_party else 0.0


@lru_cache(maxsize=1 << 16)
def reads_press(seed: int, citizen_id: int, reach: float) -> bool:
    """ADR-046: whether this citizen reads the press, fixed for the run. A draw from (seed, citizen) alone, so
    no other random stream moves, and a citizen who replaces another (ADR-035) reads or not as their own id says."""
    return bool(np.random.default_rng(np.random.SeedSequence([seed, 46, citizen_id])).random() < reach)


def returns_to_vote_blank(seed: int, citizen_id: int, share: float) -> bool:
    """ADR-051: whether this citizen's fixed draw falls under `share`. From (seed, citizen) alone, as `reads_press`: no
    other random stream moves, the same citizens return at every election, and a larger share keeps a smaller one's."""
    return bool(np.random.default_rng(np.random.SeedSequence([seed, 51, citizen_id])).random() < share)


def _press_penalty(voter: Citizen, vote: VoteConfig, incumbent: IncumbentRecord) -> float:
    """ADR-046: what a reader of the press loses of the incumbent's record: `press_weight` x the pledge gap. 0.0 exactly
    unless the press is on, the president has a gap and this voter reads it."""
    if vote.press_reach <= 0 or incumbent.press_gap <= 0 or not reads_press(incumbent.press_seed, voter.citizen_id, vote.press_reach):
        return 0.0
    return vote.press_weight * incumbent.press_gap


def _story_gain(voter: Citizen, vote: VoteConfig, story: NewsStory) -> float:
    """What a reader makes of the move a story tells: `press_judgement` x how much closer it came to their own views. They
    weigh the issues as they would without the story (`own_priorities`): the attention it draws counts once, in the distance."""
    if not vote.press_judgement or not story.then:
        return 0.0
    return vote.press_judgement * policy_gain(voter, PolicyRecord(then=story.then, now=story.now), voter.own_priorities)


def _story_term(voter: Citizen, vote: VoteConfig, incumbent: IncumbentRecord) -> float:
    """What the standing story does to a reader's view of the president it is about; 0.0 exactly for everyone else. A scandal
    costs `press_scandal`, half of it with the president's own party."""
    story = incumbent.story
    if story is None or story.president != incumbent.citizen_id or not reads_press(incumbent.press_seed, voter.citizen_id, vote.press_reach):
        return 0.0
    if story.kind == SCANDAL:
        ally = incumbent.party is not None and voter.party_affiliation == incumbent.party
        return -vote.press_scandal * (0.5 if ally else 1.0)
    return _story_gain(voter, vote, story)


def _retrospective_term(voter: Citizen, candidate: Citizen, vote: VoteConfig, incumbent: IncumbentRecord | None) -> float:
    if incumbent is None:
        return 0.0
    if candidate.citizen_id == incumbent.citizen_id:
        return vote.approval * incumbent.record + _policy_term(voter, vote, incumbent) + _economy_term(voter, vote, incumbent) - _press_penalty(voter, vote, incumbent) + _story_term(voter, vote, incumbent)
    if incumbent.party is not None and candidate.party_affiliation == incumbent.party:
        # A scandal hurts the person it touches (the owner's decision, 2026-12-25), not their party's next candidate
        story_term = 0.0 if incumbent.story is not None and incumbent.story.kind == SCANDAL else _story_term(voter, vote, incumbent)
        return (
            vote.approval * vote.approval_party_carryover * incumbent.record
            + vote.approval_party_carryover * (_policy_term(voter, vote, incumbent) + _economy_term(voter, vote, incumbent) - _press_penalty(voter, vote, incumbent) + story_term)
        )
    return 0.0


def _blamed(voter: Citizen, vote: VoteConfig, incumbent: IncumbentRecord, result: float) -> float:
    """ADR-059: what a result of the term costs or brings this voter. A bad one weighs less on a voter who approved of
    this president at the last approval reading; `result` itself at a discount of 0."""
    if result < 0 and voter.approved_president == incumbent.citizen_id:
        return result * (1.0 - vote.blame_discount)
    return result


def _economy_term(voter: Citizen, vote: VoteConfig, incumbent: IncumbentRecord) -> float:
    """ADR-034: 0.0 exactly unless both an economy record and a nonzero weight exist; the same for every voter, before
    ADR-059's discount."""
    if incumbent.policy is None or not vote.economic_voting:
        return 0.0
    return _blamed(voter, vote, incumbent, vote.economic_voting * incumbent.policy.economy)


def _policy_term(voter: Citizen, vote: VoteConfig, incumbent: IncumbentRecord) -> float:
    """S4.2: 0.0 exactly unless both a policy record and a nonzero weight exist."""
    if incumbent.policy is None or not vote.policy_retrospection:
        return 0.0
    return _blamed(voter, vote, incumbent, vote.policy_retrospection * policy_gain(voter, incumbent.policy))


def candidate_utility(
    voter: Citizen, candidate: Citizen, vote: VoteConfig,
    incumbent: IncumbentRecord | None = None, valence: Mapping[int, float] | None = None,
    platform: tuple[float, ...] | None = None,
) -> float:
    """S4.1 (ADR-011): minus the weighted distance, plus partisanship for the voter's own
    party, plus the incumbent's record for the incumbent (and a share of it for their
    party's candidate), plus valence. A term whose weight is zero is exactly 0.0, so with
    every weight at zero this orders and compares as minus build_ranking's distance.
    `platform` replaces the pledge as what the distance judges (approval judges conduct).
    ADR-049: voters are unsure where a candidate who never held the office stands; with a
    quadratic loss their distance to that candidate is hypot(distance, that uncertainty)."""
    return _judged(voter, candidate, vote, incumbent, valence, platform)[0]


def _judged(
    voter: Citizen, candidate: Citizen, vote: VoteConfig,
    incumbent: IncumbentRecord | None, valence: Mapping[int, float] | None, platform: tuple[float, ...] | None,
) -> tuple[float, float]:
    """(candidate_utility, the distance it counted)."""
    valence_term = vote.valence * valence.get(candidate.citizen_id, 0.0) if valence else 0.0
    distance = weighted_distance(voter, platform if platform is not None else _candidate_platform(candidate))
    if vote.newcomer_uncertainty and candidate.mandates_served == 0:
        distance = math.hypot(distance, vote.newcomer_uncertainty)
    utility = (
        -distance
        + _partisan_term(voter, candidate, vote)
        + _retrospective_term(voter, candidate, vote, incumbent)
        + valence_term
    )
    return utility, distance


def abstains(voter: Citizen, utilities: Sequence[float], turnout_cost: float) -> bool:
    """Indifference abstention: the voter stays home when their best candidate is worth about
    what a blank ballot is (minus their blank threshold) -- within the cost of turning out, either
    way. Not against the runner-up: in a large field the two best are nearly always close, and
    that rule kept most voters home for the field's size alone (OBS-042). A zero cost, or an empty
    field, never keeps anyone home."""
    if turnout_cost <= 0 or not utilities:
        return False
    return abs(max(utilities) + voter.blank_threshold) < turnout_cost


def scored_candidates(
    voter: Citizen, candidates: list[Citizen], vote: VoteConfig, incumbent: IncumbentRecord | None,
    valence: Mapping[int, float] | None, trace: dict[str, list[float]] | None,
) -> list[tuple[float, Citizen]]:
    """(utility, candidate) in the candidates' order, noted in `trace` with the distances when one is given."""
    judged = [_judged(voter, c, vote, incumbent, valence, None) for c in candidates]
    if trace is not None:
        trace["score"] = [utility for utility, _ in judged]
        trace["distance"] = [distance for _, distance in judged]
    return [(utility, c) for (utility, _), c in zip(judged, candidates)]


def utility_ballot(
    voter: Citizen, candidates: list[Citizen], vote: VoteConfig, *,
    incumbent: IncumbentRecord | None = None, valence: Mapping[int, float] | None = None, blank_label: str = BLANK_LABEL,
    trace: dict[str, list[float]] | None = None,
) -> list[str] | None:
    """S4.1: build_ranking with utility in place of distance, or None for a voter who
    abstains. Candidates whose utility reaches minus the voter's blank threshold rank above
    blank, highest utility first, ties to the lowest citizen_id. With every weight in
    `vote` at zero this returns exactly build_ranking's ballot (property-tested).
    `trace`, when given, receives the "distance" and "score" of each candidate, in the candidates' order."""
    if not voter.engaged:
        return None
    scored = sorted(scored_candidates(voter, candidates, vote, incumbent, valence, trace), key=lambda item: (-item[0], item[1].citizen_id))
    if abstains(voter, [utility for utility, _ in scored], vote.turnout_cost):
        return None
    names = [candidate_label(c) for _, c in scored]
    acceptable = sum(1 for utility, _ in scored if utility >= -voter.blank_threshold)
    return names[:acceptable] + [blank_label] + names[acceptable:]


ABSTAIN = "abstain"


@dataclass(frozen=True)
class FirstChoices:
    """A vote-intention poll: each candidate's share of first choices, and the shares that
    would vote blank or stay home."""

    shares: dict[int, float]
    blank: float
    abstain: float


def first_choices(
    citizens: Sequence[Citizen], candidates: list[Citizen], vote: VoteConfig, *, blank_enabled: bool,
) -> FirstChoices:
    """The poll a campaign sees: every citizen's utility ballot over the field, on the
    platforms as they stand. The sitting president's record is left out -- the poll is taken
    before the election decides whose record is judged. With the blank not a choice
    (`blank_enabled` false) a citizen's first choice is their first candidate."""
    tally: Counter[str] = Counter()
    for citizen in citizens:
        ballot = utility_ballot(citizen, candidates, vote)
        if ballot is not None and not blank_enabled:
            ballot = [label for label in ballot if label != BLANK_LABEL] or None  # an empty field: nobody to vote for
        tally[ABSTAIN if ballot is None else ballot[0]] += 1
    total = len(citizens)
    return FirstChoices(
        shares={c.citizen_id: tally[candidate_label(c)] / total for c in candidates},
        blank=tally[BLANK_LABEL] / total, abstain=tally[ABSTAIN] / total,
    )


def ballot_ranks_above_blank(ballot: list[str], label: str, blank_label: str = BLANK_LABEL) -> bool:
    """v4 Lot 3 (§7.1's mandate_strength source): is `label` ranked above
    blank on this one ballot? Format-agnostic across both ballot builders:
    build_ranking always contains every candidate (a total partition around
    blank_label), so `label` is always present for the deterministic path.
    llm_behavior_engine.ballot_from_decision diverges -- an explicit blank
    vote collapses to [blank_label] alone, and a non-blank vote's ranking is
    truncated to the top 5 for fields >6 candidates, so `label` can be
    absent from a non-blank LLM ballot too. Absence is read as "not above
    blank" (never as "exclude this ballot") -- the only reading consistent
    with mandate_strength being a fraction of *cast* ballots, at the cost of
    a real, one-directional downward bias on the LLM path once a field
    exceeds 6 candidates (never triggered by the 5 shipped parties alone).

    Both builders guarantee blank_label is present; its absence is a
    contract violation, not a possible input, so it raises with a clear
    message rather than surfacing list.index's bare ValueError."""
    if blank_label not in ballot:
        raise ValueError(f"ballot {ballot!r} does not contain blank_label {blank_label!r}")
    if label not in ballot:
        return False
    return ballot.index(label) < ballot.index(blank_label)


def without_blank(ballots: list[list[str]], blank_label: str = BLANK_LABEL) -> list[list[str]]:
    """`ballots` as counted when the Blank is not a choice (`institutions.blank_vote_enabled:
    false`): the blank dropped from every ranking, so a voter who finds no candidate acceptable
    still ranks them, and the Blank cannot win. A ballot that held only the blank (an LLM
    `blank=1`) counts for no one. The ballots themselves stay as cast: `mandate_strength` and
    `approval` still read the blank as the voter's own acceptability line."""
    stripped = [[label for label in ballot if label != blank_label] for ballot in ballots]
    return [ballot for ballot in stripped if ballot]


def blank_share(ballots: list[list[str]], blank_label: str = BLANK_LABEL) -> float:
    """v4 Lot 9 (§6bis.2): blank_share(t), the fraction of cast ballots whose
    TOP preference is blank -- ballot[0] == blank_label. Uniform across both
    ballot builders: build_ranking splices blank_label first iff zero
    candidates clear the voter's own blank_threshold; ballot_from_decision's
    blank=1 collapses the ballot to [blank_label] alone, trivially first.
    Unlike ballot_ranks_above_blank, no LLM-truncation caveat applies here --
    that one is about a specific candidate's position, not blank's, and
    blank_label is always present by both builders' own contract.

    "Suffrages exprimés" reads as every cast ballot: this simulation has no
    abstention mechanic, every citizen votes in every election. Scoped to
    list[list[str]] only -- run_simulation's own opening guard already makes
    every score-format ballot (simple_score/star/median/majority_judgment)
    unreachable, so no dict-ballot branch exists here.

    Raises on an empty ballots list (no meaningful share over zero cast
    ballots, mirroring ballot_and_aggregation.confidence_keep_ratio) and on
    any ballot missing blank_label (a contract violation, mirroring
    ballot_ranks_above_blank's own guard)."""
    if not ballots:
        raise ValueError("blank_share: no ballots cast")
    for ballot in ballots:
        if blank_label not in ballot:
            raise ValueError(f"ballot {ballot!r} does not contain blank_label {blank_label!r}")
    return sum(1 for ballot in ballots if ballot[0] == blank_label) / len(ballots)


# ── Party affiliation (the natural complement to Lot 3's k-means platforms:
#    a citizen's initial party is whichever platform sits closest to them) ──

def assign_party_affiliation(citizen: Citizen, parties: list[Party]) -> int:
    return min(
        parties, key=lambda p: (math.dist(citizen.issue_positions, p.platform), p.party_id)
    ).party_id


def founding_lock_ticks(config: PartiesConfig, ticks_per_year: int) -> int:
    """`founding_lock_years` in whole ticks, rounded up (rounded to 9 places first, so 0.7 years
    of 10 ticks is 7 ticks, not 8)."""
    return math.ceil(round(config.founding_lock_years * ticks_per_year, 9))


def locked_parties(parties: list[Party], tick: int, lock_ticks: int) -> dict[int, int]:
    """party_id -> the first tick it is no longer locked, for the parties founded at most
    `lock_ticks - 1` ticks before `tick` (ADR-018, amendment 2026-10-21). Their members can neither
    found nor be swept into a founding, so the next founding cannot empty a party (OBS-052). The
    lock follows the party: a member who leaves it is free again."""
    return {
        p.party_id: p.founded_tick + lock_ticks
        for p in parties
        if p.founded_tick is not None and 0 <= tick - p.founded_tick < lock_ticks
    }


def cofounders(
    founder: Citizen, citizens: list[Citizen], parties: list[Party], locked: Collection[int] = (),
) -> list[Citizen]:
    """The founder and everyone who would sign for their positions (the ballot-access signature
    rule) and stands nearer to them than to their own party's platform, bar the members of a
    `locked` party. Public because a forum turn is told how many it has (agents.stand_line):
    founding turns on this count, so a citizen who cannot see it cannot judge the move the
    kernel is about to refuse."""
    platforms = {p.party_id: p.platform for p in parties}

    def defects(other: Citizen) -> bool:
        if other.party_affiliation in locked:
            return False
        if weighted_distance(other, founder.issue_positions) > other.blank_threshold:
            return False
        own = platforms.get(other.party_affiliation) if other.party_affiliation is not None else None
        return own is None or weighted_distance(other, founder.issue_positions) < weighted_distance(other, own)

    return [founder, *(c for c in citizens if c.citizen_id != founder.citizen_id and defects(c))]


def _join(citizen: Citizen, party_id: int, parties: list[Party]) -> str:
    if party_id not in {p.party_id for p in parties} or party_id == citizen.party_affiliation:
        return ""
    citizen.party_affiliation = party_id
    return f"join {party_id}"


def _found(
    citizen: Citizen, citizens: list[Citizen], parties: list[Party], config: PartiesConfig, tick: int,
    locked: Collection[int],
) -> str:
    if not config.birth_enabled or citizen.party_affiliation in locked:
        return ""
    founders = cofounders(citizen, citizens, parties, locked)
    if len(founders) < config.founding_ratio * len(citizens):
        return ""
    new_id = 1 + max(p.party_id for p in parties)
    parties.append(Party(party_id=new_id, platform=citizen.issue_positions, founded_tick=tick))
    for founder in founders:
        founder.party_affiliation = new_id
    return f"found {new_id}"


def apply_party_move(
    citizen: Citizen, move: Literal["none", "join", "leave", "found"], party_id: int,
    citizens: list[Citizen], parties: list[Party], config: PartiesConfig, tick: int, locked: Collection[int],
) -> str:
    """Apply one citizen's membership move to `citizens` and `parties`, and say what happened
    ("join 2", "leave", "found 5") -- "" when the kernel refused it. Founding needs
    `birth_enabled`, a founder outside the `locked` parties (locked_parties) and co-founders
    (the founder counts, the members of a locked party do not) for at least `founding_ratio` of
    the citizens; the new party's platform is the founder's own positions, founded at `tick`.
    Joining and leaving are never locked."""
    if move == "join":
        return _join(citizen, party_id, parties)
    if move == "leave" and citizen.party_affiliation is not None:
        citizen.party_affiliation = None
        return "leave"
    return _found(citizen, citizens, parties, config, tick, locked) if move == "found" else ""


def _reassign(citizens: list[Citizen], parties: list[Party], gone: set[int]) -> None:
    for c in citizens:
        if c.party_affiliation in gone:
            c.party_affiliation = assign_party_affiliation(c, parties)


def dissolve_small_parties(
    citizens: list[Citizen], parties: list[Party], config: PartiesConfig, seated: Collection[int] = (),
) -> list[tuple[int, int]]:
    """With `death_enabled`, drop every party below half the founding ratio of the citizens
    (the gap to founding is what keeps a party from being founded and dissolved in turn), bar
    the last party and any with seats in the assembly. Members go to the nearest party left;
    independents stay independent. Returns (party_id, members) per dissolved party."""
    if not config.death_enabled:
        return []
    size = Counter(c.party_affiliation for c in citizens)
    floor = config.founding_ratio / 2 * len(citizens)
    doomed = [p for p in parties if size[p.party_id] < floor and p.party_id not in seated][: len(parties) - 1]
    gone = {p.party_id for p in doomed}
    parties[:] = [p for p in parties if p.party_id not in gone]
    _reassign(citizens, parties, gone)
    return [(p.party_id, size[p.party_id]) for p in doomed]


@dataclass(frozen=True)
class PolicyRecord:
    """S4.2 (ADR-009): where enacted policy stood when an office's term began, and now; and (ADR-034) the
    economy's x(t) at the election, which every voter judges the same. `then` and `now` are empty when no
    legislation runs and only the economy is judged."""

    then: tuple[float, ...]
    now: tuple[float, ...]
    economy: float = 0.0
    cut_lines: tuple[int, ...] = ()
    """ADR-053: the issues whose cut only those who care judge (budget.cut_reaction); none: every issue is judged alike."""
    cut_weight: float = 1.0
    """ADR-053: how many times a cut counts to those who judge it."""


CARES = 0.10
"""ADR-053: the priority on a budget line from which a citizen judges its cut."""


def policy_gain(voter: Citizen, record: PolicyRecord, priorities: tuple[float, ...] | None = None) -> float:
    """How much closer policy came to the voter over the term (negative: farther); 0 with no policy record.
    `priorities` replaces the voter's issue weights.
    ADR-053: of the `cut_lines` the term lowered, a citizen judges those they put CARES or more on and sees the others as they
    stood; what those cuts do to the judgement, on top of everything else that moved, counts `cut_weight` times."""
    if not record.then:
        return 0.0
    before = weighted_distance(voter, record.then, priorities)
    if not record.cut_lines:
        return before - weighted_distance(voter, record.now, priorities)
    weights = voter.issue_priorities if priorities is None else priorities
    uncut = tuple(max(record.then[d], v) if d in record.cut_lines else v for d, v in enumerate(record.now))
    seen = tuple(v if weights[d] >= CARES else uncut[d] for d, v in enumerate(record.now))
    rest = before - weighted_distance(voter, uncut, priorities)
    return rest + record.cut_weight * (before - weighted_distance(voter, seen, priorities) - rest)


@dataclass(frozen=True)
class GoverningRecord:
    """S4.2: the parties a legislative election judges, and the policy they presided over."""

    parties: frozenset[int]
    policy: PolicyRecord
    story: NewsStory | None = None
    """The standing story when it is about a bill of the government's, with what its readers' judgement needs."""
    vote: VoteConfig | None = None
    press_seed: int = 0


def choose_party(
    voter: Citizen, parties: list[Party], governing: GoverningRecord | None = None, retrospection: float = 0.0,
    economic: float = 0.0,
) -> int | None:
    """Party-list analogue of build_ranking's vote rule (A5), for the
    legislative election (assembly_mode: party_list): nearest party
    platform by issue-priority-weighted distance, or blank (None) if even
    the nearest party is farther than the voter's own tolerance. Ties
    broken by the lowest party_id.

    S4.2 (ADR-009): with a `governing` record and a nonzero `retrospection`, the governing
    parties' utility (minus the distance) gains retrospection x policy_gain, and the voter
    picks the highest utility -- blank when even that falls below minus their tolerance.
    At zero it is the nearest-platform rule above, exactly."""
    utility = _party_utilities(voter, parties, governing, retrospection, economic)
    best = min(parties, key=lambda p: (-utility[p.party_id], p.party_id))
    return None if utility[best.party_id] < -voter.blank_threshold else best.party_id


def _party_utilities(
    voter: Citizen, parties: Sequence[Party], governing: GoverningRecord | None, retrospection: float, economic: float = 0.0,
) -> dict[int, float]:
    """Minus the weighted distance, plus retrospection x policy_gain and (ADR-034) economic x the economy for a
    governing party: the one utility choose_party and strategic_party both rank by (at zero weights, minus the
    distance exactly)."""
    gain = retrospection * policy_gain(voter, governing.policy) if governing is not None and retrospection else 0.0
    gain += economic * governing.policy.economy if governing is not None and economic else 0.0
    in_power = governing.parties if governing is not None else frozenset()
    told, behind = _government_story(voter, governing)
    return {
        party.party_id: -weighted_distance(voter, party.platform) + (gain if party.party_id in in_power else 0.0)
        + (told if party.party_id in behind else 0.0)
        for party in parties
    }


def _government_story(voter: Citizen, governing: GoverningRecord | None) -> tuple[float, tuple[int, ...]]:
    """A reader's judgement of the government's bill in the standing story, and the parties it falls on."""
    if governing is None or governing.story is None or governing.vote is None or not governing.story.parties:
        return 0.0, ()
    if not reads_press(governing.press_seed, voter.citizen_id, governing.vote.press_reach):
        return 0.0, ()
    return _story_gain(voter, governing.vote, governing.story), governing.story.parties


def viable_parties(choices: Sequence[int | None], threshold: float) -> frozenset[int]:
    """ADR-024's poll: the parties a vote clears the electoral threshold with, measured as allocate_seats
    measures it -- a share of the votes cast for parties, blanks left out, and at least one vote."""
    counts = Counter(choice for choice in choices if choice is not None)
    total = sum(counts.values())
    return frozenset(party for party, n in counts.items() if n / total >= threshold)


def strategic_party(
    voter: Citizen, parties: list[Party], sincere: int | None, viable: frozenset[int], margin: float,
    governing: GoverningRecord | None = None, retrospection: float = 0.0, economic: float = 0.0,
) -> int | None:
    """ADR-024, the wasted vote (Cox 1997): a voter whose sincere party falls below the threshold in the
    sincere vote votes instead for the best party above it, when that costs at most `margin` in utility (the
    utility choose_party maximises) and the party is still within their tolerance. A blank ballot, a party
    above the threshold or a margin of 0 leaves the sincere choice."""
    if margin <= 0 or sincere is None or sincere in viable or not viable:
        return sincere
    utility = _party_utilities(voter, [p for p in parties if p.party_id in viable | {sincere}], governing, retrospection, economic)
    best = max(viable & utility.keys(), key=lambda party_id: (utility[party_id], -party_id))
    worth_it = utility[sincere] - utility[best] <= margin and utility[best] >= -voter.blank_threshold
    return best if worth_it else sincere


def strategic_choices(
    voters: Sequence[Citizen], parties: list[Party], sincere: Sequence[int | None], margin: float, threshold: float,
    governing: GoverningRecord | None = None, retrospection: float = 0.0, economic: float = 0.0,
) -> list[int | None]:
    """ADR-024 over an electorate: the sincere vote is the poll, and each voter it strands may desert.
    At margin 0, the sincere vote."""
    if margin <= 0:
        return list(sincere)
    viable = viable_parties(sincere, threshold)
    return [strategic_party(v, parties, s, viable, margin, governing, retrospection, economic) for v, s in zip(voters, sincere)]


# ── 2. Candidacy rule ─────────────────────────────────────────────────────

def decide_candidacy(citizen: Citizen, config: CandidacyConfig) -> bool:
    """Design doc §2.4 dominant path: ambition_score crosses a fixed
    threshold. The rare rupture path (attempt_rupture_candidacy, below) is
    entirely separate — it is independent of perceived support by design,
    so it never calls this function."""
    return citizen.ambition_score >= config.ambition_threshold


def sympathizer_ratio(citizen: Citizen, population: list[Citizen]) -> float:
    """Proxy for "parrainages simulés" (§2.3): the fraction of the
    population who would sincerely consider `citizen` an acceptable choice
    (within their own blank_threshold), reusing the same tolerance concept
    already used for voting rather than inventing a new one. No social graph
    to ground "simulated signatures"/"perceived support" more directly.

    Public (not module-private) since v2 increment 2: also the "perceived
    support" input signal llm_behavior_engine.decide_candidacies gives the
    LLM for the dominant candidacy path, alongside its existing use as the
    rupture path's signature-ratio gate below."""
    sympathizers = sum(
        1 for other in population
        if weighted_distance(other, citizen.issue_positions) <= other.blank_threshold
    )
    return sympathizers / len(population)


def ballot_access_signature_ratio(citizen: Citizen, population: list[Citizen]) -> float:
    """ADR-003's fix: §2.3's ballot-access threshold ("parrainages simulés"),
    for the rupture path's signature bar (rupture_signature_ratio) below —
    deliberately NOT sympathizer_ratio, which this excludes `citizen`
    themself from the count and that one does not.

    sympathizer_ratio is the right function for its own two call sites
    (llm_behavior_engine's "perceived support" signal): a citizen's own
    trivial self-agreement is a defensible part of "how the population would
    receive you" as an LLM input signal, and changing that function would
    perturb every LLM run's byte-identical journal, past and future, for a
    concern this ADR was never about.

    A signature one gives oneself is not a signature. Before this fix,
    sympathizer_ratio floored at 1/population_size (every citizen counts
    themselves), which made the bar structurally unreachable at
    population_size <= 200 and silently live above it (ADR-003). Excluding
    self removes that floor at every population size — 0 external
    sympathizers gives 0.0, not 1/n — rather than merely raising the
    population size at which the floor stops mattering."""
    signatures = sum(
        1 for other in population
        if other.citizen_id != citizen.citizen_id
        and weighted_distance(other, citizen.issue_positions) <= other.blank_threshold
    )
    return signatures / len(population)


def attempt_rupture_candidacy(
    citizen: Citizen,
    population: list[Citizen],
    parties: list[Party],
    config: CandidacyConfig,
    rng: np.random.Generator,
) -> bool:
    """Design doc §2.4 rare path: a citizen may declare independently of
    perceived support, gated by a per-tick draw against a probability that
    scales with the citizen's own ideological disagreement, plus a reduced
    signature bar (rupture_signature_ratio) — never by ambition_score or by
    decide_candidacy. The RNG is always drawn from when the path is
    enabled (win or lose the coin flip) so draw order — and therefore
    reproducibility — never depends on the outcome.

    Resolves Points ouverts #1 ("quelle fonction de l'écart idéologique") --
    see plan-rupture-candidacy-threshold.md: "écart" is weighted_distance
    to the citizen's OWN affiliated party's platform (already in [0, 1] by
    construction), not to an incumbent (would break this path's per-tick
    temporal symmetry) or to the population centroid (measures absolute
    extremity, not disaffection with the party system). party_affiliation
    is always a concrete party_id here (assign_party_affiliation, called
    once at population init, never returns None -- unlike choose_party,
    a different function for legislative vote choice); a citizen who left their
    party (ADR-018) is measured against the nearest platform. The distance modulates rupture_base_probability only,
    never rupture_signature_ratio -- that bar is ADR-003's generic,
    already-calibrated ballot-access filter, a distinct §2.3 concern from
    this §2.4 probability. At distance 0 (perfectly represented by one's
    own party) the multiplier is exactly 1.0, so a fully-aligned citizen's
    probability is byte-identical to pre-this-change v1 behavior."""
    if not config.rupture_path_enabled:
        return False
    disagreement = min(
        weighted_distance(citizen, p.platform) for p in parties if citizen.party_affiliation in (None, p.party_id)
    )
    probability = config.rupture_base_probability * (1 + config.rupture_distance_multiplier * disagreement)
    if rng.random() >= probability:
        return False
    return ballot_access_signature_ratio(citizen, population) >= config.rupture_signature_ratio


def select_party_nominee(
    party_id: int, citizens: list[Citizen], config: CandidacyConfig
) -> Citizen | None:
    """Design doc §2.3: a party nominates exactly one candidate among its
    ambitious members. v0 has no LLM to arbitrate (§3.6.3 is v2+), so the
    nominee is the eligible citizen with the highest ambition_score, ties
    broken by the lowest citizen_id. Returns None if no member of this
    party clears the candidacy threshold this cycle."""
    eligible = [
        c for c in citizens if c.party_affiliation == party_id and decide_candidacy(c, config)
    ]
    if not eligible:
        return None
    return max(eligible, key=lambda c: (c.ambition_score, -c.citizen_id))


def select_party_nominee_from_declared(
    party_id: int, citizens: list[Citizen], declared_cids: set[int]
) -> Citizen | None:
    """v2 increment 2's LLM-path counterpart to select_party_nominee: same
    filter shape (party match) and same tiebreak (highest ambition_score,
    lowest citizen_id), but eligibility comes from decide_candidacies'
    outcome=1 set instead of decide_candidacy's bare threshold —
    party_nomination_choice itself (design doc dt=4, arbitrating among
    several eligible members) stays this increment's deterministic tiebreak,
    out of scope for the LLM. select_party_nominee/decide_candidacy stay
    untouched, still the baseline for §11.4's comparison."""
    eligible = [c for c in citizens if c.party_affiliation == party_id and c.citizen_id in declared_cids]
    if not eligible:
        return None
    return max(eligible, key=lambda c: (c.ambition_score, -c.citizen_id))


def vacate_office(citizen: Citizen) -> None:
    """v4 Lot 2: extracted from _hold_presidential_election's inline reset
    (PR #130) -- needed at three call sites once Lot 3 (floor recall) and
    Lot 5 (lost confidence vote) exist, and three divergent copies is
    exactly how PR #130's bug came back the first time."""
    citizen.role = Role.ELECTOR
    citizen.office = Office.NONE
    citizen.term_end_tick = None


def declare_candidacy(citizen: Citizen, *, keep_record: bool = False) -> None:
    """v0 has no campaign strategizing: a candidate runs on their own
    sincere position. revealed_position is pinned equal to pledged_platform
    (design doc §7bis.5) — the deviation this enables is a v2+ LLM effect,
    zero by construction here. With `keep_record`, a former officeholder runs
    on the position they held in office instead, so voters judge what they did."""
    citizen.role = Role.CANDIDATE
    if keep_record and citizen.mandates_served > 0 and citizen.revealed_position is not None:
        citizen.pledged_platform = citizen.revealed_position
        return
    citizen.pledged_platform = citizen.issue_positions
    citizen.revealed_position = citizen.issue_positions


# ── 3. Coalition rule ─────────────────────────────────────────────────────

def tiebreak_key(
    party_id: int, seats: dict[int, int], votes: dict[int, float], tiebreak: tuple[str, ...]
) -> tuple[float, ...]:
    """Public since v2 increment 5: also the initiator-designation rule
    llm_behavior_engine.decide_coalition reuses, so the LLM path and the
    deterministic baseline designate the same formateur (§3.7.1's `action=4
    propose` stays reserved-but-unused — see CoalitionAction, codebook.py)."""
    key: list[float] = []
    for criterion in tiebreak:
        if criterion == "seats":
            key.append(-float(seats.get(party_id, 0)))
        elif criterion == "votes":
            key.append(-float(votes.get(party_id, 0.0)))
        else:  # "party_id" — config.py already validated no other value can appear
            key.append(float(party_id))
    return tuple(key)


def form_coalition(
    party_platforms: dict[int, tuple[float, ...]],
    seats: dict[int, int],
    votes: dict[int, float],
    tiebreak: tuple[str, ...],
    majority_ratio: float,
    excluded: Collection[int] = (),
) -> list[int] | None:
    """DEMARRAGE-polity-v0.md §4 — nearest-ideological-neighbour coalition
    formation. Returns the ordered list of party_ids in the governing
    coalition, or None if no coalition reaches a majority even after every
    seated party is added (§4 point 3 — journal as `coalition_failed`;
    logging is the caller's job, this function only reports the outcome).

    1. Initiator = the seated party ranked first by `tiebreak` (config:
       [seats, votes, party_id] — every level explicit, never a bare
       max()/min() on dict insertion order).
    2. Remaining seated parties are added in ascending distance from the
       initiator's platform until the coalition crosses `majority_ratio`
       of all seats; ties in distance broken by seats descending, then
       party_id (this second cascade never includes votes — a distinct,
       fixed rule from the initiator's).

    ADR-042: `excluded` parties (partners that left over a broken agreement) take no part, but their
    seats still count toward the majority.
    """
    governing = [pid for pid, s in seats.items() if s > 0 and pid not in excluded]
    if not governing:
        return None

    total_seats = sum(seats.values())  # ADR-042: the excluded parties' seats still count
    majority_threshold = majority_ratio * total_seats

    initiator = min(governing, key=lambda pid: tiebreak_key(pid, seats, votes, tiebreak))
    coalition = [initiator]
    coalition_seats = seats[initiator]
    if coalition_seats > majority_threshold:
        return coalition

    remaining = [pid for pid in governing if pid != initiator]
    remaining.sort(
        key=lambda pid: (
            math.dist(party_platforms[pid], party_platforms[initiator]),
            -seats[pid],
            pid,
        )
    )
    for pid in remaining:
        coalition.append(pid)
        coalition_seats += seats[pid]
        if coalition_seats > majority_threshold:
            return coalition

    return None


# ── 4. Pressure action rule ─────────────────────────────────────────────

def deterministic_pressure_action(
    citizen: Citizen,
    gap: float,
    menu: PressureMenuConfig,
    *,
    can_sign: bool = False,
    can_launch: bool = False,
    tolerance_scale: float = 1.0,
) -> PressureAct:
    """v4 Lot 4/5, dt=10's §11.4 baseline for a citizen already past the
    awakening gate (accountability.select_consulted) -- this function never
    decides WHO is consulted, only what a consulted citizen does. `gap` and
    the two petition-availability facts are pre-computed by the caller and
    passed in, not recomputed here, precisely so this module never imports
    accountability.py -- the "who decides" module stays free of the "what
    is the institutional state" module. `can_sign`/`can_launch` are ignored
    entirely when `menu.petition_enabled` is false: `menu.petition_enabled`
    is the single authoritative gate, so a caller that computes the facts
    without consulting the menu still cannot produce an out-of-menu act.

    Gates MOBILIZE (and, from Lot 5, the petition actions) on the citizen's
    own blank_threshold (already the "unacceptable to me" bar on the same
    weighted-distance scale as self_gap, per build_ranking) rather than
    acting unconditionally: verified numerically that a sustained
    mobilization rate amplifies into an L drop by ~33x at the shipped
    decay/weight_in_ecart values, so an unconditional rule would crash L to
    its floor on the first tick of every term and make "L moves and
    recovers" untestable. This also keeps act=0 genuinely reachable under
    electoral_only, not just theoretically legal (§16.3: "y compris
    act=0").

    Priority chain when both petition_enabled and mobilization_enabled are
    true (the "both" modality of §7bis.2's 4-way menu): sign an open,
    unsigned petition; else launch one if none is open and the target
    isn't in cooldown; else mobilize; else wait for the election. Petition
    outranks mobilization because it is the only lever with an
    institutional consequence (it can trigger a binding confidence vote),
    while mobilization "ne déclenche rien automatiquement, il rend
    visible" (§7bis.4b) -- and because the REVERSE order makes "both"
    behaviorally identical to mobilization-only (a petition would never be
    launched), collapsing one of the menu's four modalities before Lot 8
    can compare them. This rigid preference is the §11.4 BASELINE ONLY --
    Lot 7's LLM sees the whole menu and arbitrates freely; the contrast
    between a rigid preference and a free arbitration is what the palier
    exists to measure.

    `tolerance_scale` (S4.3, emotions.tolerance_scale) scales the blank threshold this
    rule acts past: anger lowers it."""
    if gap < citizen.blank_threshold * tolerance_scale:
        return PressureAct.NOTHING
    if menu.petition_enabled:
        if can_sign:
            return PressureAct.SIGN_PETITION
        if can_launch:
            return PressureAct.LAUNCH_PETITION
    if menu.mobilization_enabled:
        return PressureAct.MOBILIZE
    return PressureAct.WAIT_FOR_ELECTION


# ── 5. Confidence-vote ballot rule (v4 Lot 5, §7bis.4a) ─────────────────

def build_confidence_ballot(voter: Citizen, holder: Citizen) -> bool:
    """True = keep. Reuses build_ranking/choose_party's acceptability bar:
    keep iff weighted_distance(voter, holder.revealed_position) is within
    voter.blank_threshold -- identical math to accountability.self_gap,
    kept local so this module's dependency set is unchanged (see
    deterministic_pressure_action's own reasoning for the same choice).
    Raises if the holder has no revealed_position (a contract violation:
    every officeholder gets one at candidacy declaration).

    Uses revealed_position, not pledged_platform: the referendum is on the
    maintien of the representative AS THEY ACTUALLY ARE. Through Lot 5,
    revealed_position == pledged_platform always (declare_candidacy pins
    them equal, and nothing diverges them until Lot 6's
    representative_response exists) -- so on the deterministic path,
    build_confidence_ballot(voter, holder) is EXACTLY
    ballot_ranks_above_blank(build_ranking(voter, [holder, ...]),
    candidate_label(holder)): build_ranking's own "above blank" cutoff is
    this same `<=` comparison, and because it is a strict partition (every
    within-tolerance candidate sorts before every out-of-tolerance one), a
    candidate's position relative to blank depends only on that
    candidate's own distance, never on who else is in the field. This
    makes keep_ratio (ballot_and_aggregation.confidence_keep_ratio) equal
    to mandate_strength for the whole term on the deterministic path --
    proven, not assumed, and pinned by test. Lot 6 is what breaks this,
    deliberately: once revealed_position can drift, the confidence vote
    decouples from the election and becomes a live sanction."""
    if holder.revealed_position is None:
        raise ValueError(f"citizen {holder.citizen_id} has no revealed_position")
    return weighted_distance(voter, holder.revealed_position) <= voter.blank_threshold


# ── 6. reaction_to_event baseline (v5 Lot 3, §8) ────────────────────────

def deterministic_reaction_to_event(event_type: EventType, config: EventsConfig, *, magnitude: float = 0.0) -> float:
    """v5 Lot 3, dt=8's §11.4 baseline: a flat, population-wide salience_delta,
    applied identically to every citizen by the caller -- no Citizen
    parameter here at all (stricter than deterministic_pressure_action's
    per-citizen `gap`), because dt=8's own baseline makes no per-citizen
    judgment by construction (this is also why ReactionMotif.
    EVENT_PERSONALLY_IRRELEVANT=403 is structurally unreachable on this
    path). SCANDAL returns config.scandal_magnitude verbatim -- deliberately
    NOT additionally capped by max_reaction_delta (EventsConfig's own
    docstring: the two fields must stay analytically separable, even where
    shipped defaults happen to match). ECONOMIC_SHOCK scales by the realized
    AR(1) magnitude, capped at max_reaction_delta -- NOT normalized by
    economy_shock_threshold (that would saturate to the cap on every call,
    since this branch only ever runs once the threshold is already
    crossed)."""
    if event_type is EventType.SCANDAL:
        return config.scandal_magnitude
    if event_type is EventType.ECONOMIC_SHOCK:
        return config.max_reaction_delta * min(1.0, abs(magnitude))
    raise ValueError(f"unhandled EventType: {event_type!r}")
