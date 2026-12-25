"""ADR-046, what a story does to its readers (docs/plan/polity/press-news-attention.md): the scripted editors.

`Newsroom` is a view over the journal, like the stakeholders' book: it notes the tick's news as it is written (a scandal, a
petition, a partner leaving the government, a bill) and rebuilds itself from the journal on resume. Once a tick, with a
president seated, `edition` picks the story one of three scripts would run (`vote.press_editor`):

- `law_reporter`: the term's latest bill, else the pledge;
- `watchdog`: a scandal, a petition, a rupture or a blocked bill since the last edition, else the pledge, else the latest bill;
- `placebo`: the law reporter's story moved to issues drawn at random, the size and direction of the change kept.

The model journalist (news_journalist.py) picks instead from everything noted here over the last year.

What the story then does to a reader lives where each effect acts: the vote and approval (`simple_rules._story_term`), the
weights and the views (`run_polity_simulation._phase_press`)."""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from api.domain.polity.citizen import Citizen
from api.domain.polity.journal import JournalEvent
from api.domain.polity.legislation import PRESIDENT
from api.domain.polity.press_story import BILL, PLEDGE, SCANDAL, NewsStory

PETITION = "petition"
RUPTURE = "rupture"
CONFIDENCE = "confidence_vote"
DIRECT_DEMOCRACY = 19
"""The issue a petition raises (agents.ISSUES)."""


@dataclass(frozen=True)
class _BillNews:
    bill_id: int
    tick: int
    issues: tuple[int, ...]
    old: tuple[float, ...]
    new: tuple[float, ...]
    president: int | None
    parties: tuple[int, ...]


class Newsroom:
    def __init__(self) -> None:
        self.coalition: tuple[int, ...] = ()
        self.bills: dict[int, _BillNews] = {}
        """The bills of the sitting president's term, oldest first."""
        self.outcomes: dict[int, tuple[int, str]] = {}
        """What last happened to each of them, and when."""
        self.happened: list[tuple[NewsStory, int, str]] = []
        """The term's other news: the story, its tick and its facts in one line."""
        self.term_start = 0
        self.fresh: dict[str, tuple[int, ...]] = {}
        """What happened since the last edition: the kind, and the issues it names."""
        self.told: set[int] = set()
        """The bills whose readers have already moved: a story run again moves nobody twice."""

    @property
    def bill(self) -> _BillNews | None:
        return next(reversed(self.bills.values()), None)

    def observe(self, event: JournalEvent) -> None:
        payload = event.payload
        if event.event_type == "coalition_formed":
            self.coalition = tuple(payload["coalition"])
        elif event.event_type == "coalition_failed":
            self.coalition = ()
        elif event.event_type == "elected":  # a new term: nothing said about the last president is about this one
            self.bills, self.outcomes, self.happened, self.fresh, self.term_start = {}, {}, [], {}, event.tick
        elif event.event_type == "bill_proposed":
            by_president = payload["agenda_setter"] == PRESIDENT
            self.bills[payload["bill_id"]] = _BillNews(
                bill_id=payload["bill_id"], tick=event.tick, issues=tuple(payload["dimensions"]),
                old=tuple(payload["status_quo"]), new=tuple(payload["proposal"]), president=payload["proposer"] if by_president else None,
                parties=() if by_president else tuple(sorted({payload["proposer"], *self.coalition})),
            )
        elif event.event_type == "bill_blocked":
            self.fresh[BILL] = ()
            self.outcomes[payload["bill_id"]] = (event.tick, "the assembly passes it and the president blocks it")
        elif event.event_type == "scandal_occurred" and payload["target"] is not None:
            self.fresh[SCANDAL] = ()
            self._note(event, SCANDAL, "A scandal touches the president", president=payload["target"])
        elif event.event_type == "petition_launched":
            self.fresh[PETITION] = (DIRECT_DEMOCRACY,)
            self._note(event, PETITION, "Citizens launch a petition against the president", issues=(DIRECT_DEMOCRACY,))
        elif event.event_type == "petition_expired":
            self._note(event, PETITION, (
                f"The petition against the president ends, signed by {payload['signed_ratio']:.0%} of citizens; {payload['signature_threshold']:.0%} were needed"
            ), issues=(DIRECT_DEMOCRACY,))
        elif event.event_type == "confidence_vote_result":
            self._note(event, CONFIDENCE, f"The president {'survives' if payload['retained'] else 'loses'} a confidence vote, with {payload['keep_ratio']:.0%} for keeping them")
        elif event.event_type == "bill_voted" and not payload["passed"]:
            self.outcomes[payload["bill_id"]] = (event.tick, f"the assembly rejects it, {payload['no_seats']} seats to {payload['yes_seats']}")
        elif event.event_type == "bill_reviewed" and payload["veto"]:
            self.outcomes[payload["bill_id"]] = (event.tick, f"the citizens' chamber sends it back, {payload['no']} votes to {payload['yes']}")
        elif event.event_type == "bill_enacted":
            self.outcomes[payload["bill_id"]] = (event.tick, "it becomes law")
        elif event.event_type == "coalition_ruptured":
            self.fresh[RUPTURE] = tuple(payload["issues"])
            leavers = payload["leavers"]
            self._note(event, RUPTURE, f"Party {' and party '.join(map(str, leavers))} {'leaves' if len(leavers) == 1 else 'leave'} the government over a law", issues=tuple(payload["issues"]))
            bill = self.bills.get(payload["bill_id"])
            if bill is not None:  # the partner that left over the bill does not answer for it
                self.bills[bill.bill_id] = replace(bill, parties=tuple(p for p in bill.parties if p not in leavers))
        elif event.event_type == "press_news":
            self.fresh = {}
            if payload.get("bill_id") is not None:
                self.told.add(payload["bill_id"])

    def _note(self, event: JournalEvent, kind: str, line: str, *, issues: tuple[int, ...] = (), president: int | None = None) -> None:
        self.happened.append((NewsStory(kind=kind, tick=event.tick, issues=issues, president=president), event.tick, line))

    def replay(self, journal_path: Path) -> None:
        if journal_path.exists():
            with journal_path.open(encoding="utf-8") as handle:
                for line in handle:
                    self.observe(JournalEvent(**json.loads(line)))

    def edition(self, editor: str, holder: Citizen, policy: tuple[float, ...] | None, tick: int, seed: int) -> NewsStory | None:
        """The story `editor` runs about this term at `tick`, or None when there is nothing to say yet."""
        if editor == "watchdog":
            for kind in (SCANDAL, PETITION, RUPTURE):
                if kind in self.fresh:
                    return NewsStory(kind=kind, tick=tick, issues=tuple(i for i in self.fresh[kind] if i < len(holder.issue_positions)), president=holder.citizen_id if kind == SCANDAL else None)
            bill = self.bill_story(self.bill, policy)
            return bill if BILL in self.fresh and bill is not None else pledge_story(holder, tick) or bill
        story = self.bill_story(self.bill, policy) or pledge_story(holder, tick)
        return _moved_at_random(story, seed) if editor == "placebo" and story is not None else story

    def bill_story(self, bill: _BillNews | None, policy: tuple[float, ...] | None) -> NewsStory | None:
        if bill is None or policy is None:
            return None
        return NewsStory(
            kind=BILL, tick=bill.tick, issues=bill.issues, then=_with(policy, bill.issues, bill.old),
            now=_with(policy, bill.issues, bill.new), president=bill.president, parties=bill.parties, bill_id=bill.bill_id,
        )


def _with(vector: tuple[float, ...], issues: Sequence[int], values: Sequence[float]) -> tuple[float, ...]:
    changed = list(vector)
    for issue, value in zip(issues, values):
        changed[issue] = value
    return tuple(changed)


def pledge_story(holder: Citizen, tick: int) -> NewsStory | None:
    """The issue on which the president moved furthest from the pledge; None while they have not moved."""
    pledged, stands = holder.pledged_platform, holder.revealed_position
    if pledged is None or stands is None or pledged == stands:
        return None
    issue = max(range(len(pledged)), key=lambda i: abs(pledged[i] - stands[i]))
    return NewsStory(
        kind=PLEDGE, tick=tick, issues=(issue,), then=_with(stands, (issue,), (pledged[issue],)), now=stands, president=holder.citizen_id,
    )


def _moved_at_random(story: NewsStory, seed: int) -> NewsStory:
    """The same change on other issues, drawn from (seed, the story's tick): a bill run for a year keeps the issues it drew."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, 46, 1, story.tick]))
    others = [i for i in range(len(story.then)) if i not in story.issues]
    issues = tuple(int(i) for i in rng.choice(others, size=min(len(story.issues), len(others)), replace=False))
    deltas = [story.now[i] - story.then[i] for i in story.issues]
    new = [min(1.0, max(0.0, story.then[j] + delta)) for j, delta in zip(issues, deltas)]
    return replace(story, issues=issues, now=_with(story.then, issues, new))
