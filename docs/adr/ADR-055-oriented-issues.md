# ADR-055: the ends the owner grouped go together in every run

**Status**: Accepted (on in the scenario profile's rule runs since 2026-12-30, version 21; off in its model runs, except under `--compare`, and in the
other profiles)
**Date**: 2026-12-30
**Context**: each citizen's 20 opinions come from two hidden leanings and a loading per issue, both drawn. Related issues
are therefore strongly tied, but which way is drawn too: high taxes go with large public services in one run and against
them in the next. The study of citizens from survey data (`docs/plan/polity/survey-citizens.md`, design A, in PR #1344,
not merged when this was written) proposed to set the directions by hand and keep the random strengths.

## Decision (the owner's, 2026-12-30)

"Go with design A, orient the issues by hand." Within a group these ends go together; how strongly stays random; the two
groups stay independent. Built off, then tested on seeds before he decides whether to turn it on.

**The directions are his choice, not a measured or empirical fact.**

| group | ends that go together |
|---|---|
| economy | high taxes, large public services, generous welfare, strong worker protection, protection of local industry, public housing, universal public care, a uniform public school, small subsidised farms, strict technology regulation |
| society | open immigration, civil liberties first, climate first, renewables only, international integration, low military spending, strict secularism, progressive values |
| in neither | regions, direct democracy |

The table in the code is `citizen.ISSUE_DIRECTIONS`. The setting is `citizens.orient_issues`; it needs
`position_dist: factor_structure` and the 20 named issues.

## How

The same draws in the same order. Then, for each grouped issue, the larger of its two loadings is put on its group's
axis (economy first, society second), pointing to the group's end, and the smaller one, sign as drawn, on the other. No
magnitude changes and no number is added. Two issues of one group are then within 90 degrees of each other: **whatever
the seed, their latent correlation is never negative**. Regions, direct democracy, the leanings, each citizen's
remainders and every other trait are those of the same seed with the setting off. Newcomers, opinion changes, resume and
the run's map redraw the structure from the run's config, so they use the oriented one. Off, nothing moves: the setting
is left out of the resume hash and the profile fingerprints.

## What it gives, and what it does not

Positions of 100 founding citizens, seeds 1-500, each issue turned to its group's end (73 pairs within a group, 80
across). A description of the draw, not a run.

| correlation | off | on |
|---|---|---|
| within a group, median pair | 0.01 | 0.75 |
| within a group, the weakest 5% of pairs below | -0.90 | 0.23 |
| within a group, pairs below 0 | 50% | 0.4% (lowest -0.20) |
| across the groups, median absolute value of a pair | 0.58 | 0.37 |
| across the groups, pairs above 0.8 in absolute value | 25% | 8% |
| the two group averages, median absolute value | 0.56 | 0.16 (95% of runs below 0.45) |

- **"Always together" holds in the model, not in every sample.** A tie can be close to zero, and 100 citizens then read
  it slightly below: 88 runs of 500 have at least one such pair.
- **The groups are independent on average, not pair by pair.** The direction across groups is drawn, but the smaller
  loading is kept, so in one run two issues of different groups can still be strongly tied, either way. As whole groups
  they are loosely tied: in the median run half the citizens lean to opposite sides, and in none fewer than 26%.

**Expected effect**: related issues go together the same way in every run, and parties are easier to read as left or
right (not measured). What it does to turnout, bills passed and the number of parties was read by the seeds test below.

## Alternatives set aside

- **One leaning per group** (each grouped issue loads only on its group's axis): the groups become fully independent
  (median absolute correlation across them 0.07, sampling noise), but within a group the median pair reaches 0.91, so
  the drawn strengths no longer matter much. It is the change to make if the owner reads "independent" pair by pair.
- **Fitted numbers from a survey** (design B): needs terms of use that are not settled.

## Diversity measurement

The setting removes one difference between runs by design: which ends of a group go together. How strongly, and the
directions across groups, still differ. The seeds test compared each arm's runs with each other
([results](../plan/polity/orient-issues-test.md#results), 2026-12-30, #1350): on 120 runs of 100 citizens no visible change
in how alike they are; on 30 runs of 500, "cannot tell" (-2.7%, 95% interval -12.7% to +9.4%, margin 10%). The run label
"churn", one run in each block at 100 with the setting off, does not appear with it on.

## Turned on (the owner's, 2026-12-30)

Asked "Should related opinions point the same way in every society (design A) in the scenario profile's rule runs? The
test on 120 new seeds found nothing better or worse; bills passed, re-election and presidents who run again could not be
settled.", the owner answered "Turn it on (Recommended)", described to him as: "Rule runs of the scenario profile use your
approved directions, as profile version 21. AI runs don't change."

- **Rule runs of the scenario profile only.** Model runs keep the drawn directions: their settings do not move. The
  profile has one version number, so a model run now says 21 too, and one begun at version 20 no longer resumes.
- **`--compare` (ADR-057) turns it on for both sides**, confirmed by the owner (2026-12-30,
  [ADR-057](ADR-057-rule-against-model-comparison.md)): the two societies must be drawn the same way. The config accepts it with a model, and no prompt says anything about how issues go together:
  an agent is told its own positions and each issue's two ends, which the setting does not change.
- **The published realism figures** ([realism-targets.md](../plan/polity/realism-targets.md)) were for versions 19 and 20,
  whose rule runs drew the directions, when this was decided. They were
  [read again at version 22](../plan/polity/realism-targets.md#results-at-version-22).
