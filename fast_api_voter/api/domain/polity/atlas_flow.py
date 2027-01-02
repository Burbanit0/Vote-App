"""The data of the atlas's Flow page (scripts/engine_atlas/flow, served at /admin/atlas), read from one run's files.

Everything here is what the run recorded: its journal, its config and its yearly census. Nothing is recomputed
with the engine's rules. A run with `journal.reasons` (ADR-058) holds a rule decision's inputs (distances, limits,
how each citizen voted), passed to the page as written; without the setting the page says they are not recorded rather
than working them out again.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Any

from api.domain.polity.agents import ISSUES
from api.domain.polity.codebook import PressureAct
from api.domain.polity.run_explorer import RunView
from api.domain.polity.run_polity_simulation import TICK_PHASES

Event = Mapping[str, Any]

PHASE_EVENTS: dict[str, tuple[str, ...]] = {
    "_phase_constitution": ("amendment_vote", "amendment_resolved", "constitution_amended", "referendum_held"),
    "_phase_rupture_candidacies": ("candidacy_declared:rupture", "candidacy_considered:rupture"),
    "_phase_exogenous_events": ("scandal_occurred", "economic_shock_tick"),
    "_phase_presidential_election": (
        "extra_legal_act", "candidacy_declared", "candidacy_considered", "party_nomination_choice", "nomination_lost",
        "vote_intention_poll", "clamped_at_bound", "campaign_run", "campaign_positioning", "agent_turn:nominee", "vote_cast", "elected",
        "election_no_winner", "election_invalidated", "mandate_pledge_declared",
    ),
    "_phase_legislative_election": ("legislative_result", "coalition_decision", "coalition_formed", "coalition_failed"),
    "_phase_sortition_chamber": ("sortition_rotation", "chamber_deliberation", "clamped_at_bound"),
    "_phase_leaders": ("agent_turn:president", "amendment_proposed", "clamped_at_bound"),
    "_phase_forum": ("forum_post", "party_founded", "party_dissolved"),
    "_phase_stakeholders": (
        "stakeholders_drawn", "stakeholder_turn", "private_message", "candidacy_declared:independent",
        "amendment_proposed:citizen", "party_founded", "party_dissolved",
    ),
    "_phase_legislation": (
        "bill_proposed", "bill_voted", "bill_blocked", "bill_reviewed", "bill_enacted", "policy_status", "budget_status",
        "budget_proposed", "budget_voted", "society_ended", "coalition_ruptured", "coalition_decision",
        "coalition_formed", "coalition_failed",
    ),
    "_phase_press": ("press_news", "press_chosen"),
    "_phase_emotions": ("emotions_updated", "engagement_updated"),
    "_phase_accountability": (
        "reaction_to_event", "representative_response", "mandate_deviation_recorded", "press_story", "press_chosen",
        "pressure_action", "wake_check", "petition_launched", "petition_signed", "petition_expired", "confidence_vote_triggered",
        "confidence_vote_result", "recalled", "legitimacy_updated", "clamped_at_bound",
    ),
    "_phase_snap_election": ("snap_election_triggered",),
    "_phase_opinion_dynamics": ("opinion_dynamics_step", "citizen_replaced", "ties_rewired"),
    "_phase_party_positions": ("party_repositioned", "president_repositioned"),
}
"""What each phase of a tick journals, by the phase's function name: its number is its place in TICK_PHASES."""

_QUIET = frozenset({"pressure_action", "petition_signed", "legitimacy_updated", "reaction_to_event", "vote_cast", "wake_check"})
"""Too many to write a sentence each: the page's log leaves them out."""


ACTS = {0: "nothing", 1: "sign", 2: "launch", 3: "mobilise", 4: "wait for election"}


def act_name(act: Any) -> str:
    return ACTS.get(act, str(act)) if isinstance(act, int) else str(act)


_SENTENCES: dict[str, Callable[[Event, Mapping[str, Any], Any, str], str]] = {
    "pressure_action": lambda e, p, cid, who: (
        f"{who}: {act_name(p.get('act'))} (motif {e.get('motif')})"
    ),
    "elected": lambda e, p, cid, who: (
        f"citizen {cid} elected {p.get('office')}"
        + (
            f" ({p['abstained']} abstained)"
            if p.get("abstained") is not None
            else ""
        )
    ),
    "vote_cast": lambda e, p, cid, who: (
        f"{who} votes "
        + (
            "blank"
            if p.get("blank")
            else "ranking " + " > ".join(map(str, p.get("ranking", [])[:5]))
        )
    ),
    "candidacy_considered": lambda e, p, cid, who: (
        f"{who} {'declares' if p.get('outcome') else 'declines'} (motif {e.get('motif')})"
    ),
    "forum_post": lambda e, p, cid, who: (
        f"{who} posts; party move: {p.get('party_move') or 'none'}"
        + (
            f"; mind shifts on issue {p['shift_issue']}"
            if p.get("shift_issue") not in (-1, None)
            else ""
        )
    ),
    "citizen_replaced": lambda e, p, cid, who: (
        f"{who} replaced by a newcomer (party {p.get('party_id')}, views from a circle of {p.get('circle')})"
    ),
    "ties_rewired": lambda e, p, cid, who: f"{p.get('moved')} of {p.get('ties')} ties moved; tied citizens' views {p.get('mean_gap'):.2f} apart on average",
    "party_repositioned": lambda e, p, cid, who: (
        f"party {p.get('party_id')} " + (f"moved its platform {p.get('shift', 0):.3f}" if p.get("shift") else "kept its platform")
        + f" ({p.get('rule')}, poll share {p.get('share', 0):.2f})"
    ),
    "president_repositioned": lambda e, p, cid, who: f"{who} moved {p.get('shift', 0):.3f} toward the voters",
    "press_news": lambda e, p, cid, who: f"the press runs a {p.get('kind')} story",
    "party_founded": lambda e, p, cid, who: f"party {p.get('party_id')} founded ({_members(p)})",
    "party_dissolved": lambda e, p, cid, who: (
        f"party {p.get('party_id')} dissolved ({_members(p)})"
    ),
    "chamber_deliberation": lambda e, p, cid, who: (
        f"chamber member {cid}: motif {e.get('motif')} (deviation {p.get('chamber_deviation', 0):.2f})"
    ),
    "coalition_formed": lambda e, p, cid, who: (
        f"coalition of parties {', '.join(map(str, p.get('coalition', [])))}"
        + (
            f" after {p['rounds_used']} rounds"
            if p.get("rounds_used") is not None
            else ""
        )
    ),
    "coalition_decision": lambda e, p, cid, who: (
        f"party {p.get('party_id')} {'joins' if p.get('action') == 1 else 'stays out of'} party {p.get('initiator')}'s coalition"
        + (f" (round {p['round']})" if p.get("round") is not None else "")
        + (
            f", answered by its leader, citizen {p['leader']}"
            if p.get("leader") is not None
            else ""
        )
    ),
    "legislative_result": lambda e, p, cid, who: (
        "legislature: "
        + ", ".join(f"party {k} {v} seats" for k, v in _top_seats(p))
    ),
    "bill_proposed": lambda e, p, cid, who: (
        f"bill {p.get('bill_id')} proposed by {_drafter(p)} on issues {p.get('dimensions')}"
    ),
    "bill_voted": lambda e, p, cid, who: (
        f"bill {p.get('bill_id')} {'passes' if p.get('passed') else 'fails'}: {p.get('yes_seats')} yes / {p.get('no_seats')} no"
    ),
    "society_ended": lambda e, p, cid, who: (
        f"the society ends in year {p.get('year')} ({p.get('cause')}): debt {round(p.get('debt', 0), 2)} above {p.get('ceiling')}"
    ),
    "budget_proposed": lambda e, p, cid, who: (
        f"budget {p.get('bill_id')} proposed by the {p.get('agenda_setter')}: "
        f"{_issue_names(p.get('dimensions') or []) or 'no line moved'}"
    ),
    "budget_voted": lambda e, p, cid, who: (
        f"budget {p.get('bill_id')} {'blocked' if p.get('blocked') else 'passes' if p.get('passed') else 'fails'}: "
        f"{p.get('yes_seats')} yes / {p.get('no_seats')} no"
    ),
    "amendment_proposed": lambda e, p, cid, who: (
        f"amendment proposed on {p.get('article')} (now {p.get('old')})"
    ),
    "amendment_resolved": lambda e, p, cid, who: (
        f"amendment on {p.get('article')} {'ratified' if p.get('ratified') else 'rejected'}: {p.get('yes')}/{p.get('members')} yes"
    ),
    "constitution_amended": lambda e, p, cid, who: (
        f"constitution v{p.get('version')}: {p.get('article')} {p.get('old')} -> {p.get('new')}"
    ),
    "confidence_vote_triggered": lambda e, p, cid, who: (
        f"confidence vote on the {p.get('office')}: "
        + (
            "legitimacy fell below the floor"
            if p.get("cause") == "legitimacy_floor"
            else f"petition reached {p.get('signed_ratio', 0):.0%}"
        )
    ),
    "confidence_vote_result": lambda e, p, cid, who: (
        f"confidence vote: {p.get('keep')}/{p.get('ballots')} keep, {'retained' if p.get('retained') else 'recalled'}"
    ),
    "campaign_run": lambda e, p, cid, who: (
        f"nominee {cid} campaigns on issue {p.get('issue')} to the {p.get('audience')} ({p.get('citizens')} citizens moved)"
    ),
    "agent_turn": lambda e, p, cid, who: (
        f"{p.get('role', 'agent')} {cid}'s turn"
        + (
            f": “{(p.get('note_to_self') or '')[:90]}”"
            if p.get("note_to_self")
            else ""
        )
    ),
    "amendment_vote": lambda e, p, cid, who: (
        f"chamber member {cid} votes {p.get('vote', '?')} on {p.get('article')}"
    ),
    "sortition_rotation": lambda e, p, cid, who: (
        f"chamber reseated: {len(p.get('seated', []))} members drawn by lot"
    ),
    "legitimacy_updated": lambda e, p, cid, who: (
        f"legitimacy of the {p.get('office')}: {p.get('legitimacy', 0):.2f}"
    ),
}


def summary(event: Event) -> str:
    """One line a person can read for one journaled event."""
    p: Mapping[str, Any] = event.get("payload") or {}
    kind, cid = str(event["event_type"]), event.get("citizen_id")
    if kind.startswith("petition_"):
        return f"{kind.replace('_', ' ')} against citizen {p.get('target', cid)}: {p.get('signed_ratio', 0):.0%} signed"
    who = f"citizen {cid}" if cid is not None else "the polity"
    if kind in _SENTENCES:
        return str(_SENTENCES[kind](event, p, cid, who))
    return kind.replace("_", " ") + (f" ({who})" if cid is not None else "")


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


def _mechanic(mech: Mapping[str, Any], said: Callable[[str], str]) -> dict[str, Any]:
    shown = ("name", "when", "who", "inputs", "decision", "note")
    return {
        **mech,
        **{field: said(mech[field]) for field in shown if mech.get(field)},
        "knobs": [[knob[0], said(knob[1]), *knob[2:]] for knob in mech.get("knobs", [])],
        "refs": [[said(ref["label"]) if ref.get("label") else None, ref["file"], ref["line"]] for ref in mech.get("refs", [])],
    }


def page_content(content: Mapping[str, Any], sha: str, texts: Mapping[str, str] = MappingProxyType({})) -> dict[str, Any]:
    """The atlas's content.json in the shape the Flow page reads. `texts` translates what the page shows, keyed by the
    English (flow/content.fr.json); a string it does not have stays as it is."""

    def said(text: str) -> str:
        return texts.get(text, text)

    return {
        "sha": sha,
        "at": {key: 1 + [phase.__name__ for phase in TICK_PHASES].index(name) for key, name in _PAGE_PHASES.items()},
        "issues": [[said(issue.name), said(issue.low), said(issue.high)] for issue in ISSUES],
        "M": {key: _mechanic(mech, said) for key, mech in content["mechanics"].items()},
        "kinds": {kind: said(name) for kind, name in content["kinds"].items()},
        "fams": {family["id"]: said(family["name"]) for family in content["families"]},
        "phases": [
            {"n": p["n"], "name": said(p["name"]), "cad": p["cadence"],
             "does": said(p["does"]).replace("{phases}", str(len(TICK_PHASES))), "m": p["mechanics"]}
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


_OUTSIDER = ("rupture", "independent")
"""The candidacy paths outside the parties: the rupture draw, and a stakeholder's own (ADR-047)."""


def _phase_key(name: str, payload: Mapping[str, Any]) -> str:
    """Some types are written by more than one phase, and the payload tells which: an outsider's candidacy is not the
    parties', and a citizen's amendment is not the president's."""
    if name.startswith("candidacy_") and payload.get("path") in _OUTSIDER:
        return f"{name}:{payload['path']}"
    return f"{name}:citizen" if name == "amendment_proposed" and payload.get("by") == "citizen" else name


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


def _first_choice(ballot: Mapping[str, Any]) -> int:
    """The candidate a ballot ranks first; -1 for a blank one."""
    return -1 if ballot["blank"] else int((ballot["ranking"] or [-1])[0])


def _value(kind: str, p: Mapping[str, Any]) -> Any:
    """The one value of an event the page draws."""
    values: dict[str, Any] = {
        "candidacy_declared": lambda: int(p.get("path") in _OUTSIDER),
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
        "vote_cast": lambda: _first_choice(p),
    }
    return values[kind]() if kind in values else None


def listed(names: Sequence[str], last: str) -> str:
    """"a, b and c", `last` being the word before the last name."""
    return f" {last} ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _issue_names(dimensions: Sequence[int]) -> str:
    return listed([ISSUES[d].name if d < len(ISSUES) else f"issue {d}" for d in dimensions], "and")


def _sentence(event: Event) -> str:
    """summary(), with the bills' sentences naming the issues (a budget's already does)."""
    p, kind = event.get("payload") or {}, event["event_type"]
    if kind == "bill_proposed":
        return f"bill {p['bill_id']} proposed by {_drafter(p)}: {_issue_names(p['dimensions'])}"
    if kind == "bill_reviewed":
        return f"chamber reviews bill {p['bill_id']}: {p['yes']} yes / {p['no']} no"
    if kind == "bill_enacted":
        return f"bill {p['bill_id']} becomes law"
    if kind == "coalition_ruptured":
        parties, verb = ("party", "leaves") if len(p["leavers"]) == 1 else ("parties", "leave")
        over = "budget" if p.get("budget") else "bill"
        return f"{parties} {' and '.join(map(str, p['leavers']))} {verb} the government over {over} {p['bill_id']}"
    return summary(event)


def _bill(p: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": p["bill_id"], "by": p["proposer"], "gov": int(p["agenda_setter"] == "government"),
        "ch": [[d, round(a, 3), round(b, 3)] for d, a, b in zip(p["dimensions"], p["status_quo"], p["proposal"])],
        "st": [],
    }


def _why(payload: Mapping[str, Any], key: str) -> list[Any]:
    """[why[key]] on a run that journaled its reasons (ADR-058), else nothing: a step of a run without them is as it was."""
    return [payload["why"][key]] if "why" in payload else []


_BILL_STEPS: dict[str, Callable[[Mapping[str, Any], list[int]], list[Any]]] = {
    "bill_proposed": lambda p, seats: ["proposed"],
    "bill_voted": lambda p, seats: ["voted", p["reading"], p["yes_seats"], p["no_seats"], p["yes_parties"],
                                    p.get("conceded", []), seats, p["passed"], *_why(p, "parties")],
    "bill_reviewed": lambda p, seats: ["reviewed", p["yes"], p["no"], p["veto"], p.get("returns_at_tick"),
                                       *_why(p, "members")],
    "bill_enacted": lambda p, seats: ["enacted", [round(v, 3) for v in p["old_values"]], p.get("overridden", 0)],
    "bill_blocked": lambda p, seats: ["blocked"],
    "coalition_ruptured": lambda p, seats: ["ruptured", p["leavers"]],
}
"""What a bill's page says of each event of its path; `seats` are the assembly's, by party, at that moment."""


def _by_model(event: Event) -> bool:
    p = event.get("payload") or {}
    return bool(p.get("llm_call_id") or event.get("codebook_version")) and not p.get("llm_fallback")


def _model_mechanics(events: Sequence[Event], mechanics: Mapping[str, str]) -> set[str]:
    """The mechanics a model decided for, in at least one event that is not a fallback to the rule."""
    return {mechanics[name] for name in map(_type_name, filter(_by_model, events)) if name in mechanics}


def _next_phase(numbers: Mapping[str, list[int]], name: str, payload: Mapping[str, Any], previous: int) -> int:
    """The phase an event was written in: inside a tick the phases only go forward."""
    allowed = numbers.get(_phase_key(name, payload), [previous])
    return next((n for n in allowed if n >= previous), previous)


def _bill_of(bills: dict[int, dict[str, Any]], kind: str, p: Mapping[str, Any]) -> dict[str, Any] | None:
    """The bill an event is a step of, opened by its proposal."""
    if kind == "bill_proposed":
        bills[p["bill_id"]] = _bill(p)
    return bills.get(p.get("bill_id", -1)) if kind in _BILL_STEPS else None


def _replay(
    events: Sequence[Event], mechanics: Mapping[str, str], say: Callable[[Event], str]
) -> tuple[list[str], list[list[Any]], list[dict[str, Any]], set[str]]:
    """Every event as [tick, type, citizen or -1, value, phase, sentence?, bill?], the bills with their path, and the
    mechanics the model decided for (_model_mechanics)."""
    phases = _phase_numbers()
    types: dict[str, int] = {}
    rows: list[list[Any]] = []
    bills: dict[int, dict[str, Any]] = {}
    seats: list[int] = []
    tick, phase = -1, 1
    for event in events:
        name, kind, p = _type_name(event), str(event["event_type"]), event.get("payload") or {}
        if event["tick"] != tick:
            tick, phase = event["tick"], 1
        phase = _next_phase(phases, name, p, phase)
        cid = event.get("citizen_id")
        row: list[Any] = [tick, types.setdefault(name, len(types)), -1 if cid is None else cid, _value(kind, p), phase]
        if kind == "legislative_result":
            seats = _dense(p["seats"])
        bill = _bill_of(bills, kind, p)
        if kind not in _QUIET:
            row.append(say(event))
            if bill is not None:
                row.append(bill["id"])
        rows.append(row)
        if bill is not None:
            bill["st"].append([tick, *_BILL_STEPS[kind](p, seats)])
    return list(types), rows, list(bills.values()), _model_mechanics(events, mechanics)


_NOT_RECORDED, _SIGNED_ALREADY, _NO_PETITION = 0, 1, 2
_CALM, _SIGNED, _LAUNCHED, _STREET = 0, 1, 2, 3


def _told(event: Event) -> list[list[Any]]:
    """What a model was shown and said for its act, when the journal has it."""
    ctx, said = (event.get("payload") or {}).get("ctx") or {}, event.get("rationale") or ""
    return [[ctx.get("self_gap"), ctx.get("blank_threshold"), said]] if ctx or said else []


class _Accountability:
    """The president, their petition and the confidence vote, followed through the journal one tick at a time."""

    def __init__(self) -> None:
        self.president = -1
        self.signers: set[int] = set()
        self.expires: int | None = None
        self.legitimacy: float | None = None
        self.approval: float | None = None

    def close(self) -> None:
        self.signers, self.expires = set(), None

    def tick(self, tick: int, todays: Sequence[Event]) -> tuple[dict[str, Any], list[list[Any]]]:
        """The tick's row (who held office, signatures, legitimacy, vote) and what each woken citizen did."""
        row: dict[str, Any] = {"s0": len(self.signers), "peak": len(self.signers), "v": None, "cause": 0,
                               "L0": self.legitimacy}
        acts: list[list[Any]] = []
        for i, event in enumerate(todays):
            kind, p, cid = str(event["event_type"]), event.get("payload") or {}, event.get("citizen_id")
            if kind == "pressure_action":
                if cid is not None:
                    acts.append(self._act(tick, event, todays[i + 1] if i + 1 < len(todays) else None))
                continue
            handler = self._HANDLERS.get(kind)
            if handler is not None:
                handler(self, row, p, cid)
            if kind in ("petition_launched", "petition_signed"):
                row["peak"] = max(row["peak"], p["signatures"])
        row.setdefault("h", self.president)
        row["L"], row["app"] = self.legitimacy, self.approval
        return row, acts

    def _act(self, tick: int, event: Event, after: Event | None) -> list[Any]:
        """[citizen, the engine's act, where it led, why they could not sign], and the model's own words."""
        p, cid = event.get("payload") or {}, event["citizen_id"]
        follows = str(after["event_type"]) if after is not None and after.get("citizen_id") == cid else ""
        outcome = {"petition_launched": _LAUNCHED, "petition_signed": _SIGNED}.get(
            follows, _STREET if p["act"] == PressureAct.MOBILIZE else _CALM)
        why = _NOT_RECORDED
        if outcome in (_STREET, _CALM) and p["act"] != PressureAct.NOTHING:
            why = self._why_not(tick, cid)
        return [cid, p["act"], outcome, why, *_told(event)]

    def _why_not(self, tick: int, cid: int) -> int:
        if cid in self.signers:
            return _SIGNED_ALREADY
        open_now = self.expires is not None and tick < self.expires
        return _NOT_RECORDED if open_now else _NO_PETITION

    def _elected(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        if p.get("office") == "president":
            self.president = cid if cid is not None else -1
            self.close()

    def _void(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        """An election that elects nobody has still ended the term: the engine vacates the office at every one."""
        self.president = -1
        self.close()

    def _launched(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        self.signers, self.expires = {cid} if cid is not None else set(), p["expires_at_tick"]

    def _signed(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        if cid is not None:
            self.signers.add(cid)

    def _expired(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        self.close()

    def _replaced(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        if cid is not None:
            self.signers.discard(cid)

    def _legitimacy(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        self.legitimacy, self.approval = p["legitimacy"], p.get("approval")
        row["h"] = self.president

    def _triggered(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        # A petition's vote uses the petition up; the legitimacy floor's leaves it open.
        row["cause"] = 2 if p.get("cause") == "legitimacy_floor" else 1
        if row["cause"] == 1:
            self.close()

    def _result(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        row["v"] = [p["keep"], p["ballots"], int(p["retained"])]

    def _recalled(self, row: dict[str, Any], p: Mapping[str, Any], cid: int | None) -> None:
        row["h"] = row.get("h", self.president)
        self.president = -1
        self.close()

    _HANDLERS: dict[str, Callable[..., None]] = {
        "elected": _elected, "election_no_winner": _void, "election_invalidated": _void, "petition_launched": _launched, "petition_signed": _signed, "petition_expired": _expired,
        "citizen_replaced": _replaced, "legitimacy_updated": _legitimacy, "confidence_vote_triggered": _triggered,
        "confidence_vote_result": _result, "recalled": _recalled,
    }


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
        row, woken = state.tick(tick, by_tick.get(tick, []))
        ticks.append(row)
        if woken:
            acts[tick] = woken
    return ticks, acts


_ELECTION_ENDS = ("elected", "election_no_winner", "election_invalidated")


def _field(standing: Sequence[list[Any]]) -> list[list[Any]]:
    """Party nominees first, then the outsiders by citizen number; a nominee who also stood as an outsider is
    one candidate."""
    once: dict[int, list[Any]] = {}
    for candidate in sorted(standing, key=lambda c: (c[2], c[0] if c[2] else 0)):
        once.setdefault(candidate[0], candidate)
    return list(once.values())


def _election(event: Event, standing: Sequence[list[Any]], votes: Mapping[int, int]) -> dict[str, Any]:
    p, cid = event.get("payload") or {}, event.get("citizen_id")
    return {
        "t": event["tick"], "c": _field(standing), "win": cid if event["event_type"] == "elected" and cid is not None else -1,
        "outcome": event["event_type"], "ab": p.get("abstained_by") or {}, "away": p.get("abstained", 0),
        "votes": dict(votes) or None,
        **({"why": p["why"]} if "why" in p else {}),
    }


def _elections(events: Sequence[Event]) -> list[dict[str, Any]]:
    """Each presidential vote: who stood, who won, who stayed home, and each citizen's first choice where the journal
    has their ballot (only a model's ballots are journaled)."""
    elections: list[dict[str, Any]] = []
    standing: list[list[Any]] = []
    votes: dict[int, int] = {}
    for event in events:
        kind, p, cid = event["event_type"], event.get("payload") or {}, event.get("citizen_id")
        if kind == "candidacy_declared" and cid is not None:
            standing.append([cid, p.get("party_id"), int(p.get("path") in _OUTSIDER)])
        elif kind == "vote_cast" and cid is not None and not p.get("audit"):
            votes[cid] = _first_choice(p)
        elif kind in _ELECTION_ENDS and p.get("office") == "president":
            elections.append(_election(event, standing, votes))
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
    """The settings the page's forks compare against, as the run's own config founded them (_amended: what changed)."""
    run, institutions, petition, legitimacy, legislation, chamber = (
        config.get(section) or {}
        for section in ("run", "institutions", "petition", "legitimacy", "legislation", "sortition_chamber")
    )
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
        "parties": (config.get("parties") or {}).get("initial_count", 0),
    }


_AMENDABLE_RULES = {"petition.signature_threshold": "signatureShare", "legitimacy.recall_floor": "floor",
                    "institutions.assembly_seats": "assemblySeats"}
"""The constitution's articles (config.ARTICLES) among the settings of `_rules`. A sitting assembly keeps its size until
the next election: the page counts its seats, and takes `assemblySeats` only while none has been elected."""


def _amended(events: Sequence[Event]) -> list[list[Any]]:
    """[tick, setting, value] for each amendment of one of the page's settings, in force from that tick on."""
    return [
        [e["tick"], _AMENDABLE_RULES[e["payload"]["article"]], e["payload"]["new"]]
        for e in events
        if e["event_type"] == "constitution_amended" and e["payload"]["article"] in _AMENDABLE_RULES
    ]


def _reasons(events: Sequence[Event]) -> dict[str, dict[int, Any]]:
    """What `journal.reasons` added to the journal (ADR-058), by tick, as it was written; empty without the setting.
    An election's and a bill's reasons are with the election and the bill."""
    return {
        "wake": {e["tick"]: e["payload"] for e in events if e["event_type"] == "wake_check"},
        "confidence": {e["tick"]: e["payload"]["why"] for e in events
                       if e["event_type"] == "confidence_vote_result" and "why" in e["payload"]},
    }


def _budgets(events: Sequence[Event]) -> dict[int, dict[str, Any]]:
    """By tick, what the journal holds of the budget (ADR-053): the books closed and those before them, the draft, the
    assembly's vote with its seats by party, the parties it drove out, and the ending it caused. Payloads as written; empty without a budget."""
    out: dict[int, dict[str, Any]] = {}
    seats: list[int] = []
    books: list[float] | None = None
    for event in events:
        kind, p, tick = str(event["event_type"]), event["payload"], event["tick"]
        if kind == "legislative_result":
            seats = _dense(p["seats"])
        elif kind == "budget_status":
            out[tick] = {"books": [p["spending"], p["revenue"], p["interest"], p["debt"]], "before": books}
            books = out[tick]["books"]
        elif kind == "budget_proposed":
            out[tick]["draft"] = p  # a year's books are closed before its budget is drafted
        elif kind == "budget_voted":
            out[tick]["vote"] = {**p, "seats": seats}
        elif kind == "coalition_ruptured" and p["bill_id"] == out.get(tick, {}).get("draft", {}).get("bill_id"):
            out[tick]["left"] = p["leavers"]  # a budget can break the government as a bill does
        elif kind == "society_ended" and tick in out:
            out[tick]["end"] = p
    return out


def _naming_budgets(events: Sequence[Event], say: Callable[[Event], str]) -> Callable[[Event], str]:
    """`say`, told when a coalition breaks over a budget: its `bill_id` is numbered with the bills' (ADR-053)."""
    budgets = {e["payload"]["bill_id"] for e in events if e["event_type"] == "budget_proposed"}

    def said(event: Event) -> str:
        if event["event_type"] == "coalition_ruptured" and event["payload"]["bill_id"] in budgets:
            event = {**event, "payload": {**event["payload"], "budget": True}}
        return say(event)

    return said


def flow_run(
    run_dir: Path, lanes: Sequence[Mapping[str, Any]], say: Callable[[Event], str] = _sentence
) -> dict[str, Any]:
    """Everything the Flow page draws of one run. A run still being written is read up to its last whole line. `say` is
    the journal's sentence for an event (atlas_flow_fr for the French)."""
    view = RunView.load(run_dir)
    config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    run, llm = config.get("run") or {}, config.get("llm") or {}
    census_rows = view.snapshots
    population = int(run.get("population_size") or 1 + max((int(r["citizen_id"]) for r in census_rows), default=-1))
    mechanics = _lane_mechanics(lanes)
    types, rows, bills, model = _replay(view.events, mechanics, _naming_budgets(view.events, say))
    ticks, acts = _ticks(view.events, view.last_tick)
    ended = next((e["payload"] for e in view.events if e["event_type"] == "society_ended"), None)
    return {
        "seed": run.get("seed"),
        "n": population,
        "years": run.get("duration_years"),
        "lastTick": view.last_tick,
        "planned": view.ticks_planned,
        "model": llm.get("model") if llm.get("enabled") else None,
        "ended": {"year": ended["year"], "cause": ended["cause"]} if ended else None,
        "rules": _rules(config),
        "amended": _amended(view.events),
        "types": types,
        "mech": [mechanics.get(name, "") for name in types],
        "modelMechanics": sorted(model),
        "ev": rows,
        "bills": bills,
        "ticks": ticks,
        "acts": acts,
        "elections": _elections(view.events),
        "reasons": _reasons(view.events),
        "budgets": _budgets(view.events),
        "census": _census(census_rows, population),
    }
