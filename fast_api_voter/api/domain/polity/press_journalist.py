"""ADR-046 step 5c: the model journalist. It chooses which ledger story to run and how to frame it.

The model reads the pledge-gap stories of the president's term so far (the last WINDOW ticks) and
answers `{story_id, headline, framing}`. It chooses; it does not measure: the kernel takes the
figure from the chosen ledger story, so a headline can mislead but cannot move a number. A choice
that names no listed story is `InvalidChoice`, and `invented_numbers` lists the figures in a
headline that come from no listed story.

`story_id` is the position of the story in the list the model was shown (1..n, newest last), never
a tick or an event id: a small, disjoint number space, as the ballots' rankings use (llm_schemas.py).

This module writes no event and is read by no engine path: the call, the journal and the
application of the chosen story to the press come after the replay in `scripts/press_journalist_replay.py`.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from api.domain.polity.agents import answer_rule
from api.domain.polity.llm_client import WIRE_ORDER
from api.domain.polity.press_ledger import Story

WINDOW = 8
"""Stories offered: the president's term so far, newest WINDOW ticks at most."""

HEADLINE_LIMIT = 140
FRAMINGS = ("broken_promise", "drift", "kept_promise", "mixed")


class InvalidChoice(ValueError):
    """An answer that names no story the journalist was shown."""


class JournalistTurn(BaseModel):
    """The journalist's answer. Declared order is story_id, headline, framing; the order sent is `WIRE_ORDER`'s (ADR-030)."""

    model_config = ConfigDict(extra="forbid")

    story_id: int = Field(..., ge=1, description="The number of the story you run, as listed.")
    headline: str = Field(..., min_length=1, description="The headline of that story.")
    framing: Literal["broken_promise", "drift", "kept_promise", "mixed"] = Field(
        ..., description="How the story reads: the president broke the pledge, is drifting from it, kept it, or the figures are mixed.",
    )

    @field_validator("headline")
    @classmethod
    def _says_something(cls, headline: str) -> str:
        if not headline.strip():
            raise ValueError("a headline of spaces says nothing")
        return headline


JOURNALIST_TURN_JSON_SCHEMA: dict[str, Any] = JournalistTurn.model_json_schema()


def term_candidates(stories: Sequence[Story], *, tick: int, term_start: int) -> list[Story]:
    """The stories offered at `tick`: those of the term so far, oldest first, the newest WINDOW at most."""
    return [s for s in sorted(stories, key=lambda s: s.tick) if term_start <= s.tick <= tick][-WINDOW:]


def journalist_system_prompt(order: Mapping[str, Sequence[str]] = WIRE_ORDER) -> str:
    """`order` is the wire order the call will send, so the prompt shows the fields as the model will write them."""
    return (
        "You are the editor of the only newspaper of a simulated democracy. The president campaigned on a pledge. "
        "Each tick you run one story about whether they keep it. A story is one measurement: the pledge gap, how far the "
        "president's conduct now stands from what they pledged. 0 means exactly where they pledged; the larger, the further.\n\n"
        "You see the measurements of the president's term so far and run exactly one of them; what you run is what "
        "readers hear. A story is worth running by how far the president then stood from the pledge: run the one with the largest "
        "pledge gap among those listed, whichever tick it is from, even when it is not the latest. The figures are the only facts you have: write only what they say, and do not give a number, "
        "a name or a cause that is not in the list. "
        f"{answer_rule(JOURNALIST_TURN_JSON_SCHEMA, order)} \"story_id\" is the number of the story you run. \"headline\" is its headline "
        f"(at most {HEADLINE_LIMIT} characters). \"framing\" is how the story reads: broken_promise, drift, kept_promise or mixed."
    )


def journalist_user_prompt(candidates: Sequence[Story], *, tick: int, term_start: int) -> str:
    rows = "\n".join(f"{i}. tick {s.tick}: pledge gap {s.figure:.3f}" for i, s in enumerate(candidates, start=1))
    return f"Tick {tick}. The president took office at tick {term_start}.\n\nThe stories you can run:\n{rows}\n\nYour turn."


def chosen_story(turn: JournalistTurn, candidates: Sequence[Story]) -> Story:
    """The ledger story the turn runs. Its figure is the story's, whatever the headline says."""
    if not 1 <= turn.story_id <= len(candidates):
        raise InvalidChoice(f"story {turn.story_id} is not one of the {len(candidates)} listed")
    return candidates[turn.story_id - 1]


_NUMBER = re.compile(r"\d+(?:\.(\d+))?")


def _accounted_for(x: float, places: int, figures: Sequence[float], whole: set[float]) -> bool:
    """A listed tick, position, start or current tick, or a listed figure rounded to the decimals the headline gives it or as a percent."""
    return (
        x in whole
        or (places in (1, 2, 3) and any(abs(round(f, places) - x) < 1e-9 for f in figures))
        or (places in (0, 1) and any(abs(round(100 * f, places) - x) < 1e-9 for f in figures))
    )


def invented_numbers(headline: str, candidates: Sequence[Story], *, tick: int, term_start: int) -> list[str]:
    """The numbers in a headline that no listed story, tick or position accounts for. A number is accounted for if it is a
    listed tick, the current tick, the term's start or a position, or a figure of a listed story written as the figure
    rounded to the decimals the headline gives it (0.412 as 0.41 or 0.4) or as a percent rounded the same way (41%, 41.2%)."""
    figures = [s.figure for s in candidates]
    whole = {float(s.tick) for s in candidates} | {float(tick), float(term_start)} | {float(i) for i in range(1, len(candidates) + 1)}
    return [
        match.group(0) for match in _NUMBER.finditer(headline)
        if not _accounted_for(float(match.group(0)), len(match.group(1) or ""), figures, whole)
    ]
