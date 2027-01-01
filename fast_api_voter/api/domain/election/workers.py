"""
workers.py — the core election workers.

Divergence, campaign sensitivity, combined effects, interpret, the stepped
pipeline, coalition, districts and primary. The unified /simulate pipeline this
docstring used to describe lives in `election_service.py`; only a two-line
delegator remained here, and nothing imported it.
"""
from __future__ import annotations

import math as _math
import random as _random
from collections import Counter
from operator import itemgetter
from typing import Any, Dict, Mapping, Optional

import numpy as _np

from api.engine.constants import DEFAULT_ISSUES
from api.engine.utils.simulation_voting_utils import calculate_utility, create_voter
from api.engine.utils.demographic_data       import _seeded_rng_pair
from api.engine.utils.simulation_metrics      import compare_all_methods
from api.engine.utils.simulation_ranked_utils import (
    get_plurality_winner,
)
from api.engine.utils.blank_vote_rules        import BlankVoteRule
from api.engine.utils.campaign_dynamics       import simulate_campaign
from api.engine.utils.information_model       import apply_information_asymmetry
from api.engine.utils.cache import cache_result

# Generic helpers extracted to _helpers.py during the incremental split of
# this package. Re-exported under their original private names so the
# 30+ existing call sites in this file continue to work unchanged.
from api.engine.utils.method_registry import winner_from_utilities
from api.engine.utils.simulation_multiwinner_utils import break_tie
from ._helpers import (
    build_candidate_from_xy       as _build_candidate_from_xy,
    inter_method_agreement        as _inter_method_agreement,
    dhondt                        as _dhondt,
    parse_optional_election_configs as _parse_optional_election_configs,
    modal_keys,
    reject_unknown_methods        as _reject_unknown_methods,
    tied_extremes,
)
from ._electorate import (
    _build_base_electorate,
    _run_methods_on_electorate,
    _snapshot_election_winners,
    _apply_blank_contagion,
    elected_winner,
)
from api.engine.utils import tie_lot


# ── Divergence endpoint ───────────────────────────────────────────────────────

def _divergence_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """/divergence — Same electorate, with vs without blank vote."""
    num_voters  = max(10, min(500, int(data.get("num_voters", 200))))
    ideology    = str(data.get("ideology", "random"))
    seed        = int(data.get("seed", 42))
    cand_specs  = data.get("candidates", [
        {"name": "Alice", "x": -0.5, "y": -0.2},
        {"name": "Bob",   "x":  0.5, "y":  0.2},
        {"name": "Carol", "x":  0.0, "y":  0.3},
    ])[:8]

    blank_cfg      = data.get("blank_vote") or {}
    blank_rule_str = str(blank_cfg.get("rule", "symbolic"))
    contagion_cfg  = blank_cfg.get("contagion") or {}
    contagion_on   = bool(contagion_cfg.get("enabled", False))

    if len(cand_specs) < 2:
        return {"error": "At least 2 candidates required"}, 400

    try:
        blank_rule = BlankVoteRule(blank_rule_str)
    except ValueError:
        blank_rule = BlankVoteRule.SYMBOLIC

    # _build_base_electorate() below seeds its own local RNG pair from `seed`
    # (same electorate for both runs) instead of reseeding the shared
    # random/np.random singletons — see election_service.py for why.
    issues = DEFAULT_ISSUES
    candidates, voters, true_utilities, cand_names = _build_base_electorate(
        cand_specs, num_voters, ideology, seed, issues
    )

    # ── Run A: without blank vote ─────────────────────────────────────────
    import copy
    voters_a = copy.deepcopy(voters)
    run_a = _run_methods_on_electorate(
        voters_a, candidates, true_utilities, issues,
        blank_enabled=False, blank_rule=BlankVoteRule.SYMBOLIC, seed=seed,
    )

    # ── Run B: with blank vote (optional contagion) ───────────────────────
    voters_b = copy.deepcopy(voters)

    if contagion_on:
        _apply_blank_contagion(voters_b, contagion_cfg, num_voters, seed)

    run_b = _run_methods_on_electorate(
        voters_b, candidates, true_utilities, issues,
        blank_enabled=True, blank_rule=blank_rule, seed=seed,
    )

    # ── Compute divergence metrics ────────────────────────────────────────
    all_methods   = sorted(run_a["methods"].keys())
    methods_changed: list[str] = []

    for method in all_methods:
        winner_a = run_a["methods"].get(method, {}).get("winner")
        # For run B, compare effective winner (after rule) if available
        winner_b = elected_winner(run_b["methods"].get(method, {}))
        if winner_a != winner_b:
            methods_changed.append(method)

    delta_agreement = round(
        run_b["inter_method_agreement"] - run_a["inter_method_agreement"], 4
    )
    pct_changed = round(
        len(methods_changed) / len(all_methods), 4
    ) if all_methods else 0.0

    return {
        "without_blank": {
            "methods":               run_a["methods"],
            "inter_method_agreement": run_a["inter_method_agreement"],
            "condorcet_winner":      run_a["condorcet_winner"],
        },
        "with_blank": {
            "methods":               run_b["methods"],
            "inter_method_agreement": run_b["inter_method_agreement"],
            "condorcet_winner":      run_b["condorcet_winner"],
            "blank_rate":            run_b["blank_rate"],
        },
        "delta_agreement":     delta_agreement,
        "methods_changed":     methods_changed,
        "pct_methods_changed": pct_changed,
        "blank_rule":          blank_rule_str,
    }, 200


# ── Campaign sensitivity ──────────────────────────────────────────────────────



def _campaign_sensitivity_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """Pure-compute worker for /campaign-sensitivity (multiple snapshots)."""

    num_voters      = max(10, min(200, int(data.get("num_voters",  150))))  # cap for speed
    ideology        = str(data.get("ideology",   "random"))
    seed            = int(data.get("seed",        42))
    cand_specs      = data.get("candidates", [
        {"name": "Alice", "x": -0.5, "y": -0.2},
        {"name": "Bob",   "x":  0.5, "y":  0.2},
        {"name": "Carol", "x":  0.0, "y":  0.3},
    ])[:8]

    campaign_cfg   = data.get("campaign", {}) or {}
    num_days       = max(7,  min(60, int(campaign_cfg.get("num_days",        30))))
    polling_effect = max(0.0, min(1.0, float(campaign_cfg.get("polling_effect", 0.3))))

    blank_cfg      = data.get("blank_vote", {}) or {}
    blank_enabled  = bool(blank_cfg.get("enabled", False))
    blank_rule_str = str(blank_cfg.get("rule", "symbolic"))
    contagion_cfg  = blank_cfg.get("contagion", {}) or {}
    contagion_on   = bool(contagion_cfg.get("enabled", False))

    raw_snaps      = data.get("snapshot_days", [0, 7, 14, 21, 28, "final"])

    if len(cand_specs) < 2:
        return {"error": "At least 2 candidates required"}, 400

    try:
        blank_rule = BlankVoteRule(blank_rule_str)
    except ValueError:
        blank_rule = BlankVoteRule.SYMBOLIC

    # ── Build base electorate (local RNG pair, seeded from `seed`) ─────────
    issues = DEFAULT_ISSUES
    candidates, voters, true_utilities, cand_names = _build_base_electorate(
        cand_specs, num_voters, ideology, seed, issues
    )

    # ── Apply blank-vote contagion once (threshold adjustments) ───────────
    if contagion_on and blank_enabled:
        _apply_blank_contagion(voters, contagion_cfg, num_voters, seed)

    # ── Run campaign to get day-by-day polling shares ─────────────────────
    camp       = simulate_campaign(
        num_candidates=len(candidates),
        num_days=num_days,
        events=[],
        seed=seed,
        names=cand_names,
    )
    daily_scores = camp.get("daily_scores", {})  # {candidate: [pct_day0, …]}

    # Resolve snapshot days (convert "final" → num_days). Clamped on BOTH
    # ends: min() alone only caps the upper bound, so an out-of-range
    # negative day (schema only constrains the type, not the value) stayed
    # negative and reached `shares_list[min(day, ...)]` below as a raw
    # negative index — for a large enough magnitude that overflows CPython's
    # ssize_t, crashing with IndexError instead of wrapping or 400ing
    # (found by Schemathesis, Lot 3).
    resolved: list[int] = [
        num_days if d == "final" else max(0, min(int(d), num_days))
        for d in raw_snaps
    ]
    snapshot_days = sorted(set(resolved))

    # ── Snapshot loop ─────────────────────────────────────────────────────
    snapshots: list[Dict[str, Any]] = []
    for day in snapshot_days:
        # Get polling shares for this specific day
        day_shares: Dict[str, float] = {
            name: s[min(day, len(s) - 1)] / 100.0 for name, s in daily_scores.items()
        }

        # Blend true utilities with day-specific polling shares
        day_utilities: Dict[Any, Dict[str, float]] = {}
        for v in voters:
            day_utilities[v["id"]] = {}
            for c_name in cand_names:
                share   = day_shares.get(c_name, 1.0 / len(cand_names))
                u       = true_utilities[v["id"]][c_name]
                blended = u * (1.0 - polling_effect * 0.4) + share * (polling_effect * 0.4)
                day_utilities[v["id"]][c_name] = max(0.0, min(1.0, blended))

        methods_out = _snapshot_election_winners(
            voters, candidates, day_utilities, issues, blank_enabled, blank_rule, seed,
        )

        snapshots.append({
            "day":                   day,
            "methods":               methods_out,
            "inter_method_agreement": _inter_method_agreement(methods_out),
        })

    # ── Stability metrics ─────────────────────────────────────────────────
    all_methods = sorted(snapshots[0]["methods"].keys()) if snapshots else []
    n_snaps     = len(snapshots)

    method_stability: Dict[str, Any] = {}
    for method in all_methods:
        winners = [elected_winner(s["methods"].get(method, {})) for s in snapshots]
        changes = sum(1 for i in range(1, len(winners)) if winners[i] != winners[i - 1])
        final_w = winners[-1] if winners else None
        score   = round(1.0 - (changes / (n_snaps - 1)), 4) if n_snaps > 1 else 1.0
        method_stability[method] = {
            "winner_changes": changes,
            "final_winner":   final_w,
            "stability_score": score,
        }

    most_stable  = max(method_stability, key=lambda m: method_stability[m]["stability_score"]) \
                   if method_stability else None
    least_stable = min(method_stability, key=lambda m: method_stability[m]["stability_score"]) \
                   if method_stability else None

    return {
        "snapshots":           snapshots,
        "method_stability":    method_stability,
        "most_stable_method":  most_stable,
        "least_stable_method": least_stable,
    }, 200


# ── Combined effects (2³ factorial) ──────────────────────────────────────────

@cache_result("election:combined-effects", ttl_seconds=3600)
def _combined_effects_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """Pure-compute worker for /combined-effects. Runs in a worker thread via
    run_typed so the matrix of 8 simulations doesn't block the event loop.

    Cached via Redis (1h TTL) — the factorial 2³ matrix is fully deterministic,
    so re-running the same input is a guaranteed cache hit.
    """
    import copy
    from api.engine.utils.simulation_ranked_utils import get_condorcet_winner

    num_voters      = max(10, min(200, int(data.get("num_voters",  150))))
    ideology        = str(data.get("ideology",   "random"))
    seed            = int(data.get("seed",        42))
    cand_specs      = data.get("candidates", [
        {"name": "Alice", "x": -0.5, "y": -0.2},
        {"name": "Bob",   "x":  0.5, "y":  0.2},
        {"name": "Carol", "x":  0.0, "y":  0.3},
    ])[:8]

    blank_cfg       = data.get("blank_vote", {}) or {}
    blank_rule_str  = str(blank_cfg.get("rule", "symbolic"))
    contagion_cfg   = blank_cfg.get("contagion", {}) or {}
    contagion_on    = bool(contagion_cfg.get("enabled", False))

    info_cfg        = data.get("information_model", {}) or {}

    campaign_cfg    = data.get("campaign", {}) or {}
    num_days        = max(7,  min(60, int(campaign_cfg.get("num_days",        28))))
    polling_effect  = max(0.0, min(1.0, float(campaign_cfg.get("polling_effect", 0.35))))

    if len(cand_specs) < 2:
        return {"error": "At least 2 candidates required"}, 400

    try:
        blank_rule = BlankVoteRule(blank_rule_str)
    except ValueError:
        blank_rule = BlankVoteRule.SYMBOLIC

    issues = DEFAULT_ISSUES
    candidates, voters, true_utilities, cand_names = _build_base_electorate(
        cand_specs, num_voters, ideology, seed, issues
    )

    # ── Pre-compute campaign-adjusted utilities ────────────────────────────
    camp       = simulate_campaign(
        num_candidates=len(candidates),
        num_days=num_days,
        events=[],
        seed=seed,
        names=cand_names,
    )
    final_shares: Dict[str, float] = {
        name: s[-1] / 100.0 for name, s in camp.get("daily_scores", {}).items()
    }

    campaign_utilities: Dict[Any, Dict[str, float]] = {}
    for v in voters:
        campaign_utilities[v["id"]] = {}
        for c_name in cand_names:
            share   = final_shares.get(c_name, 1.0 / len(cand_names))
            u       = true_utilities[v["id"]][c_name]
            blended = u * (1.0 - polling_effect * 0.4) + share * (polling_effect * 0.4)
            campaign_utilities[v["id"]][c_name] = max(0.0, min(1.0, blended))

    # ── Pre-compute information-adjusted utilities ─────────────────────────
    raw_bias   = info_cfg.get("media_bias", {}) or {}
    media_bias = {
        str(i): float(raw_bias.get(c["name"], 0.0))
        for i, c in enumerate(candidates)
    }
    vseg = info_cfg.get("voter_segments") or {}
    voter_segments = {
        "low_info":    float(vseg.get("low_info",    0.3)),
        "medium_info": float(vseg.get("medium_info", 0.5)),
        "high_info":   float(vseg.get("high_info",   0.2)),
    }

    def _apply_info(
        base: Dict[Any, Dict[str, float]]
    ) -> Dict[Any, Dict[str, float]]:
        mat  = [[base[v["id"]][c["name"]] for c in candidates] for v in voters]
        perc = apply_information_asymmetry(
            mat, media_bias, voter_segments, seed=seed, names=cand_names)
        return {
            v["id"]: {c["name"]: perc[idx][j] for j, c in enumerate(candidates)}
            for idx, v in enumerate(voters)
        }

    info_utilities: Dict[Any, Dict[str, float]]      = _apply_info(true_utilities)
    camp_info_utilities: Dict[Any, Dict[str, float]] = _apply_info(campaign_utilities)

    # ── Pre-compute blank-vote adjusted voters ────────────────────────────
    blank_voters = copy.deepcopy(voters)
    if contagion_on:
        _apply_blank_contagion(blank_voters, contagion_cfg, num_voters, seed)

    # (campaign_on, info_on) → utilities dict
    utility_map: Dict[tuple[bool, bool], Dict[Any, Dict[str, float]]] = {
        (False, False): true_utilities,
        (False, True):  info_utilities,
        (True,  False): campaign_utilities,
        (True,  True):  camp_info_utilities,
    }

    # ── Run 8 combinations ────────────────────────────────────────────────
    combinations: list[Dict[str, Any]] = []

    for blank_on in (False, True):
        for campaign_on_flag in (False, True):
            for info_on in (False, True):
                combo_id = (
                    f"blank={'on' if blank_on else 'off'},"
                    f"campaign={'on' if campaign_on_flag else 'off'},"
                    f"info={'on' if info_on else 'off'}"
                )
                cur_utils  = utility_map[(campaign_on_flag, info_on)]
                cur_voters = blank_voters if blank_on else voters

                methods_out = _snapshot_election_winners(
                    cur_voters, candidates, cur_utils, issues,
                    blank_enabled=blank_on, blank_rule=blank_rule, seed=seed,
                )

                # Condorcet winner from adjusted rankings
                rankings_c: list[list[str]] = [
                    tie_lot.ranking(cand_names, cur_utils[v["id"]].__getitem__, v["id"])
                    for v in cur_voters
                ]
                condorcet_w = get_condorcet_winner(rankings_c)

                pl_md  = methods_out.get("plurality", {})
                pl_win = elected_winner(pl_md)

                combinations.append({
                    "id":                     combo_id,
                    "blank":                  blank_on,
                    "campaign":               campaign_on_flag,
                    "information_model":      info_on,
                    "plurality_winner":       pl_win,
                    "lot_draws":              pl_md.get("lot_draws"),
                    "condorcet_winner":       condorcet_w,
                    "inter_method_agreement": _inter_method_agreement(methods_out),
                    "winner_differs_from_base": False,
                })

    base_winner = combinations[0]["plurality_winner"]
    for combo in combinations:
        combo["winner_differs_from_base"] = combo["plurality_winner"] != base_winner

    # ── Factor impact (agreement delta per factor) ────────────────────────
    def _factor_delta(key: str) -> float:
        on_  = [c["inter_method_agreement"] for c in combinations if     c[key]]
        off_ = [c["inter_method_agreement"] for c in combinations if not c[key]]
        avg_on  = sum(on_)  / len(on_)  if on_  else 0.0
        avg_off = sum(off_) / len(off_) if off_ else 0.0
        return round(avg_on - avg_off, 4)

    factor_deltas: Dict[str, float] = {
        "blank":             _factor_delta("blank"),
        "campaign":          _factor_delta("campaign"),
        "information_model": _factor_delta("information_model"),
    }
    most_disruptive  = min(factor_deltas, key=lambda k: factor_deltas[k])
    least_disruptive = max(factor_deltas, key=lambda k: factor_deltas[k])
    max_disrup_combo = min(
        combinations, key=itemgetter("inter_method_agreement")
    )["id"]

    return {
        "base_winner":                base_winner,
        "combinations":               combinations,
        "factor_deltas":              {k: round(v * 100, 1) for k, v in factor_deltas.items()},
        "most_disruptive_factor":     most_disruptive,
        "least_disruptive_factor":    least_disruptive,
        "max_disruption_combination": max_disrup_combo,
    }, 200


# ── Interpret endpoint ────────────────────────────────────────────────────────

# Translation templates keyed by language
_T: Dict[str, Dict[str, str]] = {
    "fr": {
        "consensus":         "✓ Large consensus : {pct}% des méthodes élisent {winner}.",
        "moderate_diverg":   "⚠ Divergence modérée : {n_groups} vainqueurs différents ({pct}% d'accord).",
        "strong_diverg":     "🚨 Forte divergence : seulement {pct}% des méthodes s'accordent.",
        "no_condorcet":      "Il n'existe pas de vainqueur de Condorcet dans cette configuration : les préférences sont cycliques (paradoxe d'Arrow) et les méthodes ne peuvent pas toutes s'accorder.",
        "condorcet_exists":  "{winner} est le vainqueur de Condorcet — il bat tous les autres candidats en duel direct.",
        "condorcet_spoiler": "Le vainqueur de Condorcet ({cw}) diffère du vainqueur à la pluralité ({pw}) : c'est un effet spoiler classique où la fragmentation du vote défavorise le candidat préféré par la majorité.",
        "high_blank":        "Le vote blanc élevé ({pct}%) fragilise la légitimité du vainqueur. Sous la règle '{rule}', ce taux peut invalider l'élection.",
        "ped_condorcet":     "Ce résultat illustre le critère de Condorcet (1785) : une méthode 'conforme' élit toujours le candidat préféré par la majorité en comparaison binaire. La pluralité ne respecte pas ce critère.",
        "ped_arrow":         "Ce résultat illustre le théorème d'impossibilité d'Arrow (1951) : avec des préférences cycliques, aucune méthode ne peut produire un résultat socialement cohérent sans sacrifier un critère de fairness.",
        "ped_consensus":     "Ce résultat illustre un cas idéal : quand un vainqueur de Condorcet existe et que l'électorat est peu polarisé, la plupart des méthodes convergent vers le même résultat.",
        "fact_pct":          "{pct}% des méthodes ({n}/{total}) élisent {winner}.",
        "fact_condorcet_y":  "Le vainqueur de Condorcet est {winner}.",
        "fact_condorcet_n":  "Il n'existe pas de vainqueur de Condorcet (cycle de préférences).",
        "fact_best":         "Régret bayésien minimal : l'élection de {winner}, retenue par {n} méthode(s) sur {total}.",
        "team":              "Équipe {winner}",
        "invalidated":       "Élection annulée",
    },
    "en": {
        "consensus":         "✓ Broad consensus: {pct}% of methods elect {winner}.",
        "moderate_diverg":   "⚠ Moderate divergence: {n_groups} different winners ({pct}% agreement).",
        "strong_diverg":     "🚨 Strong divergence: only {pct}% of methods agree.",
        "no_condorcet":      "There is no Condorcet winner in this configuration: preferences cycle (Arrow's paradox) and methods cannot all agree.",
        "condorcet_exists":  "{winner} is the Condorcet winner — they beat every other candidate in direct head-to-head matchups.",
        "condorcet_spoiler": "The Condorcet winner ({cw}) differs from the plurality winner ({pw}): a classic spoiler effect where vote fragmentation hurts the majority's preferred candidate.",
        "high_blank":        "The high blank-vote rate ({pct}%) undermines the winner's legitimacy. Under the '{rule}' rule, this rate may invalidate the election.",
        "ped_condorcet":     "This result illustrates the Condorcet criterion (1785): a 'compliant' method always elects the candidate preferred by the majority in pairwise comparisons. Plurality does not satisfy this criterion.",
        "ped_arrow":         "This result illustrates Arrow's impossibility theorem (1951): with cyclical preferences, no method can produce a socially coherent result without sacrificing a fairness criterion.",
        "ped_consensus":     "This result illustrates an ideal case: when a Condorcet winner exists and the electorate is not highly polarised, most methods converge on the same outcome.",
        "fact_pct":          "{pct}% of methods ({n}/{total}) elect {winner}.",
        "fact_condorcet_y":  "The Condorcet winner is {winner}.",
        "fact_condorcet_n":  "No Condorcet winner exists (preference cycle).",
        "fact_best":         "Lowest Bayesian Regret: electing {winner}, the outcome of {n} of {total} methods.",
        "team":              "Team {winner}",
        "invalidated":       "Election invalidated",
    },
}


def _interpret_elected_only(methods_raw: Dict[str, Any]) -> tuple[Dict[str, Any], bool]:
    """Step 0 — a method whose winner the blank rule cancelled elects nobody:
    emptied here, it names no one in any later step. Also says whether one was."""
    cancelled = {
        name for name, md in methods_raw.items()
        if isinstance(md, dict) and md.get("blank_triggered")
        and not (md.get("winner_with_blank") or md.get("winner_after_rule"))
    }
    return {m: {} if m in cancelled else md for m, md in methods_raw.items()}, bool(cancelled)


def _interpret_group_methods(
    methods_raw: Dict[str, Any],
) -> tuple[list[Dict[str, Any]], Optional[str]]:
    """Step 1 — group methods by effective winner (`winner_after_rule` takes
    priority over `winner` when a blank-vote rule was applied), then resolve
    the plurality winner specifically (needed by Condorcet-spoiler detection
    in later steps)."""
    winner_to_methods: Dict[str, list[str]] = {}
    for method_name, md in methods_raw.items():
        if not isinstance(md, dict):
            continue
        effective = md.get("winner_after_rule") or md.get("winner")
        if not effective:
            continue
        winner_to_methods.setdefault(str(effective), []).append(method_name)

    n_methods = len(methods_raw)
    method_groups = [
        {
            "winner":  winner,
            "methods": sorted(methods),
            "pct":     round(len(methods) / n_methods, 4) if n_methods else 0.0,
        }
        for winner, methods in sorted(
            winner_to_methods.items(),
            key=lambda kv: -len(kv[1])
        )
    ]

    plurality_winner = winner_to_methods.get("plurality", [""])[0] if "plurality" in {
        method: md.get("winner") for method, md in methods_raw.items()
    } else (method_groups[0]["winner"] if method_groups else None)

    # Recompute plurality winner properly
    pl_md = methods_raw.get("plurality", {})
    plurality_winner = pl_md.get("winner_after_rule") or pl_md.get("winner") if pl_md else None

    return method_groups, plurality_winner


def _interpret_headline(
    T: Dict[str, str], inter_agreement: float, method_groups: list[Dict[str, Any]],
) -> tuple[str, str]:
    """Step 2 — headline, plus the resolved top winner name reused by later steps."""
    pct_int = round(inter_agreement * 100)
    top_group = method_groups[0] if method_groups else None
    top_winner = top_group["winner"] if top_group else "?"

    # A single group under 85% (the others elect nobody) is not "1 different winners".
    alone = len(method_groups) == 1 and inter_agreement >= 0.5
    if inter_agreement > 0.85 or alone:
        headline = T["consensus"].format(pct=pct_int, winner=top_winner)
    elif inter_agreement >= 0.5:
        headline = T["moderate_diverg"].format(n_groups=len(method_groups), pct=pct_int)
    else:
        headline = T["strong_diverg"].format(pct=pct_int)

    return headline, top_winner


def _interpret_condorcet_analysis(
    T: Dict[str, str], condorcet_exists: bool, condorcet_winner: Optional[str],
    plurality_winner: Optional[str], top_winner: str,
) -> str:
    """Step 3 — Condorcet analysis (spoiler detection vs. plain existence)."""
    if not condorcet_exists:
        return T["no_condorcet"]
    if condorcet_winner and plurality_winner and condorcet_winner != plurality_winner:
        return T["condorcet_spoiler"].format(cw=condorcet_winner, pw=plurality_winner)
    return T["condorcet_exists"].format(winner=condorcet_winner or top_winner)


def _interpret_divergence_reason(
    T: Dict[str, str], method_groups: list[Dict[str, Any]], condorcet_exists: bool,
    condorcet_winner: Optional[str], plurality_winner: Optional[str],
    condorcet_analysis: str,
) -> str:
    """Step 4 — divergence reason (reuses the Condorcet analysis text where
    it already answers the question, otherwise a dedicated spoiler message)."""
    if len(method_groups) <= 1:
        return condorcet_analysis
    if not condorcet_exists:
        return T["no_condorcet"]
    if condorcet_winner and plurality_winner and condorcet_winner != plurality_winner:
        return T["condorcet_spoiler"].format(
            cw=condorcet_winner or "?", pw=plurality_winner or "?"
        )
    return condorcet_analysis


def _interpret_best_worst_by_regret(
    methods_raw: Dict[str, Any],
) -> tuple[list[str], list[str]]:
    """Step 5 — every method tied at the lowest, and at the highest, Bayesian
    Regret. Regret is a property of the winner, so methods electing the same
    candidate tie; see `tied_extremes`."""
    return tied_extremes({
        m: float(md["bayesian_regret"])
        for m, md in methods_raw.items()
        if isinstance(md, dict) and md.get("bayesian_regret") is not None
    })


def _interpret_blank_analysis(
    T: Dict[str, str], blank_rate: float, blank_rule: str,
) -> Optional[str]:
    """Step 6 — blank-vote analysis, only when the rate is high enough to matter."""
    if blank_rate > 0.2:
        return T["high_blank"].format(pct=round(blank_rate * 100, 1), rule=blank_rule)
    return None


def _interpret_pedagogical_note(
    T: Dict[str, str], condorcet_exists: bool, inter_agreement: float,
) -> str:
    """Step 7 — pedagogical note (Arrow / Condorcet / consensus)."""
    if not condorcet_exists:
        return T["ped_arrow"]
    if inter_agreement > 0.85:
        return T["ped_consensus"]
    return T["ped_condorcet"]


def _interpret_key_facts(
    T: Dict[str, str], method_groups: list[Dict[str, Any]], n_methods: int,
    condorcet_exists: bool, condorcet_winner: Optional[str],
    methods_raw: Dict[str, Any], best_by_regret: list[str],
) -> list[str]:
    """Step 8 — key facts, a short bulleted summary of the steps above."""
    key_facts: list[str] = []
    top_group = method_groups[0] if method_groups else None
    if top_group:
        top_pct:     float     = top_group["pct"]
        top_methods: list[str] = top_group["methods"]
        key_facts.append(T["fact_pct"].format(
            pct=int(round(top_pct * 100, 0)),
            n=len(top_methods),
            total=n_methods,
            winner=top_group["winner"],
        ))
    if condorcet_exists and condorcet_winner:
        key_facts.append(T["fact_condorcet_y"].format(winner=condorcet_winner))
    else:
        key_facts.append(T["fact_condorcet_n"])
    if best_by_regret:
        # The tied methods practically always share one winner, but two winners
        # can score an identical regret; name every winner the tie covers.
        winners = dict.fromkeys(str(methods_raw[m].get("winner")) for m in best_by_regret)
        key_facts.append(T["fact_best"].format(
            winner=" / ".join(winners), n=len(best_by_regret), total=n_methods,
        ))
    return key_facts


def _interpret_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """Pure worker for /interpret — extracted for FastAPI v2.

    Each numbered step below used to be inlined here; they're now private
    `_interpret_*` helpers (one per step) so this function is a short,
    low-complexity sequence of calls instead of one large branchy block —
    same names, same computation, same order as before (CODE_AUDIT.md §5/§8
    complexity decomposition)."""
    lang = str(data.get("lang", "fr")) if str(data.get("lang", "fr")) in ("fr", "en") else "fr"
    T    = _T[lang]

    methods_raw, cancelled = _interpret_elected_only(data.get("methods") or {})
    condorcet_winner   = data.get("condorcet_winner")
    condorcet_exists   = bool(data.get("condorcet_exists", condorcet_winner is not None))
    inter_agreement    = float(data.get("inter_method_agreement", 0.0))
    blank_rate         = float(data.get("blank_rate", 0.0))
    blank_rule         = str((data.get("config") or {}).get("blank_vote", {}).get("rule", "symbolic"))

    if not methods_raw:
        return {"error": "No methods data provided"}, 400

    method_groups, plurality_winner = _interpret_group_methods(methods_raw)
    if cancelled:
        # The request's agreement counts the cancelled names too: count the elected ones.
        inter_agreement = method_groups[0]["pct"] if method_groups else 0.0
    headline, top_winner = _interpret_headline(T, inter_agreement, method_groups)
    if cancelled and not method_groups:
        headline = T["invalidated"]
    condorcet_analysis = _interpret_condorcet_analysis(
        T, condorcet_exists, condorcet_winner, plurality_winner, top_winner,
    )
    divergence_reason = _interpret_divergence_reason(
        T, method_groups, condorcet_exists, condorcet_winner, plurality_winner,
        condorcet_analysis,
    )
    best_by_regret, worst_by_regret = _interpret_best_worst_by_regret(methods_raw)
    blank_analysis = _interpret_blank_analysis(T, blank_rate, blank_rule)
    pedagogical_note = _interpret_pedagogical_note(T, condorcet_exists, inter_agreement)
    key_facts = _interpret_key_facts(
        T, method_groups, len(methods_raw), condorcet_exists, condorcet_winner,
        methods_raw, best_by_regret,
    )

    return {
        "headline":           headline,
        "condorcet_analysis": condorcet_analysis,
        "divergence_reason":  divergence_reason,
        "method_groups":      method_groups,
        "best_by_regret":     best_by_regret,
        "worst_by_regret":    worst_by_regret,
        "blank_analysis":     blank_analysis,
        "pedagogical_note":   pedagogical_note,
        "key_facts":          key_facts,
    }, 200


# ── Pipeline animation ────────────────────────────────────────────────────────

def _voter_snap(
    voters: list[Dict[str, Any]],
    utilities: Dict[Any, Dict[str, float]],
    blank_enabled: bool = False,
) -> list[Dict[str, Any]]:
    """Capture a voter snapshot with current preference and blank status."""
    snaps: list[Dict[str, Any]] = []
    for v in voters:
        u = utilities.get(v["id"], {})
        pref: Optional[str] = tie_lot.favourite(u, u.__getitem__, v["id"]) if u else None
        is_blank = blank_enabled and (max(u.values(), default=0.0) < v.get("blank_threshold", 0.375))
        snaps.append({
            "id":         v["id"],
            "x":          round(2.0 * v["issue_positions"].get("economy",       0.5) - 1.0, 3),
            "y":          round(2.0 * v["issue_positions"].get("social_welfare", 0.5) - 1.0, 3),
            "preference": pref,
            "is_blank":   is_blank,
        })
    return snaps


def _count_changed(prev: list[Dict[str, Any]], curr: list[Dict[str, Any]]) -> int:
    prev_map = {s["id"]: (s["preference"], s["is_blank"]) for s in prev}
    return sum(
        1 for s in curr
        if (s["preference"], s["is_blank"]) != prev_map.get(s["id"], (None, False))
    )


def _simulate_pipeline_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """Pure-compute worker for /simulate-pipeline (step-by-step animation)."""

    num_voters     = max(10, min(200, int(data.get("num_voters",  150))))
    ideology       = str(data.get("ideology",   "random"))
    seed           = int(data.get("seed",        42))
    cand_specs     = data.get("candidates", [
        {"name": "Alice", "x": -0.5, "y": -0.2},
        {"name": "Bob",   "x":  0.5, "y":  0.2},
        {"name": "Carol", "x":  0.0, "y":  0.3},
    ])[:8]

    (
        blank_enabled, _, contagion_cfg, contagion_on,
        info_cfg, info_enabled, campaign_cfg, campaign_on,
        num_days, polling_effect,
    ) = _parse_optional_election_configs(data)

    if len(cand_specs) < 2:
        return {"error": "At least 2 candidates required"}, 400

    issues = DEFAULT_ISSUES
    candidates, voters, true_utilities, cand_names = _build_base_electorate(
        cand_specs, num_voters, ideology, seed, issues
    )

    cands_out = [
        {
            "name":  c["name"],
            "x":     round(2.0 * c["ideology_position"] - 1.0, 3),
            "y":     round(2.0 * c["policies"].get("social_welfare", 0.5) - 1.0, 3),
            "party": c["party"],
        }
        for c in candidates
    ]

    steps:    list[Dict[str, Any]] = []
    prev_snap: list[Dict[str, Any]] = []
    current_utilities: Dict[Any, Dict[str, float]] = true_utilities.copy()

    # ── Step 1: Base electorate ───────────────────────────────────────────
    base_snap = _voter_snap(voters, true_utilities, blank_enabled)
    steps.append({
        "id":      "base",
        "label":   {"fr": "Électeurs créés",        "en": "Voters created"},
        "desc":    {"fr": f"{num_voters} électeurs générés avec distribution « {ideology} ».",
                    "en": f"{num_voters} voters generated with « {ideology} » distribution."},
        "voters":  base_snap,
        "metrics": {"num_voters": num_voters, "ideology": ideology},
    })
    prev_snap = base_snap

    # ── Step 2: Campaign ──────────────────────────────────────────────────
    if campaign_on:
        camp         = simulate_campaign(
            num_candidates=len(candidates),
            num_days=num_days, events=[], seed=seed, names=cand_names,
        )
        final_shares: Dict[str, float] = {
            name: s[-1] / 100.0 for name, s in camp.get("daily_scores", {}).items()
        }

        for v in voters:
            for c_name in cand_names:
                share   = final_shares.get(c_name, 1.0 / len(cand_names))
                u       = current_utilities[v["id"]][c_name]
                blended = u * (1.0 - polling_effect * 0.4) + share * (polling_effect * 0.4)
                current_utilities[v["id"]][c_name] = max(0.0, min(1.0, blended))

        camp_snap = _voter_snap(voters, current_utilities, blank_enabled)
        changed   = _count_changed(prev_snap, camp_snap)
        steps.append({
            "id":    "campaign",
            "label": {"fr": "Effet de campagne",    "en": "Campaign effect"},
            "desc":  {
                "fr": f"Campagne de {num_days} jours (bandwagon {round(polling_effect * 100)}%). "
                      f"{changed} électeur(s) ont changé de préférence.",
                "en": f"{num_days}-day campaign (bandwagon {round(polling_effect * 100)}%). "
                      f"{changed} voter(s) changed preference.",
            },
            "voters":  camp_snap,
            "metrics": {"changed": changed, "polling_effect": polling_effect},
        })
        prev_snap = camp_snap

    # ── Step 3: Blank-vote contagion ──────────────────────────────────────
    if contagion_on and blank_enabled:
        contagion_info = _apply_blank_contagion(voters, contagion_cfg, num_voters, seed)
        beta        = contagion_info["beta"]
        gamma       = contagion_info["gamma"]
        final_blank = contagion_info["final_blank_rate"]

        cont_snap   = _voter_snap(voters, current_utilities, blank_enabled=True)
        blank_count = sum(1 for s in cont_snap if s["is_blank"])
        steps.append({
            "id":    "contagion",
            "label": {"fr": "Vote blanc contagieux", "en": "Blank-vote contagion"},
            "desc":  {
                "fr": f"SIS (β={beta:.2f}, γ={gamma:.2f}) — taux final : "
                      f"{round(final_blank * 100, 1)} %. "
                      f"{blank_count} électeur(s) votent blanc.",
                "en": f"SIS (β={beta:.2f}, γ={gamma:.2f}) — final rate: "
                      f"{round(final_blank * 100, 1)} %. "
                      f"{blank_count} voter(s) cast blank.",
            },
            "voters":  cont_snap,
            # The share that casts blank, as on the results step; not the model's spread.
            "metrics": {"blank_rate": round(blank_count / len(voters), 4), "blank_count": blank_count},
        })
        prev_snap = cont_snap

    # ── Step 4: Information model ─────────────────────────────────────────
    effective_utilities: Dict[Any, Dict[str, float]] = current_utilities
    if info_enabled:
        raw_bias   = info_cfg.get("media_bias", {}) or {}
        media_bias = {
            str(i): float(raw_bias.get(c["name"], 0.0))
            for i, c in enumerate(candidates)
        }
        vseg = info_cfg.get("voter_segments") or {}
        voter_segments = {
            "low_info":    float(vseg.get("low_info",    0.3)),
            "medium_info": float(vseg.get("medium_info", 0.5)),
            "high_info":   float(vseg.get("high_info",   0.2)),
        }
        true_list = [[current_utilities[v["id"]][c["name"]] for c in candidates] for v in voters]
        perceived  = apply_information_asymmetry(
            true_list, media_bias, voter_segments, seed=seed, names=cand_names)
        effective_utilities = {
            v["id"]: {c["name"]: perceived[idx][j] for j, c in enumerate(candidates)}
            for idx, v in enumerate(voters)
        }

        info_snap = _voter_snap(voters, effective_utilities, blank_enabled)
        changed   = _count_changed(prev_snap, info_snap)
        steps.append({
            "id":    "information",
            "label": {"fr": "Modèle d'information",   "en": "Information model"},
            "desc":  {
                "fr": f"Biais médias appliqué. {changed} électeur(s) ont changé de préférence perçue.",
                "en": f"Media bias applied. {changed} voter(s) changed perceived preference.",
            },
            "voters":  info_snap,
            "metrics": {"changed": changed},
        })
        prev_snap = info_snap

    # ── Step 5: Results ───────────────────────────────────────────────────
    result_mc       = compare_all_methods(
        voters, candidates, issues,
        blank_vote=blank_enabled,
        override_utilities=effective_utilities,
        seed=seed,
        report_draws=True,
    )
    condorcet_w     = result_mc.get("condorcet_winner")
    blank_pct       = result_mc.get("blank_pct") or 0.0
    methods_data    = result_mc.get("methods", {})
    agreement       = _inter_method_agreement(methods_data)

    winner_map: Dict[str, list[str]] = {}
    for m, md in methods_data.items():
        w = md.get("winner")
        if w:
            winner_map.setdefault(w, []).append(m)

    steps.append({
        "id":    "results",
        "label": {"fr": "Résultats électoraux",   "en": "Election results"},
        "desc":  {
            "fr": f"Accord inter-méthodes : {round(agreement * 100)} %. "
                  + (f"Vainqueur de Condorcet : {condorcet_w}." if condorcet_w
                     else "Pas de vainqueur de Condorcet."),
            "en": f"Inter-method agreement: {round(agreement * 100)} %. "
                  + (f"Condorcet winner: {condorcet_w}." if condorcet_w
                     else "No Condorcet winner."),
        },
        "voters":  prev_snap,
        "metrics": {
            "inter_method_agreement": round(agreement, 4),
            "condorcet_winner":       condorcet_w,
            "blank_rate":             round(blank_pct, 4),
        },
        "winner_groups": [
            {"winner": w, "methods": ms, "pct": round(len(ms) / max(len(methods_data), 1), 4)}
            for w, ms in sorted(winner_map.items(), key=lambda kv: -len(kv[1]))
        ],
        "lot_draws": {m: md["lot_draws"] for m, md in methods_data.items() if "lot_draws" in md},
    })

    return {
        "steps":      steps,
        "candidates": cands_out,
        "num_steps":  len(steps),
    }, 200


# ── Coalition endpoint ────────────────────────────────────────────────────────

def _nearest(
    parties: list[str], positions: Dict[str, float], seats: Dict[str, int],
    centre: float, rng: _random.Random,
) -> str:
    """The party closest to `centre`; among equally close ones the larger, and
    only a tie on both is drawn -- a 0-seat party must not win a draw against
    one that brings seats."""
    dist = {p: abs(positions[p] - centre) for p in parties}
    nearest = min(dist.values())
    return break_tie(
        {p: seats[p] for p in parties if _math.isclose(dist[p], nearest, rel_tol=1e-9, abs_tol=1e-12)},
        rng,
    )


def _greedy_coalition(
    seats: Dict[str, int],
    positions: Dict[str, float],
    threshold: int,
    rng: _random.Random,
) -> Dict[str, Any]:
    """
    Greedy coalition formation starting from the plurality party.
    Iteratively adds the ideologically closest available party until the
    coalition reaches `threshold` seats. A tie for the most seats is drawn by
    lot (`break_tie`), not given to the first-listed; so is a tie for closest,
    after the larger of the equally close parties (`_nearest`).

    Returns {parties, seats, coalition_spread, government_possible}.
    """
    total = sum(seats.values())
    if total == 0:
        return {"parties": [], "seats": 0, "coalition_spread": 0.0, "government_possible": False}

    anchor = break_tie(seats, rng)
    coalition: list[str] = [anchor]
    coalition_seats = seats[anchor]
    remaining = [p for p in seats if p != anchor]

    while coalition_seats < threshold and remaining:
        centre = sum(positions[p] for p in coalition) / len(coalition)
        closest = _nearest(remaining, positions, seats, centre, rng)
        coalition.append(closest)
        coalition_seats += seats[closest]
        remaining.remove(closest)

    pos_vals = [positions[p] for p in coalition]
    spread = (
        float(_np.var(pos_vals)) if len(pos_vals) > 1 else 0.0
    )

    return {
        "parties":            coalition,
        "seats":              coalition_seats,
        "coalition_spread":   round(spread, 4),
        "government_possible": coalition_seats >= threshold,
    }


def _coalition_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """Pure worker for /coalition — extracted so FastAPI v2 can call it
    without going through Flask context. Same signature as the other
    workers: (data dict) -> (body, http_status)."""

    num_voters  = max(10, min(1000, int(data.get("num_voters",  300))))
    ideology    = str(data.get("ideology",   "random"))
    seed        = int(data.get("seed",        42))
    cand_specs  = data.get("candidates", [
        {"name": "Alice", "x": -0.5, "y": -0.2},
        {"name": "Bob",   "x":  0.5, "y":  0.2},
        {"name": "Carol", "x":  0.0, "y":  0.3},
    ])[:8]
    total_seats          = max(10, min(1000, int(data.get("total_seats",          100))))
    government_threshold = max(0.0, min(1.0, float(data.get("government_threshold", 0.5))))

    if len(cand_specs) < 2:
        return {"error": "At least 2 candidates required"}, 400

    issues = DEFAULT_ISSUES
    candidates, voters, true_utilities, cand_names = _build_base_electorate(
        cand_specs, num_voters, ideology, seed, issues
    )

    # Candidate ideological position (x axis, [-1, 1])
    positions: Dict[str, float] = {
        c["name"]: round(2.0 * c["ideology_position"] - 1.0, 3)
        for c in candidates
    }

    methods_data: Dict[str, Any] = compare_all_methods(
        voters, candidates, issues,
        blank_vote=False,
        override_utilities=true_utilities,
        seed=seed,
    ).get("methods", {})

    seat_threshold = int(_np.ceil(total_seats * government_threshold))

    methods_out: list[Dict[str, Any]] = []
    for method_name, md in sorted(methods_data.items()):
        winner = md.get("winner") or ""
        scores: Dict[str, float] = md.get("scores") or {}

        # Derive vote-share proxy from scores (normalise to sum=1)
        if scores:
            total_score = sum(scores.values()) or 1.0
            vote_shares = {n: scores[n] / total_score for n in cand_names if n in scores}
        else:
            # Fallback: winner gets 1, others share remainder
            n = len(cand_names)
            vote_shares = {name: (0.6 if name == winner else 0.4 / max(n - 1, 1))
                           for name in cand_names}

        # seed + 1, not seed: `seed` builds the electorate, and a lot must not be
        # the same draw that set the first voter's attributes. The coalition's
        # own generator, so its lot doesn't shift with how many D'Hondt used.
        seats_alloc = _dhondt(vote_shares, total_seats, rng=_random.Random(seed + 1))
        coal        = _greedy_coalition(seats_alloc, positions, seat_threshold, _random.Random(seed + 1))

        methods_out.append({
            "method":             method_name,
            "winner":             winner,
            "seats":              seats_alloc,
            "vote_shares":        {n: round(v, 4) for n, v in vote_shares.items()},
            "coalition_parties":  coal["parties"],
            "coalition_seats":    coal["seats"],
            "coalition_spread":   coal["coalition_spread"],
            "government_possible": coal["government_possible"],
        })

    # ── Summary across methods ─────────────────────────────────────────────
    possible = [m for m in methods_out if m["government_possible"]]
    spreads  = {m["method"]: m["coalition_spread"] for m in possible}
    most_centrist_method  = min(spreads, key=lambda k: spreads[k]) if spreads else None
    most_divergent_method = max(spreads, key=lambda k: spreads[k]) if spreads else None

    return {
        "methods":               methods_out,
        "candidates":            [
            {"name": c["name"], "x": positions[c["name"]]}
            for c in candidates
        ],
        "total_seats":           total_seats,
        "seat_threshold":        seat_threshold,
        "most_centrist_method":  most_centrist_method,
        "most_divergent_method": most_divergent_method,
        # Each method's own winner (none skipped), not its coalition's anchor:
        # a winnerless method's tied parliament has its anchor drawn by lot.
        "inter_method_agreement": _inter_method_agreement(
            {m["method"]: {"winner": m["winner"]} for m in methods_out}
        ),
    }, 200


# ── Districts endpoint ────────────────────────────────────────────────────────

def _run_district_fptp(
    cand_names: list[str],
    candidates: list[Dict[str, Any]],
    num_voters: int,
    ideology_center: float,
    ideology_variance: float,
    issues: list[str],
    seed: int,
) -> Dict[str, Any]:
    """
    Simulate one district.

    ideology_center shifts the entire voter distribution along the x axis
    by displacing economy-related issue positions.  Returns winner (FPTP)
    and raw first-choice vote counts that can be turned into shares.

    Uses a local RNG pair seeded from *seed* (a per-district seed passed by
    the caller) instead of reseeding the shared random/np.random singletons,
    so concurrent districts/runs can't perturb each other's output.
    """
    # `seed` is a required `int` here — every caller of this worker derives a
    # concrete per-district seed. A caller with no seed at all uses
    # unseeded_rng_pair() instead, not this function.
    rng, np_rng = _seeded_rng_pair(seed)

    voters = [
        create_voter(issues, i, ideology_distribution="random", rng=rng, np_rng=np_rng)
        for i in range(num_voters)
    ]

    # Shift every voter's economy position by ideology_center, plus per-voter
    # noise scaled by ideology_variance (intra-district spread around that
    # center — same 0.3 scale already used for the center shift itself).
    base_shift = ideology_center * 0.3     # max shift ≈ 0.3 to keep results legible
    for v in voters:
        voter_shift = base_shift + np_rng.normal(0, ideology_variance) * 0.3
        old_econ = v["issue_positions"].get("economy", 0.5)
        v["issue_positions"]["economy"] = max(0.0, min(1.0, old_econ + voter_shift))

    utilities: Dict[Any, Dict[str, float]] = {
        v["id"]: {c["name"]: calculate_utility(v, c, issues)["utility"] for c in candidates}
        for v in voters
    }

    rankings: list[list[str]] = []
    for v in voters:
        uid = v["id"]
        rankings.append(tie_lot.ranking(utilities[uid], utilities[uid].__getitem__, uid))

    # First-choice counts → vote shares
    first_choice: Counter[str] = Counter()
    for r in rankings:
        if r:
            first_choice[r[0]] += 1

    total = len(voters) or 1
    vote_shares = {n: round(first_choice.get(n, 0) / total, 4) for n in cand_names}
    winner = get_plurality_winner(rankings)

    # `vote_shares` is rounded for display; the raw counts are what an exact
    # proportional allocation must add up.
    return {"winner": winner, "vote_shares": vote_shares, "first_choice": first_choice}


def _districts_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """/districts — N districts with locally shifted ideology, FPTP vs proportional."""
    num_districts            = max(5,   min(50,  int(data.get("num_districts",            10))))
    voters_per_district      = max(50,  min(500, int(data.get("voters_per_district",      100))))
    district_ideology_variance = max(0.0, min(1.0, float(data.get("district_ideology_variance", 0.3))))
    seed                     = int(data.get("seed", 42))
    cand_specs               = data.get("candidates", [
        {"name": "Alice", "x": -0.5, "y": -0.2},
        {"name": "Bob",   "x":  0.5, "y":  0.2},
        {"name": "Carol", "x":  0.0, "y":  0.3},
    ])[:8]

    if len(cand_specs) < 2:
        return {"error": "At least 2 candidates required"}, 400

    issues = DEFAULT_ISSUES

    cand_names = [str(s.get("name", f"C{i}")) for i, s in enumerate(cand_specs)]
    candidates = [
        _build_candidate_from_xy(
            i,
            cand_names[i],
            max(-1.0, min(1.0, float(s.get("x", 0.0)))),
            max(-1.0, min(1.0, float(s.get("y", 0.0)))),
            issues,
        )
        for i, s in enumerate(cand_specs)
    ]

    # Generate district ideology centers: N samples from N(0, variance).
    # Local generator seeded from `seed` — each district's own simulation
    # below (_run_district_fptp) reseeds independently from seed+i+1, so this
    # never needs to touch the shared np.random singleton.
    np_rng = _np.random.RandomState(seed)
    ideology_centers = np_rng.normal(0.0, district_ideology_variance, num_districts).tolist()

    # ── Per-district simulation ────────────────────────────────────────────
    district_results: list[Dict[str, Any]] = []
    national_vote_totals: Dict[str, float] = {n: 0.0 for n in cand_names}
    national_counts: Dict[str, int] = {n: 0 for n in cand_names}

    for i, center in enumerate(ideology_centers):
        res = _run_district_fptp(
            cand_names, candidates, voters_per_district,
            float(center), district_ideology_variance, issues,
            seed=seed + i + 1,
        )
        district_results.append({
            "id":              i,
            "ideology_center": round(float(center), 3),
            "winner_fptp":     res["winner"],
            "vote_shares":     res["vote_shares"],
        })
        for n in cand_names:
            national_vote_totals[n] += res["vote_shares"].get(n, 0.0)
            national_counts[n] += res["first_choice"][n]

    # ── FPTP parliament: count district wins ───────────────────────────────
    parliament_fptp: Dict[str, int] = {n: 0 for n in cand_names}
    for dr in district_results:
        w = dr["winner_fptp"]
        if w and w in parliament_fptp:
            parliament_fptp[w] += 1

    # ── National vote shares (average across districts) ───────────────────
    national_vote_share: Dict[str, float] = {
        n: round(national_vote_totals[n] / num_districts, 4) for n in cand_names
    }

    # ── Proportional parliament: D'Hondt on national first-choice counts ───
    # Counts, not `national_vote_share`: rounding a share to 4 places both
    # destroys exact ties (250 vs 50 over 5 seats) and invents ones, and so does
    # the 4-place rounding of each district's `vote_shares` that the shares are
    # built from. (`seed`, not `seed + 1`: district i's electorate is seeded
    # `seed + i + 1`.)
    parliament_proportional = _dhondt(
        national_counts, num_districts, rng=_random.Random(seed),
    )

    # ── National Condorcet: quick pairwise from aggregated vote shares ─────
    # Build a representative ranking from national vote shares (sorted desc)
    # and compute Condorcet winner heuristically via pairwise dominance.
    sorted_by_share = sorted(cand_names, key=lambda n: -national_vote_share.get(n, 0))

    def _beats(a: str, b: str) -> bool:
        # In aggregate, a beats b in district-by-district pairwise
        a_wins = sum(
            1 for dr in district_results
            if dr["vote_shares"].get(a, 0) > dr["vote_shares"].get(b, 0)
        )
        return a_wins > num_districts / 2

    condorcet_national: Optional[str] = None
    for cand in sorted_by_share:
        if all(_beats(cand, other) for other in cand_names if other != cand):
            condorcet_national = cand
            break

    # ── Distortion index ──────────────────────────────────────────────────
    # Average absolute difference between seat share and vote share, per candidate
    total_seats = num_districts
    distortion_vals = [
        abs(parliament_fptp[n] / total_seats - national_vote_share.get(n, 0))
        for n in cand_names
    ]
    distortion = round(sum(distortion_vals) / max(len(distortion_vals), 1), 4)

    # Every party tied on seats, not the first-listed one. The client compares the
    # two lists to claim "same electorate, different parliament", and a tie on
    # either side used to make that claim out of two arbitrary picks: at seed 3
    # with candidates at -0.4 / -0.38, FPTP gave Bob 5-1 while PR tied 3-3 and
    # reported Alice.
    fptp_winner         = modal_keys(parliament_fptp)
    proportional_winner = modal_keys(parliament_proportional)

    return {
        "districts":              district_results,
        "parliament_fptp":        parliament_fptp,
        "parliament_proportional": parliament_proportional,
        "national_vote_share":    national_vote_share,
        "distortion":             distortion,
        "condorcet_winner_national": condorcet_national,
        "fptp_winner":            fptp_winner,
        "proportional_winner":    proportional_winner,
        "num_districts":          num_districts,
    }, 200


# ── Primary endpoint ──────────────────────────────────────────────────────────

def _build_primary_candidate(
    i: int, name: str, ideology_pos: float, issues: list[str]
) -> Dict[str, Any]:
    """Build a candidate dict from a 1-D ideology position in [-1, 1]."""
    return _build_candidate_from_xy(i, name, ideology_pos, 0.0, issues)


def _runner_up(
    names: list[str], first_choices: Mapping[str, int], winner: Optional[str], seed: object,
) -> Optional[str]:
    """Second place: the most first preferences among the candidates but the winner (whatever
    rule elected it), counted exactly, since the reported shares are rounded. A tie for second
    used to go to whoever was listed first; it is drawn by the seeded lot over the names."""
    others = [n for n in names if n != winner]
    return tie_lot.best(others, lambda n: first_choices.get(n, 0), seed) if others else None


def _run_primary(
    primary_candidates: list[Dict[str, Any]],
    party_voters: list[Dict[str, Any]],
    utilities: Dict[Any, Dict[str, float]],
    method: str,
    lots: "_np.random.Generator",
    seed: object = 0,
) -> Dict[str, Any]:
    """
    Run a single party primary among party_voters.

    Returns {winner, runner_up, vote_shares}.
    """
    cand_names = [c["name"] for c in primary_candidates]
    if not party_voters or not cand_names:
        return {"winner": cand_names[0] if cand_names else "", "runner_up": None, "vote_shares": {}}

    rankings: list[list[str]] = []
    for v in party_voters:
        uid = v["id"]
        u = {n: utilities.get(uid, {}).get(n, 0.0) for n in cand_names}
        rankings.append(tie_lot.ranking(u, u.__getitem__, uid))

    # First-choice counts
    first: Counter[str] = Counter(r[0] for r in rankings if r)
    total = len(party_voters) or 1
    vote_shares = {n: round(first.get(n, 0) / total, 4) for n in cand_names}

    winner = winner_from_utilities(
        method,
        {v["id"]: {n: utilities.get(v["id"], {}).get(n, 0.0) for n in cand_names}
         for v in party_voters},
        party_voters,
        seed=seed,
    )

    # A party must field a nominee even when its rule elects nobody (an IRV
    # dead tie). The nominee used to be the first-listed candidate; it is now
    # drawn by lot among those tied for the most first preferences, sorted so
    # listing order doesn't matter.
    if not winner:
        top = max(vote_shares.values())
        winner = str(lots.choice(sorted(n for n in cand_names if vote_shares[n] == top)))

    return {"winner": winner, "runner_up": _runner_up(cand_names, first, winner, seed),
            "vote_shares": vote_shares}


#: The rules /primary's three elections (primaries, general, no-primaries) run.
PRIMARY_METHODS = ("plurality", "irv", "approval")


def _primary_worker(data: Dict[str, Any]) -> tuple[Dict[str, Any], int]:
    """/primary — Internal primaries + general election."""
    parties_raw        = data.get("parties", [])
    general_num_voters = max(50, min(2000, int(data.get("general_num_voters", 500))))
    general_ideology   = str(data.get("general_ideology", "random"))
    primary_method     = str(data.get("primary_method", "plurality"))
    general_method     = str(data.get("general_method",  "plurality"))
    seed               = int(data.get("seed", 42))
    if err := _reject_unknown_methods([primary_method, general_method], PRIMARY_METHODS):
        return err

    if len(parties_raw) < 2:
        return {"error": "At least 2 parties required"}, 400

    for p in parties_raw:
        if len(p.get("primary_candidates", [])) < 2:
            return {"error": f"Party '{p.get('name')}' needs at least 2 primary candidates"}, 400

    issues = DEFAULT_ISSUES

    # ── Build all primary candidates (flat list, per party) ───────────────
    all_primary_candidates: list[Dict[str, Any]] = []
    party_meta: list[Dict[str, Any]] = []
    cand_offset = 0

    for party in parties_raw:
        pname      = str(party.get("name", "Party"))
        pcenter    = float(party.get("ideology_center", 0.0))
        pvoters_pct = max(0.05, min(1.0, float(party.get("primary_voters_pct", 0.3))))
        prim_specs = party.get("primary_candidates", [])

        prim_cands = [
            _build_primary_candidate(
                cand_offset + i,
                str(s.get("name", f"{pname}_C{i}")),
                max(-1.0, min(1.0, float(s.get("ideology_position", pcenter)))),
                issues,
            )
            for i, s in enumerate(prim_specs)
        ]
        all_primary_candidates.extend(prim_cands)
        party_meta.append({
            "name":         pname,
            "center":       pcenter,
            "voters_pct":   pvoters_pct,
            "prim_cands":   prim_cands,
        })
        cand_offset += len(prim_specs)

    # ── Build the general electorate (local RNG pair) ───────────────────────
    rng, np_rng = _seeded_rng_pair(seed)
    general_voters = [
        create_voter(issues, i, ideology_distribution=general_ideology, rng=rng, np_rng=np_rng)
        for i in range(general_num_voters)
    ]

    # Pre-compute utilities for ALL candidates against ALL general voters
    all_utils: Dict[Any, Dict[str, float]] = {
        v["id"]: {
            c["name"]: calculate_utility(v, c, issues)["utility"]
            for c in all_primary_candidates
        }
        for v in general_voters
    }

    # ── Per-party primary ─────────────────────────────────────────────────
    primaries_out: list[Dict[str, Any]] = []
    general_ballot_cands: list[Dict[str, Any]] = []

    lots = _np.random.default_rng(seed)   # tied primaries only
    for pm in party_meta:
        pcenter = pm["center"]

        # Partisan voters: closest general voters to the party centre
        # Sort by distance and take top (voters_pct * total)
        def _dist_to_center(v: Dict[str, Any]) -> float:
            econ: float = float(v["issue_positions"].get("economy", 0.5))
            diff: float = econ - (pcenter + 1.0) / 2.0
            return diff if diff >= 0.0 else -diff

        sorted_voters = sorted(general_voters, key=_dist_to_center)
        n_primary = max(2, int(len(general_voters) * pm["voters_pct"]))
        party_voters = sorted_voters[:n_primary]

        prim_result = _run_primary(pm["prim_cands"], party_voters, all_utils, primary_method, lots, seed)
        winner_name = prim_result["winner"]

        # Find winner candidate object
        winner_cand = next(
            (c for c in pm["prim_cands"] if c["name"] == winner_name),
            pm["prim_cands"][0],
        )
        general_ballot_cands.append(winner_cand)

        # Primary distortion: |position of winner - centre of party|
        winner_pos = round(2.0 * winner_cand["ideology_position"] - 1.0, 3)
        distortion = round(abs(winner_pos - pcenter), 4)

        primaries_out.append({
            "party":       pm["name"],
            "winner":      winner_name,
            "runner_up":   prim_result["runner_up"],
            "distortion":  distortion,
            "winner_pos":  winner_pos,
            "party_center": pcenter,
            "vote_shares": prim_result["vote_shares"],
            "num_primary_voters": len(party_voters),
        })

    # ── General election ──────────────────────────────────────────────────
    gen_utils: Dict[Any, Dict[str, float]] = {
        v["id"]: {c["name"]: all_utils[v["id"]][c["name"]] for c in general_ballot_cands}
        for v in general_voters
    }

    gen_rankings: list[list[str]] = []
    for v in general_voters:
        uid = v["id"]
        gen_rankings.append(
            tie_lot.ranking(gen_utils[uid], gen_utils[uid].__getitem__, uid)
        )

    first_gen: Counter[str] = Counter(r[0] for r in gen_rankings if r)
    total_gen = len(general_voters) or 1
    gen_vote_shares = {
        c["name"]: round(first_gen.get(c["name"], 0) / total_gen, 4)
        for c in general_ballot_cands
    }

    # None on an exact tie. It used to become the first candidate on the
    # ballot, who then also got a runner-up and a median-voter distance.
    general_winner_name = winner_from_utilities(general_method, gen_utils, general_voters, seed=seed)

    general_runner_up = (
        _runner_up([c["name"] for c in general_ballot_cands], first_gen, general_winner_name, seed)
        if general_winner_name else None
    )

    # ── Median voter distance ─────────────────────────────────────────────
    winner_cand_obj = next(
        (c for c in general_ballot_cands if c["name"] == general_winner_name), None,
    )
    median_econ = float(_np.median([v["issue_positions"].get("economy", 0.5) for v in general_voters]))
    median_voter_distance = (
        round(abs(winner_cand_obj["ideology_position"] - median_econ), 4)
        if winner_cand_obj else None
    )

    # ── Without-primaries: party centres run directly ─────────────────────
    center_cands = [
        _build_primary_candidate(i, f"{pm['name']}Centre", pm["center"], issues)
        for i, pm in enumerate(party_meta)
    ]
    center_utils: Dict[Any, Dict[str, float]] = {
        v["id"]: {c["name"]: calculate_utility(v, c, issues)["utility"] for c in center_cands}
        for v in general_voters
    }
    center_rankings: list[list[str]] = []
    for v in general_voters:
        uid = v["id"]
        center_rankings.append(
            tie_lot.ranking(center_utils[uid], center_utils[uid].__getitem__, uid)
        )

    no_primary_winner = winner_from_utilities(general_method, center_utils, general_voters, seed=seed)

    # Map back from "PartyNameCentre" → party name
    if no_primary_winner:
        party_name_map = {f"{pm['name']}Centre": pm["name"] for pm in party_meta}
        no_primary_winner = party_name_map.get(no_primary_winner, no_primary_winner)

    return {
        "primaries":              primaries_out,
        "general_ballot":         [c["name"] for c in general_ballot_cands],
        "general_winner":         general_winner_name,
        "general_runner_up":      general_runner_up,
        "general_vote_shares":    gen_vote_shares,
        "median_voter_distance":  median_voter_distance,
        "without_primaries_winner": no_primary_winner,
    }, 200

