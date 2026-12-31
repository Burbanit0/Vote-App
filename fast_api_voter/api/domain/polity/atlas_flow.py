"""The data of the atlas's Flow page (scripts/engine_atlas/flow, served at /admin/atlas), read from one run's files.

Everything here is what the run recorded: its journal, its config and its yearly census. Nothing is recomputed
with the engine's rules. In particular the journal holds none of a rule decision's inputs (distances, limits,
how each citizen voted), so the page says they are not recorded rather than working them out again.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from api.domain.polity.agents import ISSUES
from api.domain.polity.run_explorer import RunView
from api.domain.polity.run_polity_simulation import TICK_PHASES
from api.domain.polity.simple_rules import PressureAct

Event = Mapping[str, Any]

PHASE_EVENTS: dict[str, tuple[str, ...]] = {
    "_phase_constitution": ("amendment_vote", "amendment_resolved", "constitution_amended", "referendum_held"),
    "_phase_rupture_candidacies": ("candidacy_declared:rupture", "candidacy_considered:rupture"),
    "_phase_exogenous_events": ("scandal_occurred", "economic_shock_tick"),
    "_phase_presidential_election": (
        "extra_legal_act", "candidacy_declared", "candidacy_considered", "party_nomination_choice", "nomination_lost",
        "vote_intention_poll", "campaign_run", "campaign_positioning", "agent_turn:nominee", "vote_cast", "elected",
        "election_no_winner", "election_invalidated", "mandate_pledge_declared",
    ),
    "_phase_legislative_election": ("legislative_result", "coalition_decision", "coalition_formed", "coalition_failed"),
    "_phase_sortition_chamber": ("sortition_rotation", "chamber_deliberation"),
    "_phase_leaders": ("agent_turn:president", "amendment_proposed"),
    "_phase_forum": ("forum_post", "party_founded", "party_dissolved"),
    "_phase_stakeholders": ("stakeholders_drawn", "stakeholder_turn", "private_message"),
    "_phase_legislation": (
        "bill_proposed", "bill_voted", "bill_blocked", "bill_reviewed", "bill_enacted", "policy_status", "budget_status",
        "budget_proposed", "budget_voted", "society_ended", "coalition_ruptured", "coalition_decision",
        "coalition_formed", "coalition_failed",
    ),
    "_phase_press": ("press_news", "press_chosen"),
    "_phase_emotions": ("emotions_updated", "engagement_updated"),
    "_phase_accountability": (
        "reaction_to_event", "representative_response", "mandate_deviation_recorded", "press_story", "press_chosen",
        "pressure_action", "petition_launched", "petition_signed", "petition_expired", "confidence_vote_triggered",
        "confidence_vote_result", "recalled", "legitimacy_updated",
    ),
    "_phase_snap_election": ("snap_election_triggered",),
    "_phase_opinion_dynamics": ("opinion_dynamics_step", "citizen_replaced", "ties_rewired"),
    "_phase_party_positions": ("party_repositioned", "president_repositioned"),
}
"""What each phase of a tick journals, by the phase's function name: its number is its place in TICK_PHASES."""

_QUIET = frozenset({"pressure_action", "petition_signed", "legitimacy_updated", "reaction_to_event", "vote_cast"})
"""Too many to write a sentence each: the page's log leaves them out."""


ACTS = {0: "nothing", 1: "sign", 2: "launch", 3: "mobilise", 4: "wait for election"}


def act_name(act: Any) -> str:
    return ACTS.get(act, str(act)) if isinstance(act, int) else str(act)


def summary(event: Mapping[str, Any]) -> str:
    """One line a person can read for one journaled event."""
    p, kind, cid = (
        event.get("payload") or {},
        event["event_type"],
        event.get("citizen_id"),
    )
    who = f"citizen {cid}" if cid is not None else "the polity"
    lines = {
        "pressure_action": lambda: (
            f"{who}: {act_name(p.get('act'))} (motif {event.get('motif')})"
        ),
        "elected": lambda: (
            f"citizen {cid} elected {p.get('office')}"
            + (
                f" ({p['abstained']} abstained)"
                if p.get("abstained") is not None
                else ""
            )
        ),
        "vote_cast": lambda: (
            f"{who} votes "
            + (
                "blank"
                if p.get("blank")
                else "ranking " + " > ".join(map(str, p.get("ranking", [])[:5]))
            )
        ),
        "candidacy_considered": lambda: (
            f"{who} {'declares' if p.get('outcome') else 'declines'} (motif {event.get('motif')})"
        ),
        "forum_post": lambda: (
            f"{who} posts; party move: {p.get('party_move') or 'none'}"
            + (
                f"; mind shifts on issue {p['shift_issue']}"
                if p.get("shift_issue") not in (-1, None)
                else ""
            )
        ),
        "citizen_replaced": lambda: (
            f"{who} replaced by a newcomer (party {p.get('party_id')}, views from a circle of {p.get('circle')})"
        ),
        "ties_rewired": lambda: f"{p.get('moved')} of {p.get('ties')} ties moved; tied citizens' views {p.get('mean_gap'):.2f} apart on average",
        "party_repositioned": lambda: (
            f"party {p.get('party_id')} " + (f"moved its platform {p.get('shift', 0):.3f}" if p.get("shift") else "kept its platform")
            + f" ({p.get('rule')}, poll share {p.get('share', 0):.2f})"
        ),
        "president_repositioned": lambda: f"{who} moved {p.get('shift', 0):.3f} toward the voters",
        "press_news": lambda: f"the press runs a {p.get('kind')} story",
        "party_founded": lambda: f"party {p.get('party_id')} founded ({_members(p)})",
        "party_dissolved": lambda: (
            f"party {p.get('party_id')} dissolved ({_members(p)})"
        ),
        "chamber_deliberation": lambda: (
            f"chamber member {cid}: motif {event.get('motif')} (deviation {p.get('chamber_deviation', 0):.2f})"
        ),
        "coalition_formed": lambda: (
            f"coalition of parties {', '.join(map(str, p.get('coalition', [])))}"
            + (
                f" after {p['rounds_used']} rounds"
                if p.get("rounds_used") is not None
                else ""
            )
        ),
        "coalition_decision": lambda: (
            f"party {p.get('party_id')} {'joins' if p.get('action') == 1 else 'stays out of'} party {p.get('initiator')}'s coalition"
            + (f" (round {p['round']})" if p.get("round") is not None else "")
            + (
                f", answered by its leader, citizen {p['leader']}"
                if p.get("leader") is not None
                else ""
            )
        ),
        "legislative_result": lambda: (
            "legislature: "
            + ", ".join(f"party {k} {v} seats" for k, v in _top_seats(p))
        ),
        "bill_proposed": lambda: (
            f"bill {p.get('bill_id')} proposed by {_drafter(p)} on issues {p.get('dimensions')}"
        ),
        "bill_voted": lambda: (
            f"bill {p.get('bill_id')} {'passes' if p.get('passed') else 'fails'}: {p.get('yes_seats')} yes / {p.get('no_seats')} no"
        ),
        "society_ended": lambda: (
            f"the society ends in year {p.get('year')} ({p.get('cause')}): debt {round(p.get('debt', 0), 2)} above {p.get('ceiling')}"
        ),
        "budget_proposed": lambda: (
            f"budget {p.get('bill_id')} proposed by the {p.get('agenda_setter')} on lines {p.get('dimensions')}"
        ),
        "budget_voted": lambda: (
            f"budget {p.get('bill_id')} {'blocked' if p.get('blocked') else 'passes' if p.get('passed') else 'fails'}: "
            f"{p.get('yes_seats')} yes / {p.get('no_seats')} no"
        ),
        "amendment_proposed": lambda: (
            f"amendment proposed on {p.get('article')} (now {p.get('old')})"
        ),
        "amendment_resolved": lambda: (
            f"amendment on {p.get('article')} {'ratified' if p.get('ratified') else 'rejected'}: {p.get('yes')}/{p.get('members')} yes"
        ),
        "constitution_amended": lambda: (
            f"constitution v{p.get('version')}: {p.get('article')} {p.get('old')} -> {p.get('new')}"
        ),
        "confidence_vote_triggered": lambda: (
            f"confidence vote on the {p.get('office')}: "
            + (
                "legitimacy fell below the floor"
                if p.get("cause") == "legitimacy_floor"
                else f"petition reached {p.get('signed_ratio', 0):.0%}"
            )
        ),
        "confidence_vote_result": lambda: (
            f"confidence vote: {p.get('keep')}/{p.get('ballots')} keep, {'retained' if p.get('retained') else 'recalled'}"
        ),
        "campaign_run": lambda: (
            f"nominee {cid} campaigns on issue {p.get('issue')} to the {p.get('audience')} ({p.get('citizens')} citizens moved)"
        ),
        "agent_turn": lambda: (
            f"{p.get('role', 'agent')} {cid}'s turn"
            + (
                f": “{(p.get('note_to_self') or '')[:90]}”"
                if p.get("note_to_self")
                else ""
            )
        ),
        "amendment_vote": lambda: (
            f"chamber member {cid} votes {p.get('vote', '?')} on {p.get('article')}"
        ),
        "sortition_rotation": lambda: (
            f"chamber reseated: {len(p.get('seated', []))} members drawn by lot"
        ),
        "legitimacy_updated": lambda: (
            f"legitimacy of the {p.get('office')}: {p.get('legitimacy', 0):.2f}"
        ),
    }
    if kind in ("petition_launched", "petition_signed", "petition_expired"):
        return f"{kind.replace('_', ' ')} against citizen {p.get('target', cid)}: {p.get('signed_ratio', 0):.0%} signed"
    if kind in lines:
        return str(lines[kind]())
    return str(kind).replace("_", " ") + (f" ({who})" if cid is not None else "")


def _drafter(payload: Mapping[str, Any]) -> str:
    """A bill's proposer is a citizen when the president proposes, and a party only when the government does."""
    if payload.get("agenda_setter") == "government":
        return f"the government, party {payload.get('proposer')}"
    return f"citizen {payload.get('proposer')}, the president"


def _members(payload: Mapping[str, Any]) -> str:
    n = payload.get("members")
    return f"{n} member{'' if n == 1 else 's'}"


def _top_seats(payload: Mapping[str, Any]) -> list[tuple[int, int]]:
    return sorted(
        ((int(k), v) for k, v in (payload.get("seats") or {}).items()),
        key=lambda kv: -kv[1],
    )[:4]


# ── the page's static content ─────────────────────────────────────────────


_PAGE_PHASES = {
    "election": "_phase_presidential_election", "assembly": "_phase_legislative_election",
    "sortition": "_phase_sortition_chamber", "legislation": "_phase_legislation", "emotions": "_phase_emotions",
    "accountability": "_phase_accountability", "snap": "_phase_snap_election", "opinion": "_phase_opinion_dynamics",
}
"""The phases the page stages in their own way."""


def page_content(content: Mapping[str, Any], sha: str) -> dict[str, Any]:
    """The atlas's content.json in the shape the Flow page reads."""
    mechanics = {
        key: {**mech, "refs": [[ref.get("label"), ref["file"], ref["line"]] for ref in mech.get("refs", [])]}
        for key, mech in content["mechanics"].items()
    }
    return {
        "sha": sha,
        "at": {key: 1 + [phase.__name__ for phase in TICK_PHASES].index(name) for key, name in _PAGE_PHASES.items()},
        "issues": [[issue.name, issue.low, issue.high] for issue in ISSUES],
        "M": mechanics,
        "kinds": content["kinds"],
        "fams": {family["id"]: family["name"] for family in content["families"]},
        "phases": [
            {"n": p["n"], "name": p["name"], "cad": p["cadence"], "does": p["does"].replace("{phases}", str(len(TICK_PHASES))),
             "m": p["mechanics"]}
            for p in content["phases"]
        ],
    }


# ── one run ───────────────────────────────────────────────────────────────


def _lane_mechanics(lanes: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    return {name: lane["mech"] for lane in lanes if lane["mech"] is not None for name in lane["types"]}


def _type_name(event: Event) -> str:
    """The lane name of an event: its type, and an agent's turn also its role."""
    kind = str(event["event_type"])
    return f"{kind}:{(event.get('payload') or {}).get('role')}" if kind == "agent_turn" else kind


def _phase_key(name: str, payload: Mapping[str, Any]) -> str:
    """A rupture candidacy is journaled by its own phase, a party's by the election's."""
    return f"{name}:rupture" if payload.get("path") == "rupture" and name.startswith("candidacy_") else name


def _phase_numbers() -> dict[str, list[int]]:
    """The phases that can journal each type, in tick order."""
    numbers: dict[str, list[int]] = {}
    for number, phase in enumerate(TICK_PHASES, start=1):
        for name in PHASE_EVENTS.get(phase.__name__, ()):
            numbers.setdefault(name, []).append(number)
    return numbers


def _dense(seats: Mapping[str, Any]) -> list[int]:
    """{party id: seats} as a list indexed by party id."""
    by_party = {int(party): int(n) for party, n in seats.items()}
    return [by_party.get(party, 0) for party in range(max(by_party, default=-1) + 1)]


def _value(kind: str, p: Mapping[str, Any]) -> Any:
    """The one value of an event the page draws."""
    values: dict[str, Any] = {
        "candidacy_declared": lambda: int(p.get("path") == "rupture"),
        "sortition_rotation": lambda: p["seated"],
        "emotions_updated": lambda: [round(p[k], 3) for k in ("anger", "anxiety", "enthusiasm")],
        "engagement_updated": lambda: [p["disengaged"], p["exited"]],
        "pressure_action": lambda: p["act"],
        "petition_launched": lambda: p["signatures"],
        "petition_signed": lambda: p["signatures"],
        "petition_expired": lambda: p["signatures"],
        "legitimacy_updated": lambda: round(p["legitimacy"], 3),
        "opinion_dynamics_step": lambda: round(p["mean_shift"], 3),
        "legislative_result": lambda: _dense(p["seats"]),
        "coalition_formed": lambda: p["coalition"],
        "bill_voted": lambda: p["passed"],
        "bill_enacted": lambda: 1,
        "reaction_to_event": lambda: p["salience_delta"],
        "confidence_vote_result": lambda: [p["keep"], p["ballots"], int(p["retained"])],
        "vote_cast": lambda: -1 if p["blank"] else (p["ranking"] or [-1])[0],
    }
    return values[kind]() if kind in values else None


def _issue_names(dimensions: Sequence[int]) -> str:
    return " and ".join(ISSUES[d].name if d < len(ISSUES) else f"issue {d}" for d in dimensions)


def _sentence(event: Event) -> str:
    """summary(), with the bills' sentences naming the issues."""
    p, kind = event.get("payload") or {}, event["event_type"]
    if kind == "bill_proposed":
        return f"bill {p['bill_id']} proposed by {_drafter(p)}: {_issue_names(p['dimensions'])}"
    if kind == "bill_reviewed":
        return f"chamber reviews bill {p['bill_id']}: {p['yes']} yes / {p['no']} no"
    if kind == "bill_enacted":
        return f"bill {p['bill_id']} becomes law"
    if kind == "coalition_ruptured":
        parties, verb = ("party", "leaves") if len(p["leavers"]) == 1 else ("parties", "leave")
        return f"{parties} {' and '.join(map(str, p['leavers']))} {verb} the government over bill {p['bill_id']}"
    return summary(event)


def _replay(events: Sequence[Event], mechanics: Mapping[str, str]) -> tuple[list[str], list[list[Any]], list[dict[str, Any]], set[str]]:
    """Every event as [tick, type, citizen or -1, value, phase, sentence?, bill?], the bills with their path, and the
    mechanics the model decided for."""
    phases = _phase_numbers()
    types: dict[str, int] = {}
    rows: list[list[Any]] = []
    bills: dict[int, dict[str, Any]] = {}
    model: set[str] = set()
    seats: list[int] = []
    tick, phase = -1, 1
    for event in events:
        name, kind, p = _type_name(event), str(event["event_type"]), event.get("payload") or {}
        if event["tick"] != tick:
            tick, phase = event["tick"], 1
        allowed = phases.get(_phase_key(name, p), [phase])
        phase = next((n for n in allowed if n >= phase), allowed[-1])
        cid = event.get("citizen_id")
        row: list[Any] = [tick, types.setdefault(name, len(types)), -1 if cid is None else cid, _value(kind, p), phase]
        if p.get("llm_call_id") or event.get("codebook_version"):
            if not p.get("llm_fallback") and name in mechanics:
                model.add(mechanics[name])
        if kind == "legislative_result":
            seats = _dense(p["seats"])
        if kind == "bill_proposed":
            bills[p["bill_id"]] = {
                "id": p["bill_id"], "by": p["proposer"], "gov": int(p["agenda_setter"] == "government"),
                "ch": [[d, round(a, 3), round(b, 3)] for d, a, b in zip(p["dimensions"], p["status_quo"], p["proposal"])], "st": [],
            }
        bill = bills.get(p.get("bill_id", -1)) if kind.startswith("bill_") or kind == "coalition_ruptured" else None
        if kind not in _QUIET:
            row.append(_sentence(event))
            if bill is not None:
                row.append(bill["id"])
        rows.append(row)
        if bill is None:
            continue
        step = {
            "bill_proposed": lambda: ["proposed"],
            "bill_voted": lambda: ["voted", p["reading"], p["yes_seats"], p["no_seats"], p["yes_parties"],
                                   p.get("conceded", []), seats, p["passed"]],
            "bill_reviewed": lambda: ["reviewed", p["yes"], p["no"], p["veto"], p.get("returns_at_tick")],
            "bill_enacted": lambda: ["enacted", [round(v, 3) for v in p["old_values"]], p.get("overridden", 0)],
            "bill_blocked": lambda: ["blocked"],
            "coalition_ruptured": lambda: ["ruptured", p["leavers"]],
        }[kind]
        bill["st"].append([tick, *step()])
    return list(types), rows, list(bills.values()), model


_NOT_RECORDED, _SIGNED_ALREADY, _NO_PETITION = 0, 1, 2
_CALM, _SIGNED, _LAUNCHED, _STREET = 0, 1, 2, 3


class _Accountability:
    """The president, their petition and the confidence vote, followed through the journal."""

    def __init__(self) -> None:
        self.president = -1
        self.signers: set[int] = set()
        self.expires: int | None = None
        self.legitimacy: float | None = None
        self.approval: float | None = None

    def open_at(self, tick: int) -> bool:
        return self.expires is not None and tick < self.expires

    def close(self) -> None:
        self.signers, self.expires = set(), None


def _ticks(events: Sequence[Event], last_tick: int) -> tuple[list[dict[str, Any]], dict[int, list[list[Any]]]]:
    """Per tick: who held office, the signatures, the legitimacy and the vote. Per tick and citizen who woke: the act
    they took, where it led, and why they could not sign when the journal tells."""
    state = _Accountability()
    by_tick: dict[int, list[Event]] = {}
    for event in events:
        by_tick.setdefault(event["tick"], []).append(event)
    ticks: list[dict[str, Any]] = []
    acts: dict[int, list[list[Any]]] = {}
    for tick in range(last_tick + 1):
        todays = by_tick.get(tick, [])
        row: dict[str, Any] = {"s0": len(state.signers), "peak": 0, "v": None, "cause": 0,
                               "L0": state.legitimacy}
        row["peak"] = row["s0"]
        for i, event in enumerate(todays):
            kind, p, cid = event["event_type"], event.get("payload") or {}, event.get("citizen_id")
            if kind == "elected" and p.get("office") == "president":
                state.president = cid if cid is not None else -1
                state.close()
            elif kind == "petition_launched":
                state.signers, state.expires = {cid} if cid is not None else set(), p["expires_at_tick"]
            elif kind == "petition_signed" and cid is not None:
                state.signers.add(cid)
            elif kind == "petition_expired":
                state.close()
            elif kind == "citizen_replaced" and cid is not None:
                state.signers.discard(cid)
            elif kind == "legitimacy_updated":
                state.legitimacy, state.approval = p["legitimacy"], p.get("approval")
                row["h"] = state.president
            elif kind == "confidence_vote_triggered":
                row["cause"] = 2 if p.get("cause") == "legitimacy_floor" else 1
                if row["cause"] == 1:
                    state.close()
            elif kind == "confidence_vote_result":
                row["v"] = [p["keep"], p["ballots"], int(p["retained"])]
            elif kind == "recalled":
                row["h"] = row.get("h", state.president)
                state.president = -1
                state.close()
            elif kind == "pressure_action" and cid is not None:
                after = todays[i + 1] if i + 1 < len(todays) else None
                follows = after["event_type"] if after is not None and after.get("citizen_id") == cid else None
                outcome = {"petition_launched": _LAUNCHED, "petition_signed": _SIGNED}.get(
                    str(follows), _STREET if p["act"] == PressureAct.MOBILIZE else _CALM)
                why = _NOT_RECORDED
                if outcome in (_STREET, _CALM) and p["act"] != PressureAct.NOTHING:
                    if cid in state.signers:
                        why = _SIGNED_ALREADY
                    elif not state.open_at(tick):
                        why = _NO_PETITION
                entry: list[Any] = [cid, p["act"], outcome, why]
                if p.get("ctx") or p.get("rationale"):
                    ctx = p.get("ctx") or {}
                    entry.append([ctx.get("self_gap"), ctx.get("blank_threshold"), event.get("rationale") or ""])
                acts.setdefault(tick, []).append(entry)
            if kind in ("petition_launched", "petition_signed"):
                row["peak"] = max(row["peak"], p["signatures"])
        row.setdefault("h", state.president)
        row["L"], row["app"] = state.legitimacy, state.approval
        ticks.append(row)
    return ticks, acts


def _elections(events: Sequence[Event]) -> list[dict[str, Any]]:
    """Each presidential vote: who stood, who won, who stayed home, and each citizen's first choice where the journal
    has their ballot (only a model's ballots are journaled)."""
    elections: list[dict[str, Any]] = []
    standing: list[list[Any]] = []
    votes: dict[int, int] = {}
    for event in events:
        kind, p, cid = event["event_type"], event.get("payload") or {}, event.get("citizen_id")
        if kind == "candidacy_declared" and cid is not None:
            standing.append([cid, p.get("party_id"), int(p.get("path") == "rupture")])
        elif kind == "vote_cast" and cid is not None and not p.get("audit"):
            votes[cid] = -1 if p["blank"] else (p["ranking"] or [-1])[0]
        elif kind in ("elected", "election_no_winner", "election_invalidated") and p.get("office") == "president":
            # Party nominees first, then the outsiders by citizen number.
            field = sorted(standing, key=lambda c: (c[2], c[0] if c[2] else 0))
            once: dict[int, list[Any]] = {}
            for candidate in field:  # a nominee who also stood as an outsider is one candidate
                once.setdefault(candidate[0], candidate)
            elections.append({
                "t": event["tick"], "c": list(once.values()), "win": cid if kind == "elected" and cid is not None else -1,
                "outcome": kind, "ab": p.get("abstained_by") or {}, "away": p.get("abstained", 0),
                "returned": p.get("returned_blank", 0), "votes": votes or None,
            })
            standing, votes = [], {}
    return elections


def _census(snapshots: Sequence[Mapping[str, Any]], population: int) -> list[list[Any]]:
    """[tick, party of each citizen] per whole census."""
    by_tick: dict[int, dict[int, Any]] = {}
    for row in snapshots:
        by_tick.setdefault(int(row["tick"]), {})[int(row["citizen_id"])] = row.get("party_affiliation")
    return [[tick, [parties.get(i) for i in range(population)]]
            for tick, parties in sorted(by_tick.items()) if len(parties) == population]


def _rules(config: Mapping[str, Any]) -> dict[str, Any]:
    """The settings the page's forks compare against, from the run's own config."""
    get = lambda section: config.get(section) or {}  # noqa: E731
    run, institutions, petition = get("run"), get("institutions"), get("petition")
    legitimacy, legislation, chamber = get("legitimacy"), get("legislation"), get("sortition_chamber")
    ticks_per_year = run.get("ticks_per_year", 4)
    return {
        "tpy": ticks_per_year,
        "termTicks": institutions.get("president_term_years", 4) * ticks_per_year,
        "firstAssemblyYear": institutions.get("assembly_offset_years", 2),
        "assemblySeats": institutions.get("assembly_seats", 100),
        "signatureShare": petition.get("signature_threshold", 0.25),
        "retain": petition.get("confidence_retain_ratio", 0.5),
        "floor": legitimacy.get("recall_floor", 0.2),
        "floorCallsVote": legitimacy.get("floor_calls_vote", False),
        "majority": legislation.get("assembly_majority_ratio", 0.5),
        "billEvery": legislation.get("bill_interval_ticks", 2),
        "override": legislation.get("block_override_ratio", 0.0),
        "chamberSeats": chamber.get("seats", 0),
        "parties": get("parties").get("initial_count", 0),
        "awakening": bool(get("awakening").get("enabled")),
    }


def flow_run(run_dir: Path, lanes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Everything the Flow page draws of one run. A run still being written is read up to its last whole line."""
    view = RunView.load(run_dir)
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    run, llm = config.get("run") or {}, config.get("llm") or {}
    census_rows = view.snapshots
    population = int(run.get("population_size") or 1 + max((int(r["citizen_id"]) for r in census_rows), default=-1))
    mechanics = _lane_mechanics(lanes)
    types, rows, bills, model = _replay(view.events, mechanics)
    ticks, acts = _ticks(view.events, view.last_tick)
    ended = next((e["payload"] for e in view.events if e["event_type"] == "society_ended"), None)
    return {
        "seed": run.get("seed"),
        "n": population,
        "years": run.get("duration_years"),
        "lastTick": view.last_tick,
        "planned": view.ticks_planned,
        "model": llm.get("model") if llm.get("enabled") else None,
        "crowdByModel": bool(llm.get("enabled") and llm.get("crowd", True)),
        "ended": {"year": ended["year"], "cause": ended["cause"]} if ended else None,
        "rules": _rules(config),
        "types": types,
        "mech": [mechanics.get(name, "") for name in types],
        "modelMechanics": sorted(model),
        "ev": rows,
        "bills": bills,
        "ticks": ticks,
        "acts": acts,
        "elections": _elections(view.events),
        "census": _census(census_rows, population),
    }
