"""ADR-046: the model journalist of `vote.press_editor: journalist`. It picks the tick's story among the year's real news.

The scripted editors of newsroom.py follow a fixed order; this one is offered what happened in the president's term over the
last year (bills and what became of them, scandals, petitions, confidence votes, a party leaving the government) and how far the president
stands from the pledge, and runs what it judges best. No rule says which. It chooses, it does not measure: what a story does to its
readers comes from the story (`NewsStory`), never from the headline, which only the journal keeps. A change to the constitution
is not on the menu: how a reader judges one is not decided (docs/plan/polity/press-news-attention.md)."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import NamedTuple

import numpy as np

from api.domain.polity.agents import ISSUES, answer_rule, decide, decode_one
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import PolityConfig
from api.domain.polity.events import OMIT, LlmProvenance
from api.domain.polity.llm_behavior_engine import _validated
from api.domain.polity.llm_client import LlmClientProtocol, LlmResponseError
from api.domain.polity.llm_schemas import NEWS_TURN_JSON_SCHEMA, NewsTurn
from api.domain.polity.newsroom import CONFIDENCE, PETITION, RUPTURE, Newsroom, pledge_story
from api.domain.polity.press_story import BILL, PLEDGE, SCANDAL, NewsStory

NEWS_JOURNALIST = "news_journalist"
HEADLINE_LIMIT = 140
FALLBACK_ORDER = (SCANDAL, CONFIDENCE, PETITION, RUPTURE, PLEDGE, BILL)
"""Which of the newest stories runs when the journalist does not answer."""


class News(NamedTuple):
    """One line of the menu: the story it runs, the first edition that could carry it, and the only facts the journalist is given about it."""

    story: NewsStory
    tick: int
    line: str


def _moves(story: NewsStory) -> str:
    return "; ".join(
        f"{ISSUES[i].name} from {story.then[i]:.2f} to {story.now[i]:.2f} (0 is {ISSUES[i].low}, 1 is {ISSUES[i].high})" for i in story.issues
    )


def _pledge_news(newsroom: Newsroom, holder: Citizen, tick: int, since: int) -> list[News]:
    """Where the president stands on the issue furthest from the pledge among those moved since `since`, dated when they moved."""
    moved = [i for i, at in sorted(newsroom.moved.items()) if at >= since]
    pledge = pledge_story(holder, tick, moved) if moved else None
    if pledge is None:
        return []
    issue = pledge.issues[0]
    now, then, at = f"{pledge.now[issue]:.2f}", f"{pledge.then[issue]:.2f}", newsroom.moved[issue]
    if now == then:  # back at the pledge, to the precision the president is shown
        return []
    return [News(replace(pledge, tick=at), at, (
        f"The president now stands at {now} on {ISSUES[issue].name} (0 is {ISSUES[issue].low}, 1 is {ISSUES[issue].high}); the pledge was {then}"
    ))]


def menu(newsroom: Newsroom, holder: Citizen, policy: tuple[float, ...] | None, tick: int, *, year: int, seed: int) -> list[News]:
    """The term's news of the last `year` ticks, in an order drawn from (seed, tick) so that no place on the list means anything."""
    since = tick - year + 1
    news = [News(story, at, line) for story, at, line in newsroom.happened if at >= since]
    for bill in newsroom.bills.values():
        at, outcome = newsroom.outcomes.get(bill.bill_id, (bill.tick, "it has not been voted yet"))
        story = newsroom.bill_story(bill, policy)
        if at >= since and story is not None:
            news.append(News(story, at, f"A bill of the {'president' if bill.president is not None else 'government'}: {_moves(story)}; {outcome}"))
    news += _pledge_news(newsroom, holder, tick, since)
    order = np.random.default_rng(np.random.SeedSequence([seed, 46, 2, tick])).permutation(len(news))
    return [news[i] for i in order]


def news_system_prompt(config: PolityConfig) -> str:
    return (
        f"You are the editor of the only newspaper of a simulated democracy of {config.run.population_size} citizens. Time runs in ticks, "
        f"{config.run.ticks_per_year} a year. Each tick you run one story, and it is what your readers will have in mind until the next. You see the news "
        "of the past year, in no particular order. Which story you run is your own editorial judgement.\n\n"
        "Your paper belongs to its readers. It owes nothing to the president, the parties or the citizens' chamber, and it is not their notice board: it asks what "
        "citizens need to know to judge those who govern them, credits them when that is what the facts say, and may return to an older story.\n\n"
        "The lines you are given are the only facts you have: do not give a number, a name or a cause that is not in them. "
        f"{answer_rule(NEWS_TURN_JSON_SCHEMA)} \"story_id\" is the number of the story you run. \"headline\" is its headline (at most {HEADLINE_LIMIT} characters)."
    )


def news_user_prompt(news: Sequence[News], tick: int) -> str:
    rows = "\n".join(f"{i}. tick {n.tick}: {n.line}." for i, n in enumerate(news, start=1))
    return f"Tick {tick}.\n\nThe news you can run, each with the tick of the first edition that could carry it:\n{rows}\n\nYour turn."


def _on_the_list(turn: NewsTurn, news: Sequence[News]) -> None:
    """Held in the decode, so an answer that names no listed story is asked again like a malformed one."""
    if turn.story_id > len(news):
        raise LlmResponseError(f"story {turn.story_id} is not one of the {len(news)} listed")


class Edition(NamedTuple):
    """What ran, and for the journalist what the journal says of it (a scripted editor leaves the rest out)."""

    story: NewsStory
    offered: list[str] = OMIT
    """The kinds on the menu, in its order."""
    headline: str = OMIT
    provenance: LlmProvenance = OMIT
    """Absent when there was one story to run, so no call."""


def run_news_journalist(
    newsroom: Newsroom, holder: Citizen, policy: tuple[float, ...] | None, tick: int, config: PolityConfig, client: LlmClientProtocol,
) -> Edition | None:
    """The journalist's story at `tick`. The call is journaled under the president's id: the journalist is no citizen. When every
    attempt failed, the newest story runs. In a year without news the term's last story stands; None when there is none."""
    seed = config.run.seed
    news = menu(newsroom, holder, policy, tick, year=config.run.ticks_per_year, seed=seed)
    if not news:
        last = holder.press_news
        return Edition(last, [], "") if last is not None and last.tick >= newsroom.term_start else None
    offered = [n.story.kind for n in news]
    if len(news) == 1:
        return Edition(news[0].story, offered, "")
    outcome = decide(
        holder, decision_type=NEWS_JOURNALIST, system_prompt=news_system_prompt(config), user_prompt=news_user_prompt(news, tick),
        json_schema=NEWS_TURN_JSON_SCHEMA, config=config, client=client,
        decode=lambda raw: _validated(decode_one(raw, NewsTurn), lambda t: _on_the_list(t, news)),
    )
    turn = outcome.turn
    provenance = LlmProvenance(llm_fallback=int(turn is None), retry_sampling_varied=int(outcome.sampling_varied), llm_call_id=outcome.call_id)
    if turn is None:
        newest = max(news, key=lambda n: (n.tick, -FALLBACK_ORDER.index(n.story.kind)))
        return Edition(newest.story, offered, "", provenance)
    return Edition(news[turn.story_id - 1].story, offered, turn.headline[:HEADLINE_LIMIT], provenance)
