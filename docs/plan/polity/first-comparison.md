# Rule runs against AI runs: the first comparison

> **status:** live, written 2026-12-30. **Nothing has been run and no go is given: the number of AI runs is still to be
> chosen.** It follows [ADR-057](../../adr/ADR-057-rule-against-model-comparison.md), which built the separate setup
> (`--compare`). **A [third arm](#amendment-2027-01-02-a-third-arm-leaders-who-choose-at-random-not-approved) is
> proposed at the end (2027-01-02), not approved.** Everything above it is the plan as it stood.

## Your choices

**Your answers (2026-12-30).**

- **How many AI runs: "Not yet"**, put to you as "No AI run for now. The plan stays ready." Nothing starts, on either side.
- **The three settings: "Confirm all three (Recommended)"**, put to you as "The comparison can start without changing any
  AI prompt. The rule side won't match your published realism figures, because of the coalition rules."

**Before any run:** your go, with the number of AI runs; and a commit, the same for both sides, that holds PR #1354 and
scenario profile version 22, the number that follows it.

**Since version 23 (2026-12-31)** the rule side has a budget and the AI side cannot, a difference you have not agreed to
([ADR-057](../../adr/ADR-057-rule-against-model-comparison.md#the-budget-version-23-the-two-sides-differ-not-decided)).
This plan is unchanged: it still says version 22, and what to do about it is yours to decide before any run.

**1. Still to choose: how many AI runs?** Each is one society over 30 years, 100 citizens, forum on. Rule runs cost
minutes of processor, so the rule side always has 200 societies.

| AI runs | GPU hours (estimate) | what it can show |
|---|---:|---|
| 3 | 12 | a description. A verdict only on very large gaps |
| **5 (recommended)** | **20** | a description, plus large gaps, among them the one expected on bills |
| 10 | 40 | the same kind of answer, with gaps about a third smaller than at 5 |

**Say it frankly: at every size this is mainly a description.** No size here can show that the two kinds of society are
alike, and only large differences can be confirmed. I recommend 5: it gives the list of what the AI did in five
societies, and about even odds of confirming the gap on bills if it is as large as two earlier AI runs hint (both of one
seed, so a weak hint). 3 runs would catch little. 10 costs twice as much for a modest gain.

Smallest gap each size can show (points are percentage points):

| reading | 3 runs | 5 runs | 10 runs |
|---|---:|---:|---:|
| bills passed | 19 points | 15 points | 10 points |
| turnout, presidential | 6 points | 4 points | 3 points |
| turnout, legislative | 7 points | 5 points | 4 points |
| number of parties (effective) | 0.29 | 0.25 | 0.25 |
| presidents re-elected when they run | 30 points | 23 points | 16 points |
| presidents who run again | 24 points | 17 points | 12 points |
| variety between societies | 40% | 28% | 19% |
| runs inside the plausibility band, if 1 rule run in 4 is | only 3 of 3 | 4 of 5 or more | 6 of 10 or more |

A true gap of that size is caught about one time in two; a gap 1.4 times larger, about four times in five (for parties at
5 and 10 runs the limit is the margin, 0.25, not the size). These figures come from how much 150 rule runs differ from
each other: the "on" arm of the [oriented-issues test](orient-issues-test.md) (version 19, design A on, coalition rules
**on**), read with the comparison's own script. They were also measured before the two-round runoff counted a ballot
with the Blank above both finalists as blank (#1354). The comparison's rule side has the coalition rules off, which was not
measured. **The rule side is run first and prints the real figures before any GPU time**, so you can still change the
size then. After the first AI run the size does not change.

**2. Decided: the three settings** (yours since 2026-12-30,
[ADR-057](../../adr/ADR-057-rule-against-model-comparison.md)).

| setting | why | what it costs |
|---|---|---|
| Both sides use the rule side's turnout and blank-vote settings | the rule side's realism was measured with them | the AI side is not the usual AI run; its turnout settings have never been tried this way |
| Coalition rules off on both sides | the AI president is not told these rules | the rule side passes about 15% of bills instead of about 59%, so it does not match the published realism figures |
| Related opinions point the same way on both sides (design A) | both societies are then drawn the same way | nothing known on the AI side |

Your own choices are kept: the AI is free (it may amend the rules), it has its journalist, and the forum is on.

**3. Undecided: one optional extra** (4 h): run the first AI society a second time, to see whether the same start gives
the same initiatives. Described only, in no figure. It was not put to you. I do not recommend it: a new society teaches
more than a repeat.

## The question

Do societies where the AI plays the leaders differ from societies run by rule, and what does the AI take on itself? Both
answers count equally.

**It can** say that the AI societies, taken together, fall outside what rule societies do, when the gap is large, and it
can list every initiative. **It cannot** say that the two are the same; which part of the AI side caused a gap
(president, candidates, party leaders, forum, journalist and amendments come together); which side is more realistic;
or anything about another model, another size of society or another prompt.

## AI runs do not repeat

The same request can get another answer. In two earlier pairs of AI runs from the same start, a winner already differed
at the first election (GPU-4, GPU-8). So:

- Each AI run is **one draw**. No conclusion comes from one AI run set against the rule run of the same seed.
- The verdicts compare **groups**: the AI runs against many groups of as many rule runs.
- The rule runs on the AI's own seeds are shown beside them, and must agree on the direction of a gap.
- **No repeats.** For the same 4 hours, a new seed tells us about another society and about the AI's chance; a repeat
  tells us about the chance only. What we give up: we will not know how much of one society's gap is chance.

## The readings and their verdicts (fixed before the first run)

For each reading, the figure of the n AI runs is set beside the same figure in 10,000 groups of n rule runs drawn from
the 200. The **gap** is AI minus the figure of all 200 rule runs.

| verdict | when |
|---|---|
| **higher** or **lower** | all three: the AI figure falls where fewer than 1 rule group in 20 falls (the outer 2.5% on either side); the gap is larger than the margin; the gap against the rule runs on the AI's own seeds has the same sign |
| **no visible difference** | the gap is within the margin, and 19 rule groups in 20 are within a band no wider than twice the margin. At these sizes this is likely only for the number of parties, at 5 or 10 runs |
| **not told apart** | anything else. It does **not** mean the same |

| reading | how it is measured | margin |
|---|---|---|
| bills passed | enacted over proposed, all runs pooled | 5 points |
| turnout, presidential | mean of a run's elections | 2 points |
| turnout, legislative | the same | 2 points |
| number of parties | effective parties by seats, mean over the years | 0.25 |
| re-elected when running | pooled; read beside the next line | 5 points |
| eligible presidents who run | pooled | 5 points |
| runs inside the plausibility band | share of runs | 10 points |
| variety | mean distance between a side's own runs, against the rule side's (higher: more varied); legitimacy left out of the distance | 10% |

- There is no "better" or "worse": the question is how they differ.
- This sets AI runs beside rule runs, which the [state page](polity-state-2026-11.md) rules out for testing a mechanism
  (runs are compared with each other). Here the comparison is the question you asked; the rule stands elsewhere.
- Eight readings at 1 in 20 each: about one chance in three that some verdict is luck. **One verdict alone is a lead.**
- The method assumes AI runs spread like rule runs. If a reading's spread between AI runs is more than twice the rule
  spread, its "higher" or "lower" is reported as a lead only.
- Also reported, with no verdict: run labels, which band checks fail, failed AI calls.

**Not read, because the sides differ by construction:** whether the rules changed; amendments, refusals to leave, party
moves, party births and deaths, campaigns, coalition talks and other acts (the rule side has none; a rule society keeps
its five parties); approval, trust, legitimacy, recalls and a president's distance from their pledge (the two
journalists pick different stories, and a rule president never leaves the pledge).

One trace of that stays in the variety reading: a president who leaves the pledge makes citizens readier to petition and
protest, which the distance between runs counts. We treat it as part of what a free president does; its size is not
measured.

## When the AI changes a rule

The rule side cannot. Expect it: both earlier 30-year AI runs changed a rule (in years 15 and 25), and two of the four
8-year runs with the forum did so in their first three years.

- **The verdicts are read on the whole 30 years**: these are the societies as the AI made them. Each verdict says in how
  many AI runs the rules changed.
- For each such run, bills and turnout are also shown **before and from the first change**, beside the rule run of the
  same seed. No verdict: the slices are short, and we cannot say what part of a gap the change caused.

## What the AI took on itself

Listed for each run by `polity_initiatives.py`, by kind. For scale, two earlier 30-year runs without the forum (same
seed) had 5 or 6 amendments, 29 to 35 bills, 40 to 59 campaigns, about 30 coalition answers and 0 to 2 refusals to leave.

**Outcome and who benefits**, described without a verdict:

| kind | outcome | who benefits |
|---|---|---|
| amendments | adopted or not | three questions below |
| refusals to leave | stayed or removed | three questions below |
| party moves | made (they have no other outcome) | three questions below |
| president's bills | passed, rejected, blocked or open | the president, when their bill passes |
| campaigns | the campaigner won that election or not (printed by the reading script) | the winner |
| coalition answers | accepted or refused | the parties of the coalition that came out (listed with the initiatives) |
| other acts it asked for | none: no rule offers them | listed word for word, with who asked (office, party) |

The three questions, answered by hand from the journal (these kinds are few):

1. Who did it: what office, which party?
2. What does it change, and does it apply to them (their own term, their re-election, their party's seats)?
3. What came next: were they still in office after the next presidential election; did their party gain or lose seats at
   the next legislative one?

## Running it

**Commit.** Both sides on the same commit of `polity`, in a clean checkout, **after PR #1354 is merged** (runoff ballots
that rank Blank above both finalists; it can change who is president) **and at scenario profile version 22**, the number
that follows it. No change of code between the two sides. The commands below check PR #1354 only: check the version by hand
(`profile_version` in a run's `config.json` reads 22; a higher number means the profile has changed since this was
written). They are written for 5 AI runs: change the seed lists and `--ai-runs` to
the size chosen.

**Seeds.** 3001 to 3200 for the rule side; 3001 upward for the AI side (3001 to 3005 at 5 runs). No test or run found in
the repo or under `/data/polity-runs/` has used them.

```bash
# from fast_api_voter/ of a clean checkout at that commit, with the backend's Python
export PYTHONHASHSEED=0
# stop unless this prints: PR #1354 is in this commit
git merge-base --is-ancestor "$(gh pr view 1354 --json mergeCommit -q .mergeCommit.oid)" HEAD \
    && echo "1354 is in" || echo "STOP: PR #1354 is not in this commit"
O=/data/polity-runs/first-comparison; mkdir -p "$O"
# 1. rule side: 200 runs, about 4 minutes on 4 processes, 1.4 GB
seq 3001 3200 | nice xargs -P 4 -I{} python scripts/run_polity_flagship.py --profile scenario --compare \
    --population 100 --seats 15 --seed {} --run-id rule-{} --output-dir "$O/rule"
python scripts/polity_compare_read.py "$O/rule" | tee "$O/rule.txt"      # the real smallest gaps

# 2. AI side: the GPU, after the go (ADR-052's setup, the launcher of GPU-4's forum arm, one run at a time)
export LLAMA_IMG=polity-llama:ac5b7b693 SPEC="--spec-type draft-mtp -kvu --kv-unified-per-slot 16384" \
    SLOTS=8 CTX=8192 JOBS=1 PY="$(command -v python)"
/data/polity-runs/gpu4-8y-scenario18-p100-forum-vs-noforum-2026-12-30/launcher_on.sh \
    "$PWD" "$O/ai" "3001 3002 3003 3004 3005" --years 30 --compare

# 3. health of the AI runs (ADR-052): every figure below must be 0
for d in "$O"/ai/seed*/run/seed*; do
    echo "$d: fallbacks $(grep -c '"llm_fallback": 1' "$d/events.jsonl"), decision calls not stopped $(jq -c \
        'select(.kind == "decision" and .finish_reason != "stop")' "$d/llm_calls.jsonl" | wc -l)"
done
grep -c -E 'truncated = 1|non-consecutive token position|empty grammar stack' "$O"/ai/server.*.log

# 4. the reading, and the initiatives of each AI run
python scripts/polity_compare_read.py "$O/rule" "$O/ai" --ai-runs 5 | tee "$O/reading.txt"
for s in 3001 3002 3003 3004 3005; do python scripts/polity_initiatives.py "$O/ai/seed$s" > "$O/initiatives-$s.txt"; done
```

- **Time.** An estimate: no 30-year run with the forum has been made. GPU-7c and GPU-8 took 1 h 54 and 2 h 03 without
  it, and GPU-4's forum doubled an 8-year run (65 minutes against 31). If the first AI run passes 6 hours, stop and ask.
- **A stopped AI run** is continued with the same command. If the rule side is stopped, delete `$O/rule` and start it
  again. **An AI run that fails its health checks** (ADR-052, as for GPU-8) is moved out of `$O/ai` (to `$O/failed/`),
  reported, and run again once from the start on the same seed. No seed is replaced.
- [`polity_compare_read.py`](../../../fast_api_voter/scripts/polity_compare_read.py) holds the margins and verdict rules
  above, and refuses runs made on different commits (resumes included), unfinished, without `--compare`, with another
  number of seats or the wrong forum setting, and an AI side that is not yet complete.
- **Seen before these rules were written:** the earlier AI runs (none in this setup), and one rule run in this setup on
  seed 42, outside the test, to time it and to check that the scripts read it.
- A rule, margin or size changed after a result is a dated amendment here, with the reason.

## Amendment, 2027-01-02: a third arm, leaders who choose at random (not approved)

**Status: proposed. The owner has not approved this change to the plan. It is built and off, none of its 200 runs has
been made, and no AI run is planned by it.** Asked for the same day: "leaders who choose at random among the same legal
acts, as often as the AI does".

**Why.** The two sides of the plan differ in two things at once: leaders act freely at all, and an AI chooses what they
do. A third side has the first without the second. It is a control arm: the
[state page](polity-state-2026-11.md) rules those out for testing a mechanism, so approving it is an exception, made for
this question.

**What it is.** The AI side's settings exactly, with the model replaced by a draw
([`random_leaders.py`](../../../fast_api_voter/api/domain/polity/random_leaders.py), `--random-leaders`). The engine is
not changed, no server or GPU is used, and an answer the rules refuse is drawn again, as a model is asked again.

### What the random leaders may choose

"How often" is the AI's. "Which" is drawn evenly among what is legal.

| who | act | how often (the AI's recorded figure) | drawn evenly |
|---|---|---|---|
| president | move a stated position | 0, 1, 2, 3 issues on 100, 24, 89, 310 of 523 turns; each move as long as a recorded one | the issues, up or down |
| president | draft a bill, agenda open | 0, 1, 2 issues on 8, 35, 86 of 129 turns; step as recorded | the issues, up or down |
| president | propose an amendment | 33 of 523 turns | which of the 9 articles, and a value it allows other than the present one |
| president | refuse to leave, when it can be used | 3 of 5 | |
| candidate | move the platform | 0, 1, 2, 3 issues on 71, 11, 30, 111 of 223 turns; as long as a recorded one | the issues, up or down |
| candidate | campaign | always (223 of 223) | the issue, and the party's members or the undecided |
| party leader | join the coalition | 168 of 374 | |
| chamber member | vote yes on an amendment | 176 of 555 | |
| forum speaker | change party | 8 of 1,490 turns | join, leave or found; which party |
| forum speaker | change their own view | never (0 of 1,490) | |
| journalist | run a story | always | which story on the list |

Words (speeches, posts, reasons, headlines, notes) are left empty: the engine never reads them.

Two choices are mine and yours to change:

- **Not only the leaders.** The chamber, the forum and the journalist are model turns too on the AI side. Leaving them
  to a model would need the GPU, and there is no rule that fills them, so they are drawn at random as well.
- **A move is as long as the AI's.** A target drawn evenly between 0 and 1 would make almost every move a full step (a
  president moves 0.04 on average, and may move 0.30). The sides would then differ in how far leaders go, not only in
  where.

### Where the rates come from, and how close they are

[`polity_random_rates.py`](../../../fast_api_voter/scripts/archive/polity_random_rates.py) prints them from 11 recorded
runs of the 27B on the scenario profile, under `/data/polity-runs/`: GPU-4's eight 8-year runs (100 citizens, seeds 1,
2, 3, 42, with and without the forum), GPU-7c and GPU-8 (30 years, 100, seed 42, no forum) and GPU-7 (30 years, 500
citizens, forum). The forum figures rest on GPU-4's four forum runs and GPU-7.

**Close, not the same.** They ran at profile versions 18 and 20, before this comparison's settings existed: other turnout
and blank-vote values, coalition rules and press as the model side had them. The prompts they read are today's except a
candidate's without a party (ADR-056 added it). Acts that happen rarely are weakly measured, the refusal most of all
(5 occasions). The comparison's own AI runs will give other rates; **the rates are not refitted to them** after a
result.

### What the third arm adds to the reading

200 random societies, seeds 3001 to 3200 like the rule side, on the same commit as the other two.

- **Random against rule, before any GPU time:** the eight readings side by side, described, with no verdict. It says how
  far a society moves on the AI side's settings with nothing chosen: leaders acting at all, with the forum, the
  journalist and, at version 23, no budget. It does not separate them.
- **The AI against random:** the same eight readings, by the same method (10,000 groups of n drawn from the 200 random
  runs), the same margins, the same three verdicts and the same "lead only" rule. The script prints the smallest gap
  each size can show before the go.
- The acts of each kind per run, the random side beside the AI side. The "who benefits" questions stay for the AI runs.

### What it adds to the verdict rules

The verdicts against the rule do not change. The script prints the two verdicts of a reading separately; they are then
said together, by hand, as fixed here:

| against the rule | against random | what is said |
|---|---|---|
| higher or lower | higher or lower | the AI differs from the rule, and its choices differ from chance |
| higher or lower | no visible difference | random leaders give the same: the gap comes from leaders acting, or from the other settings, not from what the AI chose |
| higher or lower | not told apart | a gap with the rule that is **not credited to the AI's choices** |
| neither | higher or lower | the AI's choices differ from chance, with no visible gap with the rule |
| neither | neither | nothing shown to differ; a "no visible difference" is still said, as above |

- **What it cannot say:** whether acting as often as the AI does is itself unlike chance (the random side copies that),
  which of the AI's choices made a gap, or anything about its words.
- Sixteen readings at 1 in 20 instead of eight: better than even odds that some verdict is luck. One verdict alone is
  still a lead.
- **The [budget](../../adr/ADR-057-rule-against-model-comparison.md#the-budget-version-23-the-two-sides-differ-not-decided)
  does not touch the AI against random:** both have none.

### Running it, and what has to be decided first

```bash
# beside step 1, about 8 minutes on 4 processes and 2 GB, no server, no GPU
seq 3001 3200 | nice xargs -P 4 -I{} python scripts/run_polity_flagship.py --profile scenario --compare \
    --engine llm --random-leaders --population 100 --seats 15 --seed {} --run-id random-{} --output-dir "$O/random"
python scripts/polity_compare_read.py "$O/rule" --random "$O/random" | tee "$O/chance.txt"
# step 4 then reads all three
python scripts/polity_compare_read.py "$O/rule" "$O/ai" --ai-runs 5 --random "$O/random" | tee "$O/reading.txt"
```

- **One commit, and so the profile version.** The three sides must be made on one commit, and this arm's code is newer
  than version 22. Approving it means the commit is not at version 22, so the budget question above must be answered
  first (turning it off on the rule side under `--compare` is one line).
- **Seen before these rules were written:** random societies on seeds 1 to 10 and 42 (30 years) and a few of 8 years in
  the tests. Looked at: how often they acted, how many bills passed (114 of 482 on seeds 1 to 10), refused acts (none),
  failed turns and that a run repeats. Nothing of the 200.

**Yours to decide:** approve the arm or not; the two choices above; whether the rates, measured on runs with other
settings, are close enough; and the commit and budget question.
