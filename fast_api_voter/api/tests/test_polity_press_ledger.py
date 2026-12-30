"""ADR-046 step 5b: a story is data checked against the journal it cites, before any model writes it."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

from api.domain.polity import run_polity_simulation as engine
from api.domain.polity.journal import JournalEvent
from api.domain.polity.press_ledger import KIND_PLEDGE_GAP, InvalidStory, Story, check_story, pledge_gap_stories
from api.tests.polity_golden import golden_config


def _event(event_id: int, tick: int, event_type: str = "press_story", **payload: object) -> JournalEvent:
    return JournalEvent(run_id="r", event_id=event_id, tick=tick, event_type=event_type,
                        payload={"office": "president", "gap": 0.25, "readers": 10, **payload})


def _journal(*events: JournalEvent) -> dict[int, JournalEvent]:
    return {e.event_id: e for e in events}


def test_a_story_that_reads_its_cited_event_is_valid() -> None:
    check_story(Story(KIND_PLEDGE_GAP, 4, (7,), 0.25), _journal(_event(7, 4)))


@pytest.mark.parametrize(
    ("story", "match"),
    [
        (Story(KIND_PLEDGE_GAP, 4, (), 0.25), "cites no event"),
        (Story(KIND_PLEDGE_GAP, 4, (7, 8), 0.25), "exactly one event"),
        (Story(KIND_PLEDGE_GAP, 4, (99,), 0.25), "which is not in the journal"),
        (Story(KIND_PLEDGE_GAP, 4, (7,), 0.5), "is not the gap of event 7"),  # the writer brought a number the event does not carry
        (Story(KIND_PLEDGE_GAP, 4, (7,), float("nan")), "is not the gap of event 7"),
        (Story(KIND_PLEDGE_GAP, 4, (7,), "0.25"), "is not the gap of event 7"),  # type: ignore[arg-type]
        (Story(KIND_PLEDGE_GAP, 5, (7,), 0.25), "is at tick 5 but event 7 is at tick 4"),
        (Story(KIND_PLEDGE_GAP, 4, (9,), 0.25), "cites a elected event, not a press_story"),
        (Story(KIND_PLEDGE_GAP, 4, (10,), 0.25), "event 10 carries no numeric gap"),
        (Story(KIND_PLEDGE_GAP, 4, (11,), True), "is not the gap of event 11"),  # True == 1.0, but a flag is not a figure
        (Story(KIND_PLEDGE_GAP, 4, (12,), 0.25), "which is not in the journal"),  # the map's key does not match the event's own id
        (Story("scandal", 4, (7,), 0.25), "unknown story kind"),
    ],
)
def test_a_story_with_no_cited_event_or_a_figure_not_in_it_is_rejected(story: Story, match: str) -> None:
    journal = _journal(_event(7, 4), _event(8, 4), _event(9, 4, "elected"), _event(11, 4, gap=1.0))
    journal[10] = JournalEvent(run_id="r", event_id=10, tick=4, event_type="press_story", payload={"office": "president"})
    journal[12] = _event(13, 4)
    with pytest.raises(InvalidStory, match=match):
        check_story(story, journal)


def test_one_story_per_press_story_event_in_journal_order() -> None:
    events = [_event(1, 1, gap=0.0), _event(2, 1, "elected"), _event(3, 2, gap=0.125), _event(4, 3, gap=0.5)]
    stories = pledge_gap_stories(events)
    assert stories == [Story(KIND_PLEDGE_GAP, 1, (1,), 0.0), Story(KIND_PLEDGE_GAP, 2, (3,), 0.125), Story(KIND_PLEDGE_GAP, 3, (4,), 0.5)]
    assert pledge_gap_stories([]) == []
    for story in stories:
        check_story(story, _journal(*events))


def test_the_stories_of_a_real_run_are_valid_after_a_json_round_trip(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(
        config, run=dataclasses.replace(config.run, duration_years=2),
        vote=dataclasses.replace(config.vote, press_reach=0.5, press_weight=10.0),
    )
    path = engine.run_simulation(config, run_id="ledger")
    events = [JournalEvent(**json.loads(line)) for line in path.read_text().splitlines()]
    stories = pledge_gap_stories(events)
    assert stories
    journal = _journal(*events)
    for story in stories:
        check_story(story, journal)
    tampered = dataclasses.replace(stories[0], figure=stories[0].figure + 0.01)
    with pytest.raises(InvalidStory):
        check_story(tampered, journal)
