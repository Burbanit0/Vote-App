# ADR-053: the budget's money and its journal

**Status**: Accepted — built, off by default (`budget.enabled` false) in every profile. Rule engine only. The money and
the yearly vote; nothing reads the debt yet (the interest a budget must cover is open, below).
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

## The yearly vote (second pull request, 2026-12-29)

- **Who and when.** At each year's first tick, after the books are closed and before that tick's bill, whoever sets the
  agenda drafts (the president; under cohabitation the government's initiating party, on its platform). Each of the six
  lines off the drafter's aim moves toward it by at most `legislation.max_bill_step` (0.1).
- **The vote.** One reading in the assembly, by the rules bills follow (majority, agreement, discipline). A partner is not
  bound to a budget that moves a line it owns away from its platform; if the budget passes, it leaves (ADR-042). The chamber
  never reviews a budget, so a suspended bill holds nothing up. The president blocks it only with
  `budget.cohabitation_block` (false: the second arm of the page's test), under the same override as a bill.
- **Only the budget moves the six lines.** Ordinary bills draft on the other 14 issues.
- **No budget.** Not passed, or blocked, last year's lines carry on. No new election, nothing else.
- **Every year has one.** A drafter whose aim the lines already stand at puts them unchanged to the vote. Partners bound by
  discipline or the agreement back it; with neither, nobody is brought closer to their platform and it "fails", with the same
  lines either way. A year that opens with no assembly or no president has none (the books are still journaled), and the
  run's closing tick opens a year that is never run, so no budget is voted there.
- **Journal.** `budget_proposed` and `budget_voted` (with `blocked` or `overridden`), apart from the bill events so budgets
  are not counted among bills (R1). A budget takes its `bill_id` from the bills' counter, so a `coalition_ruptured` names
  one thing. The record view and the pages do not read the two events yet.

## Open: what "cover the interest" means

The page gives "the share of the year's interest the budget must cover, by lowering a spending line or raising taxation,
starting with the one its proposer weighs least". Not built, because two points are left open and both change results:

- **Against what is it measured?** Against nothing (taxes minus spending must reach the share of the interest), against the
  drafter's own draft (the share is found on top of it), or against last year's budget (found on top of that, so it adds up
  year after year).
- **Which line first when all weigh alike** (a government drafting under cohabitation weighs every issue 1)?

## Alternatives set aside

- **Ignoring the setting on a model run**: a run whose config says "budget" and has none.
- **Hashing the section always** (ADR-048 and ADR-051 moved the three profile versions for settings that were off): it would
  refuse earlier checkpoints for settings that do nothing.
- **Journaling budgets as bills**: the pages would show them at once, and every count of bills would take them in.
- **Proposing nothing in a year that changes nothing**: the journal would not say whether the year had a budget.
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
- Who reacts, the screen, the test's rules and the bankruptcy ending: the pull requests that follow.
