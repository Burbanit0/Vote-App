# Polity features for 0.4.0

> **status:** decided 2026-12-27 by the owner: **the five suggested features are kept, with the full budget in 0.4.0**, and the two tests of item 2 are run. The four others are for later. Of the five, items 1 to 3 are done, except the re-election settings, which failed their test and stay off; of item 4 only the first step is built, and item 5 is built, tested and on in the scenario profile's rule runs, with its screen ([page](budget.md), [results](budget-test.md#results)).

0.4.0 waits for the new Polity features and the screens that go with them (the owner's call, 2026-12-25). This page proposes which ones.

## Suggestion in short

**Keep five, in this order:** show why people abstain, turn on the coalition and re-election rules, show the journalist's stories, the blank vote, the budget. **Leave four for later:** citizens with a stake, petitions in the news, press freedom, places to talk.

Two of the five are mostly screen work, one is a decision plus two tests, and two are new mechanisms. The budget is by far the largest.

## The list

Size is in pull requests, a rough guess.

| # | Feature | State today | Screen it needs | Size | Suggestion |
|---|---|---|---|---|---|
| 1 | Why people abstain | Shown in the explorer since 2026-12-27 | Reasons next to each election's turnout | 1-2 | **Keep** |
| 2 | Coalition and re-election rules | Coalition rules on in rule runs since 2026-12-27; re-election off | A law that passed over the president's block is marked in the record view and on the public page | 3-4 | **Keep**, rule runs only |
| 3 | The journalist's stories | Shown in the explorer's record view since 2026-12-27 | The story of each quarter in the record view | 1-2 | **Keep** |
| 4 | Blank vote with consequences | First step on in the scenario profile's rule runs ([page](blank-vote.md)); the rest waits for the list of reasons | Blank share, reasons, what it triggered | 4-5 | **Keep** |
| 5 | Budget | On in the scenario profile's rule runs since 2026-12-31 ([page](budget.md)) | Spending by area, debt, who reacts to a cut | 6-8 | **Keep**, in full |
| 6 | Citizens with a stake | Built, off, read on one seed | Mostly there: the record view shows their turns and messages | 1 | Later |
| 7 | Petitions told more often | [Plan written](press-petitions-plan.md) | None | 1-2 | Later (decided 2026-12-26) |
| 8 | Press freedom, and a way to censor the press | Not designed | A sign on the public page | 3-4 | Later |
| 9 | Places to talk (threads, caucuses, channels) | Not designed | A new view | 5 or more | Later |

After the last one kept: rerun the three reference runs and publish them again (1 pull request). The public site shows those three runs only, so none of the new features appears there before that.

## The five to keep

### 1. Why people abstain

**Built on 2026-12-27.** Each presidential and legislative election records why people stayed home (#1301), and the explorer now shows it beside the turnout, for both kinds of election. A run from before the reasons says "unavailable", the three published reference runs included until they are run again. The blank vote's screen can build on it.

### 2. Coalition and re-election rules

> Written before the tests of 2026-12-27. Their results, and what is on now, are in [their page](coalition-rules-tests.md#results).
> The latest readings (2026-12-30, version 22, without the budget: bills 55% and 56%, re-election 46% and 59% on two blocks of seeds) are in
> [the realism targets](realism-targets.md#results-at-version-22).

Two groups of settings, both built and off when this was written:

- **Coalition discipline and the override** ([ADR-048](../../adr/ADR-048-coalition-discipline-and-block-override.md)): partners back their government's bills, and a large enough majority can pass a bill over the president's block. Bills that become law go from 15% to 59%, just under the [target](realism-targets.md) of 60% to 85%.
- **Re-election** ([ADR-049](../../adr/ADR-049-re-election-of-a-sitting-president.md)): presidents who came from outside the parties can run again, presidents court voters, and voters are less sure about newcomers. Presidents who run again win 78% of the time instead of 42%; the target is 60% to 80%.

**They do not fit together yet.** With everything on, re-election reaches 86%, above its target. With only the first group on it is 49%, below. (Both were measured before a fix of 2026-12-26 to the coalition rules, and not again since.)

**The earlier advice, in the owner's todo, was to wait for the [failure signs](failure-signs.md).** The three signs that can be measured failed their test on 2026-12-26. Two need new measures, with no date. The third (a main issue ignored) can be read again now, with the coalition rules on for the test only; that is already its planned next step.

**Suggestion,** two tests on the processor, their rules written before running:

1. **The coalition rules:** read the "main issue ignored" sign again with them on, and check the share of bills on seeds not used so far. If the check on bills holds, turn them on. At 59%, it may not.
2. **Re-election:** test the two settings that do not make the president move (outsiders may run again, voters unsure about newcomers) together with the coalition rules, a mix never measured.

Work on seeds 1-30, then confirm on **61-90**. The targets page names 31-60 for that, but the failure signs have already used those, so that page needs a dated note if this is accepted. *(Pointer, 2027-01-02: it has since been [amended](realism-targets.md#amendment-2027-01-02-one-block-of-120-seeds).)* No page of the repository reads bills or re-election on 61-90; other tests may have run those seeds.

**Two limits.** The code refuses the coalition rules when a model plays the president, because it is not told about them, so this is for rule runs. And, from the owner's todo, turning them on means rerunning the comparison of the four systems.

### 3. The journalist's stories

**Built on 2026-12-27.** In scenario runs with a model president, a model journalist picks one story each quarter and readers react to it. The record view now shows it on a newspaper lane: the headline, what it is about, who reads the paper and, the first time a bill runs, how many readers it moved toward the bill. A run without a newspaper has no such lane.

**Not in the journal:** what a story does to its readers' view of the president is applied but not recorded per story, so the screen cannot show it.

**Limit:** the three public reference runs have no model, so no journalist. Its stories would show only in the explorer on a local run, unless a run with a model is published too. That needs the GPU and is a separate decision.

### 4. Blank vote with consequences

**Decided on 2026-12-25:** enough blank votes make the citizen chamber examine the issue and weaken the leader's mandate, up to a cap. Voters pick their reason from a list the chamber writes, with an "other" choice. Blanks are tested inside and outside the valid votes, at 5%, 10% and 20%.

**Decided on 2026-12-27**, after the count below:

- **Reasons first**, before the consequences.
- **The list stays the chamber's** and waits for a model chamber: it needs model runs on the GPU. **The consequences wait for it too.**
- **The examination puts a bill to a vote:** the chamber puts a bill on the most-cited issue before the assembly, voted on like any other. A new power, so [ADR-009](../../adr/ADR-009-ordinary-legislation.md) changes.
- **Who may vote blank instead of staying home**, in the owner's words: "If blank vote is in the result, people would go voted more but I do expect a part of them to stay home still I am not sure which group thought". So a share of each group (those who gave up, those who left), both 0 by default, 25%, 50% and 75% tested, the value chosen after the results.
- **It applies to presidential elections**, where the blank counts among the valid votes, and a returner's ballot does not help choose between two finalists.

**Already there:**

- More than 50% blank first choices cancel a presidential election, which is then held again without those candidates. On in the flagship, exploration and scenario profiles (`blank_vote_competitive`), off in `polity_config.yaml`.
- A blank that wins the runoff elects nobody. In those three profiles the vote is held again the next quarter, with the same candidates allowed and no limit on repeats.
- A president's starting mandate is the share of voters who rank them above blank, so blanks already weaken it.
- The citizen chamber exists.

**New:** the reasons, the chamber's examination, and the lower thresholds. The design must say whether the 50% rule stays, and what the capped effect adds to the one that exists, so that a blank is not counted twice. Both are still open.

**First step, done 2026-12-27** ([the count, the studies and the design](blank-vote.md)): in scenario runs, before this step was on, almost nobody voted blank (1.0 to 1.9% of voters in the presidential first round), so with today's rules a 10% threshold is almost never reached and the reasons come first. What needs no model, some of those who stay home coming back to vote blank, was built on 2026-12-27 ([ADR-051](../../adr/ADR-051-blank-return.md)); the owner picked 25% of both groups (2026-12-27), which [passes on new seeds](blank-vote.md#results-of-steps-4-and-5) and adds no new run label (at 100 citizens the blank does split ten seeds, against the expectation); it is on in the scenario profile's rule runs since 2026-12-28 (version 19, the owner's call), and off in runs with a model.

### 5. Budget

**Decided on 2026-12-25:** 70% of spending is already committed (50% and 85% are tested too). Debt has no fixed limit but costs more and more (the limit was replaced on 2026-12-28: above 200% of GDP the state is bankrupt and the run ends, [ADR-053](../../adr/ADR-053-budget-money-and-journal.md)). Only citizens who care about an area react when it is cut, in a weak and a strong version. Drifts, such as gifts before an election, are watched and not programmed. The studies, the design chosen and the pull requests: [budget.md](budget.md); the money and its journal, the yearly vote, the bankruptcy ending, who reacts to a cut and the screen are built, and after its [test on seeds](budget-test.md#results) the budget is on in the scenario profile's rule runs since 2026-12-31 ([ADR-053](../../adr/ADR-053-budget-money-and-journal.md)).

**Already there:** the society has positions on taxes, public spending, welfare, healthcare, education, defence and more, and laws move them. No money is behind them: a law costs nothing.

**Why it comes last:** a budget has to be voted. While 15% of bills pass, it would mostly measure deadlock, so item 2 comes first (the coalition rules are on: 58% and 63% pass at version 19). It starts, like the blank vote, with a page of studies.

**A smaller version for 0.4.0** is possible: spending by area, the committed share and the debt, with citizens' reactions in the next release. It would show a budget without its political cost, which is the interesting part, so it is not the suggestion.

## The four to leave

- **Citizens with a stake** ([ADR-047](../../adr/ADR-047-citizens-with-a-stake-proposed.md)): ten citizens each get a goal of their own (win office, win seats, or change one policy) and ways to pursue it: petitions, joining or starting a party, running for president, proposing a rule change, private messages. It needs a model. One seed was read (8 rule changes proposed, 4 passed), and the other seeds are "not for now" since 2026-12-24. It can stay in the code, off.
- **Petitions in the news**: give the journalist the facts it lacks, such as what a petition is about. Kept for later until a petition story has an effect on readers.
- **Press freedom**: a sign that warns when a leader controls the press. It needs a way to censor the press, so a new design, and the other three signs show that a sign can fail its test.
- **Places to talk**: discussion threads, party meetings and private channels for the citizens. The forum was the largest cost of a model run and moved nobody ([OBS-068](observations.md)), and recent model runs switched it off by hand. The scenario profile itself still has it on, for 10 speakers.

## What else 0.4.0 waits for

Every [work order](../vote-app/WORK_ORDERS_2026-11.md), including the three features of Phase 7. Six of them wait for an answer from the owner: D7 (which files need your review), D8 (a separate CI job for Polity) and D9 (each Phase 7 feature starts with a one-page design note that the owner agrees to).

## Decided (the owner, 2026-12-27)

1. Keep items 1 to 5; items 6 to 9 are for later.
2. Item 2: run the two tests, and turn the coalition rules on if the first one holds. **Done the same day:** it held and they are on; the re-election test failed and those settings stay off ([results](coalition-rules-tests.md#results)). An override is marked in the journal and on screen since the same day.
3. Item 5: the full budget, in 0.4.0.

## Where this comes from

- **Checked in the code (2026-12-27, `39b1fa03`):** which settings exist and are off, the refusal with a model president, what the record view keeps and drops, the reasons for abstaining missing from the pages, that the journal does not mark an override, what blank votes already do, the forum and the citizen chamber in the profiles, the three published runs.
- **Read in documents, not measured again:** every percentage, and the results on one seed.
- **Taken from the owner's todo:** the choices on the blank vote and the budget, the advice to wait for the failure signs, and the rerun of the four systems. Their longer design pages are in the claude.ai project and could not be read here; if they say more, they win over this page.
