"""The third arm of the rule-against-model comparison (docs/plan/polity/first-comparison.md): every choice a model would
make is drawn at random among the legal ones, about as often as the model made one. Off unless asked for
(`run_polity_flagship.py --compare --engine llm --random-leaders`); the engine is handed this in place of a model and is
not changed, and no server or GPU is used.

A legal act is one the kernel would not refuse: what the briefing shows to be impossible is not drawn.

How often, and how far a position moves, are the model's, pooled over its recorded 27B runs (measured by
scripts/archive/polity_random_rates.py: GPU-4's eight 8-year runs and the 30-year runs of GPU-7, 7c and 8). Which
issue, direction, article, value, audience, story or party is drawn evenly. The words are left empty: the engine never
reads them."""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from api.domain.polity.agents import ISSUES
from api.domain.polity.config import ARTICLES

PRESIDENT_MOVES = (100, 24, 89, 310)
"""How many of 523 president turns moved 0, 1, 2 or 3 issues."""
NOMINEE_MOVES = (71, 11, 30, 111)
"""The same for 223 nominee turns."""
BILL_ISSUES = (8, 35, 86)
"""Of 129 president turns with the agenda open, how many drafted a bill on 0, 1 or 2 issues."""
# the size of one move: the middle of each twentieth of the recorded ones
PRESIDENT_SIZES = (0.01, 0.01, 0.01, 0.017, 0.02, 0.02, 0.02, 0.02, 0.03, 0.03, 0.03, 0.03, 0.04, 0.04, 0.05, 0.06, 0.066, 0.08, 0.1, 0.147)
NOMINEE_SIZES = (0.018, 0.025, 0.03, 0.04, 0.051, 0.059, 0.068, 0.08, 0.096, 0.104, 0.127, 0.143, 0.157, 0.179, 0.203, 0.242, 0.296, 0.299, 0.3, 0.3)
BILL_SIZES = (0.02, 0.029, 0.03, 0.047, 0.06, 0.061, 0.07, 0.083, 0.096, 0.099, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1)
AMENDMENT = 33 / 523
"""An amendment, per president turn."""
REFUSAL = 3 / 5
"""A refusal to leave, per turn where it could be used. Five such turns: a weak figure."""
JOIN = 168 / 374
"""A party leader joins the coalition they are asked to."""
CHAMBER_YES = 176 / 555
PARTY_MOVE = 8 / 1490
"""A forum speaker changes party; none changed a view in those turns, so none does here."""
# every nominee campaigned (223 of 223), and the journalist always runs a story

Answer = dict[str, Any]


class RandomLeaders:
    """An LlmClientProtocol with no model behind it. An answer depends on the run's seed and the request alone, so a
    run repeats and resumes. A refused answer (an amendment the rules would not hold with) is drawn again: the retry
    sends its own temperature and seed."""

    def __init__(self, seed: int) -> None:
        self.seed = seed

    def count_prompt_tokens(self, *, system_prompt: str, user_prompt: str, think: bool = True) -> int:
        return 1

    def complete_json(
        self, *, system_prompt: str, user_prompt: str, json_schema: dict[str, Any], max_tokens: int,
        think: bool = True, temperature: float | None = None, seed: int | None = None, **_: Any,  # a server's extras
    ) -> str:
        key = hashlib.sha256(f"{self.seed}\0{temperature}\0{seed}\0{system_prompt}\0{user_prompt}".encode()).digest()
        rng = np.random.default_rng(int.from_bytes(key, "big"))
        title, fields = json_schema["title"], json_schema["properties"]
        if "positions" in fields:
            return json.dumps(_leader_turn(rng, system_prompt, user_prompt, fields))
        if title == "LeaderCoalitionTurn":
            return json.dumps(_words(fields) | {"join": "yes" if rng.random() < JOIN else "no"})
        if title == "AmendmentBallot":
            return json.dumps(_words(fields) | {"vote": "yes" if rng.random() < CHAMBER_YES else "no"})
        if title == "ForumTurn":
            move = _party_move(rng, system_prompt, user_prompt)
            return json.dumps(_words(fields) | {"shift_issue": -1, "shift_direction": "none"} | move)
        if title == "NewsTurn":
            stories = len(re.findall(r"^\d+\. tick ", user_prompt, re.MULTILINE))
            return json.dumps({"story_id": int(rng.integers(stories)) + 1, "headline": "-"})
        raise ValueError(f"random leaders: no random answer to a {title}")


def _words(fields: Mapping[str, Any]) -> Answer:
    return {name: "" for name, field in fields.items() if field.get("type") == "string" and "enum" not in field}


def _columns(prompt: str) -> dict[str, list[str]]:
    """The issue table of a leader's briefing, by column."""
    lines = prompt.splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("issue | "))
    rows = [line.split(" | ") for line in lines[at + 1:at + 1 + len(ISSUES)]]
    return {name: [row[i] for row in rows] for i, name in enumerate(lines[at].split(" | "))}


def _moves(
    rng: np.random.Generator, current: Sequence[str], counts: Sequence[int], sizes: Sequence[float],
) -> list[Answer]:
    """Targets on a random number of issues, each one recorded move's size away, up or down."""
    count = int(rng.choice(len(counts), p=np.array(counts) / sum(counts)))
    targets = []
    for issue in rng.choice(len(current), size=count, replace=False):
        value, step = float(current[issue]), float(rng.choice(sizes)) * (1 if rng.random() < 0.5 else -1)
        if not 0 <= value + step <= 1:
            step = -step
        targets.append({"dimension": int(issue), "target": round(value + step, 4)})
    return targets


def _leader_turn(rng: np.random.Generator, system: str, prompt: str, fields: Mapping[str, Any]) -> Answer:
    table = _columns(prompt)
    nominee = "your platform" in table
    answer = _words(fields) | {
        "positions": _moves(rng, table["your platform" if nominee else "you state"],
                            NOMINEE_MOVES if nominee else PRESIDENT_MOVES, NOMINEE_SIZES if nominee else PRESIDENT_SIZES),
        "bill": _moves(rng, table["policy now"], BILL_ISSUES, BILL_SIZES) if "The agenda is yours" in prompt else [],
    }
    return answer | _acts(rng, system, prompt, fields)


def _acts(rng: np.random.Generator, system: str, prompt: str, fields: Mapping[str, Any]) -> Answer:
    """The fields only some leader turns have."""
    answer: Answer = {}
    if "campaign" in fields:
        answer["campaign"] = _campaign(rng, system)
    if "amendment" in fields:
        proposes = "No amendment can be proposed" not in prompt and rng.random() < AMENDMENT
        answer["amendment"] = _amendment(rng, prompt, regime="extra_legal" in fields) if proposes else None
    if "extra_legal" in fields:
        refuses = "refusing to leave can be used now" in prompt and rng.random() < REFUSAL
        answer["extra_legal"] = "refuse_to_leave" if refuses else "none"
    return answer


def _campaign(rng: np.random.Generator, system: str) -> Answer:
    # a candidate without a party is told that "base" reaches nobody (ADR-056)
    audiences = ["undecided"] if 'addressed to "base" reaches nobody' in system else ["base", "undecided"]
    return {"issue": int(rng.integers(len(ISSUES))), "audience": audiences[int(rng.integers(len(audiences)))]}


def _amendment(rng: np.random.Generator, prompt: str, *, regime: bool) -> Answer:
    """One article, and a value it allows other than the one in force (as the briefing shows it)."""
    article = ARTICLES[sorted(ARTICLES)[int(rng.integers(len(ARTICLES)))]]
    shown = re.search(rf"^- {re.escape(article.path)}: (.+?) \(amending", prompt, re.MULTILINE)
    assert shown is not None  # the briefing of a president who may amend shows every article
    present = json.loads(shown[1])
    value: Any = present
    if article.choices:
        # with the refusal to leave in force the config refuses "no term limit": the act needs a last term
        choices = [c for c in article.choices if c != present and not (regime and c is None)]
        value = choices[int(rng.integers(len(choices)))]
    while value == present:
        value = (
            int(rng.integers(int(article.low), int(article.high) + 1)) if article.integer
            else round(float(rng.uniform(article.low, article.high)), 2)
        )
    return {"article": article.path, "value": value, "reason": ""}


def _open_moves(system: str, prompt: str) -> tuple[list[str], list[int]]:
    """The moves the kernel would take (simple_rules.apply_party_move), read off what the citizen is told -- their own
    party, the parties there are, how many would co-found with them -- and the parties they could join."""
    own = re.search(r"a member of party (\d+)\.", system)
    others = [int(p) for p in re.findall(r"^- party (\d+) \(", prompt, re.MULTILINE) if own is None or p != own[1]]
    stand = re.search(r"(\d+) of the \d+ citizens stand nearer .*founding a party needs (\d+)\.", prompt)
    moves = ["join"] if others else []
    if own:
        moves.append("leave")
    if stand and int(stand[1]) >= int(stand[2]) and "can neither found a party" not in prompt:
        moves.append("found")
    return moves, others


def _party_move(rng: np.random.Generator, system: str, prompt: str) -> Answer:
    stay = {"party_move": "none", "party_id": -1}
    if rng.random() >= PARTY_MOVE:
        return stay
    moves, others = _open_moves(system, prompt)
    if not moves:
        return stay
    move = moves[int(rng.integers(len(moves)))]
    return {"party_move": move, "party_id": others[int(rng.integers(len(others)))] if move == "join" else -1}
