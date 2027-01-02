# ADR-059: a citizen who approves of the president discounts bad results

**Status**: Proposed — built, off by default (`vote.blame_discount` 0). No profile turns it on. Its
[test](../plan/polity/blame-filter-test.md#results-2027-01-02) was run on 2027-01-02: 0.33 passes and is the proposal.
**Date**: 2027-01-02
**Context**: a sitting president who runs again wins about half the time, against a
[realism target](../plan/polity/realism-targets.md) of 60% to 80%. In the model every citizen holds the president to
account for the term's results in the same way, whatever they think of the president. The owner asked for the filter on
2027-01-02, from that week's research radar.

## The evidence

| study | what it shows | what it does not |
|---|---|---|
| Tilley and Hobolt, [*Is the Government to Blame?*](https://personal.lse.ac.uk/HOBOLT/Publications/JOP.pdf), Journal of Politics 73(2), 2011. Survey experiments in Britain | Party loyalty has "pervasive effects on responsibility attributions, but somewhat weaker effects on evaluations of performance": government supporters "appear ready to absolve the government" of a crisis they acknowledge | It conditions on party identity, not on approval |
| Dalmış, [report on a phone survey in Türkiye](https://www.alphaxiv.org/abs/socarxiv:chys6), 2026, 1,047 people, a preprint | Among the governing party's voters, a bit more than a quarter of those who approve of the president blame government policy for economic hardship, and three quarters of those who disapprove or are undecided | One country, one wave, a correlation: it cannot say whether approval shields from blame, or blame ends approval |

**So the direction is supported, and neither the size nor the causal step from approval itself is.** The survey's two
shares give a discount of about two thirds at most (1 − 0.27/0.75), a ratio of shares of people and not of weights.

## Decision

**`vote.blame_discount`** in [0, 1], 0 by default. A citizen who approved of the president at the last approval reading
does not hold that share of a bad result against them.

- **What is a result:** the two things a term presides over, each on its own, when below 0: how far enacted policy
  moved away from the voter (`policy_retrospection`, ADR-009) and the economy (`economic_voting`, ADR-034). Good results
  count in full. The record term (legitimacy, which approval itself feeds), the press and a scandal are not results and
  are not discounted.
- **Where:** wherever these results are judged against the president: their approval, the presidential vote on them and
  on their party's candidate. The legislative vote judges the governing parties and is left alone.
- **Protest and recall** judge distance from the president, not results, so the filter does not reach who signs a
  petition, who mobilises, or how a confidence vote is cast. It acts on a recall only through approval: approval is
  half of the support that moves legitimacy in the scenario profile, and legitimacy under the floor calls the vote.
- **Who approves:** the citizens the last approval reading counted (`legitimacy.approval_weight` > 0, every tick in
  the scenario profile), noted on each as the president they approve of. Nobody has to be reset: another president's
  approvers are judged with full blame.
- **Rule engine only**, like the budget (ADR-053): refused with `llm.enabled`, so no prompt or briefing changes. It is
  also refused where it would do nothing: no approval reading, or neither result judged.

### The loop, and why it stays bounded

Approval decides who discounts, and the discount enters the next approval. It is a memory, not an amplifier:

- **It never makes an approver.** A citizen who did not approve at the last reading is judged with full blame.
- **It has a ceiling that does not depend on the loop:** at most the approval there would be with no bad result at all.
- **It ends:** below a discount of 1, results bad enough still lose an approver, who is then judged with full blame.
- Approval leaves the record term out, so legitimacy does not feed the filter back.

What it does is delay: a supporter gained in good times stays longer in bad ones. At a discount of 1 that delay lasts as
long as the citizen stays within tolerance of the president's positions, which is why 1 is read as a ceiling only.

## The form not built, for the owner

**Blame moved to others instead of discounted** (an approver puts the bad results on the assembly, or on the other
camp). It would change the legislative vote and the challengers' utilities, and needs a rule for who receives the
blame. Discounting is the smaller change and touches only the president, who is what the target reads.

Also not built: keying the filter on party membership instead of approval (closer to Tilley and Hobolt, and it has no
loop), and a filter that never notes anything (discounting only for those who approve despite full blame), which could
not change anyone's approval.

## Expected effect

Approval higher (by construction), and more presidents who run again re-elected, more so at a higher discount. A
president who never moves from their pledge, the rule engine's default, should lose office less often. Whether they gain
more than one who moves toward the citizens is not predicted. The [test](../plan/polity/blame-filter-test.md) decides.

## Consequences

- One field per citizen (`approved_president`), in checkpoints only once set. At 0, journals, snapshots, checkpoints and
  config hashes are unchanged and no profile version moves; a run's `config.json` lists the setting at 0.
