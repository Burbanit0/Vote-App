"""What was said and done in a run, for the run explorer's record: every speech, pledge, bill, coalition talk,
amendment, petition, post and private message, each whole (the timeline keeps only an event's scalars), with the
links between them that the journal itself holds.

One entry can gather several events: a bill's proposal, readings, review and fate are one entry, an amendment's
proposal, ballots and result another. Two entries are linked only by something recorded (the same turn, the same bill,
an issue the bill moves, the petition a vote answered, the bill a story is about), so a link says that they belong together, never that one
caused the other.

A text a run did not journal stays None. A rule run has laws, petitions and coalitions but no words.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

Kind = Literal[
    "pledge", "campaign", "speech", "law", "coalition", "amendment", "petition", "confidence_vote", "recall",
    "extra_legal", "post", "turn", "message", "election", "assembly", "scandal", "shock", "story",
]
Outcome = Literal[
    "enacted", "rejected", "blocked", "suspended", "pending", "formed", "failed", "ruptured", "ratified", "expired",
    "lapsed", "confidence_vote", "kept", "lost", "stayed", "removed",
    "elected", "no_winner", "invalidated",
]
Reason = Literal[
    "same_turn", "pledged_issue", "same_issue", "coalition_vote", "broke_coalition", "petition_vote", "removed",
    "vacancy", "conversation", "elected", "seated", "told",
]
Topic = Literal["bill", "pledge", "scandal", "petition", "rupture", "confidence_vote"]
"""What a newspaper story is about (press_story.py, newsroom.py)."""
StoryNote = Literal["one_story", "no_answer", "no_news"]
"""Why the model journalist's story has no headline of its own."""
Value = int | float | str | bool | None
Event = Mapping[str, Any]


@dataclass(frozen=True)
class IssueMove:
    issue: int
    delta: float
    before: float | None = None
    """Policy before the bill, on the issue's 0-1 scale; None for a stated position, journaled as a step only."""
    after: float | None = None
    pledge: float | None = None
    """Where the sitting president's pledge stands on the issue."""


@dataclass(frozen=True)
class Seats:
    party_id: int
    seats: int


@dataclass(frozen=True)
class BillReading:
    reading: int
    yes_seats: int
    no_seats: int
    yes_parties: tuple[int, ...]
    conceded: tuple[int, ...]
    """Partners that voted yes only because the coalition's agreement binds them (ADR-042)."""
    passed: bool
    seats: tuple[Seats, ...]
    """The assembly that voted: a suspended bill can come back before a newly elected one."""


@dataclass(frozen=True)
class Tally:
    yes: int
    no: int


@dataclass(frozen=True)
class Voice:
    """One person's answer inside an entry: a chamber member's ballot, or a party leader's in coalition talks."""

    citizen_id: int | None
    party_id: int | None
    answer: str
    """yes, no or none for a ballot; join, decline or none for a party. none: the model gave no usable answer."""
    round: int | None
    words: str | None
    rationale: str | None
    note_to_self: str | None


@dataclass(frozen=True)
class PollShare:
    citizen_id: int
    share: float


@dataclass(frozen=True)
class Story:
    """What the newspaper ran in one quarter (ADR-046); its headline, when a model wrote one, is the entry's words."""

    topic: Topic
    issues: tuple[int, ...]
    story_tick: int
    """When what it tells happened."""
    note: StoryNote | None = None
    moved: int | None = None
    """Readers whose views it moved toward its bill; journaled the first time a bill runs, None otherwise."""
    readers: int | None = None


@dataclass
class Entry:
    id: int
    tick: int
    kind: Kind
    citizen_id: int | None = None
    party_id: int | None = None
    to: int | None = None
    words: str | None = None
    rationale: str | None = None
    note_to_self: str | None = None
    other_initiative: str | None = None
    failed: bool = False
    """The model never gave a usable answer, so this turn is silent."""
    outcome: Outcome | None = None
    resolved_tick: int | None = None
    positions: tuple[float, ...] = ()
    moves: tuple[IssueMove, ...] = ()
    readings: list[BillReading] = field(default_factory=list)
    overridden: bool = False
    """A law the president would have blocked, carried past them by the assembly (ADR-048)."""
    review: Tally | None = None
    seats: tuple[Seats, ...] = ()
    coalition: tuple[int, ...] = ()
    article: str | None = None
    old: Value = None
    new: Value = None
    threshold: float | None = None
    tally: Tally | None = None
    referendum: Tally | None = None
    voices: list[Voice] = field(default_factory=list)
    signatures: int | None = None
    signed_ratio: float | None = None
    goal: str | None = None
    acts: tuple[str, ...] = ()
    poll: tuple[PollShare, ...] = ()
    """The vote intentions the nominees campaigned on, highest first."""
    magnitude: float | None = None
    story: Story | None = None


@dataclass(frozen=True)
class Link:
    source: int
    target: int
    reason: Reason


@dataclass(frozen=True)
class PressPoint:
    tick: int
    gap: float
    readers: int


@dataclass(frozen=True)
class RunRecord:
    entries: tuple[Entry, ...]
    links: tuple[Link, ...]
    press: tuple[PressPoint, ...]


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _words(payload: Mapping[str, Any], said: str) -> dict[str, Any]:
    return {
        "words": _text(payload.get(said)), "rationale": _text(payload.get("rationale")),
        "note_to_self": _text(payload.get("note_to_self")), "failed": bool(payload.get("llm_fallback")),
    }


def _seats(seats: Mapping[str, Any]) -> tuple[Seats, ...]:
    return tuple(Seats(int(party), int(count)) for party, count in sorted(seats.items(), key=lambda kv: int(kv[0])))


class _Builder:
    """Reads the journal once, in order, keeping what the next event may refer back to."""

    def __init__(self) -> None:
        self.entries: list[Entry] = []
        self.links: list[Link] = []
        self.press: list[PressPoint] = []
        self._pledge: Entry | None = None
        self._speech: Entry | None = None
        self._turns: dict[int, Entry] = {}
        self._bills: dict[int, Entry] = {}
        self._last_law_on: dict[int, Entry] = {}
        self._coalition: Entry | None = None
        self._seats: tuple[Seats, ...] = ()
        self._voices: list[Voice] = []
        self._amendment: Entry | None = None
        self._petition: Entry | None = None
        self._vote: Entry | None = None
        self._recall: Entry | None = None
        self._election: Entry | None = None
        self._assembly: Entry | None = None
        self._news: Entry | None = None
        self._poll: tuple[int, tuple[PollShare, ...]] | None = None
        self._messages: dict[frozenset[int], Entry] = {}
        self._same_turn: list[tuple[Entry, int]] = []

    def _add(self, event: Event, kind: Kind, **fields: Any) -> Entry:
        fields.setdefault("citizen_id", event.get("citizen_id"))
        entry = Entry(id=len(self.entries), tick=int(event["tick"]), kind=kind, **fields)
        self.entries.append(entry)
        return entry

    def _link(self, source: Entry | None, target: Entry, reason: Reason) -> None:
        if source is not None and source is not target:
            self.links.append(Link(source.id, target.id, reason))

    # ── elections ─────────────────────────────────────────────────────────

    def vote_intention_poll(self, event: Event, payload: Mapping[str, Any]) -> None:
        shares = [PollShare(int(s["citizen_id"]), float(s["share"])) for s in payload["shares"]]
        self._poll = int(event["tick"]), tuple(sorted(shares, key=lambda s: -s.share))

    def _held(self, event: Event, outcome: Outcome) -> Entry:
        polled = self._poll is not None and self._poll[0] == event["tick"]
        entry = self._add(event, "election", outcome=outcome, poll=self._poll[1] if self._poll is not None and polled else ())
        # A failed election leaves the office as vacant as the recall did, so the next one follows it too.
        self._link(self._recall, entry, "vacancy")
        return entry

    def elected(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._election, self._recall = self._held(event, "elected"), None

    def election_no_winner(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._held(event, "no_winner")

    def election_invalidated(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._held(event, "invalidated")

    # ── what nobody decided ───────────────────────────────────────────────

    def scandal_occurred(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._add(event, "scandal")

    def economic_shock_tick(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._add(event, "shock", magnitude=float(payload["x"]))

    # ── the president ─────────────────────────────────────────────────────

    def mandate_pledge_declared(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._lapse_petition(event)
        self._pledge = self._add(event, "pledge", positions=tuple(float(x) for x in payload["pledged_platform"]))
        self._link(self._election, self._pledge, "elected")
        self._election = None

    def agent_turn(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._add(
            event, "campaign" if payload.get("role") == "nominee" else "speech", **_words(payload, "speech"),
            other_initiative=_text(payload.get("other_initiative")),
            moves=tuple(IssueMove(int(m["dimension"]), float(m["delta"])) for m in payload.get("shifts") or ()),
        )
        if entry.kind == "speech":
            self._speech = entry
            self._claim(entry)

    def extra_legal_act(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._add(event, "extra_legal", outcome="stayed" if payload["success"] else "removed")
        self._link(self._speech, entry, "same_turn")

    # ── the newspaper ─────────────────────────────────────────────────────

    def press_story(self, event: Event, payload: Mapping[str, Any]) -> None:
        tick, readers = int(event["tick"]), int(payload["readers"])
        self.press.append(PressPoint(tick, float(payload["gap"]), readers))
        # An editor's story is journaled earlier in the tick than the count of who reads it.
        if self._news is not None and self._news.story is not None and self._news.tick == tick:
            self._news.story = replace(self._news.story, readers=readers)

    def press_chosen(self, event: Event, payload: Mapping[str, Any]) -> None:
        """The journalist ran this story in place of the tick's own, which the engine journals just before it."""
        self.press[-1] = replace(self.press[-1], gap=float(payload["figure"]))
        note: StoryNote | None = "no_answer" if payload.get("llm_fallback") else None
        self._add(event, "story", citizen_id=None, words=_text(payload.get("headline")),
                  story=Story("pledge", (), int(payload["story_tick"]), note, readers=self.press[-1].readers))

    def press_news(self, event: Event, payload: Mapping[str, Any]) -> None:
        """An editor's story (newsroom.py). The gap series stays as the engine journaled it. The event carries the
        president's id, but the story is the paper's: the entry has no author."""
        offered = payload.get("offered")  # the model journalist's only
        note: StoryNote | None = None
        if payload.get("llm_fallback"):
            note = "no_answer"
        elif offered is not None and len(offered) < 2:
            note = "one_story" if offered else "no_news"
        self._news = self._add(event, "story", citizen_id=None, words=_text(payload.get("headline")), story=Story(
            payload["kind"], tuple(int(i) for i in payload["issues"]), int(payload["story_tick"]), note, payload.get("moved"),
        ))
        if (bill_id := payload.get("bill_id")) is not None:
            self._link(self._bills.get(int(bill_id)), self._news, "told")

    def _claim(self, turn: Entry) -> None:
        """An act opened in a turn is journaled before the turn itself: tie the two once the turn is known."""
        for act, citizen_id in self._same_turn:
            if act.tick == turn.tick and citizen_id == turn.citizen_id:
                self._link(turn, act, "same_turn")
        self._same_turn = [(act, cid) for act, cid in self._same_turn if act.tick == turn.tick and cid != turn.citizen_id]

    # ── parties and laws ──────────────────────────────────────────────────

    def legislative_result(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._seats, self._coalition = _seats(payload["seats"]), None
        self._assembly = self._add(event, "assembly", seats=self._seats)

    def coalition_decision(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._voices.append(Voice(
            citizen_id=payload.get("leader"), party_id=int(payload["party_id"]),
            # A leader that never answered is counted as declining: say what happened, not how it was counted.
            answer="none" if payload.get("llm_fallback") else "join" if int(payload["action"]) == 1 else "decline", round=int(payload.get("round", 1)),
            words=_text(payload.get("statement")), rationale=_text(payload.get("rationale")),
            note_to_self=_text(payload.get("note_to_self")),
        ))

    def _coalition_talks(self, event: Event, payload: Mapping[str, Any], outcome: Outcome) -> Entry:
        entry = self._add(
            event, "coalition", outcome=outcome, seats=_seats(payload.get("seats") or {}),
            coalition=tuple(int(p) for p in payload.get("coalition") or ()), voices=self._voices,
        )
        self._voices = []
        self._link(self._assembly, entry, "seated")
        return entry

    def coalition_formed(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._coalition = self._coalition_talks(event, payload, "formed")

    def coalition_failed(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._coalition_talks(event, payload, "failed")
        self._coalition = None

    def coalition_ruptured(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._add(event, "coalition", outcome="ruptured", coalition=tuple(int(p) for p in payload["leavers"]))
        self._link(self._bills.get(int(payload["bill_id"])), entry, "broke_coalition")

    def _bill_moves(self, payload: Mapping[str, Any]) -> tuple[IssueMove, ...]:
        pledged = self._pledge.positions if self._pledge is not None else ()
        return tuple(
            IssueMove(int(d), float(to) - float(was), float(was), float(to), pledged[d] if d < len(pledged) else None)
            for d, was, to in zip(payload["dimensions"], payload["status_quo"], payload["proposal"])
        )

    def bill_proposed(self, event: Event, payload: Mapping[str, Any]) -> None:
        presidential = payload["agenda_setter"] == "president"
        entry = self._add(
            event, "law", outcome="pending",
            citizen_id=int(payload["proposer"]) if presidential else None,
            party_id=None if presidential else int(payload["proposer"]),
            moves=self._bill_moves(payload),
        )
        self._bills[int(payload["bill_id"])] = entry
        if payload.get("drafted_by") == "agent" and self._speech is not None and self._speech.tick == entry.tick:
            self._link(self._speech, entry, "same_turn")
        if presidential:
            self._link(self._pledge, entry, "pledged_issue")
        self._link(self._coalition, entry, "coalition_vote")
        earlier = {law.id: law for move in entry.moves if (law := self._last_law_on.get(move.issue)) is not None}
        for law in earlier.values():
            self._link(law, entry, "same_issue")

    def bill_voted(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._bills[int(payload["bill_id"])]
        entry.readings.append(BillReading(
            reading=int(payload["reading"]), yes_seats=int(payload["yes_seats"]), no_seats=int(payload["no_seats"]),
            yes_parties=tuple(int(p) for p in payload["yes_parties"]),
            conceded=tuple(int(p) for p in payload.get("conceded") or ()), passed=bool(payload["passed"]), seats=self._seats,
        ))
        if not payload["passed"]:
            self._settle(entry, event, "rejected")

    def bill_reviewed(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._bills[int(payload["bill_id"])]
        entry.review = Tally(int(payload["yes"]), int(payload["no"]))
        if payload["veto"]:
            entry.outcome = "suspended"

    def bill_blocked(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._settle(self._bills[int(payload["bill_id"])], event, "blocked")

    def bill_enacted(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._bills[int(payload["bill_id"])]
        self._settle(entry, event, "enacted")
        entry.overridden = bool(payload.get("overridden"))
        self._last_law_on.update({move.issue: entry for move in entry.moves})

    @staticmethod
    def _settle(entry: Entry, event: Event, outcome: Outcome) -> None:
        entry.outcome, entry.resolved_tick = outcome, int(event["tick"])

    # ── the constitution ──────────────────────────────────────────────────

    def amendment_proposed(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._amendment = self._add(
            event, "amendment", outcome="pending", article=str(payload["article"]), old=payload["old"], new=payload["value"],
            threshold=float(payload["threshold"]), words=_text(payload.get("reason")),
        )
        if self._amendment.citizen_id is not None:
            self._same_turn.append((self._amendment, self._amendment.citizen_id))

    def amendment_vote(self, event: Event, payload: Mapping[str, Any]) -> None:
        if self._amendment is not None:
            self._amendment.voices.append(Voice(
                citizen_id=event.get("citizen_id"), party_id=None, answer=str(payload["vote"]), round=None,
                words=_text(payload.get("statement")), rationale=_text(payload.get("rationale")),
                note_to_self=_text(payload.get("note_to_self")),
            ))

    def referendum_held(self, event: Event, payload: Mapping[str, Any]) -> None:
        if self._amendment is not None:
            self._amendment.referendum = Tally(int(payload["yes"]), int(payload["no"]))

    def amendment_resolved(self, event: Event, payload: Mapping[str, Any]) -> None:
        if self._amendment is not None:
            yes = int(payload["yes"])
            self._amendment.tally = Tally(yes, int(payload["members"]) - yes)
            self._settle(self._amendment, event, "ratified" if payload["ratified"] else "rejected")
        self._amendment = None

    def constitution_amended(self, event: Event, payload: Mapping[str, Any]) -> None:
        """A voted amendment is already an entry; one the run's config scripted has only this event."""
        if payload["source"] == "scripted":
            self._add(event, "amendment", outcome="ratified", resolved_tick=int(event["tick"]),
                      article=str(payload["article"]), old=payload["old"], new=payload["new"])

    # ── citizens ──────────────────────────────────────────────────────────

    def petition_launched(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._petition = self._add(event, "petition", outcome="pending", to=payload.get("target"),
                                   signatures=int(payload["signatures"]), signed_ratio=float(payload["signed_ratio"]))
        turn = self._turns.get(self._petition.citizen_id) if self._petition.citizen_id is not None else None
        if turn is not None and turn.tick == self._petition.tick:
            self._link(turn, self._petition, "same_turn")

    def _lapse_petition(self, event: Event) -> None:
        """A petition falls with the mandate it targets: at the president's recall, and at the next election."""
        if self._petition is not None:
            self._settle(self._petition, event, "lapsed")
        self._petition = None

    def _signed(self, payload: Mapping[str, Any]) -> None:
        if self._petition is not None:
            self._petition.signatures, self._petition.signed_ratio = int(payload["signatures"]), float(payload["signed_ratio"])

    def petition_signed(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._signed(payload)

    def petition_expired(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._signed(payload)
        if self._petition is not None:
            self._petition.threshold = float(payload["signature_threshold"])
            self._settle(self._petition, event, "expired")
        self._petition = None

    def confidence_vote_triggered(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._vote = self._add(event, "confidence_vote", outcome="pending")
        if payload.get("cause") is None and self._petition is not None:
            self._signed(payload)
            self._settle(self._petition, event, "confidence_vote")
            self._link(self._petition, self._vote, "petition_vote")
            self._petition = None

    def confidence_vote_result(self, event: Event, payload: Mapping[str, Any]) -> None:
        if self._vote is not None:
            self._vote.tally = Tally(int(payload["keep"]), int(payload["ballots"]) - int(payload["keep"]))
            self._settle(self._vote, event, "kept" if payload["retained"] else "lost")

    def recalled(self, event: Event, payload: Mapping[str, Any]) -> None:
        self._recall = self._add(event, "recall", outcome="removed")
        if payload.get("trigger") == "confidence_vote":
            self._link(self._vote, self._recall, "removed")
        self._lapse_petition(event)

    def forum_post(self, event: Event, payload: Mapping[str, Any]) -> None:
        logit = float(payload.get("shift_logit") or 0.0)
        self._add(event, "post", **_words(payload, "post"), acts=_acts(payload, ("party_move",)),
                  moves=(IssueMove(int(payload["shift_issue"]), logit),) if logit else ())

    def private_message(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._add(event, "message", to=int(payload["to"]), words=_text(payload.get("text")))
        if entry.citizen_id is None or entry.to is None:
            return
        pair = frozenset({entry.citizen_id, entry.to})
        self._link(self._messages.get(pair), entry, "conversation")
        self._messages[pair] = entry
        self._same_turn.append((entry, entry.citizen_id))

    def stakeholder_turn(self, event: Event, payload: Mapping[str, Any]) -> None:
        entry = self._add(event, "turn", **_words(payload, ""), goal=str(payload["goal"]),
                          acts=_acts(payload, ("pressure", "party_move", "stand", "initiative")))
        if entry.citizen_id is not None:
            self._turns[entry.citizen_id] = entry
        self._claim(entry)


def _acts(payload: Mapping[str, Any], levers: Sequence[str]) -> tuple[str, ...]:
    """The levers pulled in a turn, as the kernel journaled them ("party_move: join 2")."""
    return tuple(f"{lever}: {payload[lever]}" for lever in levers if payload.get(lever) not in (None, "", "none"))


_READ = frozenset({
    "vote_intention_poll", "elected", "election_no_winner", "election_invalidated", "scandal_occurred", "economic_shock_tick",
    "mandate_pledge_declared", "agent_turn", "extra_legal_act", "press_story", "press_chosen", "press_news", "legislative_result", "coalition_decision",
    "coalition_formed", "coalition_failed", "coalition_ruptured", "bill_proposed", "bill_voted", "bill_reviewed",
    "bill_blocked", "bill_enacted", "amendment_proposed", "amendment_vote", "referendum_held", "amendment_resolved",
    "constitution_amended", "petition_launched", "petition_signed", "petition_expired", "confidence_vote_triggered",
    "confidence_vote_result", "recalled", "forum_post", "private_message", "stakeholder_turn",
})


def build_record(events: Sequence[Event]) -> RunRecord:
    builder = _Builder()
    for event in events:
        event_type = str(event["event_type"])
        if event_type in _READ:
            read: Callable[[Event, Mapping[str, Any]], None] = getattr(builder, event_type)
            read(event, event.get("payload") or {})
    return RunRecord(tuple(builder.entries), tuple(builder.links), tuple(builder.press))
