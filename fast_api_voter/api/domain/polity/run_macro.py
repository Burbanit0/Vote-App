"""A run's institutional story over time, for the run explorer's macro curves and
timeline: the sitting president's standing tick by tick, the mix of pressure citizens put
on them, each election's outcome with its turnout, why people stayed home and its blank share, the
legislature's own, and the term bands with the institutional events laid over them.

A figure the journal does not hold stays None with its source named, never estimated:
blank share is exact when an invalidation check journaled it or every ballot was
journaled, a sample reading when only S4.1's audit ballots were, and unavailable
otherwise.

The budget (ADR-053) is read from the journal's own events, for a run that had one; how much
debt bankrupts is the run's setting, which the journal names only when it happens.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from api.domain.polity.budget import LINES
from api.domain.polity.codebook import PressureAct
from api.domain.polity.events import INSTITUTIONAL_EVENT_TYPES
from api.domain.polity.indexer import segment_terms

BlankSource = Literal["invalidation_check", "ballots", "audit_sample"]
ElectionOutcome = Literal["elected", "no_winner", "invalidated"]
Scalar = int | float | str | bool | None

_OUTCOMES: Mapping[str, ElectionOutcome] = {
    "elected": "elected", "election_no_winner": "no_winner", "election_invalidated": "invalidated",
}
TIMELINE_EVENT_TYPES = frozenset(INSTITUTIONAL_EVENT_TYPES | {"sortition_rotation"})


@dataclass(frozen=True)
class TickStanding:
    tick: int
    president: int | None
    legitimacy: float | None
    ecart: float | None
    mandate_strength: float | None
    acts: tuple[int, ...]
    """Pressure actions journaled this tick, counted by PressureAct code."""
    approval: float | None = None
    """legitimacy.approval, journaled only while legitimacy.approval_weight > 0."""


@dataclass(frozen=True)
class ElectionPoint:
    tick: int
    outcome: ElectionOutcome
    winner: int | None
    forced: bool
    turnout: float | None
    """Share of the population casting a ballot; None when no vote was held or recorded."""
    blank_share: float | None
    blank_source: BlankSource | None
    abstained_by: Mapping[str, float] | None = None
    """Why people stayed home, as shares of the population; None when the journal gives no reason."""


@dataclass(frozen=True)
class LegislativePoint:
    tick: int
    seats: Mapping[int, int]
    blank_rate: float | None
    turnout: float | None = None
    abstained_by: Mapping[str, float] | None = None


@dataclass(frozen=True)
class TermBand:
    holder: int
    start_tick: int
    end_tick: int
    ended_by: str
    lame_duck: bool
    mandate_strength: float | None


@dataclass(frozen=True)
class TimelineEntry:
    tick: int
    event_type: str
    citizen_id: int | None
    details: Mapping[str, Scalar]
    """The payload's scalar fields; lists and objects are left to the event log."""


@dataclass(frozen=True)
class BudgetBooks:
    """One year's money, in years of the run's starting budget, and each budget line's level as the year closed."""

    tick: int
    year: int
    """0 for the opening, before any year has run."""
    spending: float
    revenue: float
    interest: float
    debt: float
    levels: tuple[float, ...]
    """In the order of Budget.lines, from the policy_status journaled on the same tick."""


@dataclass(frozen=True)
class BudgetMove:
    issue: int
    before: float
    after: float


@dataclass(frozen=True)
class BudgetVote:
    tick: int
    year: int
    """The year the budget is for."""
    agenda_setter: str
    yes_seats: int
    no_seats: int
    passed: bool
    blocked: bool
    overridden: bool
    unmet: float | None
    moves: tuple[BudgetMove, ...]
    """What was proposed: it happened only if the budget passed and was not blocked."""


@dataclass(frozen=True)
class Ending:
    tick: int
    year: int
    cause: str
    debt: float
    ceiling: float


@dataclass(frozen=True)
class Budget:
    lines: tuple[int, ...]
    """The budget's issues, taxation first."""
    books: tuple[BudgetBooks, ...]
    votes: tuple[BudgetVote, ...]
    ceiling: float | None
    """The debt above which the state is bankrupt; None when the run's settings do not say."""
    ended: Ending | None


@dataclass(frozen=True)
class RunMacro:
    standings: tuple[TickStanding, ...]
    elections: tuple[ElectionPoint, ...]
    legislative: tuple[LegislativePoint, ...]
    terms: tuple[TermBand, ...]
    timeline: tuple[TimelineEntry, ...]
    budget: Budget | None = None
    """None for a run without a budget."""


def _by_tick(events: Sequence[Mapping[str, Any]]) -> dict[int, list[Mapping[str, Any]]]:
    grouped: dict[int, list[Mapping[str, Any]]] = defaultdict(list)
    for event in events:
        grouped[int(event["tick"])].append(event)
    return grouped


def _standing(tick: int, events: Sequence[Mapping[str, Any]], president: int | None) -> TickStanding:
    readings = [e["payload"] for e in events if e["event_type"] == "legitimacy_updated" and e.get("citizen_id") == president]
    reading = readings[-1] if president is not None and readings else {}
    acts = Counter(int(e["payload"]["act"]) for e in events if e["event_type"] == "pressure_action")
    return TickStanding(
        tick=tick, president=president,
        legitimacy=reading.get("legitimacy"), ecart=reading.get("ecart"), mandate_strength=reading.get("mandate_strength"),
        acts=tuple(acts.get(int(act), 0) for act in PressureAct),
        approval=reading.get("approval"),
    )


def _blank_reading(outcome: Mapping[str, Any], events: Sequence[Mapping[str, Any]]) -> tuple[float | None, BlankSource | None]:
    if outcome["event_type"] == "election_invalidated":
        share = outcome["payload"].get("blank_share")
        return (float(share), "invalidation_check") if share is not None else (None, None)
    ballots = [e["payload"] for e in events if e["event_type"] == "vote_cast"]
    if not ballots:
        return None, None
    share = sum(1 for b in ballots if b["blank"]) / len(ballots)
    return share, "audit_sample" if any(b.get("audit") for b in ballots) else "ballots"


def _abstained_by(payload: Mapping[str, Any], population: int) -> dict[str, float] | None:
    causes = payload.get("abstained_by")
    return {str(cause): int(count) / population for cause, count in causes.items()} if causes else None


def _election(outcome: Mapping[str, Any], events: Sequence[Mapping[str, Any]], population: int) -> ElectionPoint:
    payload = outcome["payload"]
    held = outcome["event_type"] == "elected" or (outcome["event_type"] == "election_no_winner" and payload.get("reason") != "no_candidates")
    blank_share, blank_source = _blank_reading(outcome, events)
    return ElectionPoint(
        tick=int(outcome["tick"]),
        outcome=_OUTCOMES[outcome["event_type"]],
        winner=outcome.get("citizen_id") if outcome["event_type"] == "elected" else None,
        forced=bool(payload.get("forced")),
        turnout=1.0 - int(payload.get("abstained", 0)) / population if held else None,
        blank_share=blank_share,
        blank_source=blank_source,
        abstained_by=_abstained_by(payload, population),
    )


def _legislative(event: Mapping[str, Any], population: int) -> LegislativePoint:
    payload = event["payload"]
    cast = sum(float(v) for v in payload["votes"].values()) + int(payload["blank_count"])
    voters = cast + int(payload.get("abstained", 0))
    return LegislativePoint(
        tick=int(event["tick"]),
        seats={int(party): int(seats) for party, seats in payload["seats"].items()},
        blank_rate=int(payload["blank_count"]) / cast if cast else None,
        turnout=cast / voters if voters else None,
        abstained_by=_abstained_by(payload, population),
    )


def _timeline_entry(event: Mapping[str, Any]) -> TimelineEntry:
    payload = event.get("payload") or {}
    return TimelineEntry(
        tick=int(event["tick"]), event_type=str(event["event_type"]), citizen_id=event.get("citizen_id"),
        details={key: value for key, value in sorted(payload.items()) if isinstance(value, int | float | str | bool) or value is None},
    )


def _budget_vote(event: Mapping[str, Any], proposal: Mapping[str, Any], year: int) -> BudgetVote:
    payload = event["payload"]
    return BudgetVote(
        tick=int(event["tick"]), year=year, agenda_setter=proposal["agenda_setter"],
        yes_seats=int(payload["yes_seats"]), no_seats=int(payload["no_seats"]), passed=bool(payload["passed"]),
        blocked=bool(payload.get("blocked")), overridden=bool(payload.get("overridden")), unmet=proposal.get("unmet"),
        moves=tuple(
            BudgetMove(issue=d, before=old, after=new)
            for d, old, new in zip(proposal["dimensions"], proposal["status_quo"], proposal["proposal"])
        ),
    )


def _ending(events: Sequence[Mapping[str, Any]]) -> Ending | None:
    return next((
        Ending(tick=int(e["tick"]), **{key: e["payload"][key] for key in ("year", "cause", "debt", "ceiling")})
        for e in events if e["event_type"] == "society_ended"
    ), None)


def _budget(events: Sequence[Mapping[str, Any]], ceiling: float | None) -> Budget | None:
    policy: Sequence[float] = ()
    books: list[BudgetBooks] = []
    votes: list[BudgetVote] = []
    proposals: dict[int, Mapping[str, Any]] = {}
    for event in events:
        kind, tick, payload = event["event_type"], int(event["tick"]), event.get("payload") or {}
        if kind == "policy_status":
            policy = payload["policy"]
        elif kind == "budget_status":
            books.append(BudgetBooks(
                tick=tick, year=len(books), spending=payload["spending"], revenue=payload["revenue"],
                interest=payload["interest"], debt=payload["debt"], levels=tuple(policy[d] for d in LINES),
            ))
        elif kind == "budget_proposed":
            proposals[payload["bill_id"]] = payload
        elif kind == "budget_voted":
            # a vote follows the books of its tick, so as many books are closed as its year's number
            votes.append(_budget_vote(event, proposals[payload["bill_id"]], year=len(books)))
    if not books:
        return None
    ended = _ending(events)
    return Budget(lines=LINES, books=tuple(books), votes=tuple(votes), ceiling=ended.ceiling if ended else ceiling, ended=ended)


def build_macro(
    events: Sequence[Mapping[str, Any]], population: int, last_tick: int, bankruptcy_debt: float | None = None,
) -> RunMacro:
    terms = segment_terms(events, last_tick)
    by_tick = _by_tick(events)

    def president_at(tick: int) -> int | None:
        """A term covers [start, end); one still open when the run ended covers its last tick too."""
        return next((t.holder_id for t in terms
                     if t.start_tick <= tick < t.end_tick or (t.ended_by == "run_end" and tick == t.end_tick)), None)

    return RunMacro(
        standings=tuple(_standing(tick, by_tick.get(tick, []), president_at(tick)) for tick in range(last_tick + 1)),
        elections=tuple(
            _election(e, by_tick[int(e["tick"])], population) for e in events if e["event_type"] in _OUTCOMES
        ),
        legislative=tuple(_legislative(e, population) for e in events if e["event_type"] == "legislative_result"),
        terms=tuple(
            TermBand(holder=t.holder_id, start_tick=t.start_tick, end_tick=t.end_tick, ended_by=t.ended_by,
                     lame_duck=t.lame_duck, mandate_strength=t.mandate_strength)
            for t in terms
        ),
        timeline=tuple(_timeline_entry(e) for e in events if e["event_type"] in TIMELINE_EVENT_TYPES),
        budget=_budget(events, bankruptcy_debt),
    )
