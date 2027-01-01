# ADR-057: a separate setup to compare a rule run with a model run

**Status**: Accepted. The separate setup, the model's freedom, its journalist, the forum on, the voting values, the two
coalition rules off and the oriented issues are the owner's choices. How many model runs the first comparison has is not
decided, and none has been run
**Date**: 2026-12-30
**Context**: the scenario profile builds a different society on each engine: 27 settings differ at version 20 (28 at
versions 21 and 22: 21 turns ADR-055's oriented issues on for rule runs only, 22 changes no setting; 32 at version 23,
which turns [the budget](#the-budget-version-23-the-two-sides-differ-not-decided) on for rule runs)
([DATA-8's page](../plan/polity/rule-ai-settings.md) counted 26 at version 19; ADR-056 added `campaign.outsiders`).
Some of those differences are the point (the model plays the leaders and may change the rules). Others are two
calibrations or an untried side (turnout, the blank return, the coalition rules, the press), and a gap between two runs
could then come from either.

## Decision

The owner's, 2026-12-30, on "Rule vs AI": "Yes, separate setup (Recommended)", and: "I like the ai to be free that is
also part of the observations / What are the initiative it will take".

Then, the same day, on two questions:

- "When we compare rule runs with AI runs, who picks the news stories on the AI side?": "AI journalist (Recommended)",
  described to him as: "The AI side keeps its journalist, in line with your wish to leave the AI free. Press reach and
  effects are the same on both sides, but part of any gap may come from the choice of stories."
- "In comparison runs, should the AI side have the forum?": "With the forum", described as: it shows every kind of
  initiative, party moves included, at about double the GPU time (about 4 hours for 30 years instead of 2).

Also the same day, on the three settings both sides share that had been working choices (turnout and blank-vote values
from the rule side, coalition rules off, design A on for both): "Confirm all three (Recommended)". The question said that
with the coalition rules off, rule runs pass about 15% of bills instead of 59%. To how many 30-year model runs the first
comparison should have, he answered "Not yet".

`run_polity_flagship.py --compare`, with `--profile scenario` only, is an overlay
(`profiles.comparison_config`) applied after the profile and the other flags. It is off by default, and the profiles,
their versions and their hashes do not move. Each run records it: `run.run_label` is `compare-<years>y-p<population>`
(in `config.json` and `run_metadata.json`'s `config_overrides`).

```bash
# rule side (CPU, seconds)
python scripts/run_polity_flagship.py --profile scenario --compare --population 100 --seats 15 --seed 42 --run-id rule-42
# model side: the same options, plus --engine llm and ADR-052's server options, and no --without forum
# (the GPU: the owner's go)
python scripts/run_polity_flagship.py --profile scenario --compare --population 100 --seats 15 --seed 42 --run-id ai-42 --engine llm ...
# what the model took on itself (amendments, its president's bills, coalition answers, ...), and from which tick the two
# sides no longer share the rules; on either side, what was decided by rule (other bills, coalitions) is counted apart
python scripts/polity_initiatives.py <output dir>/ai-42
python scripts/polity_initiatives.py <output dir>/rule-42
```

### What is made equal

| Settings | Both sides | Why |
|---|---|---|
| `vote.turnout_cost`, `habitual_abstention`, `blank_return_gave_up`, `blank_return_left` | 0.02, 0, 0.25, 0.25 (the rule side's) | the rule engine is the reference and its realism was measured there |
| `legislation.coalition_discipline`, `block_override_ratio` | off, 0 | the config refuses them with a model president, whose briefing does not tell these rules |
| `citizens.orient_issues` (version 21) | on | both societies are drawn the same way; on is the rule side's, the config accepts it with a model and no prompt becomes false |
| `vote.press_reach`, `press_judgement`, `press_scandal`, `press_opinion` | 0.5, 4.0, 0.05, 0.1 (the model side's) | ADR-046's sizes |
| `vote.press_editor` | **differs**: the model journalist, and the `watchdog` script | the journalist is a model role. `watchdog` is the only script that runs scandals, so `press_scandal` acts, and it picks among the journalist's kinds of news. A rule president never leaves the pledge, so it never runs a pledge story |

The press editor is the one setting of the three groups that still differs, by the owner's choice above. The first two
rows and the oriented issues are confirmed by the owner (2026-12-30, above).

Everything else stays as each side has it: the model side keeps its amendments, its refusal to leave, its parties and its
campaigns (not `--freeze-amendments`). A comparison run keeps the forum on (the owner's choice): without it no one can
join, leave or found a party. It is on by default with `--profile scenario --engine llm`, so nothing has to be passed; a
launcher script that adds `--without forum` of its own must drop it. `--without forum` and `--stakeholders` can only go
on the model side: a rule run has no forum to turn off and no amendments for stakeholders, and refuses both.

## The budget (version 23): the two sides differ, not decided

Version 23 turns [ADR-053's budget](ADR-053-budget-money-and-journal.md#turned-on-the-owners-2026-12-31) on in the
scenario profile's rule runs, and the config refuses it with a model. `--compare` was not changed, so **its rule side now
has a budget and its model side has none**. That is not one of the differences the owner agreed, and no choice is made
here:

- On the rule side the six lines (taxation and five areas of spending) move only through one yearly budget, and ordinary
  bills draft on the other 14 issues. On the model side they move through ordinary bills, the president's included. So
  "bills passed", the reading [the first comparison](../plan/polity/first-comparison.md) expects most of, no longer counts
  the same bills.
- A rule society can go bankrupt and end; a model one cannot. `polity_compare_read.py` does not read that ending.

| the ways out | cost |
|---|---|
| run the comparison on a commit at version 22 (before the budget), as its plan names | no code; nothing built since is in it |
| `--compare` turns the budget off on the rule side | one line in `comparison_config`; the rule side is then not the scenario profile's |
| keep it, as a difference stated beside the readings | no code; bills and the six lines are then not comparable |
| tell the model about a budget | a new mechanism, prompts and a test on the model |

## Expected effect

- **The rule side of a comparison is not the published rule run.** Without the two coalition rules it enacts about 15% of
  bills instead of about 59% ([coalition-rules-tests.md](../plan/polity/coalition-rules-tests.md), seeds 1-30, an earlier
  profile version). Its realism figures do not carry over.
- **The model side is not the usual model run.** Its turnout settings move to the rule side's. ADR-045 set the habitual
  abstention because turnout sat above the band's 0.85 on 19 of 30 seeds with a scripted president, so expect higher
  turnout. The blank return has never been run with a model.
- One seed a side is a story: the two runs part ways at the first model turn.

## The blank return with agents

Read in the code and run with a fake model (`test_polity_comparison.py`), never with a real one. The nominees' poll casts every citizen's ballot, whether or not they would stay
home, so the returners change nothing in it, and no sentence of their prompt becomes false. The president, the chamber
and the coalition leaders see each election in their record of public events, which now carries `"returned_blank": N`
beside `"abstained"`: a true count under a name no prompt explains. The president's forecasts
(voting methods) and the referendum count today's ballots without the returners, as ADR-051 already says, so a forecast
can differ a little from the election that follows.

## Not done: telling the president the coalition rules

The other way to make the two sides equal is to keep both rules on and tell the model: two rule lines in the president's
and the coalition leaders' system prompts, the president's "It passes if parties ... find it brings policy closer to
their platforms" rewritten for discipline, the config refusal removed, and tests (a few tens of lines). The cost is
elsewhere: the prompts change, so it needs a test on the model before any run is trusted.
