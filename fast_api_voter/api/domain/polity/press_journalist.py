"""ADR-046 step 5c: the model journalist. It chooses which ledger story to run and how to frame it.

The model reads the pledge-gap stories of the president's term so far (the last WINDOW ticks) and
answers `{story_id, headline, framing}`. It chooses; it does not measure: the kernel takes the
figure from the chosen ledger story, so a headline can mislead but cannot move a number. A choice
that names no listed story is `InvalidChoice`, and `invented_numbers` lists the figures in a
headline that come from no listed story.

`story_id` is the position of the story in the list the model was shown (1..n, newest last), never
a tick or an event id: a small, disjoint number space, as the ballots' rankings use (llm_schemas.py).

`run_journalist` is the engine's one call into this module (run_polity_simulation._run_accountability_phase):
each tick of a term it files the tick's story in the holder's ledger, offers the term's last WINDOW stories,
and returns the choice, which the engine journals as `press_chosen`; its gap is what the vote, the approval and the briefings read.
No rule tells it which story to run (the owner's decision, 2026-12-25). Replayed on the 27B with this prompt, it runs
the newest story, by its own judgement (docs/plan/polity/press-journalist-replay.md, third replay).
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from api.domain.polity.agents import answer_rule, decide, decode_one
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import PolityConfig
from api.domain.polity.events import LlmProvenance
from api.domain.polity.llm_behavior_engine import _validated
from api.domain.polity.llm_client import WIRE_ORDER, LlmClientProtocol, LlmResponseError
from api.domain.polity.llm_schemas import JOURNALIST_TURN_JSON_SCHEMA, JournalistTurn
from api.domain.polity.press_ledger import KIND_PLEDGE_GAP, Story

WINDOW = 8
"""Stories offered: the president's term so far, newest WINDOW ticks at most."""

HEADLINE_LIMIT = 140
PRESS_JOURNALIST = "press_journalist"


class InvalidChoice(ValueError):
    """An answer that names no story the journalist was shown."""




def term_candidates(stories: Sequence[Story], *, tick: int, term_start: int) -> list[Story]:
    """The stories offered at `tick`: those of the term so far, oldest first, the newest WINDOW at most."""
    return [s for s in sorted(stories, key=lambda s: s.tick) if term_start <= s.tick <= tick][-WINDOW:]


def journalist_system_prompt(order: Mapping[str, Sequence[str]] = WIRE_ORDER) -> str:
    """`order` is the wire order the call will send, so the prompt shows the fields as the model will write them."""
    return (
        "You are the editor of the only newspaper of a simulated democracy. The president campaigned on a pledge. "
        "Each tick you run one story about whether they keep it. A story is one measurement: the pledge gap, how far the "
        "president's conduct stood from what they pledged at that tick. 0 means exactly where they pledged; the larger, the further.\n\n"
        "You see the measurements of the president's term so far and run exactly one of them. Which one is your own editorial "
        "judgement: an older measurement is as open to you as the latest, and no rule says which one to prefer. Your readers judge "
        "the president by the gap in the story you run, until you run another. The figures are the only facts you have: write only what they say, and do not give a number, "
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


def _check(turn: JournalistTurn, candidates: Sequence[Story], *, tick: int, term_start: int) -> None:
    """What the schema cannot say, held in the decode so a refused answer is replayed like a malformed one."""
    try:
        chosen_story(turn, candidates)
    except InvalidChoice as exc:
        raise LlmResponseError(str(exc)) from exc
    if made := invented_numbers(turn.headline, candidates, tick=tick, term_start=term_start):
        raise LlmResponseError(f"the headline gives numbers no listed story does: {made}")


class Choice(NamedTuple):
    """The story the journalist ran this tick and how: `turn` is None when every attempt failed (the tick's own story ran)."""

    story: Story
    turn: JournalistTurn | None
    provenance: LlmProvenance


def run_journalist(
    holder: Citizen, config: PolityConfig, tick: int, client: LlmClientProtocol, *, gap: float, event_id: int,
) -> Choice | None:
    """The journalist's choice at `tick` among the term's stories, or None when there is nothing to choose from.

    `gap` is the tick's own pledge gap, `event_id` its `press_story`, filed in the holder's ledger here. The call is the
    holder's (the journal attributes it to their citizen id: the journalist is not a citizen). The first story of a term
    has nothing to choose from: no call. A call every attempt of which failed runs the tick's own story, the rule-only press."""
    ledger = (*(holder.press_ledger or ()), (tick, event_id, gap))
    if len(ledger) > WINDOW + 1:  # the first entry dates the term, the last WINDOW are what is offered: the rest is never read again
        ledger = (ledger[0], *ledger[-WINDOW:])
    holder.press_ledger = ledger
    term_start = ledger[0][0]
    candidates = term_candidates([Story(KIND_PLEDGE_GAP, t, (e,), g) for t, e, g in ledger], tick=tick, term_start=term_start)
    if len(candidates) < 2:
        return None
    outcome = decide(
        holder, decision_type=PRESS_JOURNALIST, system_prompt=journalist_system_prompt(),
        user_prompt=journalist_user_prompt(candidates, tick=tick, term_start=term_start),
        json_schema=JOURNALIST_TURN_JSON_SCHEMA, config=config, client=client,
        decode=lambda raw: _validated(decode_one(raw, JournalistTurn), lambda t: _check(t, candidates, tick=tick, term_start=term_start)),
    )
    turn = outcome.turn
    provenance = LlmProvenance(llm_fallback=int(turn is None), retry_sampling_varied=int(outcome.sampling_varied), llm_call_id=outcome.call_id)
    return Choice(chosen_story(turn, candidates) if turn is not None else candidates[-1], turn, provenance)
