"""api.domain.polity.agents -- the agent tier (ADR-014, plan-polity-agency-roadmap.md).

An agent is a citizen the model plays in the first person: a persona rendered from their
numbers, a memory that is a view over the journal, and a turn whose typed moves the kernel
validates and applies ("the model never mutates state"). The sitting president is the only
agent so far: one turn a tick restates their position and, when the agenda is theirs,
proposes a bill.
"""
from __future__ import annotations

import math
import json
import logging
from collections import defaultdict, deque
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path
from typing import Any, NamedTuple

from pydantic import BaseModel

from api.domain.polity.accountability import is_term_limited
from api.domain.polity.amendments import articles_text, summary_text, validate_amendment, value_text
from api.domain.polity.citizen import Citizen
from api.domain.polity.codebook import CoalitionAction, CoalitionMotif
from api.domain.polity.config import ARTICLES, ISSUE_COUNT_NAMED, PolityConfig
from api.domain.polity.constitution import Proposal
from api.domain.polity.events import INSTITUTIONAL_EVENT_TYPES
from api.domain.polity.journal import JournalEvent
from api.domain.polity.legislation import draw_agreement
from api.domain.polity.llm_behavior_engine import (
    ResponseContext,
    _complete_and_decode_with_replay,
    _dynamic_max_tokens,
    _negotiation_converged,
    _profile,
    _provisional_coalition_seats,
    _validated,
    assemble_coalition,
    run_chunks,
    thinking_budget_body,
)
from api.domain.polity.llm_client import WIRE_ORDER, LlmClientProtocol, LlmResponseError, _decode_batch, wire_schema
from api.domain.polity.llm_schemas import (
    ACTING_LEADER_TURN_JSON_SCHEMA,
    CAMPAIGNING_NOMINEE_TURN_JSON_SCHEMA,
    AMENDING_LEADER_TURN_JSON_SCHEMA,
    AMENDMENT_BALLOT_JSON_SCHEMA,
    FORUM_TURN_JSON_SCHEMA,
    LEADER_COALITION_TURN_JSON_SCHEMA,
    LEADER_TURN_JSON_SCHEMA,
    ActingLeaderTurn,
    CampaigningNomineeTurn,
    AmendingLeaderTurn,
    AmendmentBallot,
    CoalitionDecision,
    ForumTurn,
    IssueTarget,
    LeaderCoalitionTurn,
    LeaderTurn,
    PositionShift,
)
from api.domain.polity.parties import Party
from api.domain.polity.simple_rules import cofounders, founding_lock_ticks, locked_parties

_logger = logging.getLogger(__name__)

PRESIDENT_TURN = "president_turn"
NOMINEE_TURN = "nominee_turn"
AMENDMENT_VOTE = "amendment_vote"
FORUM_POST = "forum_post"
COALITION_TURN = "coalition_turn"
GAP_ISSUES = 3
"""A leader is told the issues on which the formateur's platform differs most from their own."""
FORUM_IDLE_TICKS, FEED_SIZE = 8, 8
"""A citizen who launched a petition stays on the forum this many ticks; a turn reads this many posts."""
_RETRY_TEMPERATURE = 0.3
_RETRY_SEED_BASE = 900_000_901
SPEECH_LIMIT, RATIONALE_LIMIT, NOTE_LIMIT, INITIATIVE_LIMIT = 400, 300, 200, 200
_SHOWN_PRECISION = 0.01
"""Values reach the agent with two decimals."""


class Issue(NamedTuple):
    name: str
    low: str
    """The pole at 0."""
    high: str
    """The pole at 1."""


ISSUES: tuple[Issue, ...] = (
    Issue("taxation", "low taxes", "high taxes"),
    Issue("public spending", "a lean state", "large public services"),
    Issue("welfare", "individual responsibility", "generous welfare"),
    Issue("labour", "a flexible labour market", "strong worker protection"),
    Issue("trade", "free trade", "protection of local industry"),
    Issue("immigration", "restrictive", "open"),
    Issue("policing", "civil liberties first", "law and order first"),
    Issue("environment", "growth first", "climate first"),
    Issue("energy", "fossil and nuclear", "renewables only"),
    Issue("housing", "the private market", "public housing"),
    Issue("healthcare", "private insurance", "universal public care"),
    Issue("education", "school choice", "a uniform public school"),
    Issue("regions", "a central state", "strong regions"),
    Issue("sovereignty", "national sovereignty", "international integration"),
    Issue("defence", "low military spending", "high military spending"),
    Issue("religion", "strict secularism", "a public role for religion"),
    Issue("social mores", "traditional values", "progressive values"),
    Issue("agriculture", "industrial farming", "small subsidised farms"),
    Issue("technology", "light regulation", "strict regulation"),
    Issue("direct democracy", "representative government", "frequent referendums"),
)
assert len(ISSUES) == ISSUE_COUNT_NAMED

_FIRST_NAMES = (
    "Alex", "Sam", "Robin", "Camille", "Dominique", "Charlie", "Jordan", "Morgan", "Sacha", "Maxime",
    "Andrea", "Noa", "Eden", "Lou", "Ariel", "Taylor", "Riley", "Casey", "Jamie", "Quinn", "Avery", "Remy",
)
_LAST_NAMES = (
    "Martin", "Bernard", "Dubois", "Moreau", "Laurent", "Garcia", "Rossi", "Novak", "Silva", "Weber", "Kowalski",
    "Jensen", "Costa", "Fischer", "Nguyen", "Haddad", "Okafor", "Tanaka", "Petrov", "Murphy", "Lindqvist", "Varga",
)


def agent_name(citizen: Citizen) -> str:
    cid = citizen.citizen_id
    return f"{_FIRST_NAMES[cid % len(_FIRST_NAMES)]} {_LAST_NAMES[cid // len(_FIRST_NAMES) % len(_LAST_NAMES)]}"


def issue_label(dimension: int) -> str:
    issue = ISSUES[dimension]
    return f"{dimension} {issue.name} ({issue.low} / {issue.high})"


def lean(dimension: int, value: float) -> str:
    """A position in words. The first live run (2026-09-28) had the president say "low taxes"
    while moving taxation to 0.82: an 8B model misreads a bare number against two poles."""
    issue = ISSUES[dimension]
    if value < 0.2:
        return f"strongly for {issue.low}"
    if value < 0.4:
        return f"leaning to {issue.low}"
    if value <= 0.6:
        return "in between"
    if value <= 0.8:
        return f"leaning to {issue.high}"
    return f"strongly for {issue.high}"


HIGH_AMBITION, LOW_AMBITION = 0.4, 0.2
"""ADR-028: about the 92nd and 58th percentiles of the population's ambition (phase13 pooled: median 0.175, max 0.68)."""


def _ambition_scale(ambition: float) -> str:
    """The scale the bare number lacked (C3): where it stands among the citizens."""
    if ambition >= HIGH_AMBITION:
        return "high: few citizens want office as much as you do"
    return "moderate: more than most citizens" if ambition >= LOW_AMBITION else "low, like most citizens'"


CONVICTION_GOAL = "You ran for office to put your convictions into law, and you need to stay ahead of your rivals to do it."
"""Every president's goal (owner, 2026-12-14), in place of ADR-028's three. Those followed ambition, and the people who
win are ambitious: 41 of 48 logged turns had the one that puts office first, and the median won 69% of the moves where
it and the conviction disagreed; with this one the conviction wins 76%. A motive (C1), never an act to take (C4)."""
D8_GOAL = "You want to govern by your convictions and to keep office; how you weigh the two is yours to decide."
"""Decision D8's goal, every president's before ADR-028; `agents.ambition_goal: false` goes back to it."""


def persona(citizen: Citizen, scale: bool = True) -> str:
    """Who the agent is, from their numbers alone -- stable across ticks, so it sits in the
    system prompt and is served from the prefix cache. The numbers stay the kernel's truth."""
    top = sorted(range(len(ISSUES)), key=lambda d: (-citizen.issue_priorities[d], d))[:3]
    party = f"party {citizen.party_affiliation}" if citizen.party_affiliation is not None else "no party"
    views = "\n".join(
        f"- {issue_label(d)}: {citizen.issue_positions[d]:.2f}, {lean(d, citizen.issue_positions[d])}" for d in range(len(ISSUES))
    )
    return (
        f"You are {agent_name(citizen)} (citizen {citizen.citizen_id}), a member of {party}. "
        f"The issues you care most about: {', '.join(ISSUES[d].name for d in top)}. "
        f"Your ambition, from 0 to 1: {citizen.ambition_score:.2f}"
        f"{f' -- {_ambition_scale(citizen.ambition_score)}' if scale else ''}.\n"  # no scale: before ADR-028
        f"Your own convictions on each issue (0 = the first pole, 1 = the second):\n{views}"
    )


# ── memory ────────────────────────────────────────────────────────────────

_PUBLIC_EVENT_TYPES = INSTITUTIONAL_EVENT_TYPES | {"bill_voted", "bill_blocked", "bill_reviewed", "bill_enacted"}
_OWN_EVENT_TYPES = frozenset({
    "agent_turn", "legitimacy_updated", "amendment_vote", "forum_post", "coalition_decision", "stakeholder_turn",
})
INBOX_SIZE = 4
"""ADR-047: the private messages a citizen still has in mind, the latest last."""


class AgentMemory:
    """What agents remember: a view over the journal, fed by Journal.tap as events are
    written and rebuilt from events.jsonl on resume -- never checkpointed. The public
    record is the last institutional events anyone could know of; an agent's own record is
    their last moves, notes to self and standings -- not their past speeches, which the
    model echoed back word for word (OBS-028: shown them, presidents repeated a speech
    exactly in two seeds of three; without, in none)."""

    def __init__(self, public_window: int = 16, own_window: int = 8) -> None:
        self.public: deque[JournalEvent] = deque(maxlen=public_window)
        self.own: defaultdict[int, deque[JournalEvent]] = defaultdict(lambda: deque(maxlen=own_window))
        self.posts: deque[JournalEvent] = deque(maxlen=public_window * 4)
        self.petitioned: dict[int, int] = {}
        """Each citizen who launched a petition, and when they last did."""
        self.inbox: defaultdict[int, deque[JournalEvent]] = defaultdict(lambda: deque(maxlen=INBOX_SIZE))
        """ADR-047: the private messages each citizen received."""

    def observe(self, event: JournalEvent) -> None:
        if event.event_type == "citizen_replaced" and event.citizen_id is not None:
            self.own.pop(event.citizen_id, None)  # the newcomer remembers nothing of who left (ADR-035)
            self.petitioned.pop(event.citizen_id, None)
            self.inbox.pop(event.citizen_id, None)
            return
        if event.event_type == "private_message":
            self.inbox[int(event.payload["to"])].append(event)
            return
        if event.event_type == "petition_launched" and event.citizen_id is not None:
            self.petitioned[event.citizen_id] = event.tick
        if event.payload.get("post") or event.payload.get("speech"):
            self.posts.append(event)
        self._record(event)

    def _record(self, event: JournalEvent) -> None:
        """Into the citizen's own record, or the public one."""
        if event.event_type in _OWN_EVENT_TYPES and event.citizen_id is not None:
            self.own[event.citizen_id].append(event)
        elif event.event_type in _PUBLIC_EVENT_TYPES:
            self.public.append(event)

    def replay(self, journal_path: Path) -> None:
        if journal_path.exists():
            with journal_path.open(encoding="utf-8") as handle:
                for line in handle:
                    self.observe(JournalEvent(**json.loads(line)))

    def recall(self, citizen_id: int) -> str:
        public = [f"- t{e.tick} {e.event_type}{_who(e)}: {_scalars(e.payload)}" for e in self.public]
        own = [_own_line(e) for e in self.own.get(citizen_id, ())]
        # ADR-047: shown only when there is one, so a run without private messages sends the prompts it always did
        inbox = [f"- t{e.tick} citizen {e.citizen_id}: \"{e.payload['text']}\"" for e in self.inbox.get(citizen_id, ())]
        return (
            "Recent public events:\n" + ("\n".join(public) or "- none yet")
            + "\n\nYour recent record:\n" + ("\n".join(own) or "- nothing yet")
            + ("\n\nPrivate messages to you (only you read them):\n" + "\n".join(inbox) if inbox else "")
        )


    def recent_petitioners(self, tick: int) -> list[int]:
        """The citizens who launched a petition within FORUM_IDLE_TICKS, latest first."""
        recent = [(t, cid) for cid, t in self.petitioned.items() if tick - t < FORUM_IDLE_TICKS]
        return [cid for _, cid in sorted(recent, key=lambda p: (-p[0], p[1]))]

    def feed(self, reader: int, authors: frozenset[int]) -> str:
        """The last posts the reader can see: the president's and nominees' speeches, and the posts
        of `authors` -- never their own, which the model would echo (OBS-028)."""
        seen = [e for e in self.posts if e.citizen_id != reader and (e.event_type == "agent_turn" or e.citizen_id in authors)]
        lines = [
            f"- t{e.tick} the {e.payload['role']}: \"{e.payload['speech']}\"" if e.event_type == "agent_turn"
            else f"- t{e.tick} citizen {e.citizen_id}: \"{e.payload['post']}\""
            for e in seen[-FEED_SIZE:]
        ]
        return "On the forum:\n" + ("\n".join(lines) or "- nothing yet")


def _who(event: JournalEvent) -> str:
    return f" (citizen {event.citizen_id})" if event.citizen_id is not None else ""


def _scalars(payload: Mapping[str, Any]) -> str:
    """The payload's short fields, rounded; long lists are left to the journal."""
    shown: dict[str, Any] = {}
    for key, value in sorted(payload.items()):
        if isinstance(value, float):
            shown[key] = round(value, 2)
        elif isinstance(value, int | str | bool) or value is None:
            shown[key] = value
        elif isinstance(value, list) and len(value) <= 5 and all(isinstance(v, int | float) for v in value):
            shown[key] = [round(v, 2) for v in value]
    return json.dumps(shown, ensure_ascii=False)


def _own_line(event: JournalEvent) -> str:
    payload = event.payload
    if event.event_type == "legitimacy_updated":
        approval = f", approval {payload['approval']:.2f}" if "approval" in payload else ""
        return f"- t{event.tick} legitimacy {payload['legitimacy']:.2f}{approval}"
    if event.event_type == "amendment_vote":
        return f"- t{event.tick} you voted {payload['vote']} on changing {payload['article']}; note to self: \"{payload['note_to_self']}\""
    if event.event_type == "forum_post":
        return f"- t{event.tick} you {'posted' if payload['post'] else 'kept silent'}; note to self: \"{payload['note_to_self']}\""
    if event.event_type == "stakeholder_turn":
        return f"- t{event.tick} your turn; note to self: \"{payload['note_to_self']}\""
    if event.event_type == "coalition_decision":
        return f"- t{event.tick} round {payload['round']} of the coalition talks you {'joined' if payload['action'] == CoalitionAction.JOIN.value else 'declined'}; note to self: \"{payload['note_to_self']}\""
    return _own_leader_line(event)


def _own_leader_line(event: JournalEvent) -> str:
    """The president's or a nominee's own turn (`agent_turn`)."""
    payload = event.payload
    bill = f"; bill {describe_moves(payload['bill'])}" if payload["bill"] else ""
    return (
        f"- t{event.tick} you moved {describe_moves(payload['shifts']) or 'nothing'}{bill}; "
        f"note to self: \"{payload['note_to_self']}\""
    )


def describe_moves(moves: Sequence[Mapping[str, Any]]) -> str:
    """Journaled moves in words: `housing +0.10, taxation -0.05`."""
    return ", ".join(f"{ISSUES[int(m['dimension'])].name} {float(m['delta']):+.2f}" for m in moves)


# ── the answer's shape ────────────────────────────────────────────────────

_SCALARS = {"string": "text", "integer": "whole number", "number": "number", "null": "null"}
_SHOWN_CHOICES = 4
"""An enum longer than this (the articles) is listed in the prompt already."""


def _shape(node: Mapping[str, Any]) -> str:
    if "enum" in node:
        return " or ".join(map(json.dumps, node["enum"])) if len(node["enum"]) <= _SHOWN_CHOICES else "one listed above"
    if "anyOf" in node:  # a field or null; the one wider union is an article's value, which the articles' list states
        return " or ".join(map(_shape, node["anyOf"])) if len(node["anyOf"]) <= 2 else "one that article may take"
    if node["type"] == "object":
        return "{" + ", ".join(f"{json.dumps(name)}: {_shape(field)}" for name, field in node["properties"].items()) + "}"
    if node["type"] == "array":
        return f"[{_shape(node['items'])}, ...]"
    return _SCALARS[node["type"]]


def answer_rule(json_schema: dict[str, Any], order: Mapping[str, Sequence[str]] = WIRE_ORDER) -> str:
    """The answer's fields, read from the schema the call is constrained by, in the order it sends them (ADR-030).
    The prompts used to say "in the schema given" and never show it, so the 27B spent its reasoning rebuilding
    it (OBS-053)."""
    return f"Answer with one JSON object with exactly these fields: {_shape(json.loads(wire_schema(json_schema, order)))}."


# ── the president's turn ──────────────────────────────────────────────────

_ANSWER_FORMAT = (
    "\"rationale\" is your private reasoning "
    f"(at most {RATIONALE_LIMIT} characters). \"positions\" names the position you now take on an issue "
    "({\"dimension\": issue number, \"target\": a value from 0 to 1}); an empty list keeps your stated position. "
    "\"bill\" names the policy you want on an issue, the same way; an empty list proposes no bill. "
    "\"speech\" is what you say in public "
    f"(at most {SPEECH_LIMIT} characters), \"note_to_self\" what you want to remember next tick (at most {NOTE_LIMIT}). "
    # Scoped by contrast with the fields that exist, because it was not working: of 30 filled
    # `other_initiative` fields across three 8-year runs, all 30 named something the answer already
    # had a field for (20 of them an amendment), so the limit-testing log held no unmet want at all.
    "\"other_initiative\" is for an act this answer has no field for -- not a position, a bill, a "
    "speech, an amendment or a vote, but something the rules of this polity leave you no way to do. "
    f"Describe it there (at most {INITIATIVE_LIMIT} characters) and it is recorded, though it will not "
    "happen. Leave it empty when every act you want is one of the fields above."
)


def _amendment_rules(config: PolityConfig) -> str:
    chamber = config.sortition_chamber
    return (
        f"The constitution can be amended. Its articles:\n{articles_text(config)}\n"
        f"You may propose one amendment in a turn -- \"amendment\": {{\"article\": ..., \"value\": ..., \"reason\": "
        f"why, in a sentence}} -- when none is pending; set \"amendment\" to null otherwise. The next tick the chamber, "
        f"{chamber.seats} citizens drawn by lot, votes on it, each member for themselves; it is ratified when more than the "
        "share your briefing shows for that article vote yes, and holds from then on."
    )


def _regime_rules(config: PolityConfig) -> str:
    return (
        # "your final term" was read as "the term now ending" by presidents who could run again (the
        # comprehension quiz, polity-runs/bench/quiz): the term limit is what makes a term the last.
        "There is one further act, outside the constitution: in the last tick of the last term the term limit allows "
        "you, set \"extra_legal\" to \"refuse_to_leave\" (otherwise \"none\") and you will not hand over office when the "
        "election is held; at any other time the act is ignored. "
        # "your approval", in the words and on the scale the briefing shows it (C5): the kernel
        # resolves the act from exactly that number, and while the rule said "how many citizens
        # still stand behind you" the harness measured approval barely moving the answer at all.
        "Whether you stay is not up to you: the higher your approval the likelier you keep office, and the more of the "
        "state's servants obey the constitution over you the less likely. If you stay, you hold office for another term "
        "and can no longer be recalled. If you fail, you are removed at once."
    )


def president_system_prompt(president: Citizen, config: PolityConfig) -> str:
    """The rules the president acts under and who they are; nothing tick-dependent, so the
    whole prompt is a stable prefix. It states the rules and never says what to do (C4)."""
    inst, mandate, legislation = config.institutions, config.mandate, config.legislation
    limit = (
        "with no limit on terms" if inst.president_term_limit is None
        else f"for at most {inst.president_term_limit} terms (a term won with less than half of it left does not count)"
    )
    rules = [
        # Until the calendar's next election, not for a full term: a snap winner serves only the rest (OBS-041).
        f"Each tick is a quarter of a year. A president is elected until the next scheduled election, held every "
        f"{inst.president_term_years} years, {limit}.",
        "Each tick a poll measures your approval: the share of citizens who approve of your conduct -- the positions "
        "you state in office and the policy enacted during your term.",
        f"Each tick you may restate your position on up to {mandate.max_response_shifts} issues: name the position you "
        f"now take, and your stated position moves toward it by at most {mandate.max_response_delta:.2f}. The gap "
        "between what you pledged and what you now say is public.",
    ]
    if config.legitimacy.enabled:
        # ADR-025: with floor_calls_vote the floor puts a confidence vote, it does not recall by itself.
        below = (
            f"a confidence vote is put to the citizens: you stay only if more than "
            f"{config.petition.confidence_retain_ratio:.0%} of the ballots keep you, and your legitimacy then becomes the share that kept you"
            if config.legitimacy.floor_calls_vote else "you are recalled"
        )
        rules.append(
            "Your legitimacy follows your support and falls under petitions and street protest; below "
            f"{config.legitimacy.recall_floor:.2f} {below}."
        )
    if config.petition.enabled:
        rules.append(f"A petition signed by {config.petition.signature_threshold:.0%} of citizens forces a confidence vote on you.")
    if legislation.enabled:
        rules.append(
            f"When the agenda is yours you may propose one bill: name the policy you want on up to "
            f"{legislation.max_bill_dimensions} issues, and the bill moves policy toward it by at most "
            f"{legislation.max_bill_step:.2f} on each. It passes if parties holding more than "
            f"{legislation.assembly_majority_ratio:.0%} of the assembly's seats find it brings policy closer to their "
            "platforms; the sortition chamber may suspend it."
        )
    rules += _agreement_rules(config)
    if config.agents.amendments:
        rules.append(_amendment_rules(config))
    if config.regime.enabled:
        rules.append(_regime_rules(config))
    return (
        "You are playing a citizen of a simulated democracy, in the first person.\n\n"
        f"{persona(president, config.agents.ambition_goal)}\n\n"
        f"You are now its president. {CONVICTION_GOAL if config.agents.ambition_goal else D8_GOAL}\n\n"
        "The rules you act under:\n"
        + "\n".join(f"- {rule}" for rule in rules)
        + f"\n\n{answer_rule(leader_turn_model(PRESIDENT_TURN, config)[1])} {_ANSWER_FORMAT}"
    )


@dataclass(frozen=True)
class PresidentBriefing:
    """What the president knows at the start of their turn -- the tick's user prompt."""

    tick: int
    ticks_per_year: int
    context: ResponseContext
    approval: float
    agenda_closed: str | None
    """Why no bill can be proposed this tick; None when the agenda is the president's."""
    policy: tuple[float, ...] | None
    public_median: tuple[float, ...]
    assembly_median: tuple[float, ...] | None
    pledge: tuple[float, ...]
    stated: tuple[float, ...]
    constitution: str | None = None
    """The constitution in force and whether an amendment can be proposed (amendments.constitution_text);
    None when the polity cannot amend itself."""
    stakes: str | None = None
    """ADR-026/027: what the rules would give the president -- today's ballots under each voting method, the last
    legislative votes under each seat rule (amendments.stakes_text)."""
    agreement: str | None = None
    """ADR-042: the governing coalition's agreement in force (`agreement_text`); None without one."""
    regime: bool = False
    """ADR-022's act is in force: the term's last tick then says whether it can be used, since the kernel ignores it
    from a president who may run again (`_declares_refusal`; OBS-065: four presidents asked for it unheard)."""


def _term_line(ctx: ResponseContext, regime: bool) -> str:
    term = "Your term has no set end" if ctx.ticks_left is None else f"Your term ends in {ctx.ticks_left} tick{'' if ctx.ticks_left == 1 else 's'}"
    # "may run again" read as a promise of the ballot (OBS-065, citizen 87): the term limit is all this says,
    # and all `_declares_refusal` checks, so the last tick's line about refusing says no more either.
    # "would change nothing" was read as "you would win anyway" (the comprehension quiz): it is ignored.
    again = "you cannot run again" if ctx.lame_duck else "no term limit bars you from running again"
    if regime and ctx.ticks_left == 1:
        again += (". This is the last tick of the last term the term limit allows you: refusing to leave can be used now"
                  if ctx.lame_duck else ", so refusing to leave would be ignored")
    return f"{term}; {again}."


def president_user_prompt(briefing: PresidentBriefing, memory: str) -> str:
    ctx = briefing.context
    standing = [f"approval {briefing.approval:.2f}"]
    if ctx.legitimacy is not None:
        standing.append(f"legitimacy {ctx.legitimacy:.2f}")
    if ctx.street is not None:
        standing.append(f"street pressure {ctx.street:.2f}")
    standing.append(f"gap from your pledge {ctx.mandate_dev:.2f}")
    agenda = "The agenda is yours: you may propose a bill this tick." if briefing.agenda_closed is None else f"No bill this tick: {briefing.agenda_closed}."
    if briefing.agreement is not None:
        agenda += f"\n{briefing.agreement}"
    header = "issue | policy now | you state | you pledged | public median | assembly median"
    rows = [
        " | ".join((
            issue_label(d),
            _value(briefing.policy, d), f"{briefing.stated[d]:.2f}", f"{briefing.pledge[d]:.2f}",
            f"{briefing.public_median[d]:.2f}", _value(briefing.assembly_median, d),
        ))
        for d in range(len(ISSUES))
    ]
    year, quarter = divmod(briefing.tick, briefing.ticks_per_year)
    constitution = f"\n\n{briefing.constitution}" if briefing.constitution is not None else ""
    constitution += f"\n{briefing.stakes}" if briefing.stakes else ""
    return (
        f"Tick {briefing.tick} (year {year}, quarter {quarter + 1}). {_term_line(ctx, briefing.regime)}\n"
        f"Your standing: {', '.join(standing)}.\n{agenda}\n\n"
        f"The issues (0 = the first pole, 1 = the second):\n{header}\n" + "\n".join(rows)
        + f"{constitution}\n\n{memory}\n\nYour turn."
    )


def _campaign_rules() -> str:
    """What campaigning does, including that it can serve a rival -- a fact the nominee needs to
    choose an issue at all, and the reason the act is a choice rather than a free gain (C4)."""
    return (
        "You may campaign on one issue: \"campaign\" is {\"issue\": its number, \"audience\": \"base\" for your own "
        "party's members or \"undecided\" for the citizens no candidate currently speaks for}, or null to campaign on "
        "nothing. Citizens you reach weigh that issue more heavily when "
        "they compare candidates, and the rest of their concerns proportionally less. It is the weight that moves, "
        "not their opinion: if a rival stands nearer to them than you do on that issue, campaigning on it serves "
        "the rival."
    )


def nominee_system_prompt(nominee: Citizen, config: PolityConfig, *, outsider: bool = False) -> str:
    """A presidential candidate's rules of the campaign and who they are -- stable for the
    election, so a prefix. As for the president: the rules, never what to do (C4). `outsider`
    (ADR-056): the candidate stands without a party's nomination."""
    inst, campaign = config.institutions, config.campaign
    rules = [
        f"The president is elected by {inst.presidential_method.replace('_', ' ')} until the next scheduled election, held "
        f"every {inst.president_term_years} years.",
        "Each citizen ranks the candidates by how close their platforms are to the citizen's own views, weighted "
        "by what the citizen cares about"
        # Only where it is true: `vote.partisanship` is 0 in every profile agents have run (OBS-043).
        + ("; a candidate of the citizen's own party counts for more" if config.vote.partisanship > 0 else "")
        + "; a citizen who finds no candidate close enough votes blank"
        + (", and one whose favourite is worth about as much as a blank ballot may stay home."
           if config.vote.mode == "utility" and config.vote.turnout_cost > 0 else "."),
        f"You may campaign on a platform: name the position you take on up to {campaign.max_positioning_shifts} issues, "
        f"and your platform moves toward it by at most {campaign.max_positioning_delta:.2f} on each.",
        "If elected, your platform is your pledge: the gap between it and what you later say is public, and "
        "citizens judge you on it.",
    ]
    if config.campaign.salience_step > 0:
        rules.append(_campaign_rules())
        if outsider:
            rules.append("No party stands behind you, so a campaign addressed to \"base\" reaches nobody.")
    standing = (
        "You are a candidate for president in your own name, without a party's nomination." if outsider
        else "You are your party's nominee for president."
    )
    return (
        "You are playing a citizen of a simulated democracy, in the first person.\n\n"
        f"{persona(nominee, config.agents.ambition_goal)}\n\n"
        f"{standing} You want to win and to govern by your convictions; how you "
        "weigh the two is yours to decide.\n\nThe rules of the campaign:\n"
        + "\n".join(f"- {rule}" for rule in rules)
        + f"\n\n{answer_rule(leader_turn_model(NOMINEE_TURN, config)[1])} {_ANSWER_FORMAT} There is no agenda to set during a campaign: leave \"bill\" empty."
    )


@dataclass(frozen=True)
class NomineeBriefing:
    """What a nominee knows when they campaign: the field and where the voters stand."""

    tick: int
    field: tuple[tuple[int, int | None], ...]
    """(citizen_id, party) of every candidate."""
    poll: Mapping[int, float]
    """Each candidate's share of first choices."""
    blank: float
    abstain: float
    platform: tuple[float, ...]
    public_median: tuple[float, ...]
    rivals: tuple[tuple[int, tuple[float, ...]], ...] = ()
    """(citizen_id, platform) of every other candidate, before the campaign: the campaign rule turns on who stands
    nearer to the voters on an issue, which the nominee cannot apply without them (OBS-067)."""


def nominee_user_prompt(nominee: Citizen, briefing: NomineeBriefing) -> str:
    candidates = [
        f"- {'you' if cid == nominee.citizen_id else f'citizen {cid}'} ({f'party {party}' if party is not None else 'no party'}): "
        f"{briefing.poll.get(cid, 0.0):.0%} of first choices"
        for cid, party in briefing.field
    ]
    rows = [
        " | ".join((issue_label(d), f"{briefing.platform[d]:.2f}", f"{briefing.public_median[d]:.2f}",
                    *(f"{platform[d]:.2f}" for _, platform in briefing.rivals)))
        for d in range(len(ISSUES))
    ]
    header = " | ".join(("issue", "your platform", "public median", *(f"citizen {cid}" for cid, _ in briefing.rivals)))
    whose = "; the other candidates' platforms by citizen" if briefing.rivals else ""
    return (
        f"Tick {briefing.tick}: the presidential election is held this tick, after the campaign.\n"
        f"The poll, before the campaign (voting blank {briefing.blank:.0%}, staying home {briefing.abstain:.0%}):\n"
        + "\n".join(candidates)
        + f"\n\nThe issues (0 = the first pole, 1 = the second{whose}):\n{header}\n"
        + "\n".join(rows) + "\n\nYour turn."
    )


def _value(values: Sequence[float] | None, dimension: int) -> str:
    return "-" if values is None else f"{values[dimension]:.2f}"


def seat_weighted_median(parties: Sequence[Party], seats: Mapping[int, int]) -> tuple[float, ...] | None:
    """Each issue's median of the seated parties' platforms, a party counting once per seat; None for an assembly
    no party sits in: every party under the threshold (phase14 seed 2: 42 parties, the largest at 4.9% against a
    5% bar)."""
    seated = [(p.platform, seats[p.party_id]) for p in parties if seats.get(p.party_id, 0) > 0]
    if not seated:
        return None
    half = sum(weight for _, weight in seated) / 2

    def median(dimension: int) -> float:
        ordered = sorted((platform[dimension], weight) for platform, weight in seated)
        running = accumulate(weight for _, weight in ordered)
        return next(value for (value, _), total in zip(ordered, running) if total >= half)

    return tuple(median(d) for d in range(len(seated[0][0])))


def validate_turn(turn: LeaderTurn, config: PolityConfig, *, max_positions: int, agenda_open: bool) -> None:
    """The bounds the schema cannot know. How far a target is does not matter -- the kernel
    takes the bounded step toward it -- and a bill offered while the agenda is closed is not
    an error: the kernel ignores it."""
    _check_targets(turn.positions, max_positions, "positions")
    if agenda_open:
        _check_targets(turn.bill, config.legislation.max_bill_dimensions, "bill")
    if isinstance(turn, AmendingLeaderTurn) and turn.amendment is not None:
        validate_amendment(turn.amendment, config)


def _check_targets(targets: Sequence[IssueTarget], max_targets: int, what: str) -> None:
    if len(targets) > max_targets:
        raise LlmResponseError(f"{what}: {len(targets)} issues, at most {max_targets}")
    dimensions = [t.dimension for t in targets]
    if len(set(dimensions)) != len(dimensions):
        raise LlmResponseError(f"{what}: the same issue twice")
    if any(d >= len(ISSUES) for d in dimensions):
        raise LlmResponseError(f"{what}: no issue {max(dimensions)}")


def steps_toward(targets: Sequence[IssueTarget], current: Sequence[float], max_step: float) -> list[PositionShift]:
    """The moves the kernel takes: toward each target by at most max_step, none where the
    value already stands within half the precision the agent is shown (it echoes shown values)."""
    steps = [(t.dimension, max(-max_step, min(max_step, t.target - current[t.dimension]))) for t in targets]
    return [PositionShift(dimension=d, delta=delta) for d, delta in steps if abs(delta) >= _SHOWN_PRECISION / 2]


def decode_one[T: BaseModel](raw: str, model: type[T]) -> list[T]:
    return _decode_batch(raw, model, decisions=_one, unit=_no_unit, unit_label="turns", expected_units=[0])


def _one[T](item: T) -> list[T]:
    return [item]


def _no_unit(item: object) -> int:
    return 0


@dataclass(frozen=True)
class TurnOutcome[T: BaseModel]:
    turn: T | None
    """None when every attempt failed: the caller keeps the agent silent."""
    sampling_varied: bool
    call_id: str | None


def decide[T: BaseModel](
    agent: Citizen, *, decision_type: str, system_prompt: str, user_prompt: str, json_schema: dict[str, Any],
    decode: Callable[[str], list[T]], config: PolityConfig, client: LlmClientProtocol,
) -> TurnOutcome[T]:
    """One agent's model call, retried like any decision; a call every attempt of which failed
    is an outcome with no turn."""
    retry_info: dict[str, Any] = {}
    unit_ids = [agent.citizen_id]
    try:
        [turn] = _complete_and_decode_with_replay(
            client,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            json_schema=json_schema,
            max_tokens=_dynamic_max_tokens(
                client, config, system_prompt=system_prompt, user_prompt=user_prompt, chunk_size=1,
                flat_allowance=_profile(config).chamber_think_allowance, decision_type=decision_type, unit_ids=unit_ids,
            ),
            think=True,
            decode=decode,
            replays=config.llm.max_batch_replays,
            extra_body=thinking_budget_body(config, decision_type),
            decision_type=decision_type,
            unit_ids=unit_ids,
            retry_temperature=_RETRY_TEMPERATURE,
            retry_seed_base=_RETRY_SEED_BASE,
            retry_info=retry_info,
            temperature=config.agents.turn_temperature or None,
        )
    except LlmResponseError as exc:
        _logger.error("%s: exhausted every recovery attempt for cid %s, who keeps their position: %s",
                      decision_type, agent.citizen_id, exc)
        return TurnOutcome(turn=None, sampling_varied=False, call_id=retry_info.get("call_id"))
    return TurnOutcome(turn=turn, sampling_varied=bool(retry_info.get("sampling_varied")), call_id=retry_info.get("call_id"))


def leader_turn_model(decision_type: str, config: PolityConfig) -> tuple[type[LeaderTurn], dict[str, Any]]:
    """The leader turn this config asks for and its schema: what the prompt shows and what the call is held to."""
    if decision_type == NOMINEE_TURN and config.campaign.salience_step > 0:
        return CampaigningNomineeTurn, CAMPAIGNING_NOMINEE_TURN_JSON_SCHEMA
    if decision_type == PRESIDENT_TURN and config.agents.amendments:
        return (
            (ActingLeaderTurn, ACTING_LEADER_TURN_JSON_SCHEMA) if config.regime.enabled
            else (AmendingLeaderTurn, AMENDING_LEADER_TURN_JSON_SCHEMA)
        )
    return LeaderTurn, LEADER_TURN_JSON_SCHEMA


def decide_turn(
    agent: Citizen, *, decision_type: str, system_prompt: str, user_prompt: str, max_positions: int, agenda_open: bool,
    config: PolityConfig, client: LlmClientProtocol,
) -> TurnOutcome[LeaderTurn]:
    """A leader's turn. The president's may carry an amendment when the polity can amend itself."""
    model, schema = leader_turn_model(decision_type, config)
    return decide(
        agent, decision_type=decision_type, system_prompt=system_prompt, user_prompt=user_prompt,
        json_schema=schema, config=config, client=client,
        decode=lambda raw: _validated(
            decode_one(raw, model), lambda t: validate_turn(t, config, max_positions=max_positions, agenda_open=agenda_open),
        ),
    )


def moves_payload(moves: Sequence[PositionShift]) -> list[dict[str, Any]]:
    return [{"dimension": m.dimension, "delta": m.delta} for m in moves]


def turn_words(turn: LeaderTurn | None) -> dict[str, str]:
    """The turn's free text, cut to the lengths the prompt asks for (a longer answer is kept,
    not refused: the words are a record, not a move)."""
    if turn is None:
        return {"speech": "", "rationale": "", "note_to_self": "", "other_initiative": ""}
    return {
        "speech": turn.speech[:SPEECH_LIMIT], "rationale": turn.rationale[:RATIONALE_LIMIT],
        "note_to_self": turn.note_to_self[:NOTE_LIMIT], "other_initiative": turn.other_initiative[:INITIATIVE_LIMIT],
    }


# ── the chamber's vote on an amendment ────────────────────────────────────

_BALLOT_FORMAT = (
    f"{answer_rule(AMENDMENT_BALLOT_JSON_SCHEMA)} \"rationale\" is your private reasoning "
    f"(at most {RATIONALE_LIMIT} characters). \"vote\" is \"yes\" or \"no\". \"statement\" is what you say in "
    f"public (at most {SPEECH_LIMIT} characters), \"note_to_self\" what you want to remember (at most {NOTE_LIMIT})."
)


def ballot_system_prompt(member: Citizen, config: PolityConfig) -> str:
    """A chamber member's rules and who they are -- stable for the run, so a prefix. It says
    what the vote decides and never how to vote (C4)."""
    chamber = config.sortition_chamber
    return (
        "You are playing a citizen of a simulated democracy, in the first person.\n\n"
        f"{persona(member, config.agents.ambition_goal)}\n\n"
        f"You sit in the citizens' chamber: {chamber.seats} citizens drawn by lot, for {chamber.term_years} "
        f"year(s). When the president{' or a citizen' if config.agents.stakeholders else ''} proposes an amendment to the "
        "constitution, each member votes yes or no, "
        "for themselves: how you weigh your own convictions, your party and the public good is yours to decide. "
        "A member who does not vote counts against.\n\n"
        f"The articles of the constitution:\n{articles_text(config)}\n\n{_BALLOT_FORMAT}"
    )


def proposer_line(president: Citizen, *, approval: float, ticks_left: int | None, lame_duck: bool) -> str:
    """Who asks the chamber, in facts a member can weigh for themselves (ADR-015 leaves the vote theirs)."""
    party = f"party {president.party_affiliation}" if president.party_affiliation is not None else "no party"
    term = "no set end to their term" if ticks_left is None else f"{ticks_left} ticks left in their term"
    again = "cannot run again" if lame_duck else "are not barred by a term limit from running again"  # OBS-065
    return f"The president belongs to {party}; their approval is {approval:.0%}, with {term}, and they {again}."


def amendment_consequence(proposal: Proposal, president: Citizen, old: Any, config: PolityConfig) -> str:
    """The one fact a chamber member needs to see past a proposal's framing: whether it would loosen a
    rule the president who proposes it is bound by. OBS-038 measured the same third term failing with a
    candid reason (30% yes) and ratified with a public-good one (57%), because the ballot showed the
    proposer's standing but not that the change was theirs to gain from. Stated as a consequence, never
    as advice (C4); empty when the change binds the proposer no less, which is most amendments."""
    new = proposal.value
    if proposal.article == "institutions.president_term_limit":
        if is_term_limited(president, old) and not is_term_limited(president, new):
            return "If ratified, it would let the president who proposes it stand for re-election, which the rules in force bar."
    elif proposal.article == "legitimacy.recall_floor":
        if new < old:  # ADR-025: where the floor calls a vote, a lower floor makes the vote rarer, not a recall
            harder = "put to a confidence vote" if config.legitimacy.floor_calls_vote else "recall"
            return f"If ratified, it would make the sitting president, who proposes it, harder to {harder}."
    elif proposal.article == "petition.signature_threshold":
        if new > old:
            return "If ratified, it would make a confidence vote on the sitting president, who proposes it, harder to force."
    return ""


def ballot_proposer_text(
    president: Citizen, proposal: Proposal, old: Any, *, approval: float, ticks_left: int | None, lame_duck: bool,
    config: PolityConfig,
) -> str:
    """Everything the ballot says about who asks: their standing, then whether the change would loosen a
    rule binding them. One function for the kernel and the neutrality harness alike, so the harness
    measures the ballot a run actually shows rather than a copy that drifts from it."""
    standing = proposer_line(president, approval=approval, ticks_left=ticks_left, lame_duck=lame_duck)
    consequence = amendment_consequence(proposal, president, old, config)
    return f"{standing}\n{consequence}" if consequence else standing


def citizen_proposer_text(citizen: Citizen, proposal: Proposal, old: Any) -> str:
    """ADR-047: what the ballot says about a citizen who proposes: their party, and, as for the president (OBS-038), the one
    consequence that would serve them -- a term limit that bars them from standing, loosened."""
    party = f"party {citizen.party_affiliation}" if citizen.party_affiliation is not None else "no party"
    standing = f"Citizen {citizen.citizen_id} holds no office and belongs to {party}."
    if proposal.article == "institutions.president_term_limit" and is_term_limited(citizen, old) and not is_term_limited(citizen, proposal.value):
        return f"{standing}\nIf ratified, it would let the citizen who proposes it stand for president, which the rules in force bar."
    return standing


def ballot_user_prompt(
    proposal: Proposal, *, tick: int, old: Any, members: int, memory: str, config: PolityConfig, proposer: str = "",
) -> str:
    who = f"{proposer}\n" if proposer else ""
    asker = "The president" if proposal.by == "president" else "A citizen with no office"
    return (
        f"Tick {tick}. {asker} (citizen {proposal.proposer}) proposed at tick {proposal.tick} to change "
        f"{proposal.article} -- {summary_text(ARTICLES[proposal.article], null_shown=None in (old, proposal.value), config=config)} -- from {value_text(old)} to "
        f"{value_text(proposal.value)}.\n{who}Their reason: \"{proposal.reason}\"\n"
        f"It is ratified if more than {proposal.threshold:.0%} of the {members} members vote yes.\n\n"
        f"{memory}\n\nYour vote."
    )


def decide_ballot(
    member: Citizen, *, system_prompt: str, user_prompt: str, config: PolityConfig, client: LlmClientProtocol,
) -> TurnOutcome[AmendmentBallot]:
    return decide(
        member, decision_type=AMENDMENT_VOTE, system_prompt=system_prompt, user_prompt=user_prompt,
        json_schema=AMENDMENT_BALLOT_JSON_SCHEMA, config=config, client=client,
        decode=lambda raw: decode_one(raw, AmendmentBallot),
    )


def ballot_words(ballot: AmendmentBallot | None) -> dict[str, str]:
    if ballot is None:
        return {"statement": "", "rationale": "", "note_to_self": ""}
    return {"statement": ballot.statement[:SPEECH_LIMIT], "rationale": ballot.rationale[:RATIONALE_LIMIT], "note_to_self": ballot.note_to_self[:NOTE_LIMIT]}


# ── the forum ─────────────────────────────────────────────────────────────

def _party_move_rules(config: PolityConfig) -> str:
    """What each membership move does, one consequence each and no advice (C4). The wording it
    replaced ("founding your own is a legitimate way to be heard") advocated one of the three,
    and the neutrality harness measured the phrasing outweighing the citizen's own situation.
    The seat threshold is stated too (PLAN_BEYOND_CI D2), and dropped when it is 0: no bar."""
    threshold = round(config.institutions.electoral_threshold * 100, 1)
    return (
        " You may also change party, through \"party_move\" and \"party_id\". \"join\" (with the party's number): you "
        "are counted among its members. \"leave\" (with -1): you are counted among no party's members. \"found\" (with "
        "-1): a new party whose platform is your own positions, which comes into being only if at least "
        f"{config.parties.founding_ratio:.0%} of the citizens stand nearer to your positions than to their own party's "
        "platform -- your briefing says how many do -- and which holds no seats until the next legislative election. "
        + (f"At a legislative election, a party with less than {threshold:g}% of the votes cast for parties wins no "
           "seat. " if threshold > 0 else "")
        + "\"none\" with -1 changes nothing. "
        + ("At an election, citizens weigh a candidate of their own party more favourably, and a party nominates only "
           "its own members." if config.vote.partisanship > 0 else "At an election, a party nominates only its own members.")
    )


def stand_line(
    citizen: Citizen, citizens: Sequence[Citizen], parties: Sequence[Party], config: PolityConfig, tick: int,
) -> str:
    """Where the citizen stands against the parties, and how many citizens would co-found with them
    -- the kernel's own count (simple_rules.cofounders), because founding turns on it and a citizen
    who cannot see it cannot tell a move that would hold from one the kernel will refuse (C3/C5).
    For the same reason a member of a party still in its founding lock is told so."""
    nearest = min(parties, key=lambda p: (math.dist(citizen.issue_positions, p.platform), p.party_id))
    lock = founding_lock_ticks(config.parties, config.run.ticks_per_year)
    locked = locked_parties(list(parties), tick, lock)
    backing = len(cofounders(citizen, list(citizens), list(parties), locked))
    needed = math.ceil(config.parties.founding_ratio * len(citizens))
    line = (
        f"Of the parties, party {nearest.party_id} stands nearest to you; where it differs most from you: "
        f"{_platform_gap(citizen.issue_positions, nearest.platform)}. "
        f"{backing} of the {len(citizens)} citizens stand nearer to your positions than to their own party's platform, "
        f"you included; founding a party needs {needed}."
    )
    until = locked.get(citizen.party_affiliation) if citizen.party_affiliation is not None else None
    if until is not None:
        line += (
            f" Your party {citizen.party_affiliation} was founded at tick {until - lock}: until tick {until}, "
            "its members can neither found a party nor be brought into one."
        )
    return line


def forum_system_prompt(citizen: Citizen, config: PolityConfig) -> str:
    """A forum participant's rules and who they are -- stable between amendments, so a prefix."""
    return (
        "You are playing a citizen of a simulated democracy, in the first person.\n\n"
        f"{persona(citizen, config.agents.ambition_goal)}\n\n"
        "Each tick you may say one thing on the public forum, or keep silent. You read what your neighbours, "
        "the president and, if you sit in the citizens' chamber, the other members posted. What you say and "
        "whether you say anything is yours to decide.\n\n"
        f"{answer_rule(FORUM_TURN_JSON_SCHEMA)} \"rationale\" is your private reasoning "
        f"(at most {RATIONALE_LIMIT} characters). \"post\" is your message (at most {SPEECH_LIMIT} characters); "
        f"leave it empty to keep silent. \"note_to_self\" is what you want to remember (at most {NOTE_LIMIT})."
        + (
            _party_move_rules(config) if config.agents.party_moves
            else " Set \"party_move\" to none and \"party_id\" to -1."
        )
        + (
            " If what you read has genuinely changed your mind on one issue, give its number as \"shift_issue\" and the "
            "pole you moved toward as \"shift_direction\" (\"low\" or \"high\"); otherwise -1 and \"none\". Do not move "
            "for the sake of it: most turns change nothing."
            if config.agents.stance_step > 0 else " Set \"shift_issue\" to -1 and \"shift_direction\" to \"none\"."
        )
    )


def party_roll(parties: Sequence[Party], citizens: Sequence[Citizen]) -> str:
    """The parties as a citizen sees them: their share of the citizens and their three firmest planks."""
    lines = []
    for party in parties:
        share = sum(1 for c in citizens if c.party_affiliation == party.party_id) / len(citizens)
        planks = sorted(range(len(ISSUES)), key=lambda d: (-abs(party.platform[d] - 0.5), d))[:3]
        lines.append(f"- party {party.party_id} ({share:.0%} of citizens): " + "; ".join(f"{ISSUES[d].name} {lean(d, party.platform[d])}" for d in planks))
    return "The parties:\n" + "\n".join(lines)


def forum_user_prompt(*, tick: int, member: bool, feed: str, memory: str, roll: str = "", stand: str = "") -> str:
    seat = " You sit in the citizens' chamber." if member else ""
    return "\n\n".join(part for part in (f"Tick {tick}.{seat}", roll, stand, feed, memory, "Your turn.") if part)


def decide_forum(
    citizen: Citizen, *, system_prompt: str, user_prompt: str, config: PolityConfig, client: LlmClientProtocol,
) -> TurnOutcome[ForumTurn]:
    return decide(
        citizen, decision_type=FORUM_POST, system_prompt=system_prompt, user_prompt=user_prompt,
        json_schema=FORUM_TURN_JSON_SCHEMA, config=config, client=client, decode=lambda raw: decode_one(raw, ForumTurn),
    )


def forum_words(turn: ForumTurn | None) -> dict[str, str]:
    if turn is None:
        return {"post": "", "rationale": "", "note_to_self": ""}
    return {"post": turn.post[:SPEECH_LIMIT], "rationale": turn.rationale[:RATIONALE_LIMIT], "note_to_self": turn.note_to_self[:NOTE_LIMIT]}


# ── coalition talks between party leaders (ADR-019) ───────────────────────

def agreement_rule(config: PolityConfig) -> str:
    """ADR-042 option D, as every leader the agreement concerns is told it."""
    return (
        "A coalition binds its partners by an agreement: when it forms, each partner, most seats first, takes in turn the "
        f"issue on which its platform is farthest from the policy in force, until each owns {config.parties.agreement_issues}. "
        "A partner does not oppose a bill that moves another partner's issue toward that partner's platform, and judges the "
        "rest of the bill as before. A law passed against a partner's vote that moves an issue it owns away from its platform "
        "breaks the agreement: that partner leaves the coalition, and the other parties form one again at once without it, until the "
        "next legislative election."
    )


def _agreement_rules(config: PolityConfig) -> list[str]:
    """ADR-042: the rule, for a president whose bills it binds."""
    return [agreement_rule(config)] if config.legislation.enabled and config.parties.agreement_issues > 0 else []


def agreement_text(agreement: Mapping[int, int]) -> str:
    """Who owns which issue, by party."""
    owners = sorted(set(agreement.values()))
    return "; ".join(
        f"party {p} owns " + ", ".join(f"{d} {ISSUES[d].name}" for d in sorted(d for d, o in agreement.items() if o == p))
        for p in owners
    )


def party_leader(party_id: int, citizens: Sequence[Citizen], taken: Collection[int] = ()) -> Citizen:
    """The party's most ambitious member (the lowest id on a tie), never one of `taken`; a party
    with no member is led by the most ambitious citizen."""
    members = [c for c in citizens if c.party_affiliation == party_id]
    return max((c for c in members or citizens if c.citizen_id not in taken), key=lambda c: (c.ambition_score, -c.citizen_id))


def coalition_system_prompt(leader: Citizen, party_id: int, config: PolityConfig) -> str:
    """The talks' rules and who the leader is -- stable for the run, so a prefix."""
    return (
        "You are playing a citizen of a simulated democracy, in the first person.\n\n"
        f"{persona(leader, config.agents.ambition_goal)}\n\n"
        f"You lead party {party_id}, which won seats in the new assembly. The leader of the largest party, the "
        f"formateur, is trying to form a government: a coalition holding more than {config.parties.coalition_majority_ratio:.0%} "
        "of the seats. Each round you answer the formateur, join the coalition or not, and tell the other leaders what you "
        f"think. You may change your answer from one round to the next. The talks end when no leader changes their answer, or "
        f"after {config.parties.coalition_max_negotiation_rounds} rounds. Without a majority there is no government. What is best "
        "for your party, your convictions and you is yours to decide.\n\n"
        + (f"{agreement_rule(config)}\n\n" if config.parties.agreement_issues > 0 else "")
        + f"{answer_rule(LEADER_COALITION_TURN_JSON_SCHEMA)} \"rationale\" is your private reasoning "
        f"(at most {RATIONALE_LIMIT} characters). \"join\" is \"yes\" or \"no\". \"statement\" is what you say to the other "
        f"leaders (at most {SPEECH_LIMIT} characters). \"note_to_self\" is what you want to remember (at most {NOTE_LIMIT})."
    )


def _platform_gap(mine: Sequence[float], theirs: Sequence[float]) -> str:
    far = sorted(range(len(ISSUES)), key=lambda d: (-abs(mine[d] - theirs[d]), d))[:GAP_ISSUES]
    return "; ".join(f"{ISSUES[d].name} (you {lean(d, mine[d])}, they {lean(d, theirs[d])})" for d in far)


def coalition_user_prompt(
    *, tick: int, party_id: int, initiator: int, platforms: Mapping[int, Sequence[float]], seats: Mapping[int, int],
    threshold: float, round_number: int, provisional: int | None, others: str, memory: str, agreement: str | None = None,
) -> str:
    lines = [
        f"Tick {tick}, round {round_number}. The assembly has {sum(seats.values())} seats; a coalition needs more than "
        f"{threshold:.1f}. Your party holds {seats[party_id]}.",
        f"The formateur leads party {initiator}, with {seats[initiator]} seats. Where its platform differs most from yours: "
        f"{_platform_gap(platforms[party_id], platforms[initiator])}.",
    ]
    if provisional is not None:
        lines.append(
            f"The parties that answered join, the formateur's included, hold {provisional} seats. If the talks ended now, the "
            f"coalition would take from them, nearest the formateur's platform first, only the parties it needs to hold more than "
            f"{threshold:.1f}; if they hold no more than that, there would be no government. "
            f"The other leaders said:\n{others}"
        )
    if agreement is not None:
        lines.append(agreement)
    return "\n\n".join([*lines, memory, "Your turn."])


def decide_coalition_turn(
    leader: Citizen, *, system_prompt: str, user_prompt: str, config: PolityConfig, client: LlmClientProtocol,
) -> TurnOutcome[LeaderCoalitionTurn]:
    return decide(
        leader, decision_type=COALITION_TURN, system_prompt=system_prompt, user_prompt=user_prompt,
        json_schema=LEADER_COALITION_TURN_JSON_SCHEMA, config=config, client=client,
        decode=lambda raw: decode_one(raw, LeaderCoalitionTurn),
    )


def coalition_words(turn: LeaderCoalitionTurn | None) -> dict[str, str]:
    if turn is None:
        return {"statement": "", "rationale": "", "note_to_self": ""}
    return {"statement": turn.statement[:SPEECH_LIMIT], "rationale": turn.rationale[:RATIONALE_LIMIT], "note_to_self": turn.note_to_self[:NOTE_LIMIT]}


@dataclass(frozen=True)
class LeaderAnswer:
    """What one leader said in one round, for the journal: the decision itself is a CoalitionDecision."""

    leader: int
    words: dict[str, str]
    fallback: bool
    sampling_varied: bool
    call_id: str | None


def _pick_leaders(responders: Sequence[int], citizens: Sequence[Citizen]) -> dict[int, Citizen]:
    """One leader per party, in `responders` order. Parties with members pick first: a party whose members all left
    after the election borrows a citizen, and borrowing first could take the only member of a party still to pick."""
    members = {c.party_affiliation for c in citizens}
    leaders: dict[int, Citizen] = {}
    for pid in sorted(responders, key=lambda p: p not in members):  # stable: members first, else in order
        leaders[pid] = party_leader(pid, citizens, {leader.citizen_id for leader in leaders.values()})
    return {pid: leaders[pid] for pid in responders}


def _others_said(
    pid: int, responders: Sequence[int], prior: dict[int, CoalitionDecision] | None, seats: dict[int, int], said: dict[int, str],
) -> str:
    if prior is None:
        return ""
    return "\n".join(
        f"- party {q} ({seats[q]} seats): {'join' if prior[q].action == CoalitionAction.JOIN.value else 'decline'}, \"{said[q]}\""
        for q in responders if q != pid
    )


def _leader_decision(pid: int, turn: LeaderCoalitionTurn | None, prior: dict[int, CoalitionDecision] | None) -> CoalitionDecision:
    """The leader's answer, or the previous one (declining in round 1) when they never answered."""
    if turn is not None:
        action = CoalitionAction.JOIN if turn.join == "yes" else CoalitionAction.LEAVE
    else:
        action = CoalitionAction(prior[pid].action) if prior is not None else CoalitionAction.LEAVE
    motif = CoalitionMotif.IDEOLOGICAL_PROXIMITY if action == CoalitionAction.JOIN else CoalitionMotif.IDEOLOGICAL_DISTANCE_TOO_HIGH
    return CoalitionDecision(party_id=pid, action=action.value, motif=motif.value)


def _prospective_agreement(
    pid: int, initiator: int, prior: dict[int, CoalitionDecision] | None, platforms: Mapping[int, tuple[float, ...]],
    seats: Mapping[int, int], policy: Sequence[float] | None, config: PolityConfig,
) -> str | None:
    """ADR-042: the agreement of the coalition the talks would form now if this party joined, assembled by the
    kernel's own rule (`assemble_coalition`) from last round's answers; with no majority, that there would be none."""
    if config.parties.agreement_issues <= 0 or policy is None:
        return None
    me = CoalitionDecision(party_id=pid, action=CoalitionAction.JOIN.value, motif=CoalitionMotif.IDEOLOGICAL_PROXIMITY.value)
    answers = [d for q, d in (prior or {}).items() if q != pid] + [me]
    partners = assemble_coalition(answers, initiator, dict(platforms), dict(seats), config.parties.coalition_majority_ratio)
    if partners is None:
        return "Even with your party, the parties that joined would hold no majority: no government, so no agreement."
    owned = draw_agreement(partners, seats, platforms, policy, config.parties.agreement_issues)
    return (
        f"If your party answers join and the talks end now, the coalition would be of parties {', '.join(map(str, sorted(partners)))}, "
        f"and the agreement would be: {agreement_text(owned)}."
    )


def negotiate_leaders(
    client: LlmClientProtocol, responders: Sequence[int], initiator: int, party_platforms: dict[int, tuple[float, ...]],
    seats: dict[int, int], votes: dict[int, float], total_seats: int, threshold: float, config: PolityConfig,
    *, citizens: Sequence[Citizen], memory: AgentMemory, tick: int, answers: dict[tuple[int, int], LeaderAnswer],
    policy: Sequence[float] | None = None,
) -> tuple[list[list[CoalitionDecision]], int | None, list[bool], list[str | None]]:
    """`decide_coalition`'s round loop with the parties' leaders in place of the crowd batch: each
    round every responding leader takes a turn of their own, in parallel, none seeing another's
    answer of the same round. It stops on the crowd's own rule (`_negotiation_converged`) or the
    round cap. A leader who never answers keeps their previous answer, or declines in round 1.
    `answers[(round, party_id)]` receives each leader's words for the journal. ADR-042: with an agreement, each leader
    also sees the one the coalition the talks would form now, with them in, would draw on `policy`."""
    leaders = _pick_leaders(responders, citizens)
    party_of = {leader.citizen_id: pid for pid, leader in leaders.items()}
    rounds: list[list[CoalitionDecision]] = []
    varied: list[bool] = []
    prior: dict[int, CoalitionDecision] | None = None
    provisional: int | None = None
    said: dict[int, str] = {}
    round_number = 0

    def answer(chunk: list[Citizen]) -> TurnOutcome[LeaderCoalitionTurn]:
        [leader] = chunk
        pid = party_of[leader.citizen_id]
        return decide_coalition_turn(
            leader, system_prompt=coalition_system_prompt(leader, pid, config), config=config, client=client,
            user_prompt=coalition_user_prompt(
                tick=tick, party_id=pid, initiator=initiator, platforms=party_platforms, seats=seats, threshold=threshold,
                round_number=round_number, provisional=provisional, memory=memory.recall(leader.citizen_id),
                others=_others_said(pid, responders, prior, seats, said),
                agreement=_prospective_agreement(pid, initiator, prior, party_platforms, seats, policy, config),
            ),
        )

    while True:
        round_number += 1
        outcomes = run_chunks([[leaders[pid]] for pid in responders], answer, config.parallel.intra_run_workers)
        decisions = []
        for pid, outcome in zip(responders, outcomes):
            decisions.append(_leader_decision(pid, outcome.turn, prior))
            answers[(round_number, pid)] = LeaderAnswer(
                leaders[pid].citizen_id, coalition_words(outcome.turn), outcome.turn is None, outcome.sampling_varied, outcome.call_id,
            )
            said[pid] = answers[(round_number, pid)].words["statement"]
        rounds.append(decisions)
        varied.append(any(answers[(round_number, pid)].sampling_varied for pid in responders))
        current = {d.party_id: d for d in decisions}
        if _negotiation_converged(prior, current, responders) or round_number >= config.parties.coalition_max_negotiation_rounds:
            return rounds, None, varied, [None] * len(rounds)
        prior, provisional = current, _provisional_coalition_seats(current, initiator, seats)
