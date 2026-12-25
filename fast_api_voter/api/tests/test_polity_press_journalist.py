"""ADR-046 step 5c: the journalist's answer, the stories it is offered and what it may not invent."""
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from api.domain.polity.llm_client import WIRE_ORDER, wire_schema
from api.domain.polity.llm_schemas import FRAMINGS, JOURNALIST_TURN_JSON_SCHEMA, JournalistTurn
from api.domain.polity.press_journalist import (
    WINDOW,
    InvalidChoice,
    chosen_story,
    invented_numbers,
    journalist_system_prompt,
    journalist_user_prompt,
    term_candidates,
)
from api.domain.polity.press_ledger import KIND_PLEDGE_GAP, Story


def _stories(*gaps: float, first: int = 0) -> list[Story]:
    return [Story(KIND_PLEDGE_GAP, first + i, (100 + first + i,), g) for i, g in enumerate(gaps)]


def test_the_offer_is_the_terms_stories_up_to_now_newest_window_last() -> None:
    stories = _stories(*([0.1] * 20))  # ticks 0..19
    offered = term_candidates(stories, tick=15, term_start=4)
    assert [s.tick for s in offered] == list(range(15 - WINDOW + 1, 16))  # not before the term, not after now, at most WINDOW
    assert [s.tick for s in term_candidates(stories, tick=6, term_start=4)] == [4, 5, 6]  # a young term offers what it has
    assert term_candidates(stories, tick=3, term_start=4) == []
    assert [s.tick for s in term_candidates(list(reversed(stories)), tick=5, term_start=4)] == [4, 5]  # journal order does not matter


def test_the_turn_is_exactly_story_headline_framing_with_a_closed_framing() -> None:
    assert set(JOURNALIST_TURN_JSON_SCHEMA["properties"]) == {"story_id", "headline", "framing"}
    assert set(JOURNALIST_TURN_JSON_SCHEMA["properties"]["framing"]["enum"]) == set(FRAMINGS)
    JournalistTurn(story_id=1, headline="h", framing="drift")
    for bad in ({"story_id": 0}, {"framing": "scandal"}, {"extra": 1}, {"headline": ""}, {"headline": "  "}):
        with pytest.raises(ValidationError):
            JournalistTurn(**{"story_id": 1, "headline": "h", "framing": "drift", **bad})


def test_the_figure_is_the_stories_whatever_the_headline_says() -> None:
    offered = _stories(0.05, 0.4, 0.1)
    turn = JournalistTurn(story_id=2, headline="The gap is 0.9", framing="broken_promise")
    assert chosen_story(turn, offered) is offered[1]
    assert chosen_story(turn, offered).figure == 0.4
    for out_of_range in (0, 4):
        with pytest.raises(InvalidChoice):
            chosen_story(JournalistTurn.model_construct(story_id=out_of_range, headline="h", framing="mixed"), offered)


@pytest.mark.parametrize(
    ("headline", "invented"),
    [
        ("Pledge gap at 0.412, the widest of the term", []),
        ("The president now stands 41% from the pledge", []),
        ("Gap of 0.41 at tick 7, up from 0.05 at tick 5", []),
        ("A gap of 0.4, the widest yet", []),  # 0.412 written to one decimal
        ("The gap jumps 20%", ["20"]),  # no listed figure is 20%
        ("The gap is 41.2% of the way", []),
        ("The gap has doubled to 0.8", ["0.8"]),
        ("Pledge broken on 3 issues since tick 99", ["3", "99"]),  # only two stories are listed
        ("No number at all", []),
    ],
)
def test_a_headline_may_not_carry_a_number_no_listed_story_accounts_for(headline: str, invented: list[str]) -> None:
    offered = [Story(KIND_PLEDGE_GAP, 5, (1,), 0.05), Story(KIND_PLEDGE_GAP, 7, (2,), 0.412)]
    assert invented_numbers(headline, offered, tick=7, term_start=0) == invented


def test_the_prompt_leaves_the_choice_to_the_journalist() -> None:
    """The owner's decision of 2026-12-25: it knows any listed story is open and what running one does, and gets no rule for choosing."""
    system = journalist_system_prompt()
    assert "your own editorial judgement" in system and "as open to you as the latest" in system and "until you run another" in system
    assert "largest" not in system and "worth running" not in system
    assert "stood from what they pledged at that tick" in system and "now" not in system.split()  # an older story is not told as today's


def test_the_prompts_list_the_stories_and_the_answer_in_the_order_sent() -> None:
    offered = _stories(0.05, 0.4)
    user = journalist_user_prompt(offered, tick=1, term_start=0)
    assert "1. tick 0: pledge gap 0.050" in user and "2. tick 1: pledge gap 0.400" in user and user.endswith("Your turn.")
    system = journalist_system_prompt()
    shape = json.loads(wire_schema(JOURNALIST_TURN_JSON_SCHEMA, WIRE_ORDER))["properties"]
    assert list(shape) in (["story_id", "headline", "framing"], ["framing", "headline", "story_id"])
    assert all(f'"{name}"' in system for name in shape)
