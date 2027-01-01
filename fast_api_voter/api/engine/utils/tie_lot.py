"""Exact ties in a voting rule are drawn by lot, never by the order the candidates
were listed in (docs/plan/vote-app/LISTING_ORDER_TIES.md: decided 2026-10-09).

The lot is a seeded hash of the tied names, sorted: reproducible, the same whatever
the listing order, and computed the same way by the client engine
(voter-app/src/lib/tieLot.ts). Keep the two in step: FNV-1a (32-bit) over the UTF-8
bytes of the seed and the sorted names, joined by U+001F, finalised with murmur3's
fmix32; the index is that hash modulo the number of tied names (finalised, because the
raw hash's low bit is only a parity: two tied names would alternate with the seed's).
test_tie_lot.py pins values the client test pins too.

`edge_key` orders two equal pairwise majorities when ranked pairs and River lock them: FNV-1a of
the seed, the literal "edge", the winner and the loser (in that order), finalised the same way;
`edgeKey` in tieLot.ts is its twin, and the two test files pin the same values.

`ranking` and `nearest` (a voter's own ranking and nearest option, backend only) order a
tie differently: by one finalised hash per name (`_voter_lot`), of the seed and that name,
so a tie falls like a fair coin from one voter to the next.
"""

import math
import random
import re
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Sequence, Tuple, TypeVar

import numpy as np

T = TypeVar("T")

_FNV_OFFSET = 0x811C9DC5
_FNV_PRIME = 0x01000193
_SEP = "\x1f"
# A lone surrogate (JSON allows one) hashes as U+FFFD, as the client's TextEncoder does.
_LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def _fnv1a(data: bytes) -> int:
    h = _FNV_OFFSET
    for byte in data:
        h = ((h ^ byte) * _FNV_PRIME) & 0xFFFFFFFF
    return h


def _hash(*parts: object) -> int:
    key = _LONE_SURROGATE.sub("\ufffd", _SEP.join(map(str, parts)))
    return _fnv1a(key.encode("utf-8"))


def _fmix32(h: int) -> int:
    """murmur3's finaliser: it mixes every bit of `h` into every other. FNV-1a's low bit is
    only the parity of its input bytes, so a modulo of the raw hash by two follows the
    parity of the seed (or of a name's last byte): two tied names would alternate with it."""
    h = ((h ^ (h >> 16)) * 0x85EBCA6B) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
    return h ^ (h >> 16)


def _voter_lot(seed: object, name: object) -> int:
    """A per-voter lot key: FNV-1a of the seed and the name, finalised (see `_fmix32`), so
    names differing in their last byte do not alternate with the voter's index.
    Backend only (`ranking`, `nearest`): `draw`, which the client mirrors, uses the same
    finaliser over its own key (the seed and every tied name)."""
    return _fmix32(_hash(seed, name))


_DRAWS: ContextVar[Optional[List[Dict[str, Any]]]] = ContextVar("tie_lot_draws", default=None)


@contextmanager
def recording() -> Iterator[List[Dict[str, Any]]]:
    """The draws made inside the block, as {"tied", "picked", "place"} (schemas' `LotDraw`). The
    twin of `withDraws` in tieLot.ts: a response says the draws its count made, never ones
    guessed afterwards. `edge_key` reports nothing (no draw between names)."""
    draws: List[Dict[str, Any]] = []
    token = _DRAWS.set(draws)
    try:
        yield draws
    finally:
        _DRAWS.reset(token)


def draw(tied: Iterable[T], seed: object = 0) -> T:
    """One of `tied`, drawn by the seeded lot over their names in code-point order."""
    names = sorted(tied, key=str)
    picked = names[_fmix32(_hash(seed, *names)) % len(names)]
    made = _DRAWS.get()
    if made is not None and len(names) > 1:
        made.append({"tied": [str(n) for n in names], "picked": str(picked), "place": "winner"})
    return picked


def finalists(candidates: Iterable[T], value: Callable[[T], float], seed: object = 0) -> List[T]:
    """The two runoff places (one if there is only one candidate), each by lot among those tied
    for it. A draw among them is recorded as one for a place in the runoff; two tied for first
    both go through, so that draw shuts nobody out and is not recorded (as lotDraws.ts)."""
    pool = list(candidates)
    with recording() as first_draws:
        out = [best(pool, value, seed)]
    others = [c for c in pool if c != out[0]]
    with recording() as second_draws:
        if others:
            out.append(best(others, value, seed))
    made = _DRAWS.get()
    if made is not None:
        places = [d for d in first_draws if len(d["tied"]) > 2] + second_draws
        made.extend({**d, "place": "runoff"} for d in places)
    return out


def edge_key(seed: object, winner: object, loser: object) -> int:
    """The lot's place for one pairwise majority `winner` over `loser`: the key that orders
    equal majorities (same margin, same support) when ranked pairs and River lock them, so
    the lock order never follows the names or the listing. A hash of the seed and the two
    names, finalised (see `_fmix32`); the twin of `edgeKey` in tieLot.ts."""
    return _fmix32(_hash(seed, "edge", winner, loser))


def ranking(names: Iterable[T], value: Callable[[T], float], seed: object = 0) -> List[T]:
    """`names` by value, highest first. A tie (see `tied`) is ordered by a hash of the
    seed and each name, never by the listing order; seed it per voter (their id), so a
    tie falls differently from one voter to the next. Only a tie is hashed: a ranking
    without one costs a plain sort. Backend only: no twin in tieLot.ts."""
    out: List[T] = []
    run: List[T] = []
    for n in sorted(names, key=lambda n: -value(n)):
        if run and not tied(value(n), value(run[0])):
            out += _lot_order(run, seed)
            run = []
        run.append(n)
    return out + _lot_order(run, seed)


def favourite(names: Iterable[T], value: Callable[[T], float], seed: object = 0) -> T:
    """A voter's favourite: the top of their `ranking`, so a tie for it is drawn by the
    same per-voter lot and the favourite always heads the voter's own ballot. Seed it
    per voter. (`best` is for a rule's aggregate tie, and mirrors the client's draw.)"""
    return ranking(names, value, seed)[0]


def _lot_order(run: List[T], seed: object) -> List[T]:
    return run if len(run) < 2 else sorted(run, key=lambda n: (_voter_lot(seed, n), str(n)))


def tied(a: float, b: float) -> bool:
    """Equal up to float noise: 1e-9 relative (1e-12 absolute), as `break_tie` reads a
    tie. Sums and logarithms computed in another order, or by the client's Math.log, can
    differ in the last bits; exact equality would make the two engines disagree."""
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)


def best(candidates: Iterable[T], value: Callable[[T], float], seed: object = 0) -> T:
    """The candidate with the highest value; a tie for it (see `tied`) is drawn by lot."""
    pool = list(candidates)
    values = [value(c) for c in pool]
    ranked = [v for v in values if not math.isnan(v)]
    # Every value NaN: none ranks, so the first, as the client's bestIndex answers.
    if not ranked:
        return pool[0]
    top = max(ranked)
    return draw([c for c, v in zip(pool, values) if tied(v, top)], seed)


def nearest(
    dist: Any, names: Sequence[str], seed: object = 0, rows: Any = None
) -> "np.ndarray[Any, Any]":
    """Per row of `dist` (voters x options), the column with the smallest value, as
    `dist.argmin(axis=1)`; a tie (see `tied`) is drawn by lot among the tied options'
    names (the lowest `_voter_lot` of `seed` and the row: `rows[r]`, else `r`), so it
    falls differently from one voter to the next and never by listing order. For an
    argmax, pass `-scores`."""
    d = np.asarray(dist, dtype=float)
    low = d.min(axis=1, keepdims=True)
    with np.errstate(invalid="ignore"):
        gap = np.abs(d - low)
        tie = (d == low) | (gap <= np.maximum(1e-9 * np.maximum(np.abs(d), np.abs(low)), 1e-12))
    out = d.argmin(axis=1)
    for r in np.flatnonzero(tie.sum(axis=1) > 1).tolist():
        cols = np.flatnonzero(tie[r]).tolist()
        key = f"{seed}:{r if rows is None else rows[r]}"
        out[r] = min(cols, key=lambda c: (_voter_lot(key, names[c]), str(names[c])))
    return out


@lru_cache(maxsize=8)
def voter_keys(rows: int, names: Tuple[str, ...], seed: object) -> "np.ndarray[Any, Any]":
    """`nearest`'s lot keys as a (rows x names) matrix, for a whole ranking: sort by value,
    then by these (`np.lexsort`). Cached: /hotelling ranks one electorate hundreds of times."""
    return np.array([[_voter_lot(f"{seed}:{r}", n) for n in names] for r in range(rows)])


def streams(seed: object, names: Iterable[object], model: str) -> List[random.Random]:
    """One random stream per candidate, seeded with the model, the seed and its name, so a
    candidate keeps its draws however the candidates are listed (#664), and two models'
    noise for one candidate stays independent. A `None` seed stays unseeded, as
    `random.Random(None)` is. Backend only, like `ranking` and `nearest`: no client twin."""
    return [random.Random(None if seed is None else f"{model}:{seed}:{n}") for n in names]

