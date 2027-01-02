"""The founding citizens' draws, described: the numbers docs/plan/polity/survey-citizens.md quotes.

Usage (from fast_api_voter/):  python scripts/polity_citizen_draws.py

A description of generate_population's output at the config's defaults, seeds 1-30 with 100 citizens: no
simulation is run and nothing is tested.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.agents import ISSUES  # noqa: E402
from api.domain.polity.citizen import generate_population  # noqa: E402
from api.domain.polity.config import load_config  # noqa: E402

SEEDS = range(1, 31)
POPULATION = 100
PAIRS = ((0, 1), (2, 10), (7, 8), (5, 13))
"""Issue pairs whose two high poles usually go together in real politics: a reading of the labels, not a measurement."""


def main() -> None:
    config = load_config()
    populations = [generate_population(config.citizens, POPULATION, seed) for seed in SEEDS]
    correlations = [np.corrcoef(np.array([c.issue_positions for c in p]), rowvar=False) for p in populations]

    print(f"seeds {SEEDS.start}-{SEEDS.stop - 1}, {POPULATION} citizens")
    for a, b in PAIRS:
        values = np.array([m[a, b] for m in correlations])
        print(f"  {ISSUES[a].name} with {ISSUES[b].name}: positive in {(values > 0).sum()} of {len(values)}, "
              f"from {values.min():+.2f} to {values.max():+.2f}")
    strength = [np.abs(m[np.triu_indices(len(ISSUES), k=1)]).mean() for m in correlations]
    print(f"  mean |correlation| between two issues, median over seeds: {np.median(strength):.2f}")

    tops = [max(c.issue_priorities) for p in populations for c in p]
    print(f"  weight of a citizen's first issue, median: {np.median(tops):.3f} (equal weights: {1 / len(ISSUES):.2f})")

    links = []
    for p in populations:
        traits = np.array([(c.blank_threshold, c.ambition_score, c.base_threshold, np.mean(c.issue_positions),
                            max(c.issue_priorities)) for c in p])
        links.append(np.abs(np.corrcoef(traits, rowvar=False)[np.triu_indices(traits.shape[1], k=1)]).mean())
    print(f"  mean |correlation| among tolerance, ambition, awakening, mean position and first issue's weight: {np.mean(links):.2f}")


if __name__ == "__main__":
    main()
