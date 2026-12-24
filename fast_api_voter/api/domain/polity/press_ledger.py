"""ADR-046 step 5b: the press's story ledger. A story is data before any model writes about it.

A story is `{kind, tick, cited_event_ids, figure}`. The kernel checks it against the journal:
it must cite events, every cited event must exist, be of the type its kind reads from, and sit
at the story's tick, and its figure must be the value those events carry, not a number the
writer brought. A story that fails is `InvalidStory`, so a later journalist (5c) can choose and
frame a story but cannot invent one or change its figure.

Only the pledge-gap kind exists: its figure is the `gap` of the `press_story` event it cites (the engine
journals one per seated president per tick, and there is one president; the story names no office).
No engine path reads this module yet, so a run's journal is unchanged.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from api.domain.polity.journal import JournalEvent

KIND_PLEDGE_GAP = "pledge_gap"

# kind -> (event type, payload key) its figure is read from
_FIGURE_SOURCE: Mapping[str, tuple[str, str]] = {KIND_PLEDGE_GAP: ("press_story", "gap")}


class InvalidStory(ValueError):
    """A story that does not match the journal it cites."""


@dataclass(frozen=True)
class Story:
    kind: str
    tick: int
    cited_event_ids: tuple[int, ...]
    figure: float


def _cited_event(story: Story, events: Mapping[int, JournalEvent], event_type: str) -> JournalEvent:
    """The one event the story cites, if it is in the journal under its own id, of the kind's type and at the story's tick."""
    if not story.cited_event_ids:
        raise InvalidStory(f"{story.kind} story at tick {story.tick} cites no event")
    if len(story.cited_event_ids) != 1:  # one figure, one source event; a kind reading several would say so here
        raise InvalidStory(f"{story.kind} story must cite exactly one event, not {len(story.cited_event_ids)}")
    cited = events.get(story.cited_event_ids[0])
    if cited is None or cited.event_id != story.cited_event_ids[0]:
        raise InvalidStory(f"{story.kind} story cites event {story.cited_event_ids[0]}, which is not in the journal")
    if cited.event_type != event_type:
        raise InvalidStory(f"{story.kind} story cites a {cited.event_type} event, not a {event_type}")
    if cited.tick != story.tick:
        raise InvalidStory(f"{story.kind} story is at tick {story.tick} but event {cited.event_id} is at tick {cited.tick}")
    return cited


def _is_number(value: object) -> bool:
    """A finite int or float; a bool is a flag, not a figure."""
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def check_story(story: Story, events: Mapping[int, JournalEvent]) -> None:
    """Raise InvalidStory unless the story is what its cited events say. `events` maps event_id to event."""
    source = _FIGURE_SOURCE.get(story.kind)
    if source is None:
        raise InvalidStory(f"unknown story kind {story.kind!r}")
    event_type, key = source
    cited = _cited_event(story, events, event_type)
    carried = cited.payload.get(key)
    if not _is_number(carried):
        raise InvalidStory(f"event {cited.event_id} carries no numeric {key} ({carried!r})")
    if not _is_number(story.figure) or story.figure != carried:
        raise InvalidStory(f"{story.kind} story figure {story.figure!r} is not the {key} of event {cited.event_id} ({carried!r})")


def pledge_gap_stories(events: Iterable[JournalEvent]) -> list[Story]:
    """One pledge-gap story per `press_story` event, in journal order; each one passes `check_story`."""
    return [
        Story(KIND_PLEDGE_GAP, e.tick, (e.event_id,), e.payload["gap"])
        for e in events
        if e.event_type == "press_story"
    ]
