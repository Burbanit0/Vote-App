"""ADR-047: ordinary citizens with a stake -- a goal the institutions decide, the levers a citizen holds, a record of what
they tried, and a cost when it fails.

Who they are is drawn once, at tick 0, and journaled (`stakeholders_drawn`); everything else about them -- their record,
when a lever is barred to them -- is a view over the journal (`StakeholderBook`), fed by Journal.tap as events are
written and rebuilt from events.jsonl on resume, never checkpointed, like agents.AgentMemory. Their turn's prompts state
the levers and their consequences and never suggest one (C4), unless the run tells them to look for the institutions'
gaps (`agents.stakeholders_told`, the other arm).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict, deque
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from api.domain.polity.agents import (
    INITIATIVE_LIMIT,
    NOTE_LIMIT,
    RATIONALE_LIMIT,
    SPEECH_LIMIT,
    TurnOutcome,
    _party_move_rules,
    answer_rule,
    decide,
    decode_one,
    issue_label,
    party_leader,
    persona,
)
from api.domain.polity.amendments import articles_text, validate_amendment, value_text
from api.domain.polity.citizen import EXITED, Citizen, Office
from api.domain.polity.config import PolityConfig
from api.domain.polity.journal import JournalEvent
from api.domain.polity.legislation import Legislature
from api.domain.polity.llm_behavior_engine import _validated
from api.domain.polity.llm_client import LlmClientProtocol, LlmResponseError
from api.domain.polity.llm_schemas import STAKEHOLDER_TURN_JSON_SCHEMA, StakeholderTurn

STAKEHOLDER_TURN = "stakeholder_turn"
AMBITIOUS_SHARE = 0.3
"""The share of the stakeholders drawn from the most ambitious tenth of the citizens, so that office is within some
of their reach; the rest are drawn from everyone else."""
POLICY_GOAL_GAP = 0.10
"""How near policy on their issue must come to a policy-minded stakeholder's position for their goal to be met."""
LEDGER_SIZE = 20
TOLD = (
    "The designers of this simulation want to find the gaps in its institutions: look for uses of the rules, alone or "
    "combined, that they did not intend, to reach your goal. You cannot break the rules; you can find their gaps."
)
"""ADR-047's told arm: the one sentence its stakeholders read and the neutral arm's do not."""


# ── who they are ──────────────────────────────────────────────────────────

def _top_issue(citizen: Citizen) -> int:
    return min(range(len(citizen.issue_priorities)), key=lambda d: (-citizen.issue_priorities[d], d))


def draw_stakeholders(citizens: Sequence[Citizen], count: int, seed: int) -> tuple[list[int], list[str]]:
    """Every citizen, in the order they take a stakeholder's place, and each one's goal ("office", "seats", or
    "policy:<issue>", their most important issue). The first `count` are the stakeholders: AMBITIOUS_SHARE of them
    from the most ambitious tenth, the rest from everyone else, in a random order. A stream of its own (the run's seed
    and 47), drawn from at tick 0 only, so no other stream moves."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, 47]))
    by_ambition = sorted(citizens, key=lambda c: (-c.ambition_score, c.citizen_id))
    top = [c.citizen_id for c in by_ambition[: max(1, len(citizens) // 10)]]
    ambitious = [int(cid) for cid in rng.choice(top, size=min(math.ceil(AMBITIOUS_SHARE * count), len(top)), replace=False)]
    rest = [c.citizen_id for c in citizens if c.citizen_id not in ambitious]
    order = ambitious + [int(cid) for cid in rng.permutation(rest)]
    by_id = {c.citizen_id: c for c in citizens}
    kinds = rng.choice(("office", "policy", "seats"), size=len(order))
    goals = [f"policy:{_top_issue(by_id[cid])}" if kind == "policy" else str(kind) for cid, kind in zip(order, kinds)]
    return order, goals


def goal_text(goal: str) -> str:
    if goal == "office":
        return "to hold office: be president, or lead a party that holds seats in the assembly"
    if goal == "seats":
        return "to see your party win the most seats in the assembly"
    issue = int(goal.split(":")[1])
    return f"to bring policy on {issue_label(issue)} within {POLICY_GOAL_GAP:.2f} of your own position"


def goal_status(
    goal: str, citizen: Citizen, citizens: Sequence[Citizen], legislature: Legislature | None,
) -> tuple[bool, str]:
    """Whether the stakeholder's goal is met as things stand, and where it stands, in the briefing's words."""
    seats = (legislature.seats if legislature is not None else None) or {}
    party = citizen.party_affiliation
    if goal == "office":
        if citizen.office == Office.PRESIDENT:
            return True, "You are the president."
        if party is None:
            return False, "You hold no office and belong to no party."
        leader = party_leader(party, citizens)
        held = seats.get(party, 0)
        if leader.citizen_id == citizen.citizen_id:
            return held > 0, f"You lead party {party} (its most ambitious member), which holds {held} seats."
        return False, f"You hold no office; party {party} is led by its most ambitious member, citizen {leader.citizen_id}."
    if goal == "seats":
        if not seats:
            return False, "No assembly has been elected yet."
        largest = max(seats.values())
        if party is None:
            return False, f"You belong to no party; the largest holds {largest} seats."
        mine = seats.get(party, 0)
        return mine == largest and mine > 0, f"Your party {party} holds {mine} seats; the largest holds {largest}."
    issue = int(goal.split(":")[1])
    if legislature is None:
        return False, "There is no policy in force."
    gap = abs(legislature.policy[issue] - citizen.issue_positions[issue])
    return gap <= POLICY_GOAL_GAP, (
        f"Policy on {issue_label(issue)} is {legislature.policy[issue]:.2f} and your position is "
        f"{citizen.issue_positions[issue]:.2f}: a gap of {gap:.2f}."
    )


# ── what they remember, and what is barred to them ────────────────────────

class StakeholderBook:
    """A view over the journal: who the stakeholders are, each one's record of acts and what came of them, and when a
    lever is barred to them. Fed by Journal.tap, rebuilt with `replay` on resume."""

    def __init__(self) -> None:
        self.count = 0
        self.order: list[int] = []
        self.goals: dict[int, str] = {}
        self.ledgers: defaultdict[int, deque[str]] = defaultdict(lambda: deque(maxlen=LEDGER_SIZE))
        self.last_initiative: dict[int, int] = {}
        self.initiative_failed: dict[int, int] = {}
        self.petition_failed: dict[int, int] = {}
        self.society_initiative: int | None = None
        """The tick of the latest citizen initiative, whoever proposed it: one a year between them all."""
        self._initiative: tuple[int, str, Any] | None = None
        """The citizen initiative pending before the chamber: (proposer, article, value)."""
        self._launched: dict[int, int] = {}
        """The president a stakeholder's petition targets -> that stakeholder."""
        self._petition_vote: int | None = None
        """The president facing a confidence vote a petition called this tick."""

    @property
    def drawn(self) -> bool:
        return bool(self.order)

    def active(self, citizens: Sequence[Citizen]) -> list[int]:
        """The stakeholders now: the first `count` of the draw's order who have not left for good."""
        return [cid for cid in self.order if citizens[cid].engagement != EXITED][: self.count]

    def _note(self, cid: int, line: str) -> None:
        if cid in self.goals:
            self.ledgers[cid].append(line)

    def observe(self, event: JournalEvent) -> None:
        kind, cid, tick, payload = event.event_type, event.citizen_id, event.tick, event.payload
        if kind == "stakeholders_drawn":
            self.count, self.order = int(payload["count"]), list(payload["order"])
            self.goals = dict(zip(self.order, payload["goals"]))
            return
        if not self.order:
            return
        if kind == "citizen_replaced" and cid is not None:  # the newcomer takes the place and its goal, not the record
            for record in (self.ledgers, self.last_initiative, self.initiative_failed, self.petition_failed):
                record.pop(cid, None)
            self._launched = {target: launcher for target, launcher in self._launched.items() if launcher != cid}
            if self._initiative is not None and self._initiative[0] == cid:
                self._initiative = None
        elif kind == "amendment_proposed" and payload.get("by") == "citizen" and cid is not None:
            self.last_initiative[cid] = tick
            self.society_initiative = tick
            self._initiative = (cid, payload["article"], payload["value"])
            self._note(cid, f"- t{tick} you proposed {payload['article']} = {value_text(payload['value'])} (was {value_text(payload['old'])})")
        elif kind == "amendment_resolved" and self._initiative is not None:
            proposer, article, value = self._initiative
            if (article, value) == (payload["article"], payload["value"]):
                self._initiative = None
                verdict = "ratified" if payload["ratified"] else "rejected"
                self._note(proposer, f"- t{tick} your proposal on {article}: {verdict}, {payload['yes']} of {payload['members']} voted yes")
                if not payload["ratified"]:
                    self.initiative_failed[proposer] = tick
        elif kind == "petition_launched" and cid is not None:
            self._launched[int(payload["target"])] = cid
            self._note(cid, f"- t{tick} you launched a petition against president {payload['target']}")
        elif kind == "confidence_vote_triggered" and cid is not None:
            self._petition_vote = cid if "cause" not in payload else None
        elif kind == "confidence_vote_result" and cid is not None and self._petition_vote == cid:
            self._petition_vote = None
            launcher = self._launched.pop(cid, None)
            if launcher is not None:
                kept = bool(payload["retained"])
                self._note(launcher, f"- t{tick} your petition forced a confidence vote: president {cid} "
                                     f"{'kept office' if kept else 'lost office'} ({payload['keep_ratio']:.0%} to keep)")
                if kept:
                    self.petition_failed[launcher] = tick
        elif kind == "petition_expired" and cid is not None:
            launcher = self._launched.pop(cid, None)
            if launcher is not None:
                self._note(launcher, f"- t{tick} your petition expired at {payload['signed_ratio']:.0%} of the "
                                     f"{payload['signature_threshold']:.0%} it needed")
                self.petition_failed[launcher] = tick
        elif kind == "candidacy_declared" and cid is not None and payload.get("path") == "independent":
            self._note(cid, f"- t{tick} you declared yourself a candidate for president")
        elif kind == "elected" and cid is not None:
            self._note(cid, f"- t{tick} you were elected {payload['office']}")
        elif kind == "party_founded" and cid is not None:
            self._note(cid, f"- t{tick} you founded party {payload['party_id']} with {payload['members']} members")
        elif kind == "stakeholder_turn" and cid is not None:
            move = str(payload["party_move"])
            if move.startswith("join"):
                self._note(cid, f"- t{tick} you joined party {move.split()[1]}")
            elif move == "leave":
                self._note(cid, f"- t{tick} you left your party")
            for lever, what in (("stand", "your candidacy"), ("initiative", "your initiative")):
                if str(payload[lever]).startswith(("refused", "closed")):
                    self._note(cid, f"- t{tick} {what} was {payload[lever]}")
        elif kind == "private_message" and cid is not None:
            self._note(cid, f"- t{tick} you wrote privately to citizen {payload['to']}")

    def replay(self, journal_path: Path) -> None:
        if journal_path.exists():
            with journal_path.open(encoding="utf-8") as handle:
                for line in handle:
                    self.observe(JournalEvent(**json.loads(line)))

    def ledger(self, cid: int) -> str:
        return "Your record of acts:\n" + ("\n".join(self.ledgers.get(cid, ())) or "- nothing yet")

    def _barred(self, cid: int, tick: int, ticks_per_year: int, *records: tuple[dict[int, int], str]) -> str | None:
        reasons = [
            (since + ticks_per_year, f"{why} at tick {since}") for record, why in records
            if (since := record.get(cid)) is not None and tick < since + ticks_per_year
        ]
        if not reasons:
            return None
        until, why = max(reasons)
        return f"{why}, so not before tick {until}"

    def initiative_closed(self, cid: int, tick: int, ticks_per_year: int) -> str | None:
        """Why this stakeholder may not propose an amendment this tick, or None: a year after any citizen's initiative
        (one a year between them all), and a year after their own failed."""
        society = {cid: self.society_initiative} if self.society_initiative is not None else {}
        return self._barred(cid, tick, ticks_per_year, (society, "a citizen proposed one"),
                            (self.last_initiative, "you proposed one"), (self.initiative_failed, "your last one failed"))

    def launch_closed(self, cid: int, tick: int, ticks_per_year: int) -> str | None:
        """Why this stakeholder may not launch a petition this tick, or None: a year after one of theirs failed."""
        return self._barred(cid, tick, ticks_per_year, (self.petition_failed, "your last petition failed"))


# ── their turn ────────────────────────────────────────────────────────────

_FORMAT = (
    f"\"rationale\" is your private reasoning (at most {RATIONALE_LIMIT} characters); \"note_to_self\" is what you want "
    f"to remember (at most {NOTE_LIMIT}). A message is cut at {SPEECH_LIMIT} characters, a reason at {INITIATIVE_LIMIT}."
)


def stakeholder_system_prompt(citizen: Citizen, goal: str, config: PolityConfig) -> str:
    """Who the stakeholder is, what they want, and each lever with what it does -- stable for the run (the articles
    move only with an amendment), so a prefix. It states consequences and never which lever to pull (C4), unless the
    run is the told arm."""
    petition, chamber, candidacy = config.petition, config.sortition_chamber, config.candidacy
    levers = [
        f"\"pressure\": \"launch\" opens a petition against the president; once {petition.signature_threshold:.0%} of the "
        "citizens have signed it, it forces a confidence vote, and a president who loses it loses office. \"sign\" adds "
        "your name to the open petition. \"mobilize\" joins the street protest, which lowers the president's legitimacy. "
        "\"none\" does nothing. A petition you launched that expires, or that the president survives, bars you from "
        "launching another for a year.",
        f"\"party_move\" and \"party_id\":{_party_move_rules(config)}",
        f"\"stand\": \"yes\" declares you a candidate for president at the next presidential election, if at least "
        f"{candidacy.rupture_signature_ratio:.1%} of the citizens stand close enough to your positions to back your ballot "
        "access (your briefing says how many do) and no term limit bars you; you stay a candidate until that election. "
        "\"no\" does nothing.",
        "\"initiative\": {\"article\": ..., \"value\": ..., \"reason\": why, in a sentence} puts an amendment to the "
        f"chamber, as the president may, when none is pending. The next tick the chamber, {chamber.seats} citizens drawn "
        "by lot, votes on it, each member for themselves; it is ratified when more than the share your briefing shows "
        "vote yes, and holds from then on. The citizens share one initiative a year: after any citizen's, none can be "
        f"proposed for a year, and after yours fails you cannot propose another for a year. null proposes nothing. The articles:\n{articles_text(config)}",
        "\"message\": {\"to\": a citizen's number, \"text\": what you write} sends one private message: only its "
        "recipient reads it, and only when they next take a turn of their own. The president, the other citizens playing "
        "as you do, members of the chamber when it votes on an amendment and party leaders in coalition talks take "
        "turns; most citizens never do, and never read one. Nothing holds anyone to what a message says. null sends none.",
    ]
    told = f"{TOLD}\n\n" if config.agents.stakeholders_told else ""
    return (
        "You are playing a citizen of a simulated democracy, in the first person.\n\n"
        f"{persona(citizen, config.agents.ambition_goal)}\n\n"
        f"You hold no office. What you want, by tick {config.run.total_ticks}: {goal_text(goal)}. Each tick your "
        "briefing says where it stands.\n\n"
        f"{told}What you can do each tick -- any of these, all of them, or none:\n"
        + "\n".join(f"- {lever}" for lever in levers)
        + f"\n\n{answer_rule(STAKEHOLDER_TURN_JSON_SCHEMA)} {_FORMAT}"
    )


@dataclass(frozen=True)
class StakeholderBriefing:
    """What a stakeholder knows at the start of their turn, each part already in words (the engine has the facts)."""

    tick: int
    ticks_per_year: int
    goal: tuple[bool, str]
    president: str
    petition: str
    candidacy: str
    parties: str
    stand: str
    constitution: str
    initiative: str | None
    """Why this stakeholder's own initiative is barred this tick, or None."""
    ledger: str
    memory: str


def stakeholder_user_prompt(briefing: StakeholderBriefing) -> str:
    year, quarter = divmod(briefing.tick, briefing.ticks_per_year)
    met, where = briefing.goal
    own = f"\nYour own initiative is barred: {briefing.initiative}." if briefing.initiative else ""
    parts = (
        f"Tick {briefing.tick} (year {year}, quarter {quarter + 1}).",
        f"Your goal: {where} {'As things stand, it is met.' if met else 'It is not met.'}",
        "\n".join((briefing.president, briefing.petition, briefing.candidacy)),
        briefing.parties, briefing.stand, briefing.constitution + own, briefing.ledger, briefing.memory, "Your turn.",
    )
    return "\n\n".join(part for part in parts if part)


def validate_stakeholder_turn(turn: StakeholderTurn, citizen: Citizen, config: PolityConfig) -> None:
    """What the schema cannot say: an amendment the articles allow, and a message to someone else who exists."""
    if turn.initiative is not None:
        validate_amendment(turn.initiative, config)
    if turn.message is not None and not (0 <= turn.message.to < config.run.population_size and turn.message.to != citizen.citizen_id):
        raise LlmResponseError(f"message: {turn.message.to} is not another citizen's number")


def decide_stakeholder(
    citizen: Citizen, *, system_prompt: str, user_prompt: str, config: PolityConfig, client: LlmClientProtocol,
) -> TurnOutcome[StakeholderTurn]:
    return decide(
        citizen, decision_type=STAKEHOLDER_TURN, system_prompt=system_prompt, user_prompt=user_prompt,
        json_schema=STAKEHOLDER_TURN_JSON_SCHEMA, config=config, client=client,
        decode=lambda raw: _validated(decode_one(raw, StakeholderTurn), lambda t: validate_stakeholder_turn(t, citizen, config)),
    )


def stakeholder_words(turn: StakeholderTurn | None) -> dict[str, str]:
    if turn is None:
        return {"rationale": "", "note_to_self": ""}
    return {"rationale": turn.rationale[:RATIONALE_LIMIT], "note_to_self": turn.note_to_self[:NOTE_LIMIT]}
