"""
profile_engine — the social-choice primitive (Lab reshape Phase P1).

The rigorous core of the playground: every method consumes a **preference profile**
(a utility matrix `voter_id -> {candidate_name: utility}`), and the *source* of that
profile is a swappable, user-configured generator. The 2D spatial map is just ONE
generator; statistical cultures and a hand-crafted matrix are equally first-class.

Nothing is hidden: dims, valence, the generation model and its parameters, and the
voter behaviour are all knobs set by the caller, never smuggled in.

Pure functions only (no FastAPI / no I/O). Fed to `compare_all_methods(...,
override_utilities=matrix)`, which is the existing profile-as-interface hook.
"""
from __future__ import annotations

import math
from itertools import permutations
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from . import tie_lot
from .pca import orient_axes

UtilityMatrix = Dict[int, Dict[str, float]]

# Axis order for spatial coordinates (x, y, z) sliced to `dims`.
_AXES = ("x", "y", "z")


# ── Ordinal → cardinal helper ───────────────────────────────────────────────


def _utils_from_rankings(rankings: List[List[str]], names: List[str]) -> UtilityMatrix:
    """Map each voter's strict ranking (best→worst) to utilities in [0, 1] by rank
    position. m candidates → top gets 1.0, bottom 0.0 (Borda-normalised)."""
    m = len(names)
    matrix: UtilityMatrix = {}
    for i, ranking in enumerate(rankings):
        pos = {name: r for r, name in enumerate(ranking)}
        if m > 1:
            matrix[i] = {name: (m - 1 - pos[name]) / (m - 1) for name in names}
        else:
            matrix[i] = {names[0]: 1.0}
    return matrix


# ── Generators ──────────────────────────────────────────────────────────────


def _valences(candidates: List[Dict[str, Any]], enabled: bool) -> np.ndarray:
    """Each candidate's off-ideology bonus, all zero when valence is off."""
    return np.array([float(c.get("valence", 0.0)) for c in candidates], dtype=float) * enabled


def spatial_profile(
    candidates: List[Dict[str, Any]],
    num_voters: int,
    dims: int,
    valence: bool,
    seed: int,
    turnout_model: str = "full",
    turnout_intensity: float = 0.0,
    electorate: Optional[Dict[str, Any]] = None,
    voters: Optional[List[Dict[str, float]]] = None,
) -> Tuple[UtilityMatrix, np.ndarray, np.ndarray, List[str]]:
    """Voters & candidates as vectors in ℝ^dims; utility = -distance (+ valence).

    Differential turnout (turnout_model/intensity) removes abstainers before the
    profile is built, so the effective electorate — and the winners — shift. When
    a composed `electorate` (community mixture) is supplied, voters are drawn from
    it instead of a single Gaussian, so the map matches the parliament.
    Returns (matrix, voter_points, candidate_points, names) over the voters who
    actually vote.

    `voters` are the client's own points, already thinned by its turnout: when
    given they are the electorate, and nothing is sampled or removed here.
    """
    rng = np.random.default_rng(seed)
    names = [str(c["name"]) for c in candidates]
    axes = _AXES[:dims]
    cand_pts = np.array(
        [[float(c.get(ax, 0.0)) for ax in axes] for c in candidates], dtype=float
    )
    if voters:
        voter_pts = np.array([[float(v.get(ax, 0.0)) for ax in axes] for v in voters], dtype=float)
    elif electorate and electorate.get("communities"):
        voter_pts = community_voters(
            electorate["communities"],
            float(electorate.get("correlation", 0.0)),
            float(electorate.get("noise", 0.0)),
            num_voters, seed, dims,
        )
        if voter_pts.shape[0] < 2:  # degenerate composition → Gaussian fallback
            voter_pts = np.clip(rng.normal(0.0, 0.4, size=(num_voters, dims)), -1.0, 1.0)
    else:
        voter_pts = np.clip(rng.normal(0.0, 0.4, size=(num_voters, dims)), -1.0, 1.0)
    if not voters:
        voter_pts = voter_pts[turnout_mask(voter_pts, cand_pts, turnout_model, turnout_intensity)]
    valences = _valences(candidates, valence)
    matrix: UtilityMatrix = {}
    for i in range(voter_pts.shape[0]):
        dist = np.linalg.norm(cand_pts - voter_pts[i], axis=1)
        util = -dist + valences
        matrix[i] = {names[j]: float(util[j]) for j in range(len(names))}
    return matrix, voter_pts, cand_pts, names


def community_voters(
    communities: List[Dict[str, Any]],
    correlation: float,
    noise: float,
    num_voters: int,
    seed: int,
    dims: int = 2,
) -> np.ndarray:
    """Generate a community-mixture voter cloud — the *composed electorate* engine.

    Mirrors the frontend `composeElectorate` statistically (not bit-identical):
    a weighted mixture of blocs, each Gaussian with its own `spread`, centre
    (x/y/z) and per-bloc `turnout` propensity; `correlation` ∈ [-1,1] couples the
    x↔y deviations; `noise` ∈ [0,1] adds a global measurement jitter on every axis
    (distinct from each bloc's real spread). Returns the (k, dims) clipped points
    of the voters who turn out. Falls back to the bloc centres if too few remain.
    """
    live = [c for c in communities if float(c.get("weight", 0.0)) > 0.0]
    if not live:
        return np.zeros((0, dims), dtype=float)
    rng = np.random.default_rng(seed)
    weights = np.array([float(c["weight"]) for c in live], dtype=float)
    probs = weights / weights.sum()
    idx = rng.choice(len(live), size=num_voters, p=probs)

    cx = np.array([float(c.get("x", 0.0)) for c in live], dtype=float)[idx]
    cy = np.array([float(c.get("y", 0.0)) for c in live], dtype=float)[idx]
    cz = np.array([float(c.get("z", 0.0)) for c in live], dtype=float)[idx]
    sigma = np.maximum(np.array([float(c.get("spread", 0.15)) for c in live], dtype=float)[idx], 1e-9)
    turn = np.array([float(c.get("turnout", 1.0)) for c in live], dtype=float)[idx]

    rho = float(min(max(correlation, -1.0), 1.0))
    co = math.sqrt(max(0.0, 1.0 - rho * rho))
    n_sigma = float(min(max(noise, 0.0), 1.0)) * 0.3

    ex = rng.normal(0.0, sigma)
    ey = rng.normal(0.0, sigma)
    ez = rng.normal(0.0, sigma)
    nx = rng.normal(0.0, n_sigma, num_voters) if n_sigma > 0 else 0.0
    ny = rng.normal(0.0, n_sigma, num_voters) if n_sigma > 0 else 0.0
    nz = rng.normal(0.0, n_sigma, num_voters) if n_sigma > 0 else 0.0

    x = cx + ex + nx
    y = cy + (rho * ex + co * ey) + ny if dims >= 2 else np.zeros(num_voters)
    z = cz + ez + nz if dims >= 3 else np.zeros(num_voters)
    voted = rng.random(num_voters) <= turn

    cols = [x, y, z][:dims]
    pts = np.clip(np.column_stack(cols), -1.0, 1.0)[voted]
    if pts.shape[0] >= 2:
        return np.asarray(pts)
    centres = np.clip(
        np.column_stack([
            np.array([float(c.get(ax, 0.0)) for c in live], dtype=float)
            for ax in _AXES[:dims]
        ]),
        -1.0, 1.0,
    )
    return np.asarray(centres)


def impartial_culture_profile(
    names: List[str], num_voters: int, seed: int
) -> UtilityMatrix:
    """Impartial Culture: each voter draws a uniformly-random strict ranking."""
    rng = np.random.default_rng(seed)
    rankings = [list(rng.permutation(names)) for _ in range(num_voters)]
    return _utils_from_rankings(rankings, names)


def mallows_profile(
    names: List[str], num_voters: int, phi: float, seed: int
) -> UtilityMatrix:
    """Mallows model via the Repeated Insertion Model (exact sampler).

    `phi` ∈ (0, 1] is the dispersion: phi→0 concentrates on the reference ranking
    (high consensus), phi=1 is Impartial Culture (no consensus). The reference is
    the given `names` order.
    """
    rng = np.random.default_rng(seed)
    phi = min(max(phi, 1e-6), 1.0)
    rankings: List[List[str]] = []
    for _ in range(num_voters):
        order: List[str] = []
        for i, item in enumerate(names):
            # Insert `item` into one of i+1 positions; prob(position j) ∝ phi^(i-j).
            weights = np.array([phi ** (i - j) for j in range(i + 1)], dtype=float)
            weights /= weights.sum()
            j = int(rng.choice(i + 1, p=weights))
            order.insert(j, item)
        rankings.append(order)
    return _utils_from_rankings(rankings, names)


def polya_urn_profile(
    names: List[str], num_voters: int, alpha: float, seed: int
) -> UtilityMatrix:
    """Pólya-Eggenberger urn: correlated rankings. Each voter copies a previously
    drawn ranking with probability drawn/(drawn+alpha), else draws fresh. Small
    `alpha` → strong correlation (herding); large `alpha` → Impartial Culture."""
    rng = np.random.default_rng(seed)
    alpha = max(alpha, 1e-6)
    drawn: List[List[str]] = []
    rankings: List[List[str]] = []
    for _ in range(num_voters):
        if drawn and rng.random() < len(drawn) / (len(drawn) + alpha):
            rankings.append(drawn[int(rng.integers(len(drawn)))].copy())
        else:
            fresh = list(rng.permutation(names))
            drawn.append(fresh)
            rankings.append(fresh)
    return _utils_from_rankings(rankings, names)


def iac_profile(names: List[str], num_voters: int, seed: int) -> UtilityMatrix:
    """Impartial Anonymous Culture: uniform over *anonymous* profiles. Sampled by
    drawing the ranking distribution itself from Dirichlet(1,…,1) over the m!
    rankings, then num_voters draws from it (exact for m ≤ 6; IC fallback above,
    where enumerating m! is wasteful and IC is statistically close)."""
    m = len(names)
    if m > 6:
        return impartial_culture_profile(names, num_voters, seed)
    rng = np.random.default_rng(seed)
    perms = list(permutations(names))
    probs = rng.dirichlet(np.ones(len(perms)))
    idx = rng.choice(len(perms), size=num_voters, p=probs)
    rankings = [list(perms[i]) for i in idx]
    return _utils_from_rankings(rankings, names)


def _pl_rankings(
    names: List[str], num_voters: int, weights: np.ndarray, rng: np.random.Generator
) -> List[List[str]]:
    """Plackett-Luce sampler: each voter builds a ranking by repeatedly drawing the
    next candidate among those remaining with probability ∝ its quality weight."""
    w = np.maximum(weights, 1e-12)
    rankings: List[List[str]] = []
    for _ in range(num_voters):
        remaining = list(range(len(names)))
        order: List[str] = []
        while remaining:
            ww = w[remaining]
            pick = int(rng.choice(remaining, p=ww / ww.sum()))
            order.append(names[pick])
            remaining.remove(pick)
        rankings.append(order)
    return rankings


def plackett_luce_profile(
    names: List[str], num_voters: int, quality: float, seed: int
) -> UtilityMatrix:
    """Plackett-Luce: candidates have fixed 'qualities' and voters rank them noisily
    in proportion. `quality` ≥ 0 is the gradient: 0 → all equal (≈ IC), larger →
    the first-listed candidates dominate. Quality of candidate i = (m−i)^quality."""
    m = len(names)
    w = np.arange(m, 0, -1, dtype=float) ** max(quality, 0.0)
    rng = np.random.default_rng(seed)
    return _utils_from_rankings(_pl_rankings(names, num_voters, w, rng), names)


def didi_profile(
    names: List[str], num_voters: int, concentration: float, seed: int
) -> UtilityMatrix:
    """Dirichlet (DiDi): like Plackett-Luce, but the candidate qualities are
    themselves drawn once from a Dirichlet distribution — higher `concentration`
    correlates voters (a shared, sharper quality vector)."""
    m = len(names)
    rng = np.random.default_rng(seed)
    base = np.linspace(2.0, 1.0, m) * max(concentration, 1e-6)
    q = np.maximum(rng.dirichlet(base), 1e-12)
    return _utils_from_rankings(_pl_rankings(names, num_voters, q, rng), names)


def stratification_profile(
    names: List[str], num_voters: int, weight: float, seed: int
) -> UtilityMatrix:
    """Stratification: candidates split into an upper tier (preferred by everyone)
    and a lower tier; each voter ranks randomly *within* each tier. `weight` ∈ (0,1)
    is the upper-tier share."""
    m = len(names)
    k = max(1, min(m - 1, round(weight * m)))
    upper, lower = names[:k], names[k:]
    rng = np.random.default_rng(seed)
    rankings = [
        list(rng.permutation(upper)) + list(rng.permutation(lower))
        for _ in range(num_voters)
    ]
    return _utils_from_rankings(rankings, names)


def handcrafted_profile(matrix_in: List[List[float]], names: List[str]) -> UtilityMatrix:
    """Accept a directly-supplied utility matrix (rows = voters, cols = candidates,
    aligned with `names`). Builds exact paradoxes by hand."""
    matrix: UtilityMatrix = {
        i: {names[j]: row[j] for j in range(len(names))}
        for i, row in enumerate(matrix_in)
    }
    return matrix


# ── Ballot projection (frontier FA-1) ────────────────────────────────────────
#
# The BALLOT (how a voter may express) is half the design space, separate from
# the counting rule. project_ballot() converts each voter's underlying utility
# vector into the ballot the rule actually sees — information is LOST on
# purpose, and that loss can flip winners at equal counting rule.
#
# Stated conventions:
#  · per-voter utilities are min-max normalised to [0,1] before projection;
#  · approve marks candidates at ≥ 0.5;
#  · rank_truncated keeps the top-k (top = 1.0 … k-th = 1/k), the rest at 0 —
#    methods needing a total order see those ties in an order drawn per voter
#    (tie_lot.ranking: never the listing order, #662);
#  · score/grade quantise to L levels; cumulative spreads a 10-point budget
#    proportionally to positive utilities.

BALLOT_TYPES = (
    "full", "choose_one", "approve", "rank_full", "rank_truncated",
    "score", "grade", "cumulative",
)

# Method slugs (compare_all_methods keys) that need CARDINAL intensity.
_CARDINAL_METHODS = {
    "cumulative", "evaluative", "majority_judgment", "maximin",
    "mean_median_hybrid", "median_voting", "nash", "quadratic",
    "simple_score", "star_voting", "variance_based",
}
_ORDINAL_METHODS = {
    "anti_plurality", "baldwin", "benham", "black", "borda", "bucklin",
    "coombs", "copeland", "dowdall", "irv", "kemeny_young", "minimax",
    "nanson", "plurality", "ranked_pairs", "random_ballot", "raynaud",
    "river", "schulze", "smith_irv", "split_cycle", "two_round",
}
_ALL_METHODS = _CARDINAL_METHODS | _ORDINAL_METHODS | {"approval"}


def compatible_methods(ballot_type: str) -> set[str]:
    """Which counting rules can HONESTLY run on this ballot's information."""
    if ballot_type in ("full", "score", "grade", "cumulative"):
        return _ALL_METHODS.copy()
    if ballot_type in ("rank_full", "rank_truncated"):
        return _ORDINAL_METHODS.copy()
    if ballot_type == "approve":
        return {"approval"}
    if ballot_type == "choose_one":
        # Random ballot needs only each voter's single top choice.
        return {"plurality", "two_round", "random_ballot"}
    return _ALL_METHODS.copy()


def _normalise_row(utils: Dict[str, float]) -> Dict[str, float]:
    vals = list(utils.values())
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    return {n: (u - lo) / span for n, u in utils.items()}


def project_ballot(
    matrix: UtilityMatrix,
    names: List[str],
    ballot_type: str,
    truncate_at: Optional[int] = None,
    score_levels: int = 6,
) -> UtilityMatrix:
    """Project true utilities onto the expressed ballot (as an effective
    utility matrix consumable by compare_all_methods unchanged).

    "full" is normalised per voter to [0, 1] like every other type (and the
    client's computeScores): raw -distance utilities, all <= 0, made every
    score rule tie and elect the first-listed candidate."""
    if ballot_type == "full":
        return {vid: _normalise_row(utils) for vid, utils in matrix.items()}
    k = max(1, min(len(names), truncate_at or 3))
    levels = max(2, min(10, score_levels))
    out: UtilityMatrix = {}
    for vid, utils in matrix.items():
        norm = _normalise_row(utils)
        ranked = tie_lot.ranking(names, norm.__getitem__, vid)
        if ballot_type == "choose_one":
            out[vid] = {n: (1.0 if n == ranked[0] else 0.0) for n in names}
        elif ballot_type == "approve":
            out[vid] = {n: (1.0 if norm[n] >= 0.5 else 0.0) for n in names}
        elif ballot_type == "rank_full":
            m = len(names)
            pos = {n: i for i, n in enumerate(ranked)}
            out[vid] = {n: (m - 1 - pos[n]) / max(1, m - 1) for n in names}
        elif ballot_type == "rank_truncated":
            top = ranked[:k]
            out[vid] = {
                n: ((k - top.index(n)) / k if n in top else 0.0) for n in names
            }
        elif ballot_type in ("score", "grade"):
            lv = 7 if ballot_type == "grade" else levels
            out[vid] = {n: round(norm[n] * (lv - 1)) / (lv - 1) for n in names}
        elif ballot_type == "cumulative":
            budget = 10.0
            total = sum(norm.values()) or 1.0
            out[vid] = {n: round(budget * norm[n] / total) / budget for n in names}
        else:
            raise ValueError(f"unknown ballot type: {ballot_type}")
    return out


def ballot_metrics(
    ballot_type: str, m: int, truncate_at: Optional[int] = None, score_levels: int = 6
) -> Dict[str, float]:
    """Expressiveness (bits a ballot can carry) vs cognitive load (decisions it
    demands), both normalised to [0,1]. Stated conventions, not measurements."""
    k = max(1, min(m, truncate_at or 3))
    lv = 7 if ballot_type == "grade" else max(2, min(10, score_levels))
    log2 = math.log2

    def perm_bits(n: int, r: int) -> float:  # log2(n!/(n-r)!)
        return sum(log2(n - i) for i in range(r))

    bits = {
        "full":           m * log2(101),
        "choose_one":     log2(max(2, m)),
        "approve":        float(m),
        "rank_full":      perm_bits(m, m),
        "rank_truncated": perm_bits(m, k),
        "score":          m * log2(lv),
        "grade":          m * log2(7),
        "cumulative":     m * log2(11),
    }[ballot_type]
    load = {
        "full":           3.0 * m,
        "choose_one":     1.0 * m,        # scan for your favourite, one mark
        "approve":        2.0 * m,        # one threshold decision per candidate
        "rank_full":      m * max(1.0, log2(max(2, m))) + m,
        "rank_truncated": m + k * max(1.0, log2(max(2, k))),
        "score":          3.0 * m,        # calibrate each on the scale
        "grade":          3.0 * m,
        "cumulative":     4.0 * m,        # budget juggling on top
    }[ballot_type]
    return {
        "expressiveness": round(min(1.0, bits / (m * log2(101))), 4),
        "cognitive_load": round(min(1.0, load / (4.0 * m)), 4),
    }


# ── Turnout / abstention (electorate-realism layer) ──────────────────────────


def turnout_mask(
    voter_pts: np.ndarray, cand_pts: np.ndarray, model: str, intensity: float
) -> np.ndarray:
    """Boolean mask of voters who actually vote, under Downsian abstention.

    alienation  — abstain if the nearest candidate is beyond a shrinking radius
                  ("none of these represent me").
    indifference— abstain if the top-two candidates are within a growing margin
                  ("no real stake").
    `intensity` ∈ [0,1] dials how readily voters abstain. Never empties the
    electorate (caller falls back to full turnout if <2 remain).
    """
    n = voter_pts.shape[0]
    if model == "full" or intensity <= 0 or 0 in (cand_pts.shape[0], n):
        return np.ones(n, dtype=bool)
    k = float(min(max(intensity, 0.0), 1.0))
    d = np.linalg.norm(voter_pts[:, None, :] - cand_pts[None, :, :], axis=2)
    d.sort(axis=1)
    if model == "alienation":
        radius = (1.0 - k) * 1.5 + 0.2
        mask = d[:, 0] <= radius
    elif model == "indifference":
        margin = k * 0.4
        mask = (d.shape[1] < 2) | (d[:, 1] - d[:, 0] > margin)
    else:
        return np.ones(n, dtype=bool)
    return mask if int(mask.sum()) >= 2 else np.ones(n, dtype=bool)


# ── Behaviour transform ──────────────────────────────────────────────────────


def _frontrunners(matrix: UtilityMatrix, names: List[str]) -> Tuple[str, str]:
    """Top-2 candidates by mean utility (a Borda-ish proxy for 'who's viable')."""
    totals = {n: 0.0 for n in names}
    for utils in matrix.values():
        for n in names:
            totals[n] += utils[n]
    # A tie for a place by the lot, at seed 0 like the rest of this engine.
    first = tie_lot.best(names, totals.__getitem__)
    # `or names`: nothing stops a request naming every candidate the same.
    return first, tie_lot.best([n for n in names if n != first] or names, totals.__getitem__)


def apply_behavior(
    matrix: UtilityMatrix, names: List[str], behavior: str, seed: int
) -> UtilityMatrix:
    """Transform sincere utilities by voter behaviour.

    - sincere: identity.
    - strategic: Duverger-style compression onto the two frontrunners — each voter
      pushes their preferred frontrunner to the top and the other to the bottom,
      modelling desertion of non-viable favourites. A transparent heuristic, not a
      method-specific Nash equilibrium.
    - mixed: apply the strategic transform to a random ~50% of voters.
    """
    if behavior == "sincere" or len(names) < 2:
        return matrix
    f1, f2 = _frontrunners(matrix, names)
    rng = np.random.default_rng(seed)
    out: UtilityMatrix = {}
    for vid, utils in matrix.items():
        act = behavior == "strategic" or (behavior == "mixed" and rng.random() < 0.5)
        if not act:
            out[vid] = utils
            continue
        # Swap, don't overwrite: setting the frontrunner to exactly the top value
        # tied it with the sincere favourite still holding it, and the ballot
        # builder then broke that invented tie by listing order.
        new = utils.copy()
        pref, other = (f1, f2) if utils[f1] >= utils[f2] else (f2, f1)
        # `end` of the voter's own ranking: their top, then their bottom. Two tied holders
        # are told apart by the voter's lot, not by the listing.
        for cand, end in ((pref, 0), (other, -1)):
            holder = tie_lot.ranking(new, new.__getitem__, vid)[end]
            new[cand], new[holder] = new[holder], new[cand]
        out[vid] = new
    return out


# ── Diagnostics ──────────────────────────────────────────────────────────────


def condorcet_winner(matrix: UtilityMatrix, names: List[str]) -> Optional[str]:
    """Return the Condorcet winner (beats every other in pairwise majority) or None
    if a cycle / tie leaves none."""
    n = len(names)
    voters = list(matrix.values())
    for a in names:
        wins_all = True
        for b in names:
            if a == b:
                continue
            a_better = sum(1 for u in voters if u[a] > u[b])
            b_better = sum(1 for u in voters if u[b] > u[a])
            if a_better <= b_better:
                wins_all = False
                break
        if wins_all:
            return a
    _ = n
    return None


def cycle_rate(
    source: str,
    names: List[str],
    num_voters: int,
    source_params: Dict[str, float],
    seed: int,
    replications: int = 120,
) -> float:
    """Fraction of re-generated profiles with NO Condorcet winner — the
    paradox/cycle rate. The robustness read-out that separates a structural
    property from a hand-picked artifact. Spatial profiles need candidate points,
    so this only varies the statistical-culture sources (spatial cycle rate is
    reported as 0 for ≤3 candidates where the median makes cycles rare)."""
    if source == "handcrafted":
        return 0.0
    cycles = 0
    for r in range(replications):
        s = seed + r * 7919
        if source == "impartial":
            m = impartial_culture_profile(names, num_voters, s)
        elif source == "iac":
            m = iac_profile(names, num_voters, s)
        elif source == "mallows":
            m = mallows_profile(names, num_voters, source_params.get("phi", 0.6), s)
        elif source == "urn":
            m = polya_urn_profile(names, num_voters, source_params.get("alpha", 1.0), s)
        elif source == "plackett_luce":
            m = plackett_luce_profile(names, num_voters, source_params.get("quality", 1.0), s)
        elif source == "didi":
            m = didi_profile(names, num_voters, source_params.get("concentration", 1.0), s)
        elif source == "stratification":
            m = stratification_profile(names, num_voters, source_params.get("weight", 0.5), s)
        else:
            return 0.0
        if condorcet_winner(m, names) is None:
            cycles += 1
    return round(cycles / replications, 4)


def _spatial_has_condorcet(
    cand_pts: np.ndarray, voter_pts: np.ndarray, valences: np.ndarray
) -> bool:
    """True iff some candidate beats every other in pairwise majority, where each
    voter's utility is −distance + the candidate's valence."""
    m = cand_pts.shape[0]
    dist = np.linalg.norm(voter_pts[:, None, :] - cand_pts[None, :, :], axis=2) - valences  # V×M
    for a in range(m):
        wins_all = True
        for b in range(m):
            if a == b:
                continue
            a_better = int(np.sum(dist[:, a] < dist[:, b]))
            b_better = int(np.sum(dist[:, b] < dist[:, a]))
            if a_better <= b_better:
                wins_all = False
                break
        if wins_all:
            return True
    return False


def spatial_cycle_rate(
    candidates: List[Dict[str, Any]],
    electorate: Dict[str, Any],
    num_voters: int,
    seed: int,
    dims: int = 2,
    replications: int = 120,
    valence: bool = False,
) -> float:
    """Real spatial paradox rate for a COMPOSED electorate.

    Re-samples the community mixture `replications` times and reports the fraction
    of electorates with no Condorcet winner. A single-peaked (unimodal) electorate
    keeps this ≈0 (median-voter theorem), but a multimodal mixture in ≥2D with ≥3
    candidates can manufacture genuine majority cycles — so the read-out finally
    *moves* with the electorate's shape instead of being pinned at 0."""
    comms = [c for c in (electorate.get("communities") or []) if float(c.get("weight", 0.0)) > 0.0]
    if not comms:
        return 0.0
    axes = _AXES[:dims]
    cand_pts = np.array(
        [[float(c.get(ax, 0.0)) for ax in axes] for c in candidates], dtype=float
    )
    valences = _valences(candidates, valence)
    rho = float(electorate.get("correlation", 0.0))
    noise = float(electorate.get("noise", 0.0))
    cycles = 0
    for r in range(replications):
        pts = community_voters(comms, rho, noise, num_voters, seed + r * 7919, dims)
        if pts.shape[0] < 2:
            continue
        if not _spatial_has_condorcet(cand_pts, pts, valences):
            cycles += 1
    return round(cycles / replications, 4)


def pca_embed_2d(matrix: UtilityMatrix, num_points: int) -> np.ndarray:
    """Project per-voter utility vectors to 2D via PCA so non-spatial profiles can
    still render on the map. `num_points` voters returned as an (n, 2) array."""
    rows = np.array([list(matrix[i].values()) for i in range(num_points)], dtype=float)
    if rows.shape[0] < 2 or rows.shape[1] < 2:
        return np.zeros((num_points, 2), dtype=float)
    centered = rows - rows.mean(axis=0)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    coords = centered @ orient_axes(vt[:2]).T
    # Normalise into roughly [-1, 1] for display.
    span = np.abs(coords).max() or 1.0
    return np.asarray(coords / span)


def candidate_centroids(
    matrix: UtilityMatrix, names: List[str], voter_xy: List[List[float]]
) -> List[List[float]]:
    """Biplot markers for a non-spatial profile: place each candidate at the
    utility-weighted centroid of the voters in the display plane, so candidates and
    voters share one coordinate frame even though no candidate geometry was given."""
    pts = np.asarray(voter_xy, dtype=float)
    n = pts.shape[0]
    out: List[List[float]] = []
    for name in names:
        w = np.array([max(0.0, matrix[i][name]) for i in range(n)], dtype=float)
        s = float(w.sum())
        out.append((w @ pts / s).tolist() if s > 1e-9 and n else [0.0, 0.0])
    return out


# ── Top-level builder ─────────────────────────────────────────────────────────


def build_profile(
    source: str,
    candidates: List[Dict[str, Any]],
    num_voters: int,
    dims: int,
    valence: bool,
    behavior: str,
    source_params: Dict[str, float],
    seed: int,
    handcrafted_matrix: Optional[List[List[float]]] = None,
    turnout_model: str = "full",
    turnout_intensity: float = 0.0,
    electorate: Optional[Dict[str, Any]] = None,
    voters: Optional[List[Dict[str, float]]] = None,
) -> Dict[str, Any]:
    """Build a profile from the chosen source, apply the behaviour transform, and
    return the utility matrix plus a 2D display embedding and the candidate names.

    A composed `electorate` only affects the spatial source (the map); the
    statistical cultures keep their own samplers. Nor do the client's `voters`.

    Returns: {matrix, names, display_points (n×2), candidate_points (m×2 | None)}.
    """
    candidate_points: Optional[List[List[float]]] = None

    # Single-peaked = the spatial model collapsed to one axis (Black's theorem:
    # a Condorcet winner always exists), so candidates keep a position. Sent voters
    # keep the dimensions of the map they are shown on.
    if source == "single_peaked" and not voters:
        dims = 1

    if source in ("spatial", "single_peaked"):
        matrix, voter_pts, cand_pts, names = spatial_profile(
            candidates, num_voters, dims, valence, seed,
            turnout_model, turnout_intensity, electorate, voters,
        )
        num_voters = voter_pts.shape[0]
        display = voter_pts[:, :2] if dims >= 2 else np.column_stack(
            [voter_pts[:, 0], np.zeros(num_voters)]
        )
        candidate_points = (
            cand_pts[:, :2].tolist()
            if dims >= 2
            else [[float(p[0]), 0.0] for p in cand_pts]
        )
    else:
        names = [str(c["name"]) for c in candidates]
        if source == "impartial":
            matrix = impartial_culture_profile(names, num_voters, seed)
        elif source == "iac":
            matrix = iac_profile(names, num_voters, seed)
        elif source == "mallows":
            matrix = mallows_profile(names, num_voters, source_params.get("phi", 0.6), seed)
        elif source == "urn":
            matrix = polya_urn_profile(names, num_voters, source_params.get("alpha", 1.0), seed)
        elif source == "plackett_luce":
            matrix = plackett_luce_profile(names, num_voters, source_params.get("quality", 1.0), seed)
        elif source == "didi":
            matrix = didi_profile(names, num_voters, source_params.get("concentration", 1.0), seed)
        elif source == "stratification":
            matrix = stratification_profile(names, num_voters, source_params.get("weight", 0.5), seed)
        elif source == "handcrafted":
            if not handcrafted_matrix:
                raise ValueError("handcrafted source requires a non-empty matrix")
            matrix = handcrafted_profile(handcrafted_matrix, names)
            num_voters = len(handcrafted_matrix)
        else:
            raise ValueError(f"unknown preference source: {source}")
        display = pca_embed_2d(matrix, num_voters)
        # Biplot: a same-frame position for each candidate (non-spatial profiles
        # have no given geometry, so the map shows the emergent structure).
        candidate_points = candidate_centroids(matrix, names, display.tolist())

    matrix = apply_behavior(matrix, names, behavior, seed)

    return {
        "matrix": matrix,
        "names": names,
        "display_points": np.asarray(display, dtype=float).tolist(),
        "candidate_points": candidate_points,
    }
