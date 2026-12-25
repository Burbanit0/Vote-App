"""ADR-046: the story a scripted editor runs (newsroom.py), as its readers keep it in mind."""
from __future__ import annotations

from dataclasses import dataclass

BILL = "bill"
PLEDGE = "pledge"
SCANDAL = "scandal"


@dataclass(frozen=True)
class NewsStory:
    """ADR-046, press-news-attention.md: the story the press's readers have in mind until the next one (`vote.press_editor`)."""

    kind: str
    tick: int
    issues: tuple[int, ...] = ()
    then: tuple[float, ...] = ()
    """Where policy (or the president) stood on every issue before what the story tells; empty when there is no move to judge."""
    now: tuple[float, ...] = ()
    president: int | None = None
    """The citizen_id of the president it is about, None when it is not about one."""
    parties: tuple[int, ...] = ()
    """The governing parties behind a bill of theirs."""
    bill_id: int | None = None
