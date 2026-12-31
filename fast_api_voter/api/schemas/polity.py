"""Response schemas for /api/v2/polity/* — the run explorer.

Every model is `extra="forbid"`: these shapes are generated into the Vote App's
TypeScript types, and a field the frontend was never told about is a contract bug.
Per-citizen codes are typed as `Literal` unions, so the frontend's lenses switch over
exactly the codes the replay can produce (api/domain/polity/run_frames.py).
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

Scalar = Union[bool, int, float, str, None]
XY = List[float]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── /runs ──────────────────────────────────────────────────────────────────

class PolityRunSummary(_Model):
    key: str = Field(..., description="Stable run key: sha256 of the root label and the run's path inside it, 16 hex characters.")
    label: str = Field(..., description="The run root's label.")
    relative_path: str = Field(..., description="The run's directory inside its root.")
    run_id: str
    generation: str = Field(..., description="Which files the run carries: provenanced, checkpointed or journal_only.")
    engine: Optional[str] = Field(None, description="llm or deterministic.")
    outcome: Optional[str] = Field(None, description="The digest's outcome (completed, crashed, interrupted), when a digest exists.")
    population: Optional[int] = None
    years: Optional[int] = None
    seed: Optional[int] = None
    ticks_reached: Optional[int] = None
    ticks_planned: Optional[int] = None
    ended: Optional[str] = Field(None, description="Why the simulated society ended (bankruptcy); null when it did not.")


class PolityRunList(_Model):
    runs: List[PolityRunSummary]


# ── /runs/{run_key} ────────────────────────────────────────────────────────

class PolityIssueWeight(_Model):
    issue: int = Field(..., description="0-indexed issue dimension.")
    weight: float = Field(..., description="Signed loading of the issue on the axis.")


class PolityCensusPositions(_Model):
    year: int
    xy: List[XY] = Field(..., description="One [x, y] per citizen, in citizen_id order.")


class PolityProjection(_Model):
    method: Literal["latent", "pca"] = Field(..., description="latent: the population's own two factors; pca: principal components of the tick-0 census.")
    positions: Literal["static", "yearly"] = Field(..., description="yearly: citizens move once a year, at each census (opinion dynamics).")
    axes: List[List[PolityIssueWeight]] = Field(..., description="For each of the two axes, the issues loading most on it.")
    citizens: List[PolityCensusPositions]


class PolityParty(_Model):
    party_id: int
    xy: XY


class PolityCensusParties(_Model):
    year: int
    parties: List[Optional[int]] = Field(..., description="Each citizen's party at this census (None: no party), in citizen_id order.")


class PolityTerm(_Model):
    holder: int
    start_tick: int
    end_tick: int
    ended_by: str = Field(..., description="legitimacy_floor, confidence_vote, election or run_end.")
    lame_duck: bool
    mandate_strength: Optional[float] = None


class PolityTimelineEntry(_Model):
    tick: int
    event_type: str
    citizen_id: Optional[int] = None
    details: Dict[str, Scalar] = Field(..., description="The event payload's scalar fields.")


class PolityStanding(_Model):
    tick: int
    president: Optional[int] = None
    legitimacy: Optional[float] = None
    ecart: Optional[float] = None
    mandate_strength: Optional[float] = None
    acts: List[int] = Field(..., description="Pressure actions journaled this tick, counted by act code 0-4.")
    approval: Optional[float] = Field(
        None, description="Share of citizens approving the president's conduct; journaled only while legitimacy.approval_weight > 0."
    )


ABSTAINED_BY = (
    "Why people stayed home, as shares of the population, by cause: gave_up, away, indifferent, blank_only. "
    "Null when nobody did, or when the run's journal predates the reasons."
)


class PolityElection(_Model):
    tick: int
    outcome: Literal["elected", "no_winner", "invalidated"]
    winner: Optional[int] = None
    forced: bool
    turnout: Optional[float] = Field(None, description="Share of the population casting a ballot; null when no vote was held or recorded.")
    blank_share: Optional[float] = None
    blank_source: Optional[Literal["invalidation_check", "ballots", "audit_sample"]] = Field(
        None, description="Where blank_share comes from; null when the journal holds no reading.")
    abstained_by: Optional[Dict[str, float]] = Field(None, description=ABSTAINED_BY)


class PolitySeats(_Model):
    party_id: int
    seats: int


class PolityLegislative(_Model):
    tick: int
    seats: List[PolitySeats]
    blank_rate: Optional[float] = None
    turnout: Optional[float] = Field(None, description="Share of the population casting a ballot.")
    abstained_by: Optional[Dict[str, float]] = Field(None, description=ABSTAINED_BY)


class PolityMotif(_Model):
    code: int
    label: str


class PolityBudgetBooks(_Model):
    tick: int
    year: int = Field(..., description="The year these books close; 0 for the opening.")
    spending: float = Field(..., description="In years of the run's starting budget, as revenue, interest and debt.")
    revenue: float
    interest: float
    debt: float = Field(..., description="Owed after this year; below 0, savings.")
    levels: List[float] = Field(..., description="Each budget line's level (0-1) as the year closed, in the order of `lines`.")


class PolityBudgetMove(_Model):
    issue: int = Field(..., description="0-indexed issue dimension.")
    before: float
    after: float


class PolityBudgetVote(_Model):
    tick: int
    year: int = Field(..., description="The year the budget is for.")
    agenda_setter: Literal["president", "government"]
    yes_seats: int
    no_seats: int
    passed: bool
    blocked: bool = Field(..., description="The president blocked it: last year's lines carry on.")
    overridden: bool
    unmet: Optional[float] = Field(None, description="Money of the interest to cover that the lines could not find.")
    moves: List[PolityBudgetMove] = Field(..., description="What was proposed; applied only if passed and not blocked.")


class PolityEnding(_Model):
    tick: int
    year: int
    cause: str
    debt: float
    ceiling: float


class PolityBudget(_Model):
    lines: List[int] = Field(..., description="The budget's issues, taxation first.")
    books: List[PolityBudgetBooks]
    votes: List[PolityBudgetVote]
    ceiling: Optional[float] = Field(None, description="The debt above which the state is bankrupt, in years of the starting budget.")
    ended: Optional[PolityEnding] = None


class PolityRunOverview(_Model):
    key: str
    label: str
    run_id: str
    population: int
    ticks_per_year: int
    last_tick: int
    last_checkpoint_tick: Optional[int] = None
    vote_coverage: Literal["all", "audit_sample", "none"] = Field(
        ..., description="all: every ballot journaled; audit_sample: only S4.1's audit ballots; none: no ballot journaled.")
    unknown_event_types: List[str]
    projection: PolityProjection
    parties: List[PolityParty] = Field(..., description="Every party the run had, at its platform: parties are founded and dissolved, platforms never move.")
    citizen_parties: List[PolityCensusParties] = Field(..., description="Each census year's party of every citizen.")
    terms: List[PolityTerm]
    timeline: List[PolityTimelineEntry]
    standings: List[PolityStanding]
    elections: List[PolityElection]
    legislative: List[PolityLegislative]
    motifs: List[PolityMotif]
    budget: Optional[PolityBudget] = Field(None, description="The yearly budget (ADR-053); null for a run without one.")


# ── /runs/{run_key}/frames ─────────────────────────────────────────────────

class PolityPresident(_Model):
    citizen_id: int
    xy: XY = Field(..., description="Where the president's revealed position sits on the map.")
    pledged_xy: Optional[XY] = Field(None, description="Where their pledge sits.")
    legitimacy: Optional[float] = None
    ecart: Optional[float] = None
    mandate_strength: Optional[float] = None
    lame_duck: bool


class PolityFrame(_Model):
    tick: int
    partial: bool = Field(..., description="The tick ran after the last checkpoint: journaled, never confirmed.")
    status: List[Literal[0, 1, 2]] = Field(..., description="Per citizen: 0 elector, 1 candidate, 2 elected.")
    chamber: List[Literal[0, 1]] = Field(..., description="Per citizen: 1 when seated in the sortition chamber.")
    act: List[Literal[-1, 0, 1, 2, 3, 4]] = Field(..., description="Per citizen: the pressure act taken this tick, -1 for none.")
    vote: List[Literal[-1, 0, 1, 2]] = Field(..., description="Per citizen: -1 no journaled ballot, 0 blank, 1 for the winner, 2 for another candidate.")
    candidacy: List[Literal[-1, 0, 1, 2, 3, 4]] = Field(
        ..., description="Per citizen, the furthest stage reached this tick: -1 none, 0 declined, 1 declared, 2 nomination lost, 3 standing, 4 elected.")
    president: Optional[PolityPresident] = None


class PolityFrames(_Model):
    key: str
    from_tick: int
    to_tick: int
    frames: List[PolityFrame]


# ── /runs/{run_key}/citizens/{citizen_id} ──────────────────────────────────

class PolityBiographyEntry(_Model):
    tick: int
    event_type: str
    role: Literal["actor", "target", "listed"]
    motif: Optional[int] = None
    motif_label: Optional[str] = None
    rationale: Optional[str] = Field(None, description="The model's rationale, cut at 280 characters.")
    details: Dict[str, Scalar]


class PolityBiographySections(_Model):
    roles: List[PolityBiographyEntry]
    turns: List[PolityBiographyEntry] = Field(..., description="An agent's turns (ADR-014): speech, moves, bill, note to self.")
    candidacies: List[PolityBiographyEntry]
    votes: List[PolityBiographyEntry]
    pressure_acts: List[PolityBiographyEntry]
    petitions: List[PolityBiographyEntry]
    other: List[PolityBiographyEntry]


class PolityReceived(_Model):
    tick: int
    event_type: str
    code: Optional[int] = Field(
        None, description="The pressure act, the rank ballots gave the citizen (0 = first choice), or the event reacted to (1 scandal, 2 economic shock); null for a signature.")
    count: int


class PolityCensusYear(_Model):
    year: int
    role: str
    office: str
    party: Optional[int] = None


class PolityCitizen(_Model):
    key: str
    citizen_id: int
    sections: PolityBiographySections
    received: List[PolityReceived]
    census: List[PolityCensusYear]


# ── /runs/{run_key}/record ─────────────────────────────────────────────────

class PolityIssueMove(_Model):
    issue: int = Field(..., description="0-indexed issue dimension.")
    delta: float = Field(..., description="How far it moves: on the 0-1 scale for a law or a leader's stated position, in logits for a forum post.")
    before: Optional[float] = Field(None, description="The policy before the bill; null for a stated position, journaled as a step only.")
    after: Optional[float] = None
    pledge: Optional[float] = Field(None, description="Where the sitting president's pledge stands on the issue.")


class PolityBillReading(_Model):
    reading: int = Field(..., description="1, or 2 after the chamber suspended the bill.")
    yes_seats: int
    no_seats: int
    yes_parties: List[int]
    conceded: List[int] = Field(..., description="Partners that voted yes only because the coalition's agreement binds them.")
    passed: bool
    seats: List[PolitySeats] = Field(..., description="The assembly that voted.")


class PolityTally(_Model):
    yes: int
    no: int = Field(..., description="Everyone else asked: for an amendment, a member who gave no usable answer counts here.")


class PolityVoice(_Model):
    citizen_id: Optional[int] = None
    party_id: Optional[int] = Field(None, description="The party a leader answers for, in coalition talks.")
    answer: str = Field(..., description="yes, no or none for a chamber member's ballot; join, decline or none for a party. none: no usable answer.")
    round: Optional[int] = None
    words: Optional[str] = Field(None, description="What they said in public.")
    rationale: Optional[str] = None
    note_to_self: Optional[str] = None


class PolityPollShare(_Model):
    citizen_id: int
    share: float


class PolityStory(_Model):
    topic: Literal["bill", "pledge", "scandal", "petition", "rupture", "confidence_vote"]
    issues: List[int] = Field(..., description="The issues it names; empty for a story about none.")
    story_tick: int = Field(..., description="When what it tells happened.")
    note: Optional[Literal["one_story", "no_answer", "no_news"]] = Field(None, description="Why the model journalist's story has no headline of its own.")
    moved: Optional[int] = Field(None, description="Readers whose views it moved toward its bill; journaled the first time a bill runs.")
    readers: Optional[int] = Field(None, description="Citizens who read the newspaper that quarter.")


class PolityRecordEntry(_Model):
    id: int = Field(..., description="The entry's position in the record.")
    tick: int
    kind: Literal[
        "pledge", "campaign", "speech", "law", "coalition", "amendment", "petition", "confidence_vote", "recall",
        "extra_legal", "post", "turn", "message", "election", "assembly", "scandal", "shock", "story",
    ]
    citizen_id: Optional[int] = Field(None, description="Who acted: the speaker, the proposer, the petition's launcher, the message's sender.")
    party_id: Optional[int] = Field(None, description="The party that proposed a government bill.")
    to: Optional[int] = Field(None, description="The message's recipient, or the president a petition targets.")
    words: Optional[str] = Field(None, description="What was said, whole. Null when the run journaled no text.")
    rationale: Optional[str] = None
    note_to_self: Optional[str] = None
    other_initiative: Optional[str] = Field(None, description="Something the agent wanted that the rules do not offer: recorded, never applied.")
    failed: bool = Field(..., description="The model gave no usable answer, so the turn is silent.")
    outcome: Optional[Literal[
        "enacted", "rejected", "blocked", "suspended", "pending", "formed", "failed", "ruptured", "ratified", "expired",
        "lapsed", "confidence_vote", "kept", "lost", "stayed", "removed", "elected", "no_winner", "invalidated",
    ]] = None
    resolved_tick: Optional[int] = None
    positions: List[float] = Field(..., description="A pledge's position on every issue; empty otherwise.")
    moves: List[PolityIssueMove]
    readings: List[PolityBillReading]
    overridden: bool = Field(..., description="A law the president would have blocked, carried past them by the assembly.")
    review: Optional[PolityTally] = Field(None, description="The sortition chamber's review of a bill.")
    seats: List[PolitySeats] = Field(..., description="The assembly's seats when it was elected or a coalition was discussed.")
    coalition: List[int] = Field(..., description="The partners, or the parties that left a ruptured coalition.")
    article: Optional[str] = Field(None, description="The constitution's article an amendment changes, as a config path.")
    old: Scalar = None
    new: Scalar = None
    threshold: Optional[float] = Field(None, description="The share to exceed (amendment) or reach (petition).")
    tally: Optional[PolityTally] = Field(None, description="The chamber's vote on an amendment, or the citizens' to keep the president.")
    referendum: Optional[PolityTally] = None
    voices: List[PolityVoice]
    signatures: Optional[int] = None
    signed_ratio: Optional[float] = None
    goal: Optional[str] = Field(None, description="A stakeholder's goal: office, seats, or policy:<issue> (ADR-047).")
    acts: List[str] = Field(..., description="The levers pulled in a citizen's turn or post, each as 'lever: what the kernel applied'.")
    poll: List[PolityPollShare] = Field(..., description="The vote intentions before a presidential election, highest first.")
    magnitude: Optional[float] = Field(None, description="An economic shock's size.")
    story: Optional[PolityStory] = Field(None, description="A newspaper story (ADR-046); its headline, when a model wrote one, is `words`.")


class PolityRecordLink(_Model):
    source: int
    target: int
    reason: Literal[
        "same_turn", "pledged_issue", "same_issue", "coalition_vote", "broke_coalition", "petition_vote", "removed",
        "vacancy", "conversation", "elected", "seated", "told",
    ] = Field(..., description="What ties the two entries in the journal. Never a claim that one caused the other.")


class PolityPressPoint(_Model):
    tick: int
    gap: float = Field(..., description="Distance between the president's pledge and where they stand.")
    readers: int


class PolityRunRecord(_Model):
    key: str
    issues_named: bool = Field(..., description="Whether the run's prompts gave the issues their names (agents.ISSUES); elsewhere they are only numbers.")
    entries: List[PolityRecordEntry] = Field(..., description="In journal order.")
    links: List[PolityRecordLink]
    press: List[PolityPressPoint] = Field(..., description="What the press told its readers, tick by tick (ADR-046); empty without a press.")
