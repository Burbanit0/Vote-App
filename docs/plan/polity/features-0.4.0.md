# Polity features for 0.4.0: the draft list

> **status:** draft written 2026-12-27, for the owner to keep or cut line by line. Nothing here is built because of this page, and no run was made for it.

0.4.0 waits for the new Polity features and the screens that go with them (the owner's call, 2026-12-25). This page proposes which ones.

## Suggestion in short

**Keep five, in this order:** show why people abstain, turn on the coalition and re-election rules, show the journalist's stories, the blank vote, the budget. **Leave four for later:** citizens with a stake, petitions in the news, press freedom, places to talk.

Two of the five are mostly screen work, one is a decision plus a test, and two are new mechanisms. The budget is by far the largest: if the release has to come sooner, it is the one to cut.

## The list

Size is in pull requests, a rough guess.

| # | Feature | State today | Screen it needs | Size | Suggestion |
|---|---|---|---|---|---|
| 1 | Why people abstain | In the election's journal, not shown | Reasons next to each election's turnout | 1 | **Keep** |
| 2 | Coalition and re-election rules | Built, off everywhere | Mark a law that passed over the president's block | 2-3 | **Keep**, rule runs only |
| 3 | The journalist's stories | On in runs with a model president, not shown | The story of each quarter in the record view | 1-2 | **Keep** |
| 4 | Blank vote with consequences | Main choices made, not built | Blank share, reasons, what it triggered | 4-5 | **Keep** |
| 5 | Budget | Main choices made, not built | Spending by area, debt, who reacts to a cut | 6-8 | **Keep**, or cut first |
| 6 | Citizens with a stake | Built, off, read on one seed | Mostly there: the record view shows their turns and messages | 1 | Later |
| 7 | Petitions told more often | [Plan written](press-petitions-plan.md) | None | 1-2 | Later (decided 2026-12-26) |
| 8 | Press freedom, and a way to censor the press | Not designed | A sign on the public page | 3-4 | Later |
| 9 | Places to talk (threads, caucuses, channels) | Not designed | A new view | 5 or more | Later |

After the last one kept: rerun the three reference runs and publish them again (1 pull request). The public site shows those three runs only, so none of the new features appears there before that.

## The five to keep

### 1. Why people abstain

Each presidential and legislative election now records why people stayed home (#1301). The explorer's election table shows turnout and the blank share, not the reasons. This is the smallest item, and the blank vote's screen can build on it.

### 2. Coalition and re-election rules

Two groups of settings, both built and off:

- **Coalition discipline and the override** ([ADR-048](../../adr/ADR-048-coalition-discipline-and-block-override.md)): partners back their government's bills, and a large enough majority can pass a bill over the president's block. Bills that become law go from 15% to about 60%; the [target](realism-targets.md) is 60% to 85%.
- **Re-election** ([ADR-049](../../adr/ADR-049-re-election-of-a-sitting-president.md)): presidents who came from outside the parties can run again, presidents court voters, and voters are less sure about newcomers. Presidents who run again win 78% of the time instead of 42%; the target is 60% to 80%.

**They do not fit together yet.** With everything on, re-election reaches 86%, above its target. With only the first group on it is 49%, below.

**The earlier advice was to wait for the [failure signs](failure-signs.md). It no longer works:** the three signs that can be measured failed their test on 2026-12-26, and no date is set for new ones. One of them (a main issue ignored) even needs bills to pass before it can be read again. Waiting would block the release for good.

**Suggestion:** turn the first group on. For re-election, first test the two settings that do not make the president move (outsiders may run again, voters unsure about newcomers) together with the first group, a mix never measured. Write the rule for accepting it before running, use seeds 1-30, then confirm on seeds 31-60, which nobody has looked at. This needs the processor only.

**Two limits.** The code refuses the coalition rules when a model plays the president, because it is not told about them, so this is for rule runs. And turning them on means rerunning the comparison of the four systems.

### 3. The journalist's stories

In scenario runs with a model president, a model journalist picks one story each quarter and readers react to it. The record view receives those events and drops them: a reader sees the effect on opinion and never the story. The view only draws a curve of the gap between promises and acts.

**Limit:** the three public reference runs have no model, so no journalist. Its stories would show only in the explorer on a local run, unless a run with a model is published too. That needs the GPU and is a separate decision.

### 4. Blank vote with consequences

**Decided on 2026-12-25:** enough blank votes make the citizen chamber examine the issue and weaken the leader's mandate, up to a cap. Voters pick their reason from a list the chamber writes, with an "other" choice. Blanks are tested inside and outside the valid votes, at 5%, 10% and 20%.

**Already there:** a blank vote exists, and an option lets it cancel an election above a threshold (off). The citizen chamber is on in the scenario profile. The reasons, the examination and the weaker mandate are new.

**First step:** count how many people vote blank today. If it is almost nobody, no threshold is ever reached and the reasons must come first. Then a page of studies and expected effects, for the owner to read before any test.

### 5. Budget

**Decided on 2026-12-25:** 70% of spending is already committed (50% and 85% are tested too). Debt has no fixed limit but costs more and more. Only citizens who care about an area react when it is cut, in a weak and a strong version. Drifts, such as gifts before an election, are watched and not programmed.

**Already there:** the society has positions on taxes, public spending, welfare, healthcare, education, defence and more, and laws move them. There is no money: a law costs nothing.

**Why it comes last:** a budget has to be voted. While 15% of bills pass, it would mostly measure deadlock, so item 2 comes first. It starts, like the blank vote, with a page of studies.

**A smaller version for 0.4.0** is possible: spending by area, the committed share and the debt, with citizens' reactions in the next release. It would show a budget without its political cost, which is the interesting part, so it is not the suggestion.

## The four to leave

- **Citizens with a stake** ([ADR-047](../../adr/ADR-047-citizens-with-a-stake.md)): one seed was read (8 initiatives, 4 passed), and the other seeds are "not for now" since 2026-12-24. It can stay in the code, off.
- **Petitions in the news**: kept for later until a petition story has an effect on readers.
- **Press freedom**: needs a way to censor the press, so a new design, and the other three signs show that a sign can fail its test.
- **Places to talk**: the forum was the largest cost of a model run and moved nobody ([OBS-068](observations.md)), which is why it is off in scenario runs.

## What else 0.4.0 waits for

Every [work order](../vote-app/WORK_ORDERS_2026-11.md), including the three features of Phase 7. Six of them wait for an answer from the owner: D7 (which files need your review), D8 (a separate CI job for Polity) and D9 (which of the three Phase 7 features is designed first).

## What to decide

1. Keep or cut each line of the table.
2. Item 2: turn the coalition rules on without waiting for the failure signs, and run the re-election test?
3. Item 5: the full budget in 0.4.0, or in the next release?

## Where this comes from

- **Checked in the code (2026-12-27, `39b1fa03`):** which settings exist and are off, the refusal with a model president, what the record view keeps and drops, the reasons for abstaining missing from the pages, the citizen chamber on in the scenario profile, the three published runs.
- **Read in documents, not measured again:** every percentage, and the results on one seed.
- **Taken from the owner's todo:** the choices on the blank vote and the budget. Their longer design pages are in the claude.ai project and could not be read here; if they say more, they win over this page.
