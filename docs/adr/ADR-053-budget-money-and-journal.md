# ADR-053: the budget's money and its journal

**Status**: Accepted — built, off by default (`budget.enabled` false) in every profile. Rule engine only. Nothing reads the money.
**Date**: 2026-12-28
**Context**: a law costs nothing: there are positions on taxes and spending, and no money behind them. The
[page of studies](../plan/polity/budget.md) holds the counts, the studies, the designs and the expected effects (E1 to E9);
the owner chose design B and answered its six questions the same day. This is the first of its pull requests.

## Decision

Once a year the run books what the policy in force costs and brings in, in years of the starting budget, and journals it
(`budget_status`: spending, revenue, interest, debt).

- **Lines.** Spending: the positions on public spending, welfare, healthcare, education and defence. Revenue: taxation.
  Ordinary laws still move all six, and the books follow; only the budget will move them once its vote exists.
- **Formula** (the page's). Spending = 1 + 2 × (1 − committed share) × average rise of the five lines. Revenue = 1 + 2 × 0.3 ×
  rise of taxation. Rises are counted from the policy the run started on, so a run starts balanced. Deficit = spending −
  revenue + interest. Interest = (2% + 1.5 points × debt) × debt; savings (a debt below 0) earn and cost nothing.
- **Settings** (`budget.*`, ratios checked on load): the committed share, 0.7 (the owner's; 0.5 and 0.85 are to be tested);
  the 0.3 weight on taxation, the 2% rate and the 1.5 points are **the page's choices, not sourced figures**.
- **When.** A year is closed at the next year's first tick, before that tick's bill, beside `policy_status`: its books read
  the policy it ends on, and the interest is on the debt it opened with. The page does not say at which moment of the year
  the policy is read: this is the reading taken here. So the record at tick 0 is the balanced opening, and a 30-year run has
  31 records, the opening and thirty years.
- **Carried.** The starting policy and the debt stay with the legislature, across presidents and assemblies, and in the
  checkpoint. Snapshots are per citizen and do not change.
- **Model engine: refused**, not ignored (`llm.enabled` with `budget.enabled`), as ADR-048 and ADR-051 refuse theirs: no
  model is told about a budget. `legislation.enabled` is required: without it there is no policy to cost.
- **Off, nothing moves.** The `budget` section is left out of the config hash while it is off, so no profile version
  changes, an earlier checkpoint resumes, and the journal, checkpoint and snapshots are the same bytes (E1). A run's
  `config.json` lists the new section.

## Alternatives set aside

- **Ignoring the setting on a model run**: a run whose config says "budget" and has none.
- **Hashing the section always** (ADR-048 and ADR-051 moved the three profile versions for settings that were off): it would
  refuse earlier checkpoints for settings that do nothing.
- **Reading the policy at the year's opening**: the last record would open a thirty-first year that is never run.
- **Averaging the policy over the year**: more state to carry, and the budget vote will set a year's lines at its start.

## Not settled

- **Debt has no ceiling** (the owner's choice), and the rate is linear in it, so interest compounds quadratically: a
  deficit before interest held at 0.1 of the starting budget gives about 10 years of budget of debt after 30 years, at 0.2
  about 1,200. The page already says a run with very high debt is outside what the model can say; nothing stops one. On a
  longer run it overflows: at 0.2 held, the debt is infinite by year 38, and the journal then holds `Infinity`, which a
  strict JSON reader rejects. No cap is set, since that would be a limit on the debt.
- **The committed share sets a slope, not a floor.** A society whose five lines start above 0.5 on average and are all cut
  to 0 would spend less than the committed share. The counts see nothing near such cuts.
- The vote, what happens without a budget, who reacts, the screen and the test's rules: the pull requests that follow.
