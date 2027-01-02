# ADR-053: the budget's money and its journal

**Status**: Accepted. Built. **On in the scenario profile's rule runs since 2026-12-31 (version 23)**, the owner's call
([below](#turned-on-the-owners-2026-12-31)); off by default (`budget.enabled` false), in the flagship and exploration
profiles, and on the model engine, which refuses it. No citizen reads the money or the debt.
**Date**: 2026-12-28
**Context**: a law costs nothing: there are positions on taxes and spending, and no money behind them. The
[page of studies](../plan/polity/budget.md) holds the counts, the studies, the designs and the expected effects (E1 to E9);
the owner chose design B and answered its six questions the same day. This records the first three of its pull requests, and
the bankruptcy ending (the owner, 2026-12-28).

## Decision

Once a year the run books what the policy in force costs and brings in, in years of the starting budget, and journals it
(`budget_status`: spending, revenue, interest, debt).

- **Lines.** Spending: the positions on public spending, welfare, healthcare, education and defence. Revenue: taxation.
  With the budget on, only the yearly vote moves them (below); the books follow.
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
  `config.json` lists the new section. The `legislation` scenario of `golden/polity_golden.json` pins all three files for a
  run with laws and no budget, with hashes written by the code from before the vote.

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
  one thing. The record view does not read the two events yet; the atlas's Flow page shows them (UI-9).

## The interest a budget must cover (the owner, 2026-12-29)

The page gives "the share of the year's interest the budget must cover, by lowering a spending line or raising taxation,
starting with the one its proposer weighs least". It left two points open, and the owner answered both:

- **Measured on top of the drafter's own draft** ("On top of its draft"). The budget's taxes minus spending must be the
  draft's plus `budget.interest_covered` times the year's interest. What the draft overspends is still borrowed.
- **A tie between lines weighed alike** ("Closest to its programme"): the cut or tax rise the drafter's programme is closest
  to wanting comes first. It is the case of a government drafting under cohabitation, which weighs every issue 1. Where the
  proposer does weigh the lines, the page's rule stands: the one it weighs least.

As built, `interest_covered` is 0 (none, the default), 0.5 or 1, and any share between them is accepted.

- **The interest** is that of the year being budgeted, on the debt it opens with, as the books will count it.
- **Each line is taken as far as it goes** before the next: to `max_bill_step` from where it stood, or to 0 or 1. So the
  cover can undo the draft's own rise of that line. "Closest to wanting" is how far the programme stands from the policy in
  force in the saving direction (below it for a spending line, above it for taxation); a last tie takes the lower issue.
- **When the lines cannot find it all** in one budget, they give what they can, the rest is borrowed, and
  `budget_proposed` says how much is `unmet`. Nothing is carried to the next year except through the debt.
- **Debt at 0 or below** (savings) has no interest: nothing is found, and the three settings give the same budget.

## The bankruptcy ending (the owner, 2026-12-28; built 2026-12-30)

The owner's rule: debt works as in real life, the interest rate is the rate of trust and rises with the debt, and above
200% of GDP the state is bankrupt; a state that has lost its autonomy is the end of the society, and of the run. It
replaces the earlier "debt has no fixed limit" (2026-12-25).

- **The ceiling.** `budget.bankruptcy_debt`, **5** years of the starting budget: 200% of GDP with a budget of 40% of GDP, the
  page's assumption. The model has no growth, so GDP stays what it was when the run began. A debt **above** the ceiling
  bankrupts; a debt at it does not.
- **When.** At the books, the only moment the debt moves: the first tick of the next year. No year is cut in the middle.
- **What the end means.** `society_ended` (`year`, `cause` "bankruptcy", `debt`, `ceiling`) is the journal's last line. What
  came before it in that tick has happened, an election included; no budget or bill is voted and no later phase runs. The
  checkpoint is written, and a resume runs no further tick, since the debt it holds is above the ceiling.
- **Readers.** The digest says `ended`; terms, office occupancy and coalition lifespans stop at that tick; the journal
  invariants expect no election after it; the yearly pressure series has no reading for the year that never started.
  The pages do not read the ending yet: the run list shows such a run as unfinished (ticks reached short of ticks
  planned), and the timeline names the event `society_ended` as it is.
- **The interest rate** already rose with the debt (the formula above). Nothing else moves it: "trust" here is the price of
  the debt, not the citizens' trust in anyone.

## Who reacts to a cut (third pull request, 2026-12-30)

The page's words: "A citizen with 0.10 or more on a line judges its cut; the others ignore it. Weak: as they judge any
policy today. Strong: a cut counts three times. Raises are judged as today." `budget.cut_reaction` is `none` (the default:
every citizen judges a cut as any other move), `weak` or `strong`. The 0.10 and the three times are constants
(`simple_rules.CARES`, `budget.CUT_WEIGHTS`): the owner answered Q6 and the test's arms are weak and strong only.

**What judging a policy is today.** `simple_rules.policy_gain`: how much closer the policy came to the citizen, over the
sitting president's term or since the assembly was elected, on their priorities. The reaction changes that one function,
for those two records, so it changes exactly what reads them:

- the vote for a sitting president, and in part for their party's candidate (`vote.policy_retrospection`);
- approval, hence legitimacy, hence a floor recall or a confidence vote;
- the legislative vote for the governing parties, and so who deserts to another party (ADR-024).

Not changed: how far a candidate's or a party's platform is from a citizen; anger, petitions, street pressure and the
ballot of a confidence vote, which read the president's own positions and not the policy; press stories, which tell bills
and pledges and never a budget; the sortition chamber, which reviews no budget. No new channel, no new journal field.
At `none` a run is byte for byte as before the setting, and a budget run's config hash is the same too.

**Working choices** (the page leaves them open; the reading closest to its words):

- **A cut** is a spending line that stands lower than where the judged record begins: the net move over the term, not each
  budget's. A line cut and then raised back is no cut.
- **Lines** here are the five spending lines. A fall of taxation is not a cut: it is judged as today, as raises are.
- **"Ignore it"**: that citizen sees the line where it stood.
- **"Counts three times"**: what the cuts do to the citizen's judgement, the judgement with them less the judgement with
  those lines left where they stood, is multiplied by three. It is three times for a citizen who wanted more, and also
  three times the other way for one who wanted less. **Confirmed by the owner** (2026-12-30): asked whether the cut
  should also count three times in the government's favour with those who wanted less, he answered "Both, as built".
- **Who cares** is read on the priorities the judgement itself uses at that moment, the press's raised attention included.

## Turned on (the owner's, 2026-12-31)

The [test on seeds](../plan/polity/budget-test.md#results) had all six settings pass, proposed `half-weak` by the order
agreed beforehand, and passed it too with the president's block. Asked by question tool, the owner chose **"On, with the
block"**, described to him as: "Same setting, but the president can block budgets. It also passed; the government's
budgets then pass 34% of the time instead of 80%, with fewer cuts and tax rises."

| setting | in the scenario profile's rule runs |
|---|---|
| `budget.enabled` | true |
| `budget.interest_covered` | 0.5 (half) |
| `budget.cut_reaction` | `weak` |
| `budget.cohabitation_block` | true |
| the rest (`committed_share` 0.7, `tax_weight` 0.3, `interest_rate` 0.02, `interest_per_year_of_debt` 0.015, `bankruptcy_debt` 5) | the config file's, as tested |

- **A blocked budget is overridden as a bill is** (ADR-048: two thirds of the seats), as the test ran it.
- **Version 23** of the scenario profile. Its rule fingerprint in `golden/polity_profiles.json` moves; the model one does
  not. The profile gives the arm tested, run for run (seeds 1-30 and 4001-4200).
- **Rule runs of version 22 and 23 differ**: in the tested arm every run's yearly series differs from the budget off (230
  of 230 seeds). Figures read at version 22 describe that version.
- **What it was not turned on for**: the test showed no gain in realism ([seeds 1-30 included](../plan/polity/budget-test.md#after-the-results-the-owners-choice-and-the-block-on-seeds-1-30)).
- **Model runs, the flagship and the exploration profiles keep it off.** Under `--compare` the two sides now differ, which
  is [not decided](ADR-057-rule-against-model-comparison.md#the-budget-version-23-the-two-sides-differ-not-decided).

## Alternatives set aside

- **Ignoring the setting on a model run**: a run whose config says "budget" and has none.
- **Hashing the section always** (ADR-048 and ADR-051 moved the three profile versions for settings that were off): it would
  refuse earlier checkpoints for settings that do nothing.
- **The share measured against nothing** (taxes minus spending must reach it): debt would barely grow once it appeared, so
  half and all would give nearly the same. **Against last year's budget**: it adds up, and tightens until the debt is
  repaid.
- **Among lines weighed alike, the lower issue first** (a government would always raise taxes before any cut) **or an
  even spread** over the six.
- **Journaling budgets as bills**: the pages would show them at once, and every count of bills would take them in.
- **Proposing nothing in a year that changes nothing**: the journal would not say whether the year had a budget.
- **Reading the policy at the year's opening**: the last record would open a thirty-first year that is never run.
- **Averaging the policy over the year**: more state to carry, and the budget vote sets a year's lines at its start.
- **Three times only for those a cut harms**, **three times the depth of the cut** or **three times the line's weight**:
  none is what "a cut counts three times" says.
- **Playing the ending tick out**: a bankrupt state would still vote a budget and a law.

## Not settled

- **How often the ending is reached** was measured on that test's settings only (30 years, 100 citizens): at most 4 runs
  in 200. The rate is linear in the debt, so interest compounds quadratically: a deficit before interest held at 0.1 of
  the starting budget passes 5 years of budget before year 30. The ceiling also keeps the debt finite, unless it is set
  very high.
- **Ensembles.** The readings that compare runs year by year cut to the shortest one (`trajectory.py`), so one early
  bankruptcy shortens the comparison of all. The test counts a bankrupt run apart, and so does `polity_realism.py`; the
  other measurement scripts do not ([how a bankrupt run is read](../plan/polity/budget-test.md#how-a-bankrupt-run-is-read)),
  and since version 23 they run with a budget.
- **The committed share sets a slope, not a floor.** A society whose five lines start above 0.5 on average and are all cut
  to 0 would spend less than the committed share. The counts see nothing near such cuts.
- **The reaction to a cut shows nothing visible** in the test (the page's E6): presidents whose term cut more are not
  visibly re-elected less, with either reaction. Whether a governing party loses members or votes was not read.
