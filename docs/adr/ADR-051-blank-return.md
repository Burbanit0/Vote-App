# ADR-051: some of those who stay home come back to vote blank (amends ADR-021)

**Status**: Accepted — built, off by default (`vote.blank_return_gave_up` and `vote.blank_return_left` 0), and on at 0.25
for both in the scenario profile's rule runs since version 19 (the owner's call, 2026-12-28). The owner picked 0.25 on
2026-12-27; it passes on the confirmation seeds ([results](../plan/polity/blank-vote.md#results-of-steps-4-and-5)).
**Date**: 2026-12-27
**Context**: in the scenario profile 1 to 2% of voters vote blank for president, while 6 to 10% of all citizens stay home
who would have found nobody acceptable ([count, studies and estimate](../plan/polity/blank-vote.md)). The owner expects more
people to vote when the blank is in the result, and a part of them to stay home still.

## Decision (the owner's, 2026-12-27)

At a **presidential** election, a citizen comes back to vote blank when all of these hold:

- they gave up (`disengaged`) or left (`exited`), ADR-021;
- no candidate on the field is acceptable to them, by the utility every ballot uses;
- ADR-045's habitual abstention does not keep them away;
- their draw, fixed for the run from (seed, citizen), is under their group's share. A larger share keeps a smaller one's
  returners.

Their ballot holds the blank alone: it counts in the first round, in the 50% rule and against the winner's mandate, and in a runoff
for no candidate (for the blank, when the blank is a finalist). Nothing else of ADR-021 changes: their state stays, they sign no petition and cast no legislative,
confidence or referendum vote. The condition is that the blank counts among the valid votes
(`institutions.blank_vote_enabled`); at a legislative election it gets no seat and is outside the threshold, so nobody comes
back there. ADR-039's indifferent abstainers stay home:
that test is run on engaged citizens only, and is not run again on a returner.

The outcome event records `returned_blank` when some did; `abstained` and `abstained_by.gave_up` drop by as many. Both
settings are refused with `vote.mode: llm`.

## Alternatives set aside

- **One share for both groups**: which group comes back is not known, and those who only gave up are too few to move
  anything (under 1 point of blank), so the two are tested apart.
- **A full ranking under the blank**, as other blank voters cast: a citizen who came back to say "none" would help pick
  the winner.
- **A fresh draw at each tick** (ADR-045's way): the same people returning keeps runs comparable across shares.
- **A fixed list of reasons written by us**: not adopted; the list waits for a model chamber, and the consequences with it.

## Diversity measurement

Run on 2026-12-27 ([step 5](../plan/polity/blank-vote.md#results-of-steps-4-and-5), seeds 1-10, 100 and 500 citizens). At 0.25 for
both, every run keeps its label, so no new label, and it is not shown to be more varied. At 100 citizens the blank reaches 10% in
4 runs of 10 (1 today), which meets the plan's falsifier there: the expectation is wrong at that size.

## Turned on (2026-12-28)

In the scenario profile, on the rule engine only: nothing was run with a model, so a model run keeps both at 0, as it
does not get ADR-048's coalition rules. Scenario version 18 to 19: an earlier scenario checkpoint does not resume.
[What it changes, and which published figures predate it](../plan/polity/blank-vote.md#turned-on-in-the-scenario-profiles-rule-runs).

## Not settled

- **A model run.** The setting is untested there, and refused with `vote.mode: llm`.
- **The share.** No study gives how many abstainers would come back to vote blank.
- **Turnout.** From a share of 0.5 of those who left, more than a third of runs go above ADR-039's band (seeds 1-30).
  At 0.25, read on 2026-12-28, seeds 61-90 do too: 16 of 30 runs keep turnout inside it (21 at 0)
  ([results](../plan/polity/realism-targets.md#results-at-version-19)).
- **Forecasts** (today's ballots, for a president's method stakes and a referendum) do not count returners.
- A newcomer who takes a citizen's slot (ADR-035) takes the slot's draw.
