# Settings that differ between a rule run and a model run

**Status: reference, written 2026-12-29 for the owner to decide (todo DATA-8). No setting is changed, and no model was run.
Since 2026-12-30 a comparison has its own setup, `--compare` ([ADR-057](../../adr/ADR-057-rule-against-model-comparison.md)):
it makes groups 1 to 3 equal, except who edits the press. The owner chose that day that the model side keeps its
journalist and that a comparison run keeps the forum on, and confirmed the voting values, the two coalition rules off and
the oriented issues on both sides.**

**Compared:** the scenario profile (version 19) built by `flagship_config` with `engine="deterministic"` and with
`engine="llm"`, every other argument at the launcher's default. In the model run the model plays the agents only
(president, nominees, party leaders, forum, amendments, journalist). The crowd is decided by rule on both sides
(`llm.crowd` is false), so **every citizen's election ballot is cast by the same code in both runs** (the chamber's vote
on an amendment is a model call).

**26 settings differ** (of 238). The todo line speaks of 24, from a list kept outside the repo that I did not see. This
comparison gave 24 on profile versions 17 and 18 (2026-12-27 and 28, checked at commit `4cd85019`); version 19 added the
two blank-return shares (#1329). Both counts include `llm.enabled` and `llm.max_batch_replays`, so that is the likely
explanation. Other profiles: exploration 16, flagship 3.

**Columns.** "Repo says" is the reason written in the repo. "My reading" is mine: **wanted** (it is what a model run is
for), **not done yet** (the other side's version was never written or tested), **impossible today** (a model run refuses
it, or no prompt tells the model about it), **unclear**. A rule run also refuses the model's own settings (agents,
`regime.enabled`, `campaign.salience_step`); that is not counted as "impossible", since a rule version could be written.
`P` is `fast_api_voter/api/domain/polity/profiles.py`, line numbers at `91f4eef8`.

The groups are ordered by how much they get in the way of comparing the two runs. The order is my judgement. Groups 1 to
3 have effects measured on rule runs (on different runs, so not strictly comparable); the later ones have none.

## 1. Coalition rules (2): the largest measured gap

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `legislation.coalition_discipline` | A coalition partner votes for its government's bill unless the bill moves an issue that partner owns away from its platform | true | false | `P:293-294`, ADR-048, #1304 | Config refuses it with a model president: "the president's briefing does not tell the model these rules yet" | impossible today |
| `legislation.block_override_ratio` | A bill carried by more than this share of seats cannot be blocked under cohabitation | 0.667 | 0 | same | same | impossible today |

Effect, on rule runs: bills enacted go from **15% to 59%** with both on (seeds 1-30, [coalition-rules-tests.md](coalition-rules-tests.md)).

**Suggestion.** Compare no law-making figure across the two engines until this is closed. Either add the two rules to the
president's briefing (a prompt change, to be tested on the model), or turn both off on the rule side for a comparison.
No launcher flag does that today.

## 2. How citizens vote (4): same code, different numbers

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `vote.turnout_cost` | A voter stays home when their best candidate is this close to a blank ballot | 0.02 | 0.04 | `P:140, 285`; [ADR-039](../../adr/ADR-039-turnout-cost.md), #999 (rule); #570, #819 (model) | Each side was calibrated on its own. ADR-039: "a twin-to-model comparison of the scenario profile carries that difference" | unclear |
| `vote.habitual_abstention` | Share of citizens kept home at each vote for reasons outside politics | 0 | 0.05 | `P:287`, [ADR-045](../../adr/ADR-045-habitual-abstention.md), #1193 | "Calibrated on the model engine's scripted runs only. The twin has its own turnout calibration" | unclear |
| `vote.blank_return_gave_up` | Share of those who had given up who are willing to come back and vote blank for president, when no candidate is acceptable to them | 0.25 | 0 | `P:289`, [ADR-051](../../adr/ADR-051-blank-return.md), #1329 | Never run with a model; [blank-vote.md](blank-vote.md): "there the count is part of what agents are told" | not done yet |
| `vote.blank_return_left` | The same for those who had left politics | 0.25 | 0 | same | same | not done yet |

The config **accepts either set of values on either side** (checked). None of the four needs a model: they act on the
rule-cast ballots.

Effects, each measured on its own runs: in ADR-039's sweep (rule runs, an older profile), 0.02 against 0.04 is a mean
turnout of 0.812 against 0.792, and 0.04 also met its turnout rule (85% of runs in band). A habitual abstention of
0.05 took 0.836 to 0.796 under one scripted president (ADR-045). The blank return took presidential turnout from 80.3% to
82.5% at 100 citizens and to 81.8% at 500, on seeds 1001-1030 ([blank-vote.md](blank-vote.md)); 2.1% and 1.5% of the
registered came back.

**Suggestion.** Decide these four together, and give both sides the same values for any comparison. These are the
cheapest differences to remove.

## 3. The press (5): on in model runs only

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `vote.press_reach` | Share of citizens who read the press | 0 | 0.5 | `P:240, 289`; [ADR-046](../../adr/ADR-046-press-and-places-proposed.md) decision 5, #1287 | "with a model president only"; "The owner's call, although its run and its recheck missed their plans" | unclear |
| `vote.press_editor` | Who picks each tick's story: here a model journalist | none | journalist | same | Config refuses the journalist without a model president | unclear (a rule run can only have a scripted editor) |
| `vote.press_judgement` | How much a reader's view of a bill's author moves with what the bill does for them | 0 | 4.0 | same | same as `press_reach` | unclear |
| `vote.press_scandal` | What a scandal in the news costs the president with a reader | 0 | 0.05 | same | same | unclear |
| `vote.press_opinion` | Share of the gap to a bill in the news that a reader's own view closes | 0 | 0.1 | same | same | unclear |

A rule run **can** have a press: the config accepts the other four values with a scripted editor (`watchdog` or
`law_reporter`) in place of the journalist (checked, config only, not run).

**Suggestion.** Either give rule runs a scripted editor at the same sizes, or turn the press off in the model run for a
comparison. ADR-046 is still "Proposed". On 390 CPU runs ([press-news-attention.md](press-news-attention.md)), no
reader effect passed its test at the approved sizes: readers' approval rose 2.6 points or fell 6.0 with a new bill, laws passed
were 12 to 17% against 15%, presidents re-elected 39 to 47% against 42%.

## 4. In a model run, the rules and the parties can change (6)

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `agents.amendments` | The president proposes changes to the constitution, the sortition chamber votes them | false | true | `P:342`, ADR-015, #700 | An agent's turn is a model call (the config refuses it without one) | not done yet (no rule proposes amendments) |
| `agents.amendment_stakes` | The president is shown what the last elections would give under other rules | false | true | `P:343`, ADR-026, #918 | It exists for the agent's proposal | wanted, if amendments are |
| `regime.enabled` | A president at their term limit may refuse to leave | false | true | `P:350`, ADR-022, #711 | It is a field of the president's turn | not done yet (no rule does it) |
| `agents.party_moves` | A forum speaker may join, leave or found a party | false | true | `P:345`, ADR-018, #705 | "Deterministic engine. Unchanged: party moves come only from the forum turn, which needs the model" | not done yet |
| `parties.birth_enabled` | A party can be founded | false | true | `P:347`, ADR-018, #705 | same | not done yet |
| `parties.death_enabled` | A party that gets too small is dissolved | false | true | `P:347`, ADR-018, #705 | same | not done yet |

The config accepts the two `parties.*` settings on a rule run, but they would do nothing there: founding and
dissolving are only reached from a forum turn or a stakeholder turn (`run_polity_simulation.py`, `_move_party`; ADR-047's
stakeholders are off in this profile), and both are model calls.

**Suggestion.** For a like-for-like comparison, run **both** sides with `--freeze-amendments` and the model side with
`--without forum`. That removes six of the 26 (`amendments`, `amendment_stakes`, `regime`, `forum`, `stance_step`,
`party_moves`), leaving 20; `--freeze-amendments` also turns the citizens' referendum off on both sides. Keep them on when
the point is to see what a model tries.

## 5. Other things only an agent turn does (4)

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `campaign.salience_step` | A nominee campaigns on one issue, and those reached weigh that issue more | 0 | 0.15 | `P:352`, ADR-023, #734 | A rule run refuses it: campaigning is a field of the nominee's turn, so "nothing can ask for it" | not done yet (no rule campaigns) |
| `campaign.max_reached` | How many citizens hear a campaign | 0 | 12 | same | ADR-023: a cap was needed once a model run showed campaigns reaching most voters; "Whether 12 is right is unverified". A rule run accepts it, and nothing campaigns there | not done yet |
| `agents.forum` | The chamber and recent petitioners post to each other | false | true | `P:344`, ADR-016, #702 | An agent's turn is a model call | unclear |
| `agents.stance_step` | How far a forum turn can move its speaker's own view | 0 | 0.25 | `P:344`, ADR-017, #703 | Needs the forum | unclear (goes with the forum) |

On the forum, [OBS-068](observations.md#obs-068) read, on four 27B runs: no speaker changed their view (`shift_issue`
-1 in all 1,320 forum turns) and two changed party, while the forum was 65% of the decision calls' completion tokens.

**Suggestion.** Decide the forum on its own merits (OBS-068's open choice); `stance_step` follows it.

## 6. Who the leaders are (3)

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `agents.president` | The model plays the president; a rule run keeps the formula | false | true | `P:342`, [ADR-014](../../adr/ADR-014-agent-tier.md), #689 | "The deterministic twin cannot play an agent" | wanted |
| `agents.nominees` | The model plays the presidential nominees | false | true | `P:342`, ADR-014, #698 | same | wanted |
| `agents.coalition` | Party leaders negotiate the coalition, instead of the rule that forms it | false | true | `P:344`, ADR-019, #706 | ADR-019: the crowd's model batch gave every party the same answer | wanted |

**Suggestion.** Keep all three: they are what is being compared.

## 7. The engine switch (2)

| Setting | What it does | Rule | Model | Source | Repo says | My reading |
|---|---|---|---|---|---|---|
| `llm.enabled` | The run calls a model | false | true | `P:139` | This is `--engine llm` | wanted |
| `llm.max_batch_replays` | Extra attempts on a batch of model answers that fails | 0 | 2 | `P:139`, #350 | `--max-batch-replays`, applied to model runs only | wanted |

## What this list does not show

- **Server and speed flags.** ADR-052's 27B command adds `llm.model`, `llm.base_url`, `llm.thinking_token_budget`,
  `llm.reproducibility` and `parallel.intra_run_workers`: 31.
- **Same value, different effect.** A rule president never answers pressure; a model president does (the config's own
  words: "the rules have none"). `agents.forum_size` and `agents.turn_temperature` do nothing in a rule run.
- **Off on both sides, but would differ if turned on:** the budget (`budget.enabled`, ADR-053, refused with a model)
  and `candidacy.president_step` (ADR-049, refused with a model president).
- **Context for the decisions.** Since gate G2 failed (2026-12-18), the rule engine is the instrument and the model an
  optional narrator and limit-tester ([polity-state-2026-11.md](polity-state-2026-11.md)).

## Reproduce

From `fast_api_voter/`, with the backend's Python:

```bash
PYTHONPATH=. python - <<'EOF'
import dataclasses
from pathlib import Path
from api.domain.polity.config import validate_config
from api.domain.polity.profiles import flagship_config

def flat(o, p=""):
    if dataclasses.is_dataclass(o):
        for f in dataclasses.fields(o):
            yield from flat(getattr(o, f.name), f"{p}{f.name}.")
    else:
        yield p[:-1], o

def build(engine, **flags):  # flags: what the launcher's options set, per side
    args = dict(engine=engine, years=30, population=500, seats=75, seed=42, output_dir=Path("x"),
                max_batch_replays=2, provider=None, workers=1, profile="scenario")
    c = flagship_config(**{**args, **flags})
    validate_config(c)
    return dict(flat(c))

rule, model = build("deterministic"), build("llm")
# the other counts of this page:
#   build("deterministic", freeze_amendments=True), build("llm", freeze_amendments=True, without=["forum"])   -> 20
#   build("llm", model="qwen3.8:27b-iq3_s", base_url="http://localhost:8001/v1",
#         thinking_token_budget=6144, reproducibility="relaxed", workers=24)                                -> 31
differ = [k for k in rule if rule[k] != model[k]]
print(len(differ), "of", len(rule))
for k in differ:
    print(f"{k:40} rule={rule[k]!r:20} model={model[k]!r}")
EOF
```

"The config accepts" and "refuses" above come from putting the other side's value into one side's config with
`dataclasses.replace` and calling `validate_config`. Accepted does not mean it has an effect, or was ever run.
