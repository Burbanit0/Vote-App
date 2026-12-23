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
    ("story", "why"),
    [
        (Story(KIND_PLEDGE_GAP, 4, (), 0.25), "cites no event"),
        (Story(KIND_PLEDGE_GAP, 4, (7, 8), 0.25), "exactly one"),
        (Story(KIND_PLEDGE_GAP, 4, (99,), 0.25), "not in the journal"),
        (Story(KIND_PLEDGE_GAP, 4, (7,), 0.5), "figure"),  # the writer brought a number the event does not carry
        (Story(KIND_PLEDGE_GAP, 4, (7,), float("nan")), "figure"),
        (Story(KIND_PLEDGE_GAP, 5, (7,), 0.25), "tick"),
        (Story(KIND_PLEDGE_GAP, 4, (9,), 0.25), "not a press_story"),  # an event of another type, even with a gap-like value
        (Story("scandal", 4, (7,), 0.25), "unknown story kind"),
    ],
)
def test_a_story_with_no_cited_event_or_a_figure_not_in_it_is_rejected(story: Story, why: str) -> None:
    journal = _journal(_event(7, 4), _event(8, 4), _event(9, 4, "elected"))
    with pytest.raises(InvalidStory, match=why.replace("not a press_story", "elected")):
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
