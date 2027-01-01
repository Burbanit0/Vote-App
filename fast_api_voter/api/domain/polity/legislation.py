"""S4.2 (docs/adr/ADR-009-ordinary-legislation.md): the policy status quo and the rules a
bill follows -- drafting, the assembly reading, the president's cohabitation block and the
sortition chamber's review. Pure functions over caller-assembled state; the tick phase that
runs them and journals what happened lives in run_polity_simulation.py.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field

from api.domain.polity.accountability import weighted_euclidean
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import LegislationConfig
from api.domain.polity.parties import Party

GOVERNMENT = "government"
PRESIDENT = "president"


@dataclass(frozen=True)
class Bill:
    bill_id: int
    agenda_setter: str
    """PRESIDENT or GOVERNMENT."""
    proposer: int
    """The president's citizen_id, or the government's initiating party_id."""
    dimensions: tuple[int, ...]
    proposal: tuple[float, ...]
    """The policy value the bill sets on each of `dimensions`."""
    returns_at_tick: int | None = None
    """Set once the chamber has vetoed it: when it returns for a second reading."""

    def enacted(self, policy: Sequence[float]) -> tuple[float, ...]:
        """`policy` with this bill's values in place."""
        values = dict(zip(self.dimensions, self.proposal))
        return tuple(values.get(d, value) for d, value in enumerate(policy))


@dataclass
class Legislature:
    """Everything legislation carries from tick to tick (checkpointed whole)."""

    policy: tuple[float, ...]
    seats: dict[int, int] | None = None
    """From the last legislative election; None before the first."""
    votes: dict[int, float] | None = None
    """ADR-026: the party votes of the last legislative election, re-seated under other rules for the president."""
    votes_tick: int | None = None
    """ADR-026: the tick of that election, whose seeded lot the re-seating draws its ties from."""
    coalition: tuple[int, ...] | None = None
    """The governing coalition that election formed, or the one formed again after a rupture (ADR-042); None when none did."""
    agreement: dict[int, int] | None = None
    """ADR-042: the coalition's agreement in force, issue -> the partner that owns it; None without one."""
    excluded: tuple[int, ...] = ()
    """ADR-042: the partners that left the coalition over a broken agreement, out of it until the next legislative election."""
    policy_at_term_start: tuple[float, ...] | None = None
    """Policy when the sitting president's term began."""
    policy_at_assembly_start: tuple[float, ...] | None = None
    """Policy when the sitting assembly was elected."""
    suspended: Bill | None = None
    bills_drafted: int = 0
    """Numbers the bills and, with the budget on, the yearly budgets (ADR-053)."""
    bills_enacted: int = 0
    budget_start: tuple[float, ...] | None = None
    """ADR-053: the policy the run started on, which the budget counts rises from; None with the budget off."""
    debt: float = 0.0
    """ADR-053: owed after the last year booked, in years of the starting budget; kept across presidents and assemblies."""


def population_median(citizens: Sequence[Citizen]) -> tuple[float, ...]:
    """Each issue's median position across the population."""
    columns = zip(*(c.issue_positions for c in citizens))
    return tuple(_median(sorted(column)) for column in columns)


def _median(values: list[float]) -> float:
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2


def draft_bill(
    policy: Sequence[float], aim: Sequence[float], priorities: Sequence[float], config: LegislationConfig, *,
    bill_id: int, agenda_setter: str, proposer: int,
) -> Bill | None:
    """Move policy toward `aim` on the issues with the largest priority-weighted gap (at most
    max_bill_dimensions, ties to the lower issue), each by at most max_bill_step. None when
    policy already stands at the aim."""
    gaps = sorted(
        ((priority * abs(target - value), d) for d, (value, target, priority) in enumerate(zip(policy, aim, priorities))),
        key=lambda gap: (-gap[0], gap[1]),
    )
    dimensions = tuple(sorted(d for gap, d in gaps[:config.max_bill_dimensions] if gap > 0))
    if not dimensions:
        return None
    step = config.max_bill_step
    proposal = tuple(policy[d] + max(-step, min(step, aim[d] - policy[d])) for d in dimensions)
    return Bill(bill_id=bill_id, agenda_setter=agenda_setter, proposer=proposer, dimensions=dimensions, proposal=proposal)


@dataclass(frozen=True)
class AssemblyVote:
    yes_seats: int
    no_seats: int
    yes_parties: tuple[int, ...]
    passed: bool
    conceded: tuple[int, ...] = ()
    """ADR-042: the partners that vote yes only because the agreement binds them."""
    stands: tuple[tuple[int, float, float, str], ...] = field(default=(), compare=False)
    """Per seated party: (party, its platform's distance to the policy in force, to the bill's, why it voted so)."""


def draw_agreement(
    partners: Sequence[int], seats: Mapping[int, int], platforms: Mapping[int, Sequence[float]], policy: Sequence[float], issues: int,
) -> dict[int, int]:
    """ADR-042: issue -> owning partner. The partners, most seats first (ties: coalition order), take turns at the free
    issue where their platform is farthest from `policy` (ties: the lower issue), until each owns `issues` of them."""
    order = sorted(partners, key=lambda p: -seats.get(p, 0))
    owned: dict[int, int] = {}
    for _ in range(issues):
        for p in order:
            free = [d for d in range(len(policy)) if d not in owned]
            if free:
                owned[max(free, key=lambda d: (abs(platforms[p][d] - policy[d]), -d))] = p
    return owned


def _bound(platform: Sequence[float], policy: Sequence[float], bill: Bill, owned: Mapping[int, int], platforms: Mapping[int, Sequence[float]], me: int) -> bool:
    """ADR-042: a partner's vote under the agreement. It sets aside each issue of the bill another partner owns that the
    bill moves toward that owner's platform, and judges the rest as today; yes when nothing is left."""
    values = dict(zip(bill.dimensions, bill.proposal))
    rest = [
        d for d in bill.dimensions
        if (owner := owned.get(d)) in (None, me) or owner not in platforms
        or abs(values[d] - platforms[owner][d]) >= abs(policy[d] - platforms[owner][d])
    ]
    enacted = [values[d] if d in rest else v for d, v in enumerate(policy)]
    return not rest or math.dist(platform, enacted) < math.dist(platform, policy)


def _concessions(
    parties: Sequence[Party], seats: Mapping[int, int], policy: Sequence[float], bill: Bill, agreement: Mapping[int, int],
    partners: Sequence[int], yes: Sequence[int],
) -> list[int]:
    """ADR-042: the seated partners voting no that the agreement turns to yes."""
    platforms = {p.party_id: p.platform for p in parties}
    seated = [pid for pid in partners if seats.get(pid, 0) > 0 and pid in platforms and pid not in yes]
    return [pid for pid in seated if _bound(platforms[pid], policy, bill, agreement, platforms, pid)]


def _by_coalition(
    parties: Sequence[Party], seats: Mapping[int, int], policy: Sequence[float], bill: Bill, agreement: Mapping[int, int] | None,
    partners: Sequence[int], yes: Sequence[int], discipline: bool,
) -> tuple[list[int], list[int]]:
    """The partners the coalition turns or holds to yes: those conceding under the agreement (ADR-042), and under discipline
    (ADR-048) every seated one but those the bill harms on an issue they own."""
    conceded = _concessions(parties, seats, policy, bill, agreement, partners, yes) if agreement else []
    if not discipline:
        return conceded, []
    platforms = {p.party_id: p.platform for p in parties}
    harmed = broken_by(agreement or {}, platforms, policy, bill.enacted(policy)).values()
    return conceded, [pid for pid in partners if seats.get(pid, 0) > 0 and pid not in harmed]


def assembly_vote(
    parties: Sequence[Party], seats: Mapping[int, int], policy: Sequence[float], bill: Bill, majority_ratio: float,
    agreement: Mapping[int, int] | None = None, partners: Sequence[int] = (), *, discipline: bool = False,
) -> AssemblyVote:
    """Each seated party votes for the bill iff it brings policy strictly closer to its
    platform; the bill passes when the seats for it exceed majority_ratio of all seats.
    ADR-042: under an `agreement`, a partner also votes yes when the agreement's rule says so (it only ever concedes).
    ADR-048: under `discipline`, every partner also votes yes unless the bill moves an issue it owns away from its platform."""
    enacted = bill.enacted(policy)
    distances = {
        p.party_id: (math.dist(p.platform, policy), math.dist(p.platform, enacted))
        for p in parties if seats.get(p.party_id, 0) > 0
    }
    yes = [party for party, (quo, new) in distances.items() if new < quo]
    conceded, backed = _by_coalition(parties, seats, policy, bill, agreement, partners, yes, discipline)
    voted = set(yes) | set(conceded) | set(backed)
    in_order = tuple(p.party_id for p in parties if p.party_id in voted)
    yes_seats = sum(seats[pid] for pid in in_order)
    total = sum(seats.values())
    return AssemblyVote(
        yes_seats=yes_seats, no_seats=total - yes_seats, yes_parties=in_order, passed=yes_seats > majority_ratio * total,
        conceded=tuple(pid for pid in in_order if pid in conceded),
        stands=_stands(distances, yes, conceded, backed),
    )


def _stands(
    distances: Mapping[int, tuple[float, float]], yes: Collection[int], conceded: Collection[int], backed: Collection[int],
) -> tuple[tuple[int, float, float, str], ...]:
    """AssemblyVote.stands: each seated party's two distances and why it voted so."""
    why = {**dict.fromkeys(backed, "discipline"), **dict.fromkeys(conceded, "agreement"), **dict.fromkeys(yes, "closer")}
    return tuple((pid, quo, new, why.get(pid, "not_closer")) for pid, (quo, new) in distances.items())


def broken_by(
    agreement: Mapping[int, int], platforms: Mapping[int, Sequence[float]], before: Sequence[float], after: Sequence[float],
    accepted: Collection[int] = (),
) -> dict[int, int]:
    """ADR-042 option D: the owned issues (issue -> owner) a law moved away from their owner's platform. An owner
    no longer among the parties (dissolved) owns nothing, and one in `accepted` (it voted for the law) lets it pass."""
    return {
        d: owner for d, owner in agreement.items()
        if owner in platforms and owner not in accepted and abs(after[d] - platforms[owner][d]) > abs(before[d] - platforms[owner][d])
    }


def moves_away(position: Sequence[float], priorities: Sequence[float], policy: Sequence[float], bill: Bill) -> bool:
    """Does the bill leave policy farther from `position`, weighted by `priorities`?"""
    return weighted_euclidean(position, bill.enacted(policy), priorities) > weighted_euclidean(position, policy, priorities)


@dataclass(frozen=True)
class ChamberReview:
    yes: int
    no: int
    votes: tuple[tuple[int, bool, float, float], ...] = field(default=(), compare=False)
    """Per member: (citizen_id, voted yes, distance from their position to the policy in force, to the bill's)."""

    @property
    def rejects(self) -> bool:
        return self.no > self.yes


def chamber_review(members: Sequence[Citizen], policy: Sequence[float], bill: Bill) -> ChamberReview:
    """Each seated member votes for the bill iff it brings policy strictly closer to their
    chamber_position, weighted by their priorities."""
    enacted = bill.enacted(policy)
    votes = []
    for member in members:
        position = member.chamber_position if member.chamber_position is not None else member.issue_positions
        quo = weighted_euclidean(position, policy, member.issue_priorities)
        new = weighted_euclidean(position, enacted, member.issue_priorities)
        votes.append((member.citizen_id, new < quo, quo, new))
    yes = sum(vote[1] for vote in votes)
    return ChamberReview(yes=yes, no=len(members) - yes, votes=tuple(votes))


@dataclass(frozen=True)
class Congruence:
    median_distance: float
    """RMS per-issue distance from policy to the population's median."""
    mean_citizen_distance: float
    """Mean distance from a citizen to policy, weighted by their priorities."""


def rms_distance(a: Sequence[float], b: Sequence[float]) -> float:
    return math.dist(a, b) / math.sqrt(len(a)) if len(a) else 0.0


def congruence(citizens: Sequence[Citizen], policy: Sequence[float]) -> Congruence:
    return Congruence(
        median_distance=rms_distance(population_median(citizens), policy),
        mean_citizen_distance=sum(weighted_euclidean(c.issue_positions, policy, c.issue_priorities) for c in citizens) / max(len(citizens), 1),
    )
