"""ADR-058: what each choice was made from, as journaled under `journal.reasons`.

Every number here is handed over by the code that decided with it; this module only lays it out for the journal.
Floats are rounded to DIGITS places, so a reader takes the outcome (who woke, who voted how) from its own key and
never by comparing two rounded numbers. Columns are indexed by citizen_id.
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any

from api.domain.polity.accountability import WakeCheck
from api.domain.polity.citizen import Citizen
from api.domain.polity.events import OMIT
from api.domain.polity.legislation import AssemblyVote, ChamberReview
from api.domain.polity.simple_rules import BLANK_LABEL, citizen_id_from_label

DIGITS = 4


def _short(value: float) -> float:
    return round(float(value), DIGITS)


def _id(label: str) -> int:
    """A ballot label as a citizen id; -1 for the Blank."""
    return -1 if label == BLANK_LABEL else citizen_id_from_label(label)


def _column(population: int, values: Mapping[int, Any]) -> list[Any]:
    return [values.get(cid) for cid in range(population)]


def _shared(column: list[Any]) -> Any:
    """The one value when every citizen who has one has the same, else the column."""
    given = [value for value in column if value is not None]
    return given[0] if given and given.count(given[0]) == len(given) else column


def _grouped(reasons: Mapping[int, str | None]) -> dict[str, list[int]]:
    groups: dict[str, list[int]] = {}
    for cid, reason in reasons.items():
        if reason is not None:
            groups.setdefault(reason, []).append(cid)
    return groups


# ── wake up, too far to accept, can they sign ─────────────────────────────


class WakeNotes:
    """One holder's tick: the awakening gate's checks, then what each woken citizen met on the way to their act."""

    def __init__(self) -> None:
        self.checks: list[WakeCheck] = []
        self.limits: dict[int, tuple[float, float]] = {}
        """(blank threshold, anger's scale on it), for those the rule decided for."""
        self.no_sign: dict[int, str | None] = {}
        self.no_launch: dict[int, str | None] = {}

    def payload(self, population: int, woken: Sequence[int]) -> dict[str, Any]:
        """The fields of the tick's WakeChecked event."""
        terms = sorted({name for check in self.checks for name in check.moved})
        moved = {
            name: _shared(_column(population, {c.citizen_id: _short(c.moved.get(name, 0.0)) for c in self.checks}))
            for name in terms if any(c.moved.get(name) for c in self.checks)
        }
        limits = {cid: _short(limit) for cid, (limit, _) in self.limits.items()}
        scales = {cid: _short(scale) for cid, (_, scale) in self.limits.items()}
        return dict(
            distance=_column(population, {c.citizen_id: _short(c.distance) for c in self.checks}),
            base=_column(population, {c.citizen_id: _short(c.base) for c in self.checks}),
            threshold=_column(population, {c.citizen_id: _short(c.threshold) for c in self.checks}),
            moved=moved,
            woken=list(woken),
            limit=_column(population, limits) if limits else OMIT,
            scale=_shared(_column(population, scales)) if scales else OMIT,
            no_sign=_grouped(self.no_sign) or OMIT,
            no_launch=_grouped(self.no_launch) or OMIT,
        )


# ── the president ─────────────────────────────────────────────────────────


def confidence_ballots(voters: Sequence[Citizen], ballots: Sequence[bool]) -> dict[str, Any]:
    """Who kept and who removed; anyone in neither list cast no ballot."""
    return {
        "keep": [voter.citizen_id for voter, keep in zip(voters, ballots) if keep],
        "remove": [voter.citizen_id for voter, keep in zip(voters, ballots) if not keep],
    }


def election(
    citizens: Sequence[Citizen], nominees: Sequence[Citizen], home: Mapping[int, str | None],
    traces: Mapping[int, Mapping[str, Sequence[float]]], ballots: Mapping[int, list[str]], returned: Collection[int],
) -> dict[str, Any]:
    """A presidential election, citizen by citizen. `traces` are utility_ballot's own distances and scores, in the
    nominees' order; none for a ballot a model cast. `home` holds why those kept home were; who voted nothing despite
    not being kept home was indifferent."""
    why_home = {
        cid: reason or ("indifferent" if cid not in ballots else None)
        for cid, reason in home.items() if cid not in returned
    }
    why: dict[str, Any] = {
        "candidates": [c.citizen_id for c in nominees],
        "limit": [_short(c.blank_threshold) for c in citizens],
        "ballot": [[_id(label) for label in ballots[c.citizen_id]] if c.citizen_id in ballots else None for c in citizens],
        "home": _grouped(why_home),
    }
    if traces:
        for key in ("distance", "score"):
            why[key] = _column(len(citizens), {cid: [_short(x) for x in trace[key]] for cid, trace in traces.items() if trace})
    if returned:
        why["returned"] = sorted(returned)
    return why


def runoff(finalists: Sequence[str], choices: Mapping[int, str | None], population: int) -> dict[str, Any]:
    """Second round: who went through, and whom each ballot counted for (-1 the Blank, None no one)."""
    return {
        "finalists": [_id(label) for label in finalists],
        "choice": _column(population, {cid: None if label is None else _id(label) for cid, label in choices.items()}),
    }


def lot(draws: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The tie lots the count drew (tie_lot.recording), by citizen id."""
    return [{"tied": [_id(n) for n in d["tied"]], "picked": _id(d["picked"]), "place": d["place"]} for d in draws]


# ── the assembly and the chamber ──────────────────────────────────────────


def party_votes(vote: AssemblyVote) -> dict[str, Any]:
    """[party, distance from its platform to the policy in force, to the bill's, why it voted so] per seated party."""
    return {"parties": [[party, _short(quo), _short(new), reason] for party, quo, new, reason in vote.stands]}


def chamber_votes(review: ChamberReview) -> dict[str, Any]:
    """[member, 1 yes or 0 no, distance from their position to the policy in force, to the bill's] per member."""
    return {"members": [[cid, int(yes), _short(quo), _short(new)] for cid, yes, quo, new in review.votes]}
