# ADR-045: some citizens stay home for reasons outside politics (habitual abstention 0.05)

**Status**: Accepted — `vote.habitual_abstention` (default 0) is **0.05** in the scenario profile **on the model engine**. The deterministic
engine (the rule-only twin) keeps ADR-039's calibration and 0; every other profile is unchanged.
**Date**: 2026-12-16
**Context**: ADR-043's CPU test (persuasion by the president) could not be read: its plausibility band already failed at step 0, before
persuasion acts. Under a scripted president who follows the public median, mean turnout was 0.852 and 14 of 30 seeds sat above the
band's 0.85 (`polity-runs/bench/persuade`). The owner's call (2026-12-16): find out why, fix it, then run ADR-043's test again unchanged.

## Cause

On the scenario profile a citizen abstains for one of two reasons: anger has disengaged them (ADR-021), or their best candidate is within
`turnout_cost` of the blank ballot (ADR-039; 0.04 on the model engine). Per presidential election at step 0 of ADR-043's test:

| scripted president | abstained, of 100 | disengaged by anger | indifferent | mean anger before the vote |
|---|---:|---:|---:|---:|
| conviction | 18.7 | 13.8 | ~5 | 0.120 |
| median | 14.8 | 8.5 | ~6 | 0.075 |

A president who angers few citizens almost halves the abstention that anger causes, and nothing else keeps anyone home. Real turnout stays
well below 1 under popular governments: some citizens are kept away by work, health, travel or habit, whoever governs.

## Decision

At every election and recall vote, each engaged citizen stays home with probability `vote.habitual_abstention`, decided by a hash of
(seed, tick, citizen) as the model audit sample is (`stays_home`, `run_polity_simulation.py`): the same citizens at every vote of a tick
and on every replay, and no draw taken from the run's random streams, so a run at 0 is unchanged byte for byte. `_voters` is the one gate;
the rule-cast presidential ballot now goes through it too. A referendum counts the ballots citizens would cast (`ballots_today`), not a
vote held that tick, and is left out.

The share is **the smallest at which at least two thirds of the seeds are inside the plausibility band under both scripted presidents**,
the rule of ADR-039. It was registered before the runs (`polity-runs/bench/habit/PREREGISTRATION.md`) and read on seeds 31 to 60, not on
the seeds 1 to 30 that ADR-043's test is read on. The scenario profile with the forum off, every agent answered by the scripted controls
of the 27B runs, the president restating at most 2 issues a tick; 300 runs (`run.py`, `report.py`, `RESULT.txt`).

| share | seeds in band (conviction / median) | mean turnout (conviction / median) | seeds above 0.85 (conviction / median) |
|---:|---|---|---|
| 0 | 16 / 9 | 0.836 / 0.861 | 12 / 19 |
| **0.05** | **24 / 21** | **0.796 / 0.821** | **3 / 7** |
| 0.10 | 27 / 25 | 0.751 / 0.775 | 1 / 1 |
| 0.15 | 25 / 27 | 0.708 / 0.733 | 0 / 0 |
| 0.20 | 28 / 28 | 0.664 / 0.687 | 0 / 0 |

No seed falls below 0.5 at any share. Re-elections per run do not move with the share (0.47 to 0.57 under the conviction president, 0.83
to 0.87 under the median one). The remaining failures are panel stability (2 seeds per arm, at every share) and volatility (0 to 3 seeds).

## Not settled

- 0.05 passes the rule with one seed to spare under the median president (21 of 30). 0.10 would have more room; it is not taken, since
  that would be choosing beyond the registered rule.
- Calibrated on the model engine's scripted runs only. The twin has its own turnout calibration (ADR-039, cost 0.02) and keeps 0 here.
- The 27B's own runs (four 8-year seeds) have not been run with it.
