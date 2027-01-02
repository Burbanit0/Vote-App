"""
simulation_compare.py — Method-comparison endpoints.

Serves SimulationComparePage (/simulation/compare) tabs:
Winner Matrix, Metrics, Strategic Impact, Condorcet Matrix,
Arrow Criteria, Sensitivity.

All endpoints use the spatial utility pipeline.

Phase 4.5.a.7: the request logic lives in framework-agnostic `_*_worker`
functions (return `(body, status)`) so the FastAPI sibling
(api/routes/simulations.py) can reuse it. The Flask routes below are thin
delegates kept as a rollback target.
"""
import random
from itertools import chain
from math import factorial, sqrt
from statistics import fmean, stdev
from typing import Any, Dict, List, Optional, Tuple





from api.engine.utils.demographic_data import _seeded_rng_pair, unseeded_rng_pair
from api.engine.utils.simulation_voting_utils import calculate_utility, create_candidate, create_voter
from api.engine.utils.tie_lot import best, draw, ranking
from api.domain.election.workers_playground import _assembly_voters
from api.engine.constants import DEFAULT_ISSUES, ECONOMY_ISSUES, ENV_ISSUES, SOCIAL_ISSUES
from api.engine.utils.error_handling import log_and_error_response
from api.engine.utils.profile_engine import spatial_profile
from api.engine.utils.logger import get_logger
from api.engine.utils.simulation_ranked_utils import (
    _pairwise_wins,
    get_plurality_winner,
    get_schulze_winner,
)

log = get_logger(__name__)



# ── /simulations/compare ────────────────────────────────────────────────────





# ── /simulations/strategic-impact ───────────────────────────────────────────





# ── /simulations/condorcet-matrix ───────────────────────────────────────────





# ── /simulations/sensitivity ────────────────────────────────────────────────





# ── /simulations/arrow-criteria ─────────────────────────────────────────────





# ── /simulations/scenario ─────────────────────────────────────────────────





# ── /simulations/manipulability ──────────────────────────────────────────────

_MANIPULABILITY_METHODS = [
    "plurality", "borda", "irv", "two_round", "approval",
    "schulze", "coombs", "bucklin", "minimax",
]

#: Map positions for a caller who sends none: the playground's three default candidates, then
#: five more spread around them.
_DEFAULT_POSITIONS = [
    (-0.5, -0.2), (0.5, 0.2), (0.0, 0.3), (-0.7, 0.5),
    (0.7, -0.5), (0.2, -0.6), (-0.2, 0.7), (0.9, 0.1),
]

#: Elections one request averages: as many as its size allows, within these two.
_MIN_ELECTIONS, _MAX_ELECTIONS = 5, 300
#: Work one request may spend, in candidates² x voters x distinct ballots searched. One unit
#: takes 1 to 2.5 µs (measured, 2 to 8 candidates), so about 5 to 12 s where the budget binds.
_WORK_BUDGET = 5_000_000


def _elections_for(num_candidates: int, num_voters: int, tested: int) -> int:
    """Fixed by the request's size, not by the clock: the same seed gives the same figures."""
    distinct = min(tested, factorial(num_candidates))
    fits = _WORK_BUDGET // (num_candidates**2 * num_voters * distinct)
    return max(_MIN_ELECTIONS, min(_MAX_ELECTIONS, fits))


def _t95(elections: int) -> float:
    """Student's 95 % factor for that many elections (its series in 1/df; 2.73 for 2.78 at 5)."""
    df = elections - 1
    return 1.96 + 2.37 / df + 2.82 / df**2


def _groups(rates: Dict[str, list[float]]) -> Dict[str, int]:
    """Splits the methods into groups the elections separate; 1 has the lowest averages.

    Two methods differ when the mean of their election-by-election gap is beyond its 95 %
    interval. A new group starts only where every method below differs from every method
    above, so two that do not differ always share one. The converse does not hold: one group
    may hold two methods that differ, linked by a third that differs from neither.
    """
    def differ(a: str, b: str) -> bool:
        gaps = [y - x for x, y in zip(rates[a], rates[b])]
        return abs(fmean(gaps)) > _t95(len(gaps)) * stdev(gaps) / sqrt(len(gaps))

    order = sorted(rates, key=lambda m: fmean(rates[m]))
    group, groups = 1, {}
    for i, method in enumerate(order):
        if i and all(differ(a, b) for a in order[:i] for b in order[i:]):
            group += 1
        groups[method] = group
    return groups


def _manipulability_worker(params: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """
    Estimate the Gibbard-Satterthwaite manipulability index for multiple
    voting methods, averaged over many synthetic elections. `params` carries the (string or
    typed) query parameters: num_candidates, num_voters, num_trials, ideology,
    methods, and optionally seed and candidate_x / candidate_y (map positions,
    which then set the number of candidates).

    `num_trials` is the number of voters tried in each election. The number of elections
    follows from the size of the request (`_elections_for`).

    Each electorate is the parliament views' own (`_assembly_voters`: centrist,
    polarized, or a wide cloud for any other ideology) on the spatial model, each
    voter ranking the candidates by distance.
    """
    try:
        num_candidates  = max(2, min(8,    int(params.get("num_candidates", 4))))
        num_voters      = max(50, min(500,  int(params.get("num_voters",     500))))
        num_trials_arg  = max(10, min(50,   int(params.get("num_trials",     10))))
        ideology_dist   = params.get("ideology", "random") or "random"
        methods_arg     = params.get("methods", "all") or "all"
        seed            = params.get("seed")
        xs, ys          = params.get("candidate_x"), params.get("candidate_y")
    except (TypeError, ValueError) as e:
        return {"error": f"Invalid query parameter: {e}"}, 400

    if xs or ys:
        if len(xs or ()) != len(ys or ()):
            return {"error": "candidate_x and candidate_y must have the same length"}, 400
        positions = list(zip(xs or (), ys or ()))
        num_candidates = len(positions)
    else:
        positions = _DEFAULT_POSITIONS[:num_candidates]

    # ── Build synthetic population ─────────────────────────────────────────
    _NAMES = ["Alice", "Bob", "Carol", "Dave", "Eve", "Frank", "Grace", "Hugo"]
    candidate_names = _NAMES[:num_candidates]

    # Without a seed: random either way, but from its own pair.
    rng = unseeded_rng_pair()[0] if seed is None else _seeded_rng_pair(int(seed))[0]
    specs = [{"name": n, "x": x, "y": y} for n, (x, y) in zip(candidate_names, positions)]

    def _election(election_seed: int) -> list[list[str]]:
        """The sincere rankings of one drawn electorate."""
        points = _assembly_voters(num_voters, election_seed, ideology_dist)
        utilities = spatial_profile(
            specs, num_voters, 2, False, election_seed,
            voters=[{"x": float(x), "y": float(y)} for x, y in points],
        )[0]
        return [ranking(candidate_names, utilities[i].__getitem__, i) for i in utilities]

    # ── Select methods ─────────────────────────────────────────────────────
    if str(methods_arg).strip().lower() == "all":
        target_methods = _MANIPULABILITY_METHODS
    else:
        # Once each: a method named twice would gather both runs' figures.
        target_methods = list(dict.fromkeys(m.strip() for m in str(methods_arg).split(",") if m.strip()))
        if not target_methods:
            return {"error": "No valid methods specified"}, 400

    # ── Compute manipulability per method ──────────────────────────────────
    from api.engine.utils.gibbard_satterthwaite import compute_manipulability_index

    tested = min(num_trials_arg, num_voters)
    num_elections = _elections_for(num_candidates, num_voters, tested)
    rates: Dict[str, list[float]] = {m: [] for m in target_methods}
    gains = dict.fromkeys(target_methods, 0.0)
    examples: Dict[str, list[Any]] = {m: [] for m in target_methods}
    errors: Dict[str, str] = {}

    for _ in range(num_elections):
        # One seed per election for every method: they are scored on the same electorates
        # and the same tried voters, so they can be compared election by election.
        election_seed = rng.randrange(2**32)
        try:
            rankings = _election(election_seed)
        except Exception as exc:
            return log_and_error_response(
                log, "simulation.manipulability.population_build_failed",
                {"error": f"Population build failed: {exc}"},
            )
        for method in target_methods:
            if method in errors:
                continue
            try:
                result = compute_manipulability_index(method, rankings, num_trials=tested,
                                                      rng=random.Random(election_seed))
                if "error" in result:
                    errors[method] = result["error"]
                    continue
                rates[method].append(100 * result["num_manipulators"] / result["num_sampled"])
                gains[method] += result["average_gain"] * result["num_manipulators"]
                examples[method] += result["examples"][:3 - len(examples[method])]
            except Exception as exc:
                log.warning("simulation.manipulability.method_failed", method=method, exc_info=True)
                errors[method] = str(exc)

    groups = _groups({m: r for m, r in rates.items() if m not in errors})
    results: list[Dict[str, Any]] = []
    for method in target_methods:
        if method in errors:
            results.append({
                "method": method, "manipulability_rate": None, "margin": None, "group": None,
                "num_elections_with_gain": 0, "average_gain": 0.0, "num_manipulators": 0,
                "num_sampled": 0, "examples": [], "error": errors[method],
            })
            continue
        r = rates[method]
        manipulators = round(sum(r) * tested / 100)
        results.append({
            "method": method,
            "manipulability_rate": round(fmean(r), 2),
            # Half-width of the 95 % interval around the average.
            "margin": round(_t95(len(r)) * stdev(r) / sqrt(len(r)), 2),
            "group": groups[method],
            "num_elections_with_gain": sum(x > 0 for x in r),
            "average_gain": round(gains[method] / manipulators, 3) if manipulators else 0.0,
            "num_manipulators": manipulators,
            "num_sampled": tested * len(r),
            "examples": examples[method],
        })

    # By group, lowest first, the unknown ones last; inside a group the order asked for,
    # which ranks nothing.
    results.sort(key=lambda r: (r["group"] is None, r["group"] or 0))

    return {
        "num_candidates": num_candidates,
        "num_voters":     num_voters,
        "ideology":       ideology_dist,
        "num_trials":     tested,
        "num_elections":  num_elections,
        "results":        results,
    }, 200


# ── Vote-steps (step-by-step counting animation) ──────────────────────────────

_VOTE_STEPS_METHODS = {"irv", "borda", "plurality", "schulze", "approval"}
_PARTY_CYCLE_STEPS  = ("Green", "Conservative", "Liberal", "Independent")


def _irv_steps(
    rankings: list[list[str]], n_voters: int, *, seed: object = 0
) -> list[dict[str, Any]]:
    """
    Return a list of round dicts for IRV animation.

    Each non-final round:
        { "round": N, "scores": {name: pct}, "eliminated": name|null, "transfers": {name: pct}|null }
    Final round:
        { "round": N, "winner": name }   (a dead tie is drawn by lot, as in get_irv_winner)

    The "eliminated" / "transfers" fields on round N describe what happened
    at the *end of round N-1* (i.e. why the scores changed from N-1 to N).
    """
    from collections import Counter

    rounds: list[dict[str, Any]] = []
    active: set[str]             = set(chain.from_iterable(rankings))
    last_eliminated: Optional[str]                  = None
    last_transfers:  Optional[dict[str, float]]     = None

    while True:
        # Every surviving candidate starts at 0, as in get_irv_winner, so one
        # with no first preferences is eliminated rather than protected.
        counts: Counter[str] = Counter({c: 0 for c in active})
        for r in rankings:
            for c in r:
                if c in active:
                    counts[c] += 1
                    break

        total = sum(counts.values()) or 1
        scores = {c: round(counts.get(c, 0) / total, 4) for c in sorted(active)}
        rnum = len(rounds) + 1

        # Majority winner?
        winner = next((c for c, v in counts.items() if v * 2 > total), None)
        if winner or len(active) == 1:
            winner = winner or next(iter(active))
            rounds.extend((
                {"round": rnum, "scores": scores,
                 "eliminated": last_eliminated, "transfers": last_transfers},
                {"round": rnum + 1, "winner": winner},
            ))
            break

        # Eliminate ALL candidates at the minimum count at once, as get_irv_winner does.
        min_c = min(counts.values())
        eliminated_set = {c for c, v in counts.items() if v == min_c}

        # Compute vote transfers: voters whose top active choice was eliminated
        # transfer to their next non-eliminated preference.
        transfers: Counter[str] = Counter()
        new_active = active - eliminated_set
        for r in rankings:
            active_r = [c for c in r if c in active]
            if active_r and active_r[0] in eliminated_set:
                rest = [c for c in active_r if c not in eliminated_set]
                if rest:
                    transfers[rest[0]] += 1
        transfer_pct = {c: round(v / n_voters, 4) for c, v in transfers.items()} if transfers else None

        # Display label: sorted list of eliminated names joined by " + "
        elim_label = " + ".join(sorted(eliminated_set))

        rounds.append({"round": rnum, "scores": scores,
                       "eliminated": last_eliminated, "transfers": last_transfers})
        active = new_active
        last_eliminated = elim_label
        last_transfers  = transfer_pct

        # Every remaining candidate tied for last: the lot draws among them, as in
        # get_irv_winner (this used to crown the alphabetically first of them).
        if not active:
            rounds.append({"round": rnum + 1, "winner": str(draw(eliminated_set, seed))})
            break

    return rounds


def _borda_steps(
    rankings: list[list[str]], *, seed: object = 0
) -> tuple[list[dict[str, Any]], Optional[str]]:
    """Return (steps_list, winner) for Borda animation (one step per rank)."""
    all_candidates = sorted(set(chain.from_iterable(rankings)))
    n = max((len(r) for r in rankings), default=0)
    cumulative: dict[str, int] = {c: 0 for c in all_candidates}
    steps: list[dict[str, Any]] = []

    for rank_idx in range(n):
        points = len(all_candidates) - 1 - rank_idx  # by the field, as get_borda_winner
        for r in rankings:
            if rank_idx < len(r):
                cumulative[r[rank_idx]] += points
        steps.append({
            "rank":           rank_idx + 1,
            "points_awarded": points,
            "tally":          cumulative.copy(),
        })

    # The engine's winner: the highest total, a tie drawn by lot (as get_borda_winner).
    winner: Optional[str] = str(best(cumulative, cumulative.__getitem__, seed)) if cumulative else None
    return steps, winner


def _schulze_matrices(
    rankings: list[list[str]],
    candidate_names: list[str],
    *,
    seed: object = 0,
) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]], Optional[str]]:
    """Return (duel_pct, path_pct, winner) for Schulze animation."""
    from itertools import permutations

    n       = len(rankings) or 1
    cands   = candidate_names

    wins = _pairwise_wins(rankings)  # the engine's own duel count
    pref: dict[str, dict[str, int]] = {
        c1: {c2: wins.get(c1, {}).get(c2, 0) for c2 in cands if c2 != c1} for c1 in cands
    }

    duel_pct = {c1: {c2: round(pref[c1][c2] / n, 4) for c2 in cands if c2 != c1} for c1 in cands}

    # Strongest paths as get_schulze_winner computes them: seed only the winning
    # direction of each duel, then widest-path Floyd-Warshall with the
    # intermediate candidate outermost. This seeded both directions and put the
    # intermediate innermost, so some displayed paths were not Schulze's.
    strength: dict[str, dict[str, int]] = {
        c1: {c2: pref[c1][c2] if pref[c1][c2] > pref[c2][c1] else 0 for c2 in cands if c2 != c1}
        for c1 in cands
    }
    for k in cands:
        for c1, c2 in permutations([c for c in cands if c != k], 2):
            strength[c1][c2] = max(strength[c1][c2], min(strength[c1][k], strength[k][c2]))

    path_pct = {c1: {c2: round(strength[c1][c2] / n, 4) for c2 in cands if c2 != c1} for c1 in cands}

    # The engine's winner, so the animation cannot name another. Counting beat-path
    # wins here disagreed with it on about 1 profile in 20 with a cycle.
    return duel_pct, path_pct, get_schulze_winner(rankings, seed=seed)


def _vote_steps_worker(data: Dict[str, Any]) -> Tuple[Dict[str, Any], int]:
    """
    Per-step intermediate data for animating how a single method counts the
    same set of ballots.
    """
    from collections import Counter

    method        = str(data.get("method",    "plurality")).lower()
    num_voters    = max(10, min(500, int(data.get("num_voters", 100))))
    # Align cap with /api/election/simulate (SINGLE_WINNER_CAP=8) so animation
    # and main endpoints always operate on the SAME set of candidates. Mismatched
    # caps were the root cause of Le Pen / Megret winner divergence on France 2002.
    raw_cands_in  = data.get("candidates", ["Alice", "Bob", "Charlie"])[:8]
    ideology      = str(data.get("ideology",  "random"))
    seed          = int(data.get("seed",       42))

    # Accept either ["name", "name"] or [{"name": ..., "x": ..., "y": ...}, ...]
    # When positions are provided, build candidates from them (same logic as
    # /api/election/simulate) so that animation winners match the main sim.
    raw_cands: List[str]                                = []
    cand_positions: List[Optional[Tuple[float, float]]] = []
    for c in raw_cands_in:
        if isinstance(c, dict):
            raw_cands.append(str(c.get("name", f"Cand{len(raw_cands)}")))
            x = float(c.get("x", 0.0))
            y = float(c.get("y", 0.0))
            cand_positions.append((max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y))))
        else:
            raw_cands.append(str(c))
            cand_positions.append(None)

    if len(raw_cands) < 2:
        return {"error": "At least 2 candidates required"}, 400
    if method not in _VOTE_STEPS_METHODS:
        return {"error": f"method must be one of: {', '.join(sorted(_VOTE_STEPS_METHODS))}"}, 400

    rng, np_rng = _seeded_rng_pair(seed)

    issues     = DEFAULT_ISSUES

    def _build_from_xy(i: int, name: str, x: float, y: float) -> Dict[str, Any]:
        """Mirror /api/election/simulate's _build_candidate_from_xy for consistency."""
        econ_pos = (x + 1) / 2
        soc_pos  = (y + 1) / 2
        env_pos  = 1.0 - econ_pos
        policies = {
            iss: (
                econ_pos if iss in ECONOMY_ISSUES else
                env_pos  if iss in ENV_ISSUES     else
                soc_pos  if iss in SOCIAL_ISSUES  else
                (econ_pos + soc_pos) / 2
            )
            for iss in issues
        }
        return {
            "id":                i,
            "name":              name,
            "party":             _PARTY_CYCLE_STEPS[i % len(_PARTY_CYCLE_STEPS)],
            "party_lean":        x,
            "ideology_position": econ_pos,
            "policies":          policies,
            "charisma":          0.7, "scandals": 0,
            "campaign_funds":    500_000, "experience": 10, "popularity": 0.6,
        }

    candidates = []
    for i, (name, pos) in enumerate(zip(raw_cands, cand_positions)):
        if pos is not None:
            candidates.append(_build_from_xy(i, name, pos[0], pos[1]))
        else:
            candidates.append(create_candidate(
                issues, i, name, _PARTY_CYCLE_STEPS[i % len(_PARTY_CYCLE_STEPS)], rng=rng,
            ))
    voters = [create_voter(issues, i, ideology_distribution=ideology, rng=rng, np_rng=np_rng)
              for i in range(num_voters)]

    cand_names: list[str] = [str(c["name"]) for c in candidates]
    utilities: Dict[Any, Dict[str, float]] = {
        v["id"]: {str(c["name"]): calculate_utility(v, c, issues)["utility"] for c in candidates}
        for v in voters
    }

    # Build rankings without default-argument lambda (mypy-safe closure)
    rankings: list[list[str]] = []
    for v in voters:
        vid = v["id"]
        rankings.append(ranking(cand_names, utilities[vid].__getitem__, vid))

    if method == "irv":
        return {"method": "irv", "rounds": _irv_steps(rankings, num_voters, seed=seed)}, 200

    if method == "borda":
        steps, winner = _borda_steps(rankings, seed=seed)
        return {"method": "borda", "num_candidates": len(cand_names),
                "steps": steps, "winner": winner}, 200

    if method == "plurality":
        fc: Counter[str] = Counter(r[0] for r in rankings if r)
        pct = {c: round(fc.get(c, 0) / num_voters, 4) for c in cand_names}
        return {"method": "plurality", "first_choices": pct, "winner": get_plurality_winner(rankings, seed=seed)}, 200

    if method == "schulze":
        duel, path, winner_s = _schulze_matrices(rankings, cand_names, seed=seed)
        return {"method": "schulze", "duel_matrix": duel,
                "path_matrix": path, "winner": winner_s}, 200

    # approval
    approval: Counter[str] = Counter()
    threshold = 0.5
    for v in voters:
        u = utilities[v["id"]]
        for cname, score in u.items():
            if score >= threshold:
                approval[cname] += 1
    approval_pct = {c: round(approval.get(c, 0) / num_voters, 4) for c in cand_names}
    winner_a: Optional[str] = best(approval_pct, approval_pct.__getitem__, seed) if approval_pct else None
    return {"method": "approval", "threshold_used": threshold,
            "approval_scores": approval_pct, "winner": winner_a}, 200




# ── Ideology map ──────────────────────────────────────────────────────────────

_IDEOLOGY_MAP_PARTIES = ("Green", "Liberal", "Conservative", "Independent")


