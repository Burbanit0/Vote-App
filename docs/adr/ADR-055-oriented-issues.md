# ADR-055: the ends the owner grouped go together in every run

**Status**: Accepted (built, off in every profile)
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

**Expected effect** (not measured): related issues go together the same way in every run, and parties are easier to read
as left or right. The effect on turnout, bills passed and the number of parties is unknown: the seeds test comes next.

## Alternatives set aside

- **One leaning per group** (each grouped issue loads only on its group's axis): the groups become fully independent
  (median absolute correlation across them 0.07, sampling noise), but within a group the median pair reaches 0.91, so
  the drawn strengths no longer matter much. It is the change to make if the owner reads "independent" pair by pair.
- **Fitted numbers from a survey** (design B): needs terms of use that are not settled.

## Diversity measurement

**Not run.** The setting removes one difference between runs by design: which ends of a group go together. How strongly,
and the directions across groups, still differ. How alike the runs' parties, bills and turnout become is for the seeds
test, comparing runs with each other, before any decision to turn it on.

## Not settled

- **Turning it on.** It would take a new profile version and a new reading of the realism targets.
