"""Typed journal events (S3.3): one frozen type per event_type, whose fields are
exactly that event's payload keys, and one registry every event-type set derives from.

Before this, a payload was a dict literal at its write site, and three modules kept
their own hand-grepped lists of event names -- run_digest's ALL_EVENT_TYPES,
viz_export's institutional set, indexer's presidential-election set -- each with a
docstring explaining which grep produced it and what the grep missed. A renamed key
or a new event could drift from all three silently; the golden references caught it
only for the two golden scenarios.

`payload()` produces the same dict the literal did, so journal bytes are unchanged:
- a field left at OMIT is absent from the payload, not null -- several keys exist only
  on one path (LLM provenance on pressure_action, `attempt` on a rerun election), and
  absent and null mean different things to a reader;
- an LlmProvenance field is flattened into its three keys.

`validate_event` checks a journal line against its type: known event_type, no key
missing, no key extra.
"""
from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, ClassVar


class _Omit:
    """Marks a payload key this event does not carry on this path."""

    def __repr__(self) -> str:
        return "OMIT"


OMIT: Any = _Omit()


@dataclass(frozen=True)
class LlmProvenance:
    """The three provenance keys LLM decision events carry since S0.3/S0.5."""

    llm_fallback: int
    retry_sampling_varied: int
    llm_call_id: str | None

    KEYS: ClassVar[tuple[str, ...]] = ("llm_fallback", "retry_sampling_varied", "llm_call_id")

    @classmethod
    def for_unit(
        cls, fallback: Mapping[int, bool], sampling_varied: Mapping[int, bool], call_ids: Mapping[int, str | None], unit: int,
    ) -> LlmProvenance:
        """From a decision outcome's per-unit maps (llm_fallback, retry_sampling_varied,
        llm_call_ids); a unit absent from a map is not a fallback, not a retry."""
        return cls(int(fallback.get(unit, False)), int(sampling_varied.get(unit, False)), call_ids.get(unit))


@dataclass(frozen=True, kw_only=True)
class Event:
    EVENT_TYPE: ClassVar[str]
    INSTITUTIONAL: ClassVar[bool] = False
    """An election, coalition, petition, recall or exogenous-shock event: the
    calendar-level story viz_export and the digest's timeline show."""
    PRESIDENT_ELECTION_OUTCOME: ClassVar[bool] = False
    LLM_DECISION: ClassVar[bool] = False
    """Written from a model decision (on the LLM path); carries codebook_version."""

    def payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        for field in dataclasses.fields(self):
            value = getattr(self, field.name)
            if value is OMIT:
                continue
            if isinstance(value, LlmProvenance):
                payload.update(dataclasses.asdict(value))
            else:
                payload[field.name] = value
        return payload

    @classmethod
    def payload_keys(cls) -> tuple[frozenset[str], frozenset[str]]:
        """(keys always present, keys present only on some paths)."""
        required: set[str] = set()
        optional: set[str] = set()
        for field in dataclasses.fields(cls):
            keys = LlmProvenance.KEYS if field.name == "provenance" else (field.name,)
            (optional if field.default is OMIT else required).update(keys)
        return frozenset(required), frozenset(optional)


# ── candidacy, nomination, campaign ───────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class CandidacyDeclared(Event):
    EVENT_TYPE = "candidacy_declared"
    path: str
    party_id: int = OMIT  # absent on the rupture path


@dataclass(frozen=True, kw_only=True)
class CandidacyConsidered(Event):
    EVENT_TYPE = "candidacy_considered"
    LLM_DECISION = True
    outcome: int
    path: str
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class PartyNominationChoice(Event):
    EVENT_TYPE = "party_nomination_choice"
    LLM_DECISION = True
    party_id: int
    contenders: list[int]
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class NominationLost(Event):
    EVENT_TYPE = "nomination_lost"
    party_id: int


@dataclass(frozen=True, kw_only=True)
class CampaignPositioning(Event):
    EVENT_TYPE = "campaign_positioning"
    LLM_DECISION = True
    shifts: list[dict[str, Any]]
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class ClampedAtBound(Event):
    EVENT_TYPE = "clamped_at_bound"
    decision_event: str
    dimensions: list[int]


# ── presidential election ─────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class VoteCast(Event):
    EVENT_TYPE = "vote_cast"
    LLM_DECISION = True
    blank: int
    ranking: list[int]
    provenance: LlmProvenance
    audit: int = OMIT  # 1 on an S4.1 audit ballot: asked of the model beside the utility vote, never counted


@dataclass(frozen=True, kw_only=True)
class ElectionInvalidated(Event):
    EVENT_TYPE = "election_invalidated"
    INSTITUTIONAL = True
    PRESIDENT_ELECTION_OUTCOME = True
    office: str  # Office value, e.g. "president"
    blank_share: float | None
    threshold: float
    attempt: int
    candidate_ids: list[int]
    barred_candidate_ids: list[int]
    next_attempt_tick: int
    # No `abstained` count here: a new whole number on a public event reaches the agents' prompts.
    abstained_by: dict[str, int] = OMIT
    returned_blank: int = OMIT  # ADR-051, as on Elected
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


@dataclass(frozen=True, kw_only=True)
class Elected(Event):
    EVENT_TYPE = "elected"
    INSTITUTIONAL = True
    PRESIDENT_ELECTION_OUTCOME = True
    office: str  # Office value, e.g. "president"
    attempt: int = OMIT  # present when blank_vote_competitive
    forced: int = OMIT
    abstained: int = OMIT  # S4.1: voters who stayed home, present once any did
    abstained_by: dict[str, int] = OMIT  # why, present with `abstained`; see _abstention_causes
    returned_blank: int = OMIT  # ADR-051: those who gave up or left and came back to vote blank, present once any did
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


@dataclass(frozen=True, kw_only=True)
class ElectionNoWinner(Event):
    EVENT_TYPE = "election_no_winner"
    INSTITUTIONAL = True
    PRESIDENT_ELECTION_OUTCOME = True
    office: str  # Office value, e.g. "president"
    attempt: int = OMIT
    forced: int = OMIT
    reason: str = OMIT  # "no_candidates" when the field was empty
    abstained: int = OMIT
    abstained_by: dict[str, int] = OMIT
    returned_blank: int = OMIT  # ADR-051, as on Elected
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


@dataclass(frozen=True, kw_only=True)
class MandatePledgeDeclared(Event):
    EVENT_TYPE = "mandate_pledge_declared"
    office: str  # Office value, e.g. "president"
    pledged_platform: list[float]
    mandates_served: int
    lame_duck: bool


@dataclass(frozen=True, kw_only=True)
class SnapElectionTriggered(Event):
    EVENT_TYPE = "snap_election_triggered"
    INSTITUTIONAL = True
    office: str  # Office value, e.g. "president"
    recalled_citizen_id: int | None
    next_attempt_tick: int


# ── legislative, coalition ────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class LegislativeResult(Event):
    EVENT_TYPE = "legislative_result"
    INSTITUTIONAL = True
    seats: dict[int, int]
    votes: dict[int, float]
    blank_count: int
    abstained: int = OMIT  # ADR-021: disengaged and exited citizens, present once any stayed home
    abstained_by: dict[str, int] = OMIT  # why, present with `abstained`
    deserted: int = OMIT  # ADR-024: voters who left a party below the threshold, present while strategic voting is on
    sincere_votes: dict[int, float] = OMIT  # ADR-024: the vote before desertion (the poll), present with `deserted`


@dataclass(frozen=True, kw_only=True)
class CoalitionFormed(Event):
    EVENT_TYPE = "coalition_formed"
    INSTITUTIONAL = True
    coalition: list[int]
    seats: dict[int, int]
    rounds_used: int = OMIT  # LLM negotiation only
    agreement: dict[int, int] = OMIT  # ADR-042: issue -> owning partner, present when an agreement is in force (two partners or more)


@dataclass(frozen=True, kw_only=True)
class CoalitionRuptured(Event):
    """ADR-042 option D: a law moved an issue a partner owns away from its platform; the partner leaves, and a
    coalition_formed or coalition_failed follows, the same tick, for the coalition formed again without it."""

    EVENT_TYPE = "coalition_ruptured"
    INSTITUTIONAL = True
    bill_id: int
    leavers: list[int]
    issues: list[int]


@dataclass(frozen=True, kw_only=True)
class CoalitionFailed(Event):
    EVENT_TYPE = "coalition_failed"
    INSTITUTIONAL = True
    coalition: None
    seats: dict[int, int]
    rounds_used: int = OMIT  # negotiated to a genuine no-majority
    aborted_at_round: int | None = OMIT  # cut short by an LLM failure
    rounds_completed: int = OMIT


@dataclass(frozen=True, kw_only=True)
class CoalitionDecision(Event):
    EVENT_TYPE = "coalition_decision"
    LLM_DECISION = True
    party_id: int
    action: int
    initiator: int | None
    round: int
    # No llm_fallback: a failed negotiation aborts the round instead of falling back.
    retry_sampling_varied: int
    llm_call_id: str | None
    leader: int = OMIT  # agents.coalition only: the party leader who answered, and what they said
    statement: str = OMIT
    rationale: str = OMIT
    note_to_self: str = OMIT
    llm_fallback: int = OMIT  # agents.coalition only: the leader never answered, so the party declined


# ── exogenous events ──────────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class ScandalOccurred(Event):
    EVENT_TYPE = "scandal_occurred"
    INSTITUTIONAL = True
    target: int | None


@dataclass(frozen=True, kw_only=True)
class EconomicShockTick(Event):
    EVENT_TYPE = "economic_shock_tick"
    INSTITUTIONAL = True
    x: float
    threshold: float


@dataclass(frozen=True, kw_only=True)
class ReactionToEvent(Event):
    EVENT_TYPE = "reaction_to_event"
    LLM_DECISION = True
    event_type: int
    target: int | None
    salience_delta: float
    magnitude: float = OMIT  # economic shocks only
    ctx: dict[str, Any] = OMIT  # LLM path only
    provenance: LlmProvenance = OMIT  # LLM path only


# ── accountability, pressure, petitions ───────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class RepresentativeResponse(Event):
    EVENT_TYPE = "representative_response"
    LLM_DECISION = True
    office: str  # Office value, e.g. "president"
    stance: int
    shifts: list[dict[str, Any]]
    ctx: dict[str, Any]
    unified_deviation: float | None
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class MandateDeviationRecorded(Event):
    EVENT_TYPE = "mandate_deviation_recorded"
    office: str  # Office value, e.g. "president"
    deviation: float | None
    unified_deviation: float | None


@dataclass(frozen=True, kw_only=True)
class PressStory(Event):
    """ADR-046: the tick's own story, one per seated president while `vote.press_reach` is above 0: the distance between the
    president's pledge and where they now stand, and how many citizens read the press. Its readers are told this gap, unless
    a `press_chosen` follows: then they are told that one's."""

    EVENT_TYPE = "press_story"
    office: str  # Office value, e.g. "president"
    gap: float  # unified_mandate_deviation, 0.0 for a holder with no pledge or no position yet
    readers: int  # citizens who read the press (reach x population, fixed per citizen for the run)


@dataclass(frozen=True, kw_only=True)
class PressNews(Event):
    """ADR-046 (press-news-attention.md): the story the editor ran this tick (`vote.press_editor`), the one its readers
    keep in mind until the next. The last three fields are the model journalist's (news_journalist.py), the provenance only when it was asked."""

    EVENT_TYPE = "press_news"
    LLM_DECISION = True
    kind: str  # press_story.BILL, PLEDGE or SCANDAL, or newsroom.PETITION, RUPTURE or CONFIDENCE
    issues: list[int]
    story_tick: int  # when what it tells happened
    bill_id: int = OMIT
    moved: int = OMIT  # readers whose views moved toward the bill, present the first time a bill runs under press_opinion
    offered: list[str] = OMIT  # the kinds it could run, in the order listed
    headline: str = OMIT  # "" when there was one story to run, or on a fallback
    provenance: LlmProvenance = OMIT


@dataclass(frozen=True, kw_only=True)
class PressChosen(Event):
    """ADR-046 step 5c: the story the model journalist ran this tick, picked from the term's `press_story` events
    (`vote.press_journalist`). `story_event_id` is the cited `press_story`; `figure` is its gap, the one the
    ballot, the approval and the briefings read until the next story. When the call failed, `provenance.llm_fallback` is 1 and
    the story is this tick's own (the rule-only press)."""

    EVENT_TYPE = "press_chosen"
    LLM_DECISION = True
    office: str  # Office value, e.g. "president"
    story_event_id: int
    story_tick: int
    figure: float
    framing: str  # one of llm_schemas.FRAMINGS, "" on a fallback
    headline: str  # "" on a fallback
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class PressureAction(Event):
    EVENT_TYPE = "pressure_action"
    LLM_DECISION = True
    target: int
    act: int
    ctx: dict[str, Any] = OMIT  # LLM path only
    provenance: LlmProvenance = OMIT  # LLM path only


@dataclass(frozen=True, kw_only=True)
class WakeChecked(Event):
    """ADR-058, under journal.reasons: the awakening gate over the whole population, and what each woken citizen met
    on the way to their act (choice_reasons.WakeNotes). Columns are indexed by citizen_id."""

    EVENT_TYPE = "wake_check"
    holder: int
    distance: list[float | None]
    base: list[float | None]
    threshold: list[float | None]
    moved: dict[str, Any]
    woken: list[int]
    limit: list[float | None] = OMIT
    scale: Any = OMIT
    no_sign: dict[str, list[int]] = OMIT
    no_launch: dict[str, list[int]] = OMIT


@dataclass(frozen=True, kw_only=True)
class PetitionLaunched(Event):
    EVENT_TYPE = "petition_launched"
    INSTITUTIONAL = True
    target: int
    signatures: int
    signed_ratio: float
    expires_at_tick: int


@dataclass(frozen=True, kw_only=True)
class PetitionSigned(Event):
    EVENT_TYPE = "petition_signed"
    target: int
    signatures: int
    signed_ratio: float


# ── legitimacy, confidence, recall ────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class LegitimacyUpdated(Event):
    EVENT_TYPE = "legitimacy_updated"
    office: str  # Office value, e.g. "president"
    legitimacy: float
    mandate_strength: float
    ecart: float
    approval: float = OMIT  # present when legitimacy.approval_weight > 0


@dataclass(frozen=True, kw_only=True)
class ConfidenceVoteTriggered(Event):
    EVENT_TYPE = "confidence_vote_triggered"
    INSTITUTIONAL = True
    office: str  # Office value, e.g. "president"
    # A petition's: absent when the floor called the vote (ADR-025), which no one signed.
    opened_at_tick: int | None = OMIT
    signatures: int = OMIT
    signed_ratio: float = OMIT
    cause: str = OMIT  # ADR-025: "legitimacy_floor" when the floor called the vote; absent for a petition


@dataclass(frozen=True, kw_only=True)
class ConfidenceVoteResult(Event):
    EVENT_TYPE = "confidence_vote_result"
    INSTITUTIONAL = True
    office: str  # Office value, e.g. "president"
    bf: int
    ballots: int
    keep: int
    keep_ratio: float
    retained: bool
    averted_recall: bool
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


@dataclass(frozen=True, kw_only=True)
class PetitionExpired(Event):
    EVENT_TYPE = "petition_expired"
    INSTITUTIONAL = True
    office: str  # Office value, e.g. "president"
    opened_at_tick: int | None
    signatures: int
    signed_ratio: float
    signature_threshold: float


@dataclass(frozen=True, kw_only=True)
class Recalled(Event):
    EVENT_TYPE = "recalled"
    INSTITUTIONAL = True
    office: str  # Office value, e.g. "president"
    legitimacy: float
    recall_floor: float
    trigger: str  # "legitimacy_floor" or "confidence_vote"


# ── sortition chamber ─────────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class SortitionRotation(Event):
    EVENT_TYPE = "sortition_rotation"
    seated: list[int]
    vacated: list[int]
    pool_relaxed: int


@dataclass(frozen=True, kw_only=True)
class ChamberDeliberation(Event):
    EVENT_TYPE = "chamber_deliberation"
    LLM_DECISION = True
    shifts: list[dict[str, Any]]
    ctx: dict[str, Any]
    chamber_deviation: float | None
    motif_corrected: int
    provenance: LlmProvenance


# ── ordinary legislation (S4.2) ───────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class BillProposed(Event):
    EVENT_TYPE = "bill_proposed"
    INSTITUTIONAL = True
    bill_id: int
    agenda_setter: str  # "president" or "government"
    proposer: int  # the president's citizen_id, or the government's initiating party_id
    dimensions: list[int]
    status_quo: list[float]  # policy on those dimensions before the bill
    proposal: list[float]
    drafted_by: str = OMIT  # "agent" when a president agent chose the bill (agents.py)


@dataclass(frozen=True, kw_only=True)
class BillVoted(Event):
    EVENT_TYPE = "bill_voted"
    bill_id: int
    reading: int  # 1, or 2 after the chamber's suspensive veto
    yes_seats: int
    no_seats: int
    yes_parties: list[int]
    passed: int
    conceded: list[int] = OMIT  # ADR-042: partners voting yes only because the agreement binds them, present under an agreement
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


@dataclass(frozen=True, kw_only=True)
class BillBlocked(Event):
    """The president blocked a passed bill under cohabitation."""

    EVENT_TYPE = "bill_blocked"
    INSTITUTIONAL = True
    bill_id: int


@dataclass(frozen=True, kw_only=True)
class BillReviewed(Event):
    EVENT_TYPE = "bill_reviewed"
    bill_id: int
    yes: int
    no: int
    veto: int
    returns_at_tick: int = OMIT  # present when the veto suspended the bill
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


@dataclass(frozen=True, kw_only=True)
class BillEnacted(Event):
    EVENT_TYPE = "bill_enacted"
    INSTITUTIONAL = True
    bill_id: int
    dimensions: list[int]
    old_values: list[float]
    new_values: list[float]
    enacted: int  # bills enacted so far in the run, this one included
    overridden: int = OMIT  # ADR-048: 1 when the president would have blocked it and the assembly carried it past them


@dataclass(frozen=True, kw_only=True)
class PolicyStatus(Event):
    """Yearly: the policy in force and how congruent it is with the population."""

    EVENT_TYPE = "policy_status"
    policy: list[float]
    median_distance: float
    mean_citizen_distance: float


@dataclass(frozen=True, kw_only=True)
class BudgetStatus(Event):
    """Yearly, with budget.enabled: the books of the year just ended (budget.py, ADR-053; at tick 0, the balanced
    opening), in years of the run's starting budget. The year's deficit is spending - revenue + interest."""

    EVENT_TYPE = "budget_status"
    spending: float
    revenue: float
    interest: float  # on the debt owed when the year opened
    debt: float  # owed after this year's deficit; below 0, savings


@dataclass(frozen=True, kw_only=True)
class SocietyEnded(Event):
    """The run stops here, short of its last tick: nothing is journaled after it. Today one cause, "bankruptcy"
    (ADR-053): the year's books left more debt than budget.bankruptcy_debt."""

    EVENT_TYPE = "society_ended"
    INSTITUTIONAL = True
    year: int  # the simulated year whose books closed it, 1 for the first
    cause: str
    debt: float  # in years of the run's starting budget
    ceiling: float  # budget.bankruptcy_debt


@dataclass(frozen=True, kw_only=True)
class BudgetProposed(Event):
    """Yearly, with budget.enabled: the budget its drafter puts to the assembly (ADR-053). Only the lines it moves are
    listed; `bill_id` is numbered with the bills, so a rupture over it names one thing."""

    EVENT_TYPE = "budget_proposed"
    bill_id: int
    agenda_setter: str  # "president" or "government"
    proposer: int
    dimensions: list[int]
    status_quo: list[float]
    proposal: list[float]
    unmet: float = OMIT  # money of the interest to cover that the lines could not find, in years of the starting budget


@dataclass(frozen=True, kw_only=True)
class BudgetVoted(Event):
    """The assembly's one reading of a budget. It takes effect when it passed and was not blocked; otherwise last
    year's lines carry on."""

    EVENT_TYPE = "budget_voted"
    bill_id: int
    yes_seats: int
    no_seats: int
    yes_parties: list[int]
    passed: int
    conceded: list[int] = OMIT  # ADR-042: as on bill_voted
    blocked: int = OMIT  # 1 when the president blocked it (budget.cohabitation_block)
    overridden: int = OMIT  # ADR-048: 1 when the assembly carried it past the president's block
    why: dict[str, Any] = OMIT  # ADR-058, under journal.reasons


# ── dynamic citizens (S4.3) ───────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class OpinionDynamicsStep(Event):
    """One opinion-dynamics update of the whole population (opinion_dynamics.py)."""

    EVENT_TYPE = "opinion_dynamics_step"
    mean_shift: float
    max_shift: float
    influenced: int
    radicalised: int = OMIT  # ADR-033: citizens an angry shock-struck push moved this update, present while radical_step > 0
    persuaded: int = OMIT  # ADR-043: citizens the president's restated positions moved by a counted amount this tick, present while persuasion_step > 0


@dataclass(frozen=True, kw_only=True)
class CitizenReplaced(Event):
    """A generation turns over (demography.py, ADR-035): this citizen's slot now holds a newcomer, who took
    the average views of the `circle` of citizens they were tied to, plus noise, and was assigned to a party."""

    EVENT_TYPE = "citizen_replaced"
    party_id: int | None
    circle: int


@dataclass(frozen=True, kw_only=True)
class TiesRewired(Event):
    """The social ties moved (social_graph.py, ADR-036): `moved` of the `ties` were dropped by one end and tied
    elsewhere, and the average distance between the views of two tied citizens is now `mean_gap`."""

    EVENT_TYPE = "ties_rewired"
    moved: int
    ties: int
    mean_gap: float


@dataclass(frozen=True, kw_only=True)
class EmotionsUpdated(Event):
    """The population's mean emotions after this tick's appraisal (emotions.py)."""

    EVENT_TYPE = "emotions_updated"
    anger: float
    anxiety: float
    enthusiasm: float


@dataclass(frozen=True, kw_only=True)
class EngagementUpdated(Event):
    """How many citizens have stopped voting and signing (disengaged) or left for good (exited),
    after this tick's anger (emotions.py, ADR-021)."""

    EVENT_TYPE = "engagement_updated"
    disengaged: int
    exited: int


@dataclass(frozen=True, kw_only=True)
class ExtraLegalAct(Event):
    """The president refused to leave at the end of their last term, and the kernel resolved it
    (regime.py, ADR-022): `success` 1 keeps them in office for another term, irregularly; 0
    removes them."""

    EVENT_TYPE = "extra_legal_act"
    INSTITUTIONAL = True
    act: str
    approval: float
    probability: float
    success: int


@dataclass(frozen=True, kw_only=True)
class CampaignRun(Event):
    """ADR-023: a nominee campaigned on one issue, and the citizens it reached now weigh that
    issue more when they compare candidates. Institutional: a campaign is public."""

    EVENT_TYPE = "campaign_run"
    INSTITUTIONAL = True
    issue: int
    audience: str
    citizens: int
    step: float


# ── agents (ADR-014) ──────────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class AgentTurn(Event):
    """One agent's turn (agents.py): the moves the kernel applied, and the agent's own words."""

    EVENT_TYPE = "agent_turn"
    LLM_DECISION = True
    role: str
    shifts: list[dict[str, Any]]  # applied to the agent's stated position, {dimension, delta}
    bill: list[dict[str, Any]]  # the bill's moves, {dimension, delta}; empty when none was proposed
    speech: str
    rationale: str
    note_to_self: str
    other_initiative: str  # something the rules do not offer: recorded, never applied
    provenance: LlmProvenance
    # ADR-022: a president's answer to the extra-legal act ("none" or "refuse_to_leave"), present when the act
    # is on the menu -- recorded whether or not it is legal that tick, so an act not taken is in the journal too.
    extra_legal: str = OMIT


@dataclass(frozen=True, kw_only=True)
class VoteIntentionPoll(Event):
    """The poll presidential nominees campaign on (simple_rules.first_choices)."""

    EVENT_TYPE = "vote_intention_poll"
    shares: list[dict[str, Any]]  # {citizen_id, share} per candidate
    blank: float
    abstain: float


# ── constitution (ADR-015) ────────────────────────────────────────────────

@dataclass(frozen=True, kw_only=True)
class ConstitutionAmended(Event):
    """An article of the constitution changed; the new value holds from this tick on."""

    EVENT_TYPE = "constitution_amended"
    INSTITUTIONAL = True
    article: str  # config path, e.g. "institutions.presidential_method"
    old: Any
    new: Any
    version: int  # the constitution's version once amended (the founding one is 0)
    source: str  # "scripted": the run's config ordered it; "vote": the chamber ratified it


@dataclass(frozen=True, kw_only=True)
class AmendmentProposed(Event):
    """The president put an amendment to the chamber, which votes it next tick."""

    EVENT_TYPE = "amendment_proposed"
    INSTITUTIONAL = True
    article: str
    value: Any
    old: Any
    reason: str
    threshold: float  # the share of the chamber the yes votes must beat (constitution.threshold_for)
    by: str = OMIT  # ADR-047: "citizen" for a citizen initiative; absent for the president's proposals


@dataclass(frozen=True, kw_only=True)
class AmendmentVote(Event):
    """One chamber member's vote on the pending amendment (agents.decide_ballot)."""

    EVENT_TYPE = "amendment_vote"
    LLM_DECISION = True
    article: str
    vote: str  # "yes", "no", or "none" when every attempt failed (counted against)
    statement: str
    rationale: str
    note_to_self: str
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class ForumPost(Event):
    """One citizen's turn on the forum (agents.decide_forum): what they posted, "" when they kept
    silent or every attempt failed."""

    EVENT_TYPE = "forum_post"
    LLM_DECISION = True
    post: str
    rationale: str
    note_to_self: str
    provenance: LlmProvenance
    shift_issue: int = -1
    """The issue the speaker's mind moved on after reading (ADR-017), -1 for none."""
    shift_logit: float = 0.0
    """How far the kernel moved them on it (signed, toward the high pole positive)."""
    party_move: str = ""
    """The membership move the kernel applied (ADR-018): "join 2", "leave", "found 5"; "" for none."""


@dataclass(frozen=True, kw_only=True)
class PartyFounded(Event):
    """A citizen founded a party on their own positions, with the citizens who sided with them."""

    EVENT_TYPE = "party_founded"
    INSTITUTIONAL = True
    party_id: int
    members: int
    platform: list[float]


@dataclass(frozen=True, kw_only=True)
class PartyDissolved(Event):
    """A party fell below half the founding ratio; its members went to the nearest party."""

    EVENT_TYPE = "party_dissolved"
    INSTITUTIONAL = True
    party_id: int
    members: int


@dataclass(frozen=True, kw_only=True)
class PartyRepositioned(Event):
    """A party's leader took its yearly decision (leaders.py, ADR-040): by `rule`, having read a poll share of `share` (the
    citizens the party is nearest to), it moved its platform `shift` far, to `platform` (a shift of 0: it stayed)."""

    EVENT_TYPE = "party_repositioned"
    party_id: int
    rule: str
    share: float
    shift: float
    platform: list[float]


@dataclass(frozen=True, kw_only=True)
class PresidentRepositioned(Event):
    """ADR-049: the sitting president moved `shift` far toward the citizens' mean position, to `platform`."""

    EVENT_TYPE = "president_repositioned"
    shift: float
    platform: list[float]


@dataclass(frozen=True, kw_only=True)
class AmendmentResolved(Event):
    """The chamber's tally of the pending amendment: ratified, or not."""

    EVENT_TYPE = "amendment_resolved"
    INSTITUTIONAL = True
    article: str
    value: Any
    yes: int
    members: int
    threshold: float
    ratified: int


@dataclass(frozen=True, kw_only=True)
class ReferendumHeld(Event):
    """The citizens' vote on a voting-method change the chamber ratified: those who would have
    ranked the new method's winner above the old one's, against those who would not."""

    EVENT_TYPE = "referendum_held"
    INSTITUTIONAL = True
    article: str
    value: Any
    trigger: str
    yes: int
    no: int
    passed: int


@dataclass(frozen=True, kw_only=True)
class StakeholdersDrawn(Event):
    """ADR-047: who the citizens with a stake are, and their goals. `order` ranks every citizen: the stakeholders are
    the first `count` in it who have not left for good, so one who exits is followed by the next."""

    EVENT_TYPE = "stakeholders_drawn"
    count: int
    order: list[int]
    goals: list[str]  # aligned with `order`


@dataclass(frozen=True, kw_only=True)
class StakeholderTurnTaken(Event):
    """ADR-047: one stakeholder's turn: their goal and whether it is met as they choose, each lever they pulled and
    what the kernel made of it, in their own words."""

    EVENT_TYPE = "stakeholder_turn"
    LLM_DECISION = True
    goal: str
    goal_met: int
    pressure: str  # the act chosen: none, launch, sign, mobilize (the pressure_action the accountability phase applies)
    party_move: str  # the move the kernel applied ("join 2", "leave", "found 5"), "" for none or refused
    stand: str  # "declared", "refused: <why>", or "" when they did not ask
    initiative: str  # "proposed", "closed: <why>", or "" when they proposed none
    message_to: int  # the recipient of their private message, -1 for none
    rationale: str
    note_to_self: str
    provenance: LlmProvenance


@dataclass(frozen=True, kw_only=True)
class PrivateMessageSent(Event):
    """ADR-047: a stakeholder's private message; only its recipient reads it, at their next turn (agents.AgentMemory)."""

    EVENT_TYPE = "private_message"
    to: int
    text: str


# ── registry ──────────────────────────────────────────────────────────────

EVENT_CLASSES: tuple[type[Event], ...] = (
    CandidacyDeclared, CandidacyConsidered, PartyNominationChoice, NominationLost, CampaignPositioning,
    ClampedAtBound, VoteCast, ElectionInvalidated, Elected, ElectionNoWinner, MandatePledgeDeclared,
    SnapElectionTriggered, LegislativeResult, CoalitionFormed, CoalitionFailed, CoalitionDecision, CoalitionRuptured,
    ScandalOccurred, EconomicShockTick, ReactionToEvent, RepresentativeResponse, MandateDeviationRecorded,
    PressureAction, WakeChecked, PetitionLaunched, PetitionSigned, LegitimacyUpdated, ConfidenceVoteTriggered,
    ConfidenceVoteResult, PetitionExpired, Recalled, SortitionRotation, ChamberDeliberation,
    OpinionDynamicsStep, CitizenReplaced, TiesRewired, EmotionsUpdated, BillProposed, BillVoted, BillBlocked, BillReviewed, BillEnacted, PolicyStatus, BudgetStatus, SocietyEnded, BudgetProposed, BudgetVoted,
    AgentTurn, VoteIntentionPoll, ConstitutionAmended, AmendmentProposed, AmendmentVote, AmendmentResolved, ForumPost,
    ReferendumHeld, EngagementUpdated, ExtraLegalAct, CampaignRun, PartyFounded, PartyDissolved, PartyRepositioned,
    PresidentRepositioned,
    StakeholdersDrawn, StakeholderTurnTaken, PrivateMessageSent,
    PressStory, PressChosen, PressNews,
)

EVENT_TYPES: dict[str, type[Event]] = {cls.EVENT_TYPE: cls for cls in EVENT_CLASSES}
ALL_EVENT_TYPES: frozenset[str] = frozenset(EVENT_TYPES)
INSTITUTIONAL_EVENT_TYPES: frozenset[str] = frozenset(t for t, cls in EVENT_TYPES.items() if cls.INSTITUTIONAL)
PRESIDENT_ELECTION_OUTCOMES: frozenset[str] = frozenset(
    t for t, cls in EVENT_TYPES.items() if cls.PRESIDENT_ELECTION_OUTCOME
)
LLM_DECISION_EVENT_TYPES: frozenset[str] = frozenset(t for t, cls in EVENT_TYPES.items() if cls.LLM_DECISION)


def validate_event(event: Mapping[str, Any]) -> list[str]:
    """What is wrong with one parsed journal line against its registered type; empty
    when nothing is."""
    event_type = event.get("event_type")
    cls = EVENT_TYPES.get(str(event_type))
    if cls is None:
        return [f"unknown event_type {event_type!r}"]
    required, optional = cls.payload_keys()
    keys = set((event.get("payload") or {}).keys())
    problems = [f"{event_type}: missing payload key {key!r}" for key in sorted(required - keys)]
    problems += [f"{event_type}: unexpected payload key {key!r}" for key in sorted(keys - required - optional)]
    return problems
