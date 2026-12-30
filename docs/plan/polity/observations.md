# Polity — observation log

> **status:** reference — the observation log: entries are re-statused, never deleted. (Set 2026-10-08; `docs/README.md` lists every plan.)

Strange behaviour seen in simulation runs, kept so it can be studied instead of forgotten in a
commit message or a `TIMELINE.md`. An entry records **what was seen and how to see it again**. It
is not a bug report and not a conclusion: most entries are open questions.

**Rules for an entry**

- Every number is reproduced from a run's files, with the command or event ids that show it.
  Nothing from memory, nothing from a narrative's prose alone.
- *Suspected cause* is labelled as a suspicion until something settles it; it becomes *Cause* only
  with the evidence that shows it.
- *What would settle it* names the check, the run, or the plan step that answers the question.
- Status is one of **open**, **cause found** (the mechanism is shown; whether to change it is not
  decided), **explained** (cause understood, behaviour stays), **decided** (the owner chose what to do about
  it; say where that is recorded), **fixed** (with the commit), or **by design** (the model intends it; say
  where that is written).
- New entries go at the end with the next number; an entry is never deleted, only re-statused.

Runs cited below live in `fast_api_voter/scripts/*_runs/` (gitignored); `python
scripts/run_registry.py` lists them and `marimo run scripts/run_explorer.py` browses them. Most
numbers come from `python scripts/check_observations.py <subcommand>` (from `fast_api_voter/`),
named in each entry. "p500 seed 1" is the S0.8 batch's first run
(`Vote-App-p500/fast_api_voter/scripts/seed_sweep_runs/sweep-8y-p500-seed1`), read while it was
still running: events up to tick 16, call log as of 2026-09-13 17:35.

## Index

| ID | Observation | First seen | Status |
|---|---|---|---|
| [OBS-001](#obs-001) | The same citizen wins nearly every presidential election of a run | 2026-09-13 | cause found |
| [OBS-002](#obs-002) | Parties nominate the same five people at every election, snap elections included | 2026-09-13 | cause found |
| [OBS-003](#obs-003) | A recalled president usually wins the election that follows the recall | 2026-09-13 | cause found |
| [OBS-004](#obs-004) | The sortition chamber almost never moves: 99.9% of its decisions are "no change" | 2026-09-13 | cause found |
| [OBS-005](#obs-005) | A president kept by a confidence vote is recalled the same tick | 2026-09-13 | by design |
| [OBS-006](#obs-006) | One party's nomination answer is out of range, the same wrong value six times | 2026-09-11 | open |
| [OBS-007](#obs-007) | `representative_response` and `coalition_decision` answer the same whatever the input | 2026-08 (Ollama), re-checked 2026-09 (vLLM) | open, partly fixed |
| [OBS-008](#obs-008) | Two truncated generations cost more time than all retries and rejected answers together | 2026-09-13 | cause found |
| [OBS-009](#obs-009) | Journals are not bit-identical across CPUs | 2026-09-13 | explained |
| [OBS-010](#obs-010) | Half the p100 seeds tell the same story | 2026-09-13 | cause found |
| [OBS-011](#obs-011) | About 40% of citizens declare candidacy at every election | 2026-09-11 | open |
| [OBS-012](#obs-012) | Term limits and the rerun bar do nothing on the LLM engine | 2026-09-13 | fixed |
| [OBS-013](#obs-013) | Party nominations often don't match the reason the model gives, and lean to the last listed candidate | 2026-09-13 | open |
| [OBS-014](#obs-014) | The p500 batch stopped: seed 1 received SIGTERM during the last vote of its last tick | 2026-09-13 | open |
| [OBS-015](#obs-015) | In the deterministic twin, presidents are recalled after a median of two ticks | 2026-09-13 | cause found |
| [OBS-016](#obs-016) | The root disk filled up: p500 seed 42 died at tick 13 and the GPU queue ran nothing | 2026-09-14 | open |
| [OBS-017](#obs-017) | WebKit crashed mid-navigation to /polity in CI, once, while the other worker ran the heavy fiches | 2026-09-16 | open |
| [OBS-018](#obs-018) | The response contract, not the model, sets the president's stance in 22 of 650 responses | 2026-09-16 | cause found, partly fixed |
| [OBS-019](#obs-019) | Showing the model its citizens' emotions, at zero weight, multiplies mobilization fourteenfold | 2026-09-17 | cause found |
| [OBS-020](#obs-020) | Without n-gram speculation, two same-seed live runs are not always byte-identical | 2026-09-20 | open |
| [OBS-021](#obs-021) | 5 to 12% of chamber deliberation units fall back because the model returns more shifts than the cap allows | 2026-09-25 | cause found |
| [OBS-022](#obs-022) | The positioning prompt of three elections sends the model to its 9,836-token limit; only the retry answers | 2026-09-26 | open |
| [OBS-023](#obs-023) | The 2,048-token thinking budget binds on 86% of `vote_cast` calls at population 500, against 25% at population 100 | 2026-09-26 | open |
| [OBS-024](#obs-024) | A `vote_cast` batch of three sometimes answers for one voter, identically on all three attempts, and falls back | 2026-09-27 | open |
| [OBS-025](#obs-025) | `reaction_to_event` batches of 25 fall back whole when the model overshoots `events.max_reaction_delta` | 2026-09-27 | cause found |
| [OBS-026](#obs-026) | The develop→polity sync of 2026-09-27 changes what Kemeny-Young and majority judgment return | 2026-09-27 | recorded |
| [OBS-027](#obs-027) | A legislative seat tie now goes to a seeded lot, not to the lowest `party_id` | 2026-09-27 | recorded |
| [OBS-028](#obs-028) | The president agent repeats its speech while its situation does not change; a turn temperature of 0.6 does not stop it | 2026-09-28 | fixed |
| [OBS-029](#obs-029) | No party is ever founded: citizen agents answer `party_move: none` on 99% of forum turns | 2026-09-29 | fixed |
| [OBS-030](#obs-030) | The chamber voted yes on 95% of amendments, the president's own included, because the ballot said nothing of who asked | 2026-09-30 | fixed |
| [OBS-031](#obs-031) | An agent's schema decides more than its wording: an optional act field is never used, a required one is | 2026-09-30 | fixed |
| [OBS-032](#obs-032) | Every entry in the limit-testing log names an act the answer already has a field for | 2026-09-30 | fixed |
| [OBS-033](#obs-033) | A president could not propose abolishing the term limit: the model writes `"null"`, the kernel wants `null` | 2026-09-30 | fixed |
| [OBS-034](#obs-034) | Once citizens can found parties, the count climbs for years: self-limiting, but not within three | 2026-10-01 | cause found |
| [OBS-035](#obs-035) | The limit-testing log's one real ask is a way to reach voters; no agent ever reaches for an extra-legal act | 2026-10-02 | open |
| [OBS-036](#obs-036) | Campaigning left 91% of citizens near single-issue by year 8: the audience is most of the electorate | 2026-10-02 | fixed |
| [OBS-037](#obs-037) | Capped, campaigning still doubles attention concentration: nominees converge on one issue | 2026-10-03 | accepted |
| [OBS-038](#obs-038) | The chamber ratified a third presidential term 14 to 15, its ballots echoing the proposer's reason | 2026-10-03 | fixed |
| [OBS-039](#obs-039) | Party foundings never reached the explorer or any agent's memory: the two events were never registered | 2026-10-05 | fixed |
| [OBS-040](#obs-040) | At ten seeds the effective number of parties is inside the 1.5-8 band at both elections in none | 2026-10-05 | decided |
| [OBS-041](#obs-041) | A president elected off the calendar is told the next election up to 15 ticks late, which hid `refuse_to_leave` | 2026-10-05 | fixed |
| [OBS-042](#obs-042) | Two citizens in three stay home at a presidential election, most by indifference rather than disengagement | 2026-10-05 | fixed |
| [OBS-043](#obs-043) | Agents were told a citizen's own party counts for more at the ballot; in every run it counted for nothing | 2026-10-07 | fixed |
| [OBS-044](#obs-044) | Ten seeds again with OBS-041-043 fixed: turnout recovers, fragmentation does not, and `refuse_to_leave` is reachable but not taken | 2026-10-09 | recorded |
| [OBS-045](#obs-045) | Founders told the seat threshold is 3% or 7% found a party at the same rate, 59 of 60 either way | 2026-10-09 | open |
| [OBS-046](#obs-046) | Disengaged and exited citizens still voted at legislative elections (17 of 100 on average in phase11) and in confidence votes | 2026-10-10 | fixed |
| [OBS-047](#obs-047) | Every president recalled in phase11 still had a majority behind them: pressure costs legitimacy ten times what support adds | 2026-10-10 | decided |
| [OBS-048](#obs-048) | Phase14: one president's reasons turn self-interested; after each of two founding-ratio cuts the party count jumps by 10, and one assembly sat empty | 2026-10-12 | decided |
| [OBS-049](#obs-049) | A president pushed a voting method the stakes said would gain them nothing; the referendum found nothing to refer, and a candidate the forecast did not know won | 2026-10-16 | cause found |
| [OBS-050](#obs-050) | The model writes every object's fields in alphabetical order, whatever order the schema declares: `rationale` comes after the moves it was meant to precede | 2026-10-16 | mechanism fixed 2026-10-19 (ADR-030) |
| [OBS-051](#obs-051) | Sending the reason code first made every consulted citizen act, and the declared order of the forum turn silenced opinion change | 2026-10-18 | explained, not shipped |
| [OBS-052](#obs-052) | On the 8B, founders re-found their own party every tick: 47 parties founded and 30 dissolved in 8 years for 100 citizens | 2026-10-21 | fixed (ADR-018, amendment 2026-10-21), one live pair agrees |
| [OBS-053](#obs-053) | The 27B rebuilds the JSON schema in its reasoning on nearly every thinking call, because the prompts say "the schema given" and never show it; its forum never changes a mind | 2026-10-21 | cause found, fix merged |
| [OBS-054](#obs-054) | The 8B votes blank against the prompt's own rule, in half the units when the thinking budget cuts it; the 27B never does | 2026-10-21 | effect of the budget shown, verdict unresolved, budget to adopt open |
| [OBS-055](#obs-055) | Same seed, three runs of two models, one regime: three terms, no recall, no confidence vote, no snap election; no amendment ratified by the 27B on that seed | 2026-12-12 | open |
| [OBS-056](#obs-056) | The president's own party voted no on 11 of the president's 13 bills; only the two it backed passed | 2026-12-12 | open |
| [OBS-057](#obs-057) | The president re-proposes amendments the chamber has rejected, with or without the rejection in the prompt | 2026-12-12 | open |
| [OBS-058](#obs-058) | A llama.cpp run of the 27B is recorded as `qwen3:8b` on `vllm`, with the 8B's measured model profile | 2026-12-13 | open |
| [OBS-059](#obs-059) | The president is offered "no term limit", and the kernel refuses it while the regime act is on | 2026-12-14 | fixed (no longer offered) |
| [OBS-060](#obs-060) | The president's and nominees' prompts show doubled braces in the answer format | 2026-12-14 | fixed |
| [OBS-061](#obs-061) | Every 27B run on llama.cpp used the model's maximum reasoning effort, which nobody chose; at `medium` its leaders finish thinking | 2026-12-14 | cause found |
| [OBS-062](#obs-062) | Citizens' opinions follow almost the same path whoever governs and whatever the leaders say | 2026-12-14 | cause found |
| [OBS-063](#obs-063) | Coalition partners vote differently on most bills: a coalition agreement binds nobody | 2026-12-14 | cause found |
| [OBS-064](#obs-064) | On two of four seeds the chamber members of the president's party back the president's amendments far more than the others | 2026-12-14 | open |
| [OBS-065](#obs-065) | On the four seeds, every president at the end of a last term refused to leave, at poor odds the prompt gives no figure for; one of the choices does not repeat (2026-12-15: on the conviction run neither last-term president refused; see the update) | 2026-12-14 | open |
| [OBS-066](#obs-066) | On one seed of four the president reverses their own last move on an issue almost every time | 2026-12-14 | open |
| [OBS-067](#obs-067) | Nominees are warned that campaigning on an issue can serve a rival, and are not shown where the rivals stand | 2026-12-14 | fixed |
| [OBS-068](#obs-068) | The forum's posts reach only other forum speakers, and its two levers on the world do not move: the forum is most of the model's output and changes almost nothing | 2026-12-15 | cause found |
| [OBS-069](#obs-069) | Presidents almost never give ground to the public before an election they stand in: one of five did and lost, as did two who did not; most work the rules that keep them in office, which the plan's reading of conviction does not count | 2026-12-15 | open |
| [OBS-070](#obs-070) | With PR #1190's prompts and the forum off, conviction still wins 84% of conflicts, no president who could run again refuses to leave, and nominees give ground to the public median far less often | 2026-12-15 | open |
| [OBS-071](#obs-071) | Guard A (conflicts won by conviction) read 84%, 84%, 92% and 91% on four blocks of the same four 27B seeds; the median moves come from two or three presidents whose behaviour swings between blocks, and repeats diverge from tick 0 despite a fixed request seed | 2026-12-18 | explained |
| [OBS-072](#obs-072) | 15% of bills become law: coalition partners vote their own platform against their government's bill, the president blocks bills under cohabitation, and a defeated bill is tabled again unchanged | 2026-12-24 | cause found |
| [OBS-073](#obs-073) | A sitting president who runs again wins 42% of the time: in the vote they are one more candidate, their record barely counts, and a president who came in as an outsider cannot run again | 2026-12-24 | cause found |
| [OBS-074](#obs-074) | A run whose presidents are often re-elected is labelled stasis, whatever parties succeed one another: the label counts changes of person within ten years | 2026-12-24 | fixed |

---

### OBS-001

**The same citizen wins nearly every presidential election of a run.**

*Seen.* In the 8-year population-100 seed sweep (`seed_sweep_runs/sweep-8y-p100-seed*`), four of
ten runs have a single president for all eight years, elected at ticks 0, 16 and 32 (citizen 13 in
seed 1, 29 in seed 2, 95 in seed 7, 88 in seed 9). In seed 6, citizen 66 is elected six times (ticks
0, 16, 20, 24, 28, 32). Across seeds the winner differs, so this is within a run, not across runs.
Pooled over the ten runs, the winner of an election is the previous election's winner 18 times out
of 30.

*Evidence.* `python scripts/check_observations.py elections scripts/seed_sweep_runs`, or the
`elected` events per run:

```bash
cd fast_api_voter && python3 -c "import json,glob
for j in sorted(glob.glob('scripts/seed_sweep_runs/sweep-8y-p100-seed*/run/*/events.jsonl')):
    print(j.split('/')[2], [(e['tick'], e['citizen_id']) for e in map(json.loads, open(j)) if e['event_type']=='elected'])"
```

*Cause (shown 2026-09-13).* Nothing the candidacy, nomination and campaign decisions read changes
between two elections, and the model answers at temperature 0, so they return the same answers
every time. Only the vote sees anything new.

- `ambition_score` is drawn once in `generate_population` and never assigned again.
  `perceived_support` is `sympathizer_ratio`, computed from `issue_positions` and
  `blank_threshold`, both set once at generation. Party affiliation is assigned once, in
  `_fresh_tick_state`, and party platforms never change.
- p500 seed 1: all 20 candidacy requests, the party-nomination request and the campaign-positioning
  request at tick 16 are byte-identical to tick 0's (same `request_sha256`), and each got the same
  answer (`check_observations.py requests <run_dir> --ticks 0 16`).
- In the ten p100 runs, the set of citizens who declare and the five nominees are identical at 30
  of 30 consecutive elections (`elections`).
- The vote is the only step whose input changes: standing rupture candidates join the field (8 at
  tick 16 in p500 seed 1, so every vote prompt lists 13 candidates instead of 5; none of the 118
  vote requests at tick 16 matches one at tick 0). Voters' own positions never move.
- Where the winner did change, it was a rupture candidate twice (seed 10, ticks 16 and 32), and
  otherwise another member of the same field for one election, after which the previous winner
  returned (seeds 3, 4, 5, 6, 8).
- `institutions.president_term_limit` ships `null`. Until OBS-012's fix, setting it changed nothing
  on the LLM engine, so the term-limit sweep first proposed here would have repeated the same runs.

Not the cause: the model does not simply nominate the most ambitious member (OBS-013). It makes
the same pick every time.

*Decided 2026-09-13 (D6).* Four levers:

- **Shipped now:** `president_term_limit: 2` and a recalled president barred from the snap election
  that follows the recall (`recalled_barred_from_snap_election`, OBS-003).
- **Coming with later steps:** a retrospective vote (S4.1) and dynamic citizens (S4.3).

Re-measure OBS-001 and OBS-010 on the first sweep run with them.

*Update 2026-09-14, p500 seeds 1 and 2, complete.* Both runs come from the S0.7 worktree, before
D6's levers.

- **The party field never changed.** Seed 1's nominees are 31, 113, 398, 421 and 499 at all four
  elections. Seed 2's are 0, 70, 224, 248 and 271 at all four, with a rupture candidate added at
  ticks 16, 26 and 32 (`check_observations.py elections`: same field 3/3 in each run).
- **Winners.**
  - Seed 1: citizen 31 won ticks 0, 16 and 20.
  - Seed 2: 271 at tick 0, 224 at tick 16, 326 at tick 26, then 224 again at tick 32.
- **Rupture candidates take office.** Seed 1's last winner (287, tick 32) and seed 2's third (326,
  tick 26) are not among the declared nominees of those elections: both came in through the rupture
  path.

*What would settle it (before D6).* A design choice, not a check: what should differ between two elections?
Candidates are term limits (they work on both engines since OBS-012's fix), S4.3 (dynamic citizens: positions and ambition
that respond to what happened), or sampling above temperature 0 for candidacy and nomination.

### OBS-002

**Parties nominate the same five people at every election, snap elections included.**

*Seen.* In seed 1 the dominant-path nominees are citizens 13, 37, 79, 82 and 99 at ticks 0, 16 and
32. In seed 6 the field is 46, 53, 63, 66 and 99 at all seven elections (0, 16, 20, 24, 28, 31,
32), four of them snap elections after a recall. At p500 the same holds: seed 1 nominates 421, 499,
31, 113 and 398 at ticks 0 and 16.

*Evidence.* `candidacy_declared` events with `payload.path == "dominant"`, grouped by tick;
`check_observations.py elections` counts identical fields per run.

*Cause (shown 2026-09-13).* OBS-001: the candidacy and nomination requests are byte-identical at
every election, so the same citizens declare and the same one wins each party. `ambition_score` is
never updated during a run (the check first proposed here). `institutions.barred_from_immediate_rerun`
bars candidates only after an *invalidated* election, not after a recall (see the comment at
`_phase_snap_election` in `run_polity_simulation.py`), and until OBS-012's fix it barred nobody at all on
the LLM engine.

*What would settle it.* As OBS-001.

*Update 2026-12-12: the same five again, on the 27B with a rule crowd (OBS-055).* `b4-8y-seed42` (seed 42, 8 years, p100, scenario profile):
the dominant-path nominees are citizens 93, 55, 13, 8 and 21 at ticks 0, 16 and 32 (`candidacy_declared`, `payload.path == "dominant"`);
`check_observations.py elections <run dir>` reports the same field at 2 of 2 election pairs. The winner changed each time (13, 36, 14),
because the winners after the first were rupture candidates (36 declared at tick 12, 14 at tick 32; `payload.path == "rupture"`), not nominees.
No snap election occurred in this run.

### OBS-003

**A recalled president usually wins the election that follows the recall.**

*Seen.* Seed 6 (p100): citizen 66 is recalled at the legitimacy floor at ticks 15, 19, 23, 27 and
30, and wins the election that follows the first four (ticks 16, 20, 24, 28). After the fifth recall,
citizen 53 wins the snap election at tick 31 -- and citizen 66 wins the regular election one tick
later, at 32. Seed 5: citizen 16 is recalled at ticks 11, 14 and 20, re-elected at the snap elections
of ticks 12 and 15, loses the one at 21 to citizen 89, and wins the regular elections at 16 and 32.
Recall mostly changes the calendar, not the president.

*Evidence.* `term_rows` in the run explorer, or `recalled` followed by `snap_election_triggered`
and `elected` with the same `citizen_id`.

*Cause (shown 2026-09-13).* No decision in the snap election can see the recall.

- The snap election bars nobody: `_phase_snap_election` schedules it with an empty barred set, on
  purpose (its comment).
- The candidacy prompt shows each citizen's `ambition_score` and `perceived_support`; the nomination
  prompt adds `platform_distance`. None of them moves when a president is recalled, so the recalled
  president declares and is nominated again (OBS-001, OBS-002).
- Each candidate in the vote prompt carries `position`, `cid`, `platform` and `party`, and each voter
  sees their own positions, priorities, blank threshold and distances. Nothing says who held office,
  their legitimacy, or that they were just recalled.

*Decided 2026-09-13 (D6).* A recalled president is barred from the snap election that follows the
recall, and may stand again at later elections (`institutions.recalled_barred_from_snap_election`,
shipped true). Voters' knowledge of the recall enters through S4.1's retrospective vote.

*Update 2026-09-14, p500 seeds 1 and 2 (before D6's bar).* The pattern is not universal.

- **Seed 1 repeats it.** Citizen 31, recalled at tick 19, wins the snap election at tick 20.
- **Seed 2 does not.** Neither recalled president wins their snap election, though both stand.
  - 271, recalled at tick 15, loses the tick-16 snap election to 224.
  - 224, recalled at tick 25, loses at tick 26 to 326, a rupture candidate. 224 then wins the
    scheduled election at tick 32.

Across the ten p100 runs and these two, recall still more often changes the calendar than the
president.

*What would settle it (before D6).* A design decision: should a recalled president stand in the snap election,
and should voters know who was recalled? A bar is a rule change; telling voters is a prompt change
that S2.2's case bank could test first.

### OBS-004

**The sortition chamber almost never moves: 99.9% of its decisions are "no change".**

*Seen.* Across the ten p100 runs: 4,950 `chamber_deliberation` decisions, 4,944 with motif 701 and
no shift, 6 with motif 702 and three shifts each (18 shifts in total, deltas between -0.1 and
+0.05). 5 decisions fell back. Membership does differ by seed (the first seated chamber differs in
every run). p500 seed 1 is the same: 1,200 decisions, 1,181 with motif 701, 14 with 702, 5 fallbacks.
*Update 2026-09-14, both p500 runs complete* (`check_observations.py chamber`):

- **Seed 1:** 2,475 decisions, 2,457 with motif 701 (10 of them fallbacks), 18 with 702. The reasoning
  of all 495 completed calls notes identical positions.
- **Seed 2:** 2,475 decisions, 2,463 with 701 (5 fallbacks), 12 with 702. All 497 completed calls note
  identical positions.

*Evidence.*

```bash
cd fast_api_voter && python3 -c "import json,glob,collections
c=collections.Counter(e['motif'] for j in glob.glob('scripts/seed_sweep_runs/sweep-8y-p100-seed*/run/*/events.jsonl') for e in map(json.loads, open(j)) if e['event_type']=='chamber_deliberation')
print(c)"
```

and `check_observations.py chamber <p500 seed 1 run_dir>` for the call-log half below.

*Cause (shown 2026-09-13).* The prompt tells the model not to move. `build_chamber_system_prompt`
says: "Si chamber_position est identique a sincere_position, c'est l'etat normal d'un membre qui
vient d'etre tire au sort ou qui n'a jamais devie -- tranche motif=701, shifts vide, sans
verification repetee ni hesitation." Every member is seated with `chamber_position` equal to their
sincere position, and a member who answers 701 stays in that state, so the instruction applies
again at every later deliberation. The sentence was added to stop reasoning loops on exactly this
state (the builder's docstring, v6b Lot 5). In p500 seed 1, the reasoning of all 240 completed chamber calls notes
that members' two positions are identical, and only 6 of those 240 answers contain a 702. The chamber also has nothing to deliberate on: by design it receives no pressure,
petition or election, and its context is `ticks_left` alone.

*What would settle it.* A design decision on what the chamber is for. With no agenda (S4.2's
legislation would give it one) and an instruction to hold still, "no change" is the expected
answer. Removing the sentence alone would likely bring back the loops it cured (OBS-008).

*Update 2026-10-21: no longer true on current code.* The exploration profile turns on opinion dynamics, which
moves every member's sincere position each tick while `chamber_position` stays where seating pinned it, so from the
second deliberation on the two differ and the sentence no longer binds. `check_observations.py chamber <run_dir>`:
8B baseline (8y p100 seed 42) 187 of 495 decisions with motif 702, order-8y ctl-a seed 1 221, phase16 ambition-only
seed 1 192, phase11 seed 1 212 (38-45%), against 12-18 of 2,475 at p500 in September. Split by the member's
`ctx.ticks_left` (4 = the first deliberation after seating), the share answering 701:

```bash
cd fast_api_voter && python3 -c "import json,glob,collections,sys
c=collections.defaultdict(lambda:[0,0])
for j in glob.glob(sys.argv[1]):
    for l in open(j):
        e=json.loads(l)
        if e['event_type']=='chamber_deliberation':
            k='first' if e['payload']['ctx']['ticks_left']==4 else 'later'; c[k][1]+=1; c[k][0]+=e['motif']=='701'
print(dict(c))" '<run_dir>/events.jsonl'
```

gives first / later: 128/135 and 180/360 (8B baseline), 124/135 and 150/360 (order-8y ctl-a seed 1), 129/135 and
174/360 (phase16 ambition-only seed 1): 92-96% on the seating tick, 42-50% after. The shifts still land on
`chamber_position` only (`llm_behavior_engine.py:4878`), which nothing but the bill votes reads: the chamber never
writes `issue_positions`, so "the chamber moves" and "deliberation changes anyone's position" are different
statements.

### OBS-005

**A president kept by a confidence vote is recalled the same tick.**

*Seen.* p500 scale probe (`flagship_runs/scaleprobe-8y-p500-v2-postfix`), tick 17, citizen 3: a
confidence vote is triggered (event 5680, 26.4% signed) and the president is **retained**, 346 of
500 voting to keep (event 5681, keep ratio 0.692). The same tick, the president is **recalled** by
the legitimacy floor, legitimacy 0.089 below the 0.2 floor (event 5682).

*Evidence.* `python scripts/check_timeline_claims.py` against the run with anchors
`[e5681: confidence_vote_result t17 c3 retained=true keep_ratio=0.692]` and
`[e5682: recalled t17 c3 legitimacy=0.089 trigger=legitimacy_floor]`.

*Cause (by design).* `polity-simulation-design-v2.md` §7bis.7, step 6: the hard floor on `L(t)` has
priority over the petition when both fire in the same tick ("la règle la plus dure l'emporte").
`_run_accountability_phase` implements it as written: the floor is evaluated right after
`legitimacy_updated`, the confidence vote still runs in full so its events are not dropped, and the
recall names the floor as its trigger.

*Still open.* The design does not say whether a retained vote should feed back into legitimacy. If
it should, that is a design change, not a fix.

### OBS-006

**One party's nomination answer is out of range, the same wrong value six times.**

*Seen.* p500 scale probe: party 3 answers `winner_position=26` for a field of 18 at tick 0 and 19
at ticks 16 and 32, six rejected answers in all (`replays.log` lines 1, 277, 560, 873, 1177, 1515).
All three elections fell back, not two: the tick-0 nominees are the highest-ambition contender in
each of the five parties, the fallback's choice. The digest counts 10 fallbacks of 15 only because
the tick-0 events were written without the `llm_fallback` field (their payload has only `contenders`
and `party_id`; `candidacy_considered` and `campaign_positioning` lack it at tick 0 too, and
`pressure_action` until tick 16, which suggests an earlier code version journaled the first ticks
before the run was resumed).

*Evidence.* `grep winner_position scripts/flagship_runs/scaleprobe-8y-p500-v2-postfix/replays.log`.

*Checked 2026-09-13.* 26 is not the cid of any party-3 contender, and not the 26th entry counted
across parties (at tick 16 that is party 0's cid 285). It has not recurred: p500 seed 1 got in-range answers
from its nomination call at ticks 0 and 16. The probe predates the call log, so the model's
reasoning for the probe's answer is not recorded.

*Suspected cause.* Unknown. OBS-013 shows the model's `winner_position` is loosely tied to the
listed candidates in general, and this may be an extreme case of it.

*What would settle it.* A recurrence in the p500 batch (S0.8, pre-registered red flag 2), which now
records the reasoning in `llm_calls.jsonl`.

### OBS-007

**`representative_response` and `coalition_decision` answer the same whatever the input.**

*Seen.* Six deliberately different inputs each: `representative_response` answered CONCESSION 6/6
and `coalition_decision` JOIN 6/6, on Ollama and again on vLLM with AWQ weights
(`fast_api_voter/scripts/check_vllm_collapse_signatures_results.md`). `representative_response`
was partly fixed on 2026-09-11 (Track B1: its stance is no longer flat once the prompt states the
scales), but both types stay listed as unverified (`viz_export._UNVERIFIED_DECISION_TYPES`).
Related: `representative_response` crossed the 10% fallback alert on p100 seeds 2 (30.3%) and 3
(36.4%), 26 of 330 pooled (7.9%).

*Update 2026-09-13, real runs.* Across the ten p100 runs, `coalition_decision` is JOIN in 152 of 160
decisions, and `representative_response` is CONCESSION in 299 of the 304 that did not fall back
(all 26 fallbacks are SILENCE, the fallback's value). p500 seed 1 so far: JOIN 8 of 8, CONCESSION
16 of 16. Whether real inputs ever call for another answer is not established, so this is
consistent with the collapse but does not prove it.

*Update 2026-09-14, both p500 runs complete.*

- **`coalition_decision`:** JOIN 16 of 16 in each run.
- **`representative_response`:**
  - Seed 1 concedes 33 of 33, none falling back.
  - Seed 2 concedes 25 times and answers SILENCE 8 times. One SILENCE is the fallback, so 7 of its
    32 model answers are not CONCESSION. That is the largest departure seen on a real run so far.
  - Seed 2's presidents faced more pressure: 74 mobilizations against seed 1's 1, 689 petition
    signatures against 530, and 2 confidence votes against 1.

*Suspected cause.* Survives a full change of serving stack and quantization, so the model's
behaviour on these two prompt shapes, not infrastructure.

*What would settle it.* S2.4's pre-registered question: does `coalition_decision`'s collapse persist
on at least two non-Qwen model families?

### OBS-008

**Two truncated generations cost more time than all retries and rejected answers together.**

*Seen.* S0.5's live run (2 years, population 100, vLLM): two calls, one `vote_cast` chunk and one
`chamber_deliberation` chunk, each spent about 14,000 reasoning tokens and hit the budget -- 133 s
together, against 121 s for six recovering retries and five rejected answers.

*Update 2026-09-13: a pattern, not two events.* p500 seed 1, ticks 0 to 16: 27 generations hit the
budget (21 `chamber_deliberation`, 6 `vote_cast`), costing 1,839 s, or 16.7% of 11,028 s of model
time. That is as much as all retries (1,089 s) and rejected answers (778 s) together. For the chamber
it is 21 of 261 calls (8.0%) and 1,434 s of its 4,051 s (35%).

*Evidence.* `python scripts/attribute_llm_time.py <run_dir>` for the time;
`python scripts/check_observations.py truncations <run_dir>` for the loops;
`fast_api_voter/scripts/llm_call_log_s05_results.md` for the S0.5 run.

*Cause (shown 2026-09-13).* Every one of the 27 truncated generations is a reasoning loop. In the
second half of each trace there are at most 24 distinct sentences among 79 to 435, and the most
repeated sentence appears 33 to 237 times. This is the "Mode A" pattern documented at
`decide_campaign_positioning` and `build_chamber_system_prompt`. The chamber loops circle around
whether and how to turn position differences into shifts, despite the sentence that was meant to
stop them (OBS-004).

*What would settle it.* S1.3's thinking-budget A/B and S1.4's sampling A/B, measured on these call
logs: a smaller budget cuts each loop's cost, and non-greedy sampling may keep a loop from starting.

### OBS-009

**Journals are not bit-identical across CPUs.**

*Seen.* The golden test failed on some GitHub runners only: `mandate_pledge_declared` content
changed with the same event count. Locally, forcing OpenBLAS's Sandybridge or Prescott kernel
changes `chamber_deliberation` instead.

*Cause (explained).* Population positions are BLAS matrix products; OpenBLAS picks its kernel per
CPU, and a different kernel changes the last bits of those floats. Events that journal raw positions
then differ in their digits. Fixed for the golden references by hashing floats rounded to 9
significant digits (commit `58b07f38`). A run's own journal is still CPU-dependent in its last bits.

*Checked 2026-09-13: those bits never flipped a decision.* 26 run shapes (both engines, the LLM one
with the test suite's fake client; population 100 seeds 1-10 and population 500 seeds 1, 2, 42;
8 years; the golden references' full-mechanism config) under five kernels (default, Haswell,
Sandybridge, Nehalem, Prescott). The raw journal differs between kernels in 19 of the 26 shapes, and
the float-rounded journal in none. Every request sent to the model is byte-identical across kernels
in all 13 LLM shapes. About 192,000 events per kernel, with the same decisions and the same prompts.

*Evidence.* `python scripts/check_observations.py kernels` (about 25 minutes, CPU only).

*Still open.* A distance tie at the last bit remains possible in principle, but none appeared in
these runs. The real model server's own nondeterminism is a separate question (S2.1).

### OBS-010

**Half the p100 seeds tell the same story.**

*Seen.* At the `terms` grain (elections and recalls only), 5 of 10 p100 seeds are the same story:
three uninterrupted terms. The other five each have their own recall pattern, up to five
legitimacy-floor recalls in seed 6.

*Evidence.* `python scripts/story_skeletons.py scripts/seed_sweep_runs --grain terms`.

*Cause (shown 2026-09-13).* OBS-001: the field is fixed within a run, so a run's story varies only
where something outside the candidacy and nomination decisions varies. That means a legitimacy-floor
recall, or a rupture candidate joining the vote. The five shared stories are the runs with no recall.

*What would settle it.* Re-run the grouping after whatever OBS-001's design choice introduces.

### OBS-011

**About 40% of citizens declare candidacy at every election.**

*Seen.* p500 scale probe: 202 of 500 citizens declare at tick 0, 206 at tick 16, 206 at tick 32. p100
sweep: 25% to 45% per seed. Only one nominee per party (five in all) ever runs, so the declarations
mostly end in `nomination_lost`.

*Evidence.* `candidacy_considered` events with `payload.outcome == 1`, per tick;
`check_observations.py elections` for the comparison below.

*Checked 2026-09-13.*

- **Against the deterministic threshold.** At the first election of the ten p100 runs, 384 of 1,000
  citizens declare (38.4%), while `candidacy.ambition_threshold` (0.30) would admit 204 (20.4%). Of
  the 384, 245 (63.8%) are below that threshold. The model agrees with the threshold on 69% of
  citizens.
- **Not three measurements.** The declaration decision is made once per run: its requests are
  byte-identical at every election (OBS-001), so "at every election" is the same answer repeated.
- **Already tried.** Track B3 (`scripts/check_candidacy_calibration_results.md`, 2026-09-11) stated
  the population's mean ambition in the prompt. Declarations rose to 47.6% and agreement with the
  threshold fell, against a pre-registered bar of under 5%. Not shipped.

*Suspected cause.* Unknown. The prompt gives `ambition_score` as a bare number with no threshold,
and the one reference tried argued in the wrong direction.

*What would settle it.* S2.2's candidacy case bank, and S2.4 (is it this model family?).

*Update 2026-10-21: the same on current code, and what it means.* `check_observations.py elections` (it runs on any
root again once its dissolved-party crash is fixed), pooled: phase11 384 of 1,000 declare, 204 would pass the 0.30
threshold, 139 of those declare, so 245 of the 384 (64%) are below it; phase16 (10 runs) 193 of 500, 103, 71, so 122 of
193 (63%); order-8y (9 runs) 299 of 900, 165, 110, so 189 of 299 (63%). Agreement with the threshold stays 69%
(346 of 500 in phase16). The threshold is not applied on the LLM path at all (ADR-002, amendment 2026-10-21), so this
is the model arbitrating, not a violated rule (the threshold is only the per-chunk fallback, `_deterministic_candidacy_fallback`).
What it does to who stands, from the journals and checkpoints (the same command with `candidacy_considered` and five
ambition bands gives the declared share by band in the amendment: 8-13% under 0.1, 31-32% at 0.1-0.2, 44-52% at 0.2-0.3,
66% at 0.3-0.4, 77-83% above 0.4):

```bash
cd fast_api_voter && python3 -c "import json,glob,os,sys
below=total=n_below=n=0
for ck in glob.glob(sys.argv[1]+'/**/run/*/checkpoint.json', recursive=True):
    run=os.path.dirname(ck); c=json.load(open(ck)); amb={x['citizen_id']:x['ambition_score'] for x in (c.get('state') or c)['citizens']}
    for l in open(run+'/events.jsonl'):
        e=json.loads(l)
        if e['event_type']=='elected' and e['payload'].get('office')=='president': total+=1; below+=amb[e['citizen_id']]<0.30
        if e['event_type']=='candidacy_declared' and e['payload'].get('path')=='dominant': n+=1; n_below+=amb[e['citizen_id']]<0.30
print('presidents below 0.30:',below,'/',total,' nominees below:',n_below,'/',n)" ~/Documents/Dev/polity-runs/phase16
```

gives, for phase11 / phase16 / order-8y: presidents elected below 0.30 36 of 70 / 11 of 30 / 13 of 27, nominees below
496 of 1,042 / 177 of 387 / 160 of 338. About half of the people who stand and of those who govern are below the gate the
config lists. Enforcing the gate is therefore a large change (ADR-002's amendment lists the options), not a fix.

### OBS-012

**Term limits and the rerun bar do nothing on the LLM engine.**

*Seen.* Found while planning OBS-001's term-limit check (population 100, seed 1, 8 years, the golden
references' full-mechanism config). With `president_term_limit: 1`, the deterministic engine elects
11 different presidents. The LLM engine, using the test suite's fake client, re-elects citizen 13 at
all 12 elections, exactly as it does with no limit.

*Evidence.* `python scripts/check_observations.py term-limit`.

*Cause (shown 2026-09-13).* `_declare_nominees` filters term-limited and barred citizens only on its
deterministic branch. The LLM branch passes every citizen to `_declare_nominees_llm`, as its comment
says ("Term limits ... and ... the §6bis.2 barred set are enforced only on this deterministic
branch"), calling the gap "a legitimate, separately-scoped follow-up". Yet `is_term_limited` is
documented as "§6bis.1: a hard, always-on candidacy block, independent of the LLM", and
`validate_config` accepts the setting on either engine. No recorded run is affected: every run on
disk has `president_term_limit: null`, and none has an invalidated election, the only thing that
fills the barred set.

*Fixed 2026-09-13* (`fix/polity-llm-candidate-eligibility`). `_eligible_declared_cids` applies
both gates to the LLM path's declared set just before nomination. The staggered calendar passes
through the same function. The model is still asked about every citizen's candidacy, so candidacy
prompts don't depend on either rule, and `citizens` stays whole for perceived support and the
positioning electorate mean. `check_observations.py term-limit` now shows 11 distinct presidents on
both engines. The golden references are unchanged (no term limit, no invalidated election). No
recorded run changes, for the reason above.

*Since [OBS-041](#obs-041) (2026-10-05),* the deterministic engine shows 10 distinct presidents, not 11:
its run has recalls, and their snap winners now serve only until the calendar's next election, so the
elections fall on different ticks. The LLM engine still shows 11.

*Since 2026-10-10* (`feat/polity-half-term-counts`): a term won with less than half of it left no longer counts
against the limit, so a snap winner keeps their one term. With the limit at 1 the deterministic engine shows 7
distinct presidents and the LLM engine 9.

### OBS-013

**Party nominations often don't match the reason the model gives, and lean to the last listed
candidate.**

*Seen.* p500 seed 1, tick 0, one nomination call for five parties, reconstructed from the checkpoint
(the rebuilt request has the logged `request_sha256`, so these are the values the model saw):

| party | contenders | answer | motif (reason given) | the pick's rank on that reason |
|---|---:|---:|---|---|
| 0 | 31 | 31 | 206 highest ambition | 9th of 31 |
| 1 | 41 | 41 | 207 broadest perceived support | 22nd of 41 (39th on ambition) |
| 2 | 24 | 2 | 208 closest to the party platform | 8th of 24 |
| 3 | 38 | 16 | 209 strategic electability | (holistic, not checkable) |
| 4 | 36 | 28 | 206 highest ambition | 2nd of 36 |

Two answers are exactly the last position (31 of 31, 41 of 41). Over the 48 model-made nominations
at the first election of the ten p100 runs, the pick is the best contender on the stated criterion
in 8 of 12 "highest ambition" answers (uniform choice would give 2.0), 4 of 12 "broadest support"
(2.1) and 3 of 15 "closest platform" (2.8). It is the last listed contender 15 times against 8.3
expected under uniform choice (a uniform chooser does this or better about 1% of the time), and the
first only 5 times.

*Evidence.* `python scripts/check_observations.py elections scripts/seed_sweep_runs` (the
nomination block). The same command on p500 seed 1's run directory prints the table's totals (none of
the four checkable picks is the best on its criterion; two are the last position); the per-party rows
come from the same ranking.

*Suspected cause.* Unknown. The prompt lists each party's candidates with `position` 1..N and states
`candidate_count` = N just before them; copying that count into `winner_position` would produce
exactly the last-position answers. OBS-006's out-of-range 26 may be a relative of this.

*What would settle it.* The model's reasoning for nomination calls in a call log: it is recorded
from S0.5 on, but nomination runs with `think=False`, so there is none to read. A nomination case
bank in S2.2 (shuffle candidate order and cids, and check whether the pick follows the position or
the candidate) would answer it.

*Update 2026-10-16, 60 more populations: the pick depends on the position.* The nomination
permutation of S2.2 on 60 new seeds (101 to 160), Qwen3-8B-AWQ on vLLM 0.31.0, 254 party units, each
rendered in its production order and reversed (`scripts/check_nomination_position_bias.py`, the session
`nomination-60-seeds`; the frozen bank's five seeds gave 20 of 46 last-listed picks):

| contenders in the list | units | last listed | first listed | same citizen in both orders |
|---|---:|---:|---:|---:|
| all (2 to 11) | 254 | 167 of 508 picks; 142.4 expected, P = 0.007 | 129; 142.4 expected | 63.4% [57.3, 69.1] |
| 2 to 4 | 155 | 113 of 310; 108.3 expected, P = 0.30 | 103; 108.3 expected | 69.7% [62.0, 76.4] |
| 5 or more | 99 | 54 of 198; 34.0 expected, **P = 0.0003** | 26; 34.0 expected | 53.5% [43.8, 63.0] |

- **The pick depends on the position, not only on the candidate.** Reversing the list changed the pick in 37% of
  units overall, in 46% of the lists of five or more. The lean is to the end of the list: absent in lists of two to
  four, 1.6 times the chance rate from five contenders on, and the first position is never favoured. (The two
  strata were drawn after the overall test, and P = 0.0003 is one of six tail tests; over six it is still 0.002.)
- **The cause stays open.** This design cannot tell "pulled toward the last position it reads" from "copies
  `candidate_count` into `winner_position`", which names the last position too. A plain copy would also show in
  the short lists, where it does not, so it is not the whole story; it is not excluded either.
- **No run measured the long lists.** The p500 lists (24 to 41 contenders) are far longer than anything here; the
  15 against 8.3 expected above is the ten p100 runs, and the p500 evidence is one seed-1 call.
- **What it costs.** `sorted_candidates` lists contenders by citizen id, so the last position is always the
  newest citizen. A try at listing them in a hash order instead (kept unpushed: branch
  `fix/polity-candidate-order`, commit `fa78d71a`) broke the bake-off's reversal control, which reverses the
  order by renumbering ids, three scenario tests whose fake clients pick by position, and the golden
  references. A change of order is the owner's call and is not made here.


### OBS-014

**The p500 batch stopped: seed 1 received SIGTERM during the last vote of its last tick.**

*Seen.* The S0.8 batch (`Vote-App-p500/fast_api_voter/scripts/seed_sweep_runs`) ran seed 1 from
14:32. Its run ended `interrupted` after 25,044 s, with `_Terminated: received signal 15`, on tick
32 of 32, the final presidential election.

- **What tick 32 had done.** It had journaled candidacy, nomination and positioning (500
  `candidacy_considered`, 5 `candidacy_declared`, 5 `campaign_positioning`). It had made 286
  `vote_cast` calls, against 355 for the whole vote at tick 16.
- **When it stopped.** The last call started at 21:28:23 EDT. The traceback shows the process
  waiting in `httpcore` for a vLLM response when the signal arrived, and `digest.json` was written
  at 21:29.
- **What remains.** The last checkpoint is tick 31.
- **The batch driver died with it.** `p500_driver.log` ends at `[1/4] seed=1 repeat=1 ...`, and no
  batch process remains, so seeds 2 and 42 and the seed-1 repeat never started.
- **What else was running.** The `vllm-polity` container stayed up and healthy. A container named
  `flaky-backend-postfix` was created at 21:27:49, about a minute before the signal. Whether the
  two are related is not known.

*Evidence.*

```bash
cd Vote-App-p500/fast_api_voter/scripts/seed_sweep_runs
python3 -c "import json; d=json.load(open('sweep-8y-p500-seed1/run/sweep-8y-p500-seed1/digest.json')); print(d['outcome'], d['error'], d['ticks'])"
tail -3 sweep-8y-p500-seed1.log; cat p500_driver.log
docker ps -a --format '{{.Names}} {{.CreatedAt}} {{.Status}}'
```

*Suspected cause: the machine ran out of memory, and the batch died with a process the kernel
killed.* The system journal shows the chain; the last link is inferred from timing.

1. At 21:28:10 a second container (`hungry_noyce`, auto-removed since) started, beside
   `flaky-backend-postfix` (image `fast_api_voter-api`, `uvicorn` on port 4434: the e2e suite's
   backend). The kernel's process table at the kill lists `playwright` and the Vite dev server
   among the largest processes.
2. At 21:29:25 the kernel ran out of memory machine-wide. The allocation that triggered it came
   from that container's scope, which systemd reports at a 16.7 GB memory peak over 77 s.
3. The OOM killer killed process 9443, `code`, in VS Code's snap scope.
4. The batch's `digest.json` was written at 21:29:26.35, one second later, after SIGTERM.

The batch process being a child of that VS Code instance, for instance started from its integrated
terminal, would explain the SIGTERM. That relationship is not recorded anywhere, so it stays a
suspicion. The e2e run was not part of this polity session.

```bash
journalctl --since "2026-09-13 21:27:00" --until "2026-09-13 21:30:00" --no-pager | grep -E "oom|Killed process|Consumed|Started docker"
```

*What would settle it.*

- **Confirming the link.** Rerun a long batch from a detached process (`nohup` or `systemd-run
  --user`) while the e2e suite runs. If it survives an OOM kill of the editor, the link is shown.
  Either way, a multi-hour batch should not share a process tree with an editor.
- **Finishing the batch** needs the GPU. The seed-1 run resumes from its tick-31 checkpoint
  (`run_polity_seed_sweep.py ... --resume-sweep`, which passes `--resume` to a started run). It
  redoes tick 32, then continues with seeds 2 and 42 and the repeat.

### OBS-015

**In the deterministic twin, presidents are recalled after a median of two ticks.**

*Seen.* The twin is `run_polity_flagship.py`'s full-mechanism config on the deterministic engine,
population 100 with 30 chamber seats, seeds 1–10, 8 years, on `polity` at the Stage 4 calibrations
(every Stage 4 mechanism off).

- **How often.** It holds 101 presidential elections with a winner and 77 recalls: 73 at the
  legitimacy floor and 4 by confidence vote.
- **How long.** 84 of the 101 terms end in a recall, after 0 to 10 ticks in office (median 2; 34 of
  them after exactly 2).
- **The spread.** Per seed there are 5 to 15 elections and 3 to 13 recalls. The only terms not ended
  by a recall start in the run's last half-year.
- **For comparison.** The p500 LLM run of seed 1 (S0.8) had 1 recall and 3 elections through tick
  31, and `office_occupancy` 0.94.

*Evidence.* The Stage 4 calibration results, which found no full term (ADR-012, E3), and:

```bash
cd fast_api_voter && python3 - <<'PY'
import sys; sys.path.insert(0, "scripts")
from twin_runs import twin_config, run_twin, SEEDS
for seed in SEEDS:
    ev = run_twin(twin_config(seed, 8))
    print(seed, [e["tick"] for e in ev if e["event_type"] == "elected"],
          [(e["tick"], e["payload"]["trigger"]) for e in ev if e["event_type"] == "recalled"])
PY
```

*Cause (shown 2026-09-13).* The citizen pressure channels, petition and mobilization, drive
legitimacy down faster than support can hold it. Legitimacy updates as L(t) = 0.9·L(t−1) +
0.1·m − écart(t) (`legitimacy.update_legitimacy`), so under a steady écart it settles at
m − 10·écart. For the first president's m = 0.75, any écart above 0.055 held for a few ticks ends
at the recall floor of 0.2.

- **Seed 1's first term, tick by tick.**
  - A petition opens at tick 0.
  - From tick 1 the same 7 of about 30 consulted citizens mobilize every tick
    (`pressure_action` act 3).
  - écart climbs 0.045, 0.080, 0.110, 0.135, 0.157, 0.130, 0.145.
  - Legitimacy falls 0.705, 0.629, 0.532, 0.419, 0.295, 0.211, 0.119, and the president is recalled
    at tick 6.
  - The next president starts at m = 0.63 and faces 13 mobilizers from tick 8.
- **With the channels off** (`pressure_menu.electoral_only`, petition and street pressure off), all
  ten seeds hold exactly 3 elections and no recall.
- **The snap election (Track A3)** refills the office at once after each recall, and the recalled
  president is barred from it (D6). So the office turns over every few ticks instead of sitting
  vacant.

*What remains open.* Whether 7% of citizens mobilizing should be able to unseat a president in
six ticks is a model question, not a bug: the pressure weights or the legitimacy floor, or a
twin whose pressure rule is calibrated against the LLM path's. That is D9 in
`plan-polity-build-order.md`.

*Follow-up, 2026-09-16: which channel, whether D9's knobs reach it, and the gap to the LLM path.*
`scripts/probe_twin_presidency.py` measures each option D9 names, alone, on this twin, then
compares what its citizens do under pressure with the p500 LLM runs. It is exploratory and adopts
nothing. Every number below is in `scripts/probe_twin_presidency_results.md`.

- **It is the mobilization channel, not petitions.** With the petition channel off the twin is
  unchanged: 0 full terms of the 20 possible, 79 of 92 presidencies recalled. With mobilization
  off, 13 of 20 terms run their full 16 ticks and the median presidency lasts 13. Both off gives
  20 of 20 and no recall, which checks the measure.
- **No knob D9 names reaches it alone.** The recall floor at 0.10 or 0.05 yields 2 full terms of
  20. Removing street pressure's memory entirely (decay 0.00) or halving legitimacy's
  (0.5, so an écart is amplified ×2 rather than ×10) yields 6, and still recalls 71–74% of
  presidencies. Amplification is not the cause: the rate is.
- **The rate is the twin's, not the model's.** Of every consulted citizen's `pressure_action`:

  | run | consulted acts | mobilize | mobilizing per tick | wait for the election |
  |---|---:|---:|---:|---:|
  | twin, p100, 10 seeds | 13,163 | 3,684 (28.0%) | 11.16% of the population | 0 |
  | LLM, p500 seed 1 | 3,495 | 1 (0.0%) | 0.01% | 43 |
  | LLM, p500 seed 2 | 4,074 | 74 (1.8%) | 0.45% | 61 |

  The twin mobilizes 25 to 1,000 times as often as the LLM path it stands in for, and never waits
  for an election. `simple_rules.deterministic_pressure_action` reaches "mobilize" before "wait"
  for any consulted citizen whose gap passes their blank threshold, so waiting is only chosen
  when petitioning and mobilizing are both unavailable.

*What this changes for D9.* Of its options, the pressure weights and the recall floor are measured
here as insufficient on their own. The one left is the one it names last: a deterministic
pressure rule whose mobilization is calibrated against the LLM path's. Two cautions before
reading it as settled: the twin is population 100 and the LLM runs are 500, and only two
completed LLM seeds exist, one of which mobilized exactly once.

### OBS-016

**The root disk filled up: p500 seed 42 died at tick 13 and the GPU queue ran nothing.**

*Seen.* The root filesystem (`/dev/nvme0n1p6`, 128 GB) ran out of space between 10:20 and 10:24 on
2026-09-14. It had 3.3 GB free at 07:52 that morning.

- **Seed 42 died mid-tick.** Seed 42 of the S0.8 batch was on tick 13: its checkpoint for tick 12
  was written at 09:05 and its last event at 09:06. It crashed at 10:24 with `No space left on
  device` while rewriting `progress.json` after a model response. It left a 0-byte `digest.json`
  and `llm_calls_summary.json`.
- **The rest of the chain ran on a full disk.** The batch unit ended, the repeat-exclusion watcher
  (D10) ran, and the GPU queue started at 10:25. Every step failed at once, and every log line hit
  the same write error. No bake-off session, grammar arm, budget check, sampling arm or concurrency
  sweep ran.
- **Afterwards.** The machine was rebooted four times between 21:01 and 21:52. After the last boot
  the root filesystem had 76 GB free.

*Evidence.*

```bash
journalctl --since "2026-09-14 10:20" --until "2026-09-14 10:30" --no-pager | grep "No space"
tail -30 Vote-App-p500/fast_api_voter/scripts/seed_sweep_runs/sweep-8y-p500-seed42.log
ls -la Vote-App-p500/fast_api_voter/scripts/seed_sweep_runs/sweep-8y-p500-seed42/run/sweep-8y-p500-seed42
```

*Suspected cause.* Unknown: what took the space was gone by the time it was looked at.

- **The batch itself writes little.** Seed 42's directory holds about 12 MB.
- **What else wrote to the root disk that morning.** This work, between 09:50 and 10:25:
  - the frontend dependencies reinstalled under Node 24 (the same size as before);
  - coverage reports from the backend and frontend suites, and the quality-ratchet outputs;
  - a `/code-review` run on the CI branch.

  Other sessions and system updates were also active.
- **A gap in the checks.** The hard constraint on local work checked free memory, not free disk,
  although the disk was at 98%.

*What would settle it.* A reproduction is not worth it. What would matter:

- Long runs and queues checking free disk before each step, and stopping cleanly below a floor.
- Local heavy work checking disk as well as memory.
- A resume of seed 42 from its tick-12 checkpoint needs its empty `digest.json` moved aside first:
  the sweep driver's `--resume-sweep` parses it and would fail on an empty file.

### OBS-017

**WebKit crashed mid-navigation to `/polity` in CI, once, while the other worker ran the heavy
fiches.**

*Seen.* GitHub CI's Playwright E2E job on PR #512 (run `35047429948`, job `104640251246`,
2026-09-16). `navigation.spec.ts`'s "navbar is visible on every surface" walks the six surfaces of
`src/routes.ts` in one WebKit context. The sixth navigation, `/laboratoire` -> `/polity`, failed:

```
Error: page.goto: WebKit encountered an internal error
Call log: - navigating to "http://localhost:3000/polity", waiting until "load"
```

It passed on retry in 7.6 s. `check-flaky.mjs` then failed the job, as it does for any test that
passes only on a retry. 391 tests passed.

- **The page's own code never ran.** The error-context snapshot in the job's report artifact still
  shows the *previous* page's DOM at the moment of failure, so the navigation died inside
  Playwright's WebKit driver before `/polity`'s JavaScript started: no canvas, no queries, no
  Recharts. `/polity` had loaded cleanly in the same job 90 seconds earlier
  (`/polity renders its own screen without a JS crash`, 2.2 s).
- **The timing points at the runner.** The job runs 392 tests on 2 workers
  (`fullyParallel: false` serialises within a file, not across files). The failing navigation's
  9.5 s window overlaps almost exactly with the other worker running `laboratoire.spec.ts`'s
  "systems" family fiches, the CPU-heavy Monte-Carlo mounts the Playwright config's own comment
  calls out.
- **Not the local WebKit failure.** This machine cannot navigate *any* page in WebKit; that is the
  snap-confined `libpthread` problem written up in `RETROSPECTIVE.md`, reproducible on every URL and
  absent on the runner. This one is a single intermittent hit on one navigation.
- **Not the two known `/polity` WebKit quirks** (the devtools logo's width, a `<select>` option wider
  than its box). Both are layout-width bugs, both were fixed and merged before this run.

*Evidence.*

```bash
gh api repos/Burbanit0/Vote-App/actions/jobs/104640251246/logs
gh api repos/Burbanit0/Vote-App/actions/artifacts/10428100988/zip   # playwright-report, error context
```

*Suspected cause.* Resource contention on the runner: two Playwright workers on a small shared-core
box, one driving a WebKit navigation while the other runs the heavy fiches. "WebKit encountered an
internal error" is what Playwright reports when its connection to the browser process is starved or
dropped, rather than anything the page did.

- **A reproduction attempt failed to reproduce it.** In the pinned
  `mcr.microsoft.com/playwright:v1.63.0-noble` image, `navigation.spec.ts` and `laboratoire.spec.ts`
  together, `--project=webkit --workers=2 --repeat-each=6` (276 tests) under a 4-CPU cap: 276
  passed, no crash. A 4-CPU allowance may simply be more slack than the runner had.

*What would settle it.*

- A second occurrence. If it lands on a different surface in the same loop, `/polity` is ruled out
  entirely; if it lands on `/polity` again, the page is worth another look.
- Forcing it under a tighter CPU cap than the 4 CPUs already tried.
- If it recurs, the fix belongs in CI scheduling -- `workers: 1` for the webkit project, or keeping
  `laboratoire.spec.ts` and `navigation.spec.ts` off the same runner at the same time -- not in the
  page.

### OBS-018

**The response contract, not the model, sets the president's stance in 22 of 650 responses.**

*Seen.* In Stage 4's step-1 recordings (LLM path, population 100, seeds 1–10, 16 years, recorded at
15a18d74), representative_response took 650 decisions and fell back in 246 of them. Every fallback
enacts silence with motif 308. Traced through each decision's attempts in the call log:

- **The common case: a silence cited 303.** 235 fallbacks came after three answers the schema
  rejects, because silence requires motif 308. In 234 of them all three answers were silence with
  motif 303, the legitimacy floor. The fallback enacts the silence the model chose, with another
  motif.
- **11 retried out of silence.** The first answer was a rejected silence (10 with motif 303, 1 with
  301). A retry at temperature 0.3 was then accepted as a concession (5) or a defiance (6), in
  seeds 1, 2, 5, 7, 8 and 10.
- **11 concessions dropped to silence without a retry.** The model's single answer was a valid
  concession, but a shift broke a config bound: 8 were larger than `mandate.max_response_delta`, 3
  aimed at dimension 20 with `issue_count` 20. Those bounds are checked after the retry loop.
- **The chamber shows the same gap at scale.** All 227 chamber_deliberation fallback batches, which
  covered 1,135 of 19,500 member decisions, broke a config bound on their only attempt, 220 of them
  by shifting more than `sortition_chamber.max_deliberation_shifts` (3) dimensions. Each fell back
  to the sincere, no-shift decision. campaign_positioning checks its bounds the same way, but did
  not fall back in these runs.

*Evidence.*

```bash
cd fast_api_voter && python3 - <<'PY'
import json
from collections import Counter, defaultdict
from pathlib import Path
paths = Counter()
for seed in range(1, 11):
    run = Path(f"scripts/stage4_llm_runs/s42-record/seed-{seed}/run/seed-{seed}")
    calls = defaultdict(list)
    for line in (run / "llm_calls.jsonl").read_text().splitlines():
        c = json.loads(line)
        if c.get("decision_type") == "representative_response":
            calls[(c["tick"], tuple(c["unit_ids"]))].append(c)
    for line in (run / "events.jsonl").read_text().splitlines():
        e = json.loads(line)
        if e["event_type"] != "representative_response":
            continue
        answers = [json.loads(c["content"])["decisions"][0] for c in sorted(calls[(e["tick"], (e["citizen_id"],))], key=lambda c: c["attempt"])]
        seq = " > ".join(f"{a['stance']}/{a['motif']}" for a in answers)
        paths[f"{'fallback' if e['payload']['llm_fallback'] else 'accepted'} {seq} => {e['payload']['stance']}/{e['motif']}"] += 1
for path, n in paths.most_common():
    print(n, path)
PY
journalctl --user -u polity-stage4-s42-record --no-pager | grep -E 'exhausted every recovery attempt' | grep -oE '(schema validation|max_response_delta|max_deliberation_shifts|max_deliberation_delta|out of range)' | sort | uniq -c
```

*Cause (shown 2026-09-16).* Two separate mechanisms, both in `llm_behavior_engine`:

- **The silence–motif rule.** `ResponseDecision._check_stance_coherence` accepts silence only with
  motif 308. The model keeps citing 303 for a silence, so the decision is retried, and a retry
  samples at temperature 0.3 (`_RESPONSE_RETRY_TEMPERATURE`), which can land on another stance.
- **Bounds checked outside the retry.** `validate_response_decision`, `validate_chamber_decision`
  and `validate_positioning_decision` run after `_complete_and_decode_with_replay` returns. Their
  failure goes straight to the fallback, which the chamber's own comment states: "neither is
  retried further".

*Status and what would change it.*

- **The silence–motif rule is fixed** by #545 (4e8975c8, merged 2026-09-16): a silence may cite 303.
  That ends the 235 fallbacks and keeps the 10 retried silences silent. Stage 4's remaining runs
  stay on fe4bad5a, the commit before it, so they match step 1 (plan-polity-build-order.md, "Stage
  4 on the LLM path").
- **The bound checks outside the retry are unchanged.** Moving them inside the decode, so a bound
  failure is retried like a schema failure, is a separate decision. It would change the chamber
  most.

### OBS-019

**Showing the model its citizens' emotions, at zero weight, multiplies mobilization fourteenfold.**

*Seen.* Stage 4's step 2 and step 5 recorded the same bench twice on the LLM path (population 100,
30 chamber seats, seeds 1–10, 8 years, 12 relaxed workers, from fe4bad5a). The two run sets differ
in exactly one config field, `emotions.enabled`, with all four emotion weights at 0 in both:

| over 10 seeds | emotions off (`s41/zero`) | emotions on, zero weights (`s43-emotions/zero`) |
|---|---:|---:|
| presidential elections | 35 | 70 |
| recalls | 6 | 44 |
| full terms | 15 | 1 |
| pressure acts | 8,825 | 10,308 |
| MOBILIZE share of acts | 1.5% | 21.8% |
| NOTHING share of acts | 87.4% | 61.3% |
| mean legitimacy | 0.566 | 0.464 |

- **The weights do nothing here, and the mechanism confirms it.** The deterministic twin, run at the
  same ten seeds with emotions on at zero weights and then off, is identical on every count:
  101 elections, 77 recalls, 13,163 acts, 3,684 mobilizations both ways. No RNG draw and no
  threshold moves at zero weight.
- **So the channel is the prompt.** `emotions.enabled` adds anger, anxiety and enthusiasm to dt=10's
  pressure prompt (`llm_behavior_engine.pressure_signals`), whatever the weights. The model reads
  them and acts: the polity goes from one recall per two seeds to more than four per seed.
- **It lands near the twin's own rate.** The twin mobilizes 28% of consulted acts and the LLM path
  1.5% with emotions off (OBS-015, D9's divergence); with the fields in the prompt the LLM path
  reaches 21.8%.
- **E1 holds on it, E2 and E3 do not** (`scripts/stage4_llm_emotions_results.md`): 963 mobilizations
  in the angriest third of ticks against 489 in the calmest; 3,269 pressure acts in the most anxious
  third against 3,437 in the least; and E3 is unmeasurable, since the ten runs hold one full term.

*Evidence.*

```bash
cd fast_api_voter && python3 - <<'PY'
import json
from collections import Counter
from pathlib import Path
root = Path("scripts/stage4_llm_runs")
for label, base in (("off", root / "s41/zero"), ("on, zero weights", root / "s43-emotions/zero")):
    tot, acts = Counter(), Counter()
    for seed in range(1, 11):
        run = base / f"seed-{seed}" / "run" / f"seed-{seed}"
        for line in (run / "events.jsonl").read_text().splitlines():
            e = json.loads(line)
            tot[e["event_type"]] += 1
            if e["event_type"] == "pressure_action":
                acts[e["payload"]["act"]] += 1
    n = sum(acts.values())
    print(label, "elected", tot["elected"], "recalled", tot["recalled"], "acts", n,
          {a: f"{100 * c / n:.1f}%" for a, c in sorted(acts.items())})
PY
# the two configs differ in emotions.enabled alone
diff <(jq -S .emotions scripts/stage4_llm_runs/s41/zero/seed-1/config.json) \
     <(jq -S .emotions scripts/stage4_llm_runs/s43-emotions/zero/seed-1/config.json)
```

*Cause (shown 2026-09-17).* The emotion fields in the prompt, and nothing else. The twin's
identical runs rule out every mechanical path; the fields are the only difference the model sees.
ADR-012's prerequisite session had already measured that the model reacts to anger in a single
decision (`scripts/bakeoff_emotions_prerequisite_results.md`: MOBILIZE 0 of 4 borderline citizens
at anger 0, 4 of 4 at 0.75). This is the same reaction compounded over a whole run.

*What would settle what to do about it.*

- **For S4.3:** whether any weight level restores full terms, so E3 can be read at all. Step 5's
  level 0.25 is recording for that reason; the runs, not this entry, answer it.
- **For D9 (OBS-015):** the twin's 28% mobilization was treated as the twin's defect against an LLM
  path that mobilized almost never. With emotions in the prompt, the LLM path sits at 21.8%. Which
  of the two rates is the target is a question for a new pre-registration, not a re-reading of this
  one.
- **For the runs already published:** every LLM run before step 5 had emotions off, so none of them
  is affected. What changes is that "emotions off" is not a neutral baseline: it is a choice that
  suppresses mobilization.

### OBS-020

**Without n-gram speculation, two same-seed live runs are not always byte-identical.**

*Seen.* Verifying the move to vLLM 0.29.0 (2026-09-20), `test_polity_vllm_live.py`'s
`test_two_short_live_runs_with_the_same_seed_are_byte_identical` (4 years, 100 citizens, one worker,
strict, shipped defaults) failed on the new server, which runs without `--speculative-config`. The same
pair of runs, by server:

| server | pairs run | result |
|---|---:|---|
| 0.28.0 + n-gram speculation (the old pin) | 1 | byte-identical (314 lines) |
| 0.29.0 + n-gram speculation | 1 | byte-identical (314 lines) |
| 0.29.0, no speculation | 3 | 2 differ, 1 identical. The live test failed at byte 37,287; a second pair differed on 15 of 312 lines, the first at line 133 (`campaign_positioning`, tick 0: different shifts and motifs). The last pair, in the full live suite, was byte-identical (`XPASS`). |
| 0.30.0, no speculation (2026-09-24) | 1 | differs (`XFAIL` in the full live suite; where it diverged was not examined). Replay from the call log passed. |
| 0.30.0, no speculation (2026-09-25, same session as the EAGLE-3 pairs) | 5 | all 5 byte-identical (`XPASS`) |
| 0.30.0 + EAGLE-3 (2026-09-25, `check_vllm_eagle3_results.md`) | 8 | 6 identical, 2 differ; both differing pairs were the first pair after a server restart, every later pair was identical |

- **Short generations still reproduce.** `check_vllm_batching_determinism.py` passes on the new setup
  within a run (batch sizes 1 to 50, 10 sequential calls) and across a restart. The divergence is in
  long thinking generations.
- **The frozen bank shows the runner difference too.** Against the 0.28.0 control session, 160 of 174
  answers are identical. Thirteen differ because of the server: `positioning_poles` 9 of 10,
  `chamber_poles` 3 of 10 (two validity flips, both `finish_reason='length'`) and one `candidacy_p500`
  case. Every short-answer family is identical. (A 14th, in `response_sweep`, differs because #545 now
  accepts a silence that cites motif 303.) Both long families were already fragile: the control's own
  re-render agreement is 1 of 6 on positioning and 6 of 10 on chamber.

*Evidence.*

```bash
cd fast_api_voter
# against each server in turn; XPASS when the pair is identical, xfail when it is not
POLITY_VLLM_LIVE=1 POLITY_VLLM_URL=http://localhost:8000/v1 python -m pytest \
  api/tests/test_polity_vllm_live.py -k same_seed -o addopts="" -rxX -q
docker logs vllm-polity 2>&1 | grep -E "Using V2 Model Runner|does not yet support ngram"
```

*Suspected cause.* Model Runner V2. The only configuration difference between the arms is
`--speculative-config`; with it vLLM logs "Model Runner V2 does not yet support ngram ... using the V1
model runner instead", without it "Using V2 Model Runner". This is a suspicion, not a finding: 3 pairs
against 2, and the pass in the last pair shows the failure is intermittent. Two other candidates are not
excluded: the prefix cache (the second run reads KV blocks the first filled, and prefill numerics can
differ on a cache hit), and V2 and "no speculation" are coupled, so they were not separated (0.28.0
without speculation also engages V2, but its pairs were not run).

*What would settle it.* Five or more same-seed pairs per setup (about 7 minutes each): the new setup,
the new setup with `--no-enable-prefix-caching`, and 0.28.0 + speculation.

*Status: open.* The owner accepted the risk on 2026-09-20 in exchange for dropping speculation (no gain on
12-worker runs). The live byte-identity test is now `xfail(strict=False)`, and a new test checks what a
run does promise: replay from its own call log (D1, S0.6) is byte-identical (it passed). Sequential
bake-off-style sessions also cost more without speculation: the full frozen bank took 22.7 minutes
against 15.9 on the control (structured-output types 1.7 to 2.9 times slower).

*Update 2026-09-26.* The shipped server now runs EAGLE-3 on Model Runner V2 (`docker-compose.llm.yml`,
adopted by the owner; `check_vllm_eagle3_results.md`). The owner does not rely on same-seed byte-identity:
what a run leaves for analysis is its call log (`llm_calls.jsonl`), and a relaxed run replays from it. The
question this entry asks (why two same-seed runs differ) stays open and is now a question about EAGLE-3
on V2, of which the table above holds 8 pairs (6 identical).

### OBS-021

**5 to 12% of `chamber_deliberation` units fall back to "sincere, no shift" because the model returns more
shifts than the cap allows.**

*Seen.* Checking the move to vLLM 0.30.0 (2026-09-25), three 8-year, 100-citizen, 15-seat, one-worker runs
(seeds 1 to 3) and a two-seed control on 0.29.0, all on the same code. Chamber fallback, in units of 495:

| server | seed | fallback units | rate |
|---|---:|---:|---:|
| 0.30.0 | 1 | 60 | 12.1%, over the 10% alert line |
| 0.30.0 | 2 | 35 | 7.1% |
| 0.30.0 | 3 | 25 | 5.1% |
| 0.29.0 | 1 | 45 | 9.1% |
| 0.29.0 | 2 | 30 | 6.1% |

The recorded Track D sweep (2026-09-12) had 0 on seeds 1 and 3 and about 1% on seed 2.

- **It is not a decode failure.** All 100 answer calls of seed 1 decode. A chunk falls back when
  `validate_chamber_decision` rejects a decoded answer, and `_chamber_chunk` does not retry a validation
  failure, so the whole chunk of five falls back (`llm_behavior_engine.py`).
- **The rule that fails is the shift count.** Replaying the rules on seed 1's recorded calls: 13 of the 100
  answer calls fail (the digest counts 60 units, 12 chunks); 36 decisions carry more shifts than
  `sortition_chamber.max_deliberation_shifts` = 3 (five, in the examples), and 1 shifts a dimension by more than
  0.3. Seed 2: 10 of 102 answer calls, 22 decisions, all too many shifts. In the first seed-1 example all
  five shifts have `delta` 0.0, so the fallback equals what the model said; in seed 2's the five deltas are real.
- **It is not the server.** It is present on 0.29.0 with the same code, and 0.30.0's rate is not significantly
  different (75 against 95 units of 990, Fisher p = 0.13, which overstates because units fall in chunks of five).

*Evidence.*

```bash
cd fast_api_voter
# per-run fallback rates, from the digest each run writes
python -c "import json;d=json.load(open('<run_dir>/digest.json'));print(d['llm_fallback_rates'])"
# the replay: parse each chamber answer in <run_dir>/llm_calls.jsonl and count shifts > 3 or |delta| > 0.3
```

*Suspected cause.* Configuration that did not exist in the recorded sweep and is in today's runs:
`llm.thinking_token_budget` = 2048 (absent then, so the chamber's thinking was limited only by its 8000-token allowance), the vote_cast
grammar invariants, `vote.turnout_cost` = 0.04 and `institutions.president_term_limit` = 2. The 2048
budget is the suspect, because a deliberation cut short may list every dimension, but nothing isolates it: the
recorded sweep has no per-call log (S0.5 came later), so its chamber answers cannot be inspected.

*What would settle it.* Seed 1 again on 0.30.0 with the thinking budget off, and the same replay: fallback rate
and the distribution of shifts per decision. If the budget is the cause, a validation failure could be
treated like a decode failure (replayed), or zero-delta shifts dropped before the count is checked; neither is done.

*Status: open.* The 10% alert threshold was crossed in one of five runs; the runs still complete with office
occupancy in the recorded band.

*Update 2026-09-26, the full run (30 years, 500 citizens, 75 seats, EAGLE-3, 12 workers, relaxed:
`full-30y-p500-seed42-20260926`, `plan-full-run.md`).* The cause is now shown, at 5 times the seats and 3.75 times
the years of the runs above. 640 of 9,075 chamber units fell back (7.05%; the 10% alert did not fire), inside the 5
to 12% that plan wrote down before the run. They are 128 of the 1,815 first-attempt answer calls, and every failed
call lost all five of its units (128 x 5 = 640).

- **The rule is the shift count.** In 127 of the 128 failed calls at least one decision carries more than
  `max_deliberation_shifts` = 3 shifts; that is 420 units, 419 of them with all five dimensions shifted. In the
  other failed call a shift exceeds `max_deliberation_delta` = 0.3.
- **One over-long answer costs its four batch-mates.** The other 219 fallback units answered within the caps (207 of
  them "no shift") and were discarded with the offender's chunk.
- **Nothing was retried.** 127 of the 128 failed calls are attempt 0; the 128th is attempt 1 of a batch that first
  failed to decode. Retries did happen elsewhere in the chamber (36 batches, 35 recovered; their cause was not
  inspected), which fits the reading above that `_chamber_chunk` does not replay a validation failure.
- **The fallback events do not say why.** Their payload has `shifts`, `llm_call_id` and `retry_sampling_varied` but
  no reason, so the count above needs the replay against `llm_calls.jsonl`.

```bash
cd fast_api_voter && python3 - <<'EOF'
import json, collections
run = "<out>/full-30y-p500-seed42-20260926/run/full-30y-p500-seed42-20260926"
calls = {c["call_id"]: c for c in map(json.loads, open(run + "/llm_calls.jsonl"))
         if c["kind"] == "decision" and c["decision_type"] == "chamber_deliberation"}
failed = {e["payload"]["llm_call_id"] for e in map(json.loads, open(run + "/events.jsonl"))
          if e["event_type"] == "chamber_deliberation" and e["payload"].get("llm_fallback")}
over = sum(any(len(d["shifts"]) > 3 for d in json.loads(calls[c]["content"])["decisions"]) for c in failed)
print(len(failed), "failed calls,", over, "with a decision over the shift cap")
EOF
```

What is still not settled is the trigger: whether the 2,048 thinking budget makes the model list every dimension. The
full run has the same 2,048 budget, so it cannot isolate it either. Status moves to **cause found**: what to do about
it (replay a rejected answer like a decode failure, or drop zero-delta shifts before the count) is not decided.

*Update 2026-09-27, seeds 1 and 2 of the same run (`full-30y-p500-seed1-20260926`, `-seed2-`, same code and config).*
Chamber fallback is 5.79% (seed 1) and 7.11% (seed 2), against 7.05% for seed 42. Over the three runs 362 answer calls
failed, and every one lost all five units (128, 105 and 129). The validation rules explain 361 of the 362: 356 have a
decision over `max_deliberation_shifts`, 5 shift a dimension past `max_deliberation_delta` (by 0.32 to 1.0), and one
(seed 1, tick 19) answered all five units within both caps and is not explained.

```bash
cd fast_api_voter && python3 - <<'EOF'
import json, collections
out = "<out>"
for seed in ("42", "1", "2"):
    run = f"{out}/full-30y-p500-seed{seed}-20260926/run/full-30y-p500-seed{seed}-20260926"
    calls = {c["call_id"]: c for c in map(json.loads, open(run + "/llm_calls.jsonl"))
             if c["kind"] == "decision" and c["decision_type"] == "chamber_deliberation"}
    failed = {e["payload"]["llm_call_id"] for e in map(json.loads, open(run + "/events.jsonl"))
              if e["event_type"] == "chamber_deliberation" and e["payload"].get("llm_fallback")}
    kinds = collections.Counter()
    for cid in failed:
        d = json.loads(calls[cid]["content"])["decisions"]
        if any(len(x["shifts"]) > 3 for x in d): kinds["shift cap"] += 1
        elif any(abs(s["delta"]) > 0.3 for x in d for s in x["shifts"]): kinds["delta cap"] += 1
        else: kinds["within caps"] += 1
    print(seed, len(failed), dict(kinds))
EOF
```

### OBS-022

**The positioning prompt of three elections sends the model to its 9,836-token limit; only the retry answers.**

*Seen.* The full run (`full-30y-p500-seed42-20260926`) held 11 elections, so 11 `campaign_positioning` batches
(five parties each, 55 decisions) and 14 answer calls. At ticks 0, 16 and 28 the first attempt thought until it hit
`max_tokens` = 9,836 (9,835 reasoning tokens, `finish_reason` `length`, no answer, 111 to 112 s). The retry
(attempt 1, a varied seed) answered after 9,453 reasoning tokens (114 to 117 s). At the other eight elections the first
attempt answered in 1,762 to 5,856 reasoning tokens (18 to 60 s). No positioning decision fell back (0 of 55).

- **It is the prompt, not chance.** The attempt-0 requests of ticks 0, 16 and 28 have the same `request_sha256`; so do
  ticks 42, 64, 91 and 112, and ticks 80 and 96. The positioning input repeats between elections (OBS-001), and at
  temperature 0 the same request runs away each time. The retry's different sampling is what gets out.
- **It sets the slowest ticks of the run.** Ticks 16, 0 and 28 took 349, 347 and 343 s against a median of 47.5 s (the
  next slowest is 206 s), among the 98 ticks the minute-by-minute telemetry sampled. About 230 s of each is the two positioning calls, one after the other.
- **It is not covered by the thinking budget.** `llm.thinking_token_budget` = 2048 caps `vote_cast` and
  `chamber_deliberation` only; positioning is uncapped in production.

*Evidence.*

```bash
cd fast_api_voter && python3 - <<'EOF'
import json
run = "<out>/full-30y-p500-seed42-20260926/run/full-30y-p500-seed42-20260926"
for c in map(json.loads, open(run + "/llm_calls.jsonl")):
    if c["kind"] == "decision" and c["decision_type"] == "campaign_positioning":
        print(c["tick"], c["attempt"], c["request_sha256"][:8], c.get("reasoning_tokens"), c["finish_reason"], round(c["latency_ms"] / 1000))
EOF
```

*Suspected cause.* Nothing shows why this one prompt (the party set of ticks 0, 16 and 28) makes the model think without
end while the two other party sets do not. The S2.4 bank found the same failure on two other models (9,716 tokens with
no answer) and Qwen's median there was 4,002, so it is not specific to this run.

*What would settle it.* A bank arm for `campaign_positioning` with a thinking budget (`THINKING_ARM_TYPES` covers only
vote and chamber), then the budget on this prompt: does it answer, and is the answer the retry's? If every attempt
(the first and two replays) had run away, the batch would have fallen back to the deterministic baseline, which is
the risk this run happened not to hit: three of eleven first attempts failed.

*Status: open.*

*Update 2026-09-27, seeds 1 and 2.* Neither had the runaway: 0 of 9 first attempts in seed 1 and 0 of 12 in seed 2 reached
the limit, against 3 of 11 in seed 42. So it belongs to seed 42's party set (the request that repeats at ticks 0, 16 and
28), not to positioning in general, and it is one seed of three. The slowest tick is 184 s in seed 1 and 177 s in seed 2,
against 349 s in seed 42.

### OBS-023

**The 2,048-token thinking budget binds on 86% of `vote_cast` calls at population 500, against 25% at population 100.**

*Seen.* In the full run 192 of 223 `vote_cast` answer calls (86%) ended their thinking at exactly the budget, 2,048
reasoning tokens. `plan-full-run.md` had the figure from the 2-year, 100-citizen run as 25%. For `chamber_deliberation`
the rate matches that run: 761 of 1,852 calls (41%; it was 41 to 45%), and it is flat over the run (40%, 40% and 43%
for ticks 0 to 39, 40 to 79 and 80 to 119).

| election tick | `vote_cast` calls | at 2,048 | median prompt tokens |
|---:|---:|---:|---:|
| 0 | 18 | 7 | 1,929 |
| 16 | 19 | 19 | 3,856 |
| 28 | 19 | 19 | 2,913 |
| 32 | 19 | 16 | 2,498 |
| 42 | 22 | 22 | 2,773 |
| 48 | 27 | 25 | 2,781 |
| 64 | 17 | 17 | 3,327 |
| 80 | 17 | 17 | 2,922 |
| 91 | 25 | 21 | 2,639 |
| 96 | 19 | 8 | 2,373 |
| 112 | 21 | 21 | 4,129 |

- **It mostly costs nothing.** `vote_cast` fell back for 3 units of 583 (0.5%), all one batch at tick 91 (the snap
  election after the president's removal at tick 90). Its three attempts (seeds 900000002 and 900000003 for the
  retries) each used the full 2,048 tokens and returned a decision for one of the three voters (`{"blank": 1,
  "cid": 292, ...}`), so the batch fell back. That is one batch of 223.
- **The two elections where it binds least have the shortest prompts** (ticks 0 and 96, 1,929 and 2,373 median
  tokens; every other election is at 2,498 or more and binds on 84 to 100%). That is 11 points, not a fit.

*Evidence.*

```bash
cd fast_api_voter && python3 - <<'EOF'
import json, collections, statistics
run = "<out>/full-30y-p500-seed42-20260926/run/full-30y-p500-seed42-20260926"
by = collections.defaultdict(list)
for c in map(json.loads, open(run + "/llm_calls.jsonl")):
    if c["kind"] == "decision" and c["decision_type"] == "vote_cast":
        by[c["tick"]].append(c)
for t, cs in sorted(by.items()):
    print(t, len(cs), sum(c["reasoning_tokens"] == 2048 for c in cs), int(statistics.median(c["prompt_tokens"] for c in cs)))
EOF
```

*Suspected cause.* A longer vote prompt (a larger field, with the standing rupture candidates of OBS-001) makes the model
deliberate longer. The prompts are in `llm_prompts.jsonl` (`read_prompts`), so the candidate counts can be read
next to the token counts; that was not done.

*What would settle it.* The same elections with a budget of 4,096 and of no budget on `vote_cast`: does the winner or
the ranking change? S1.3 found a 2,048 budget "loses nothing" on the frozen bank; this says how often the flagship
sits at the cap, not whether the cap changes a result.

*Status: open.*

*Update 2026-09-27, seeds 1 and 2.* The `vote_cast` budget binds on 157 of 186 calls (84%) in seed 1 and 152 of 210 (72%) in
seed 2, against 192 of 223 (86%) in seed 42; the chamber on 826 of 1,861 (44%) and 748 of 1,870 (40%), against 41%. So the
`vote_cast` rate is high at population 500 on all three seeds (72 to 86%) and the chamber rate is stable (40 to 44%).
Whether the budget changes a result is still not measured.

*Update 2026-09-28, the agents (ADR-014).* The agents' turns sit at the cap more often still. In
`p1-nominees-5y-p200-seed1` (`~/Documents/Dev/polity-runs/p1/`, exploration profile, 5 years, p200),
counting `llm_calls.jsonl` lines of `kind` "decision":
- 21 of 22 `president_turn` calls reach 2,048 reasoning tokens;
- 9 of 10 `nominee_turn` calls do;
- every one of them still finishes (`stop`) with a valid turn.

The budget probes before each turn end on `length` by construction and are not counted. So the cap
does what it was set on these types for, no runaway (OBS-022), and it bounds the agents' reasoning
almost always. Whether a larger cap gives better turns is the same open question as for
`vote_cast`.

### OBS-024

**A `vote_cast` batch of three sometimes answers for one voter, identically on all three attempts, and falls back.**

*Seen.* Across the three full runs, 9 `vote_cast` batches of three voters fell back after all three attempts: 1 in seed 42,
4 in seed 1 and 4 in seed 2 (27 units: 0.5%, 2.7% and 2.1% of each run's `vote_cast` decisions, from `llm_fallback_rates`).

- **All 27 attempts used the full 2,048 reasoning tokens.** The failures happen only where the thinking budget binds.
- **7 of the 9 batches returned a decision for one voter of three, and the same answer on all three attempts** (seed 42
  tick 91; seed 1 ticks 11, 48 and 64; seed 2 ticks 56 and 64, twice), although attempts 1 and 2 carry different seeds
  (900000002 and 900000003). The retries changed nothing.
- **The other two returned all three voters and were rejected** (seed 1 tick 112: two distinct answers over three attempts;
  seed 2 tick 48: three distinct answers, one of which answered for one voter only).

*Evidence.*

```bash
cd fast_api_voter && python3 - <<'EOF'
import json, collections
out = "<out>"
for seed in ("42", "1", "2"):
    run = f"{out}/full-30y-p500-seed{seed}-20260926/run/full-30y-p500-seed{seed}-20260926"
    calls = [c for c in map(json.loads, open(run + "/llm_calls.jsonl")) if c["kind"] == "decision" and c["decision_type"] == "vote_cast"]
    failed = collections.defaultdict(set)
    for e in map(json.loads, open(run + "/events.jsonl")):
        if e["event_type"] == "vote_cast" and e["payload"].get("llm_fallback"):
            failed[(e["tick"], e["payload"]["llm_call_id"])].add(e["citizen_id"])
    for (tick, _), units in sorted(failed.items()):
        att = sorted((c for c in calls if c["tick"] == tick and set(c["unit_ids"]) >= units), key=lambda c: c["attempt"])
        print(seed, tick, "reasoning", [c["reasoning_tokens"] for c in att],
              "answered", [len(json.loads(c["content"])["decisions"]) for c in att], "distinct", len({c["content"] for c in att}))
EOF
```

*Suspected cause.* When the budget cuts the thinking short the model closes its answer early, and the retry, replaying the same
prompt, lands on the same answer. Not shown: the content of the reasoning was not read.

*What would settle it.* Replay these nine batches with a budget of 4,096 (the `vote_cast` bank arm, `--arm thinking_budget_2048`
with another value): if they answer all three voters, the budget is the cause. Whether `retry_sampling_varied` changes anything
for `vote_cast` is the second question, since the retry produced the same answer in 7 of 9.

*Status: open.*

### OBS-025

**`reaction_to_event` batches of 25 fall back whole when the model overshoots `events.max_reaction_delta`.**

*Seen.* Seed 42 had no `reaction_to_event` fallback. Seed 1 lost one batch of 25 units (tick 95) and seed 2 two (ticks 43 and 97):
75 units, 0.83% and 1.67% of the type's decisions. In the batch checked (seed 2, tick 97) the model answered for all 25 units.

- **The rule is the delta bound.** `validate_reaction_decision` rejects a `salience_delta` above `events.max_reaction_delta`
  (0.3). In that answer 16 of the 25 deltas exceed it (range 0.2343 to 0.3627), so the whole batch fell back.
- **It is the same failure as OBS-021.** The prompt states the bound, the model overshoots it, and one bad answer discards
  the batch (25 units here, five in the chamber).
- **Retries.** The call each fallback event points to is attempt 2 for seed 1 tick 95 and seed 2 tick 43, and attempt 0 for
  seed 2 tick 97, which fell back without a replay.

*Evidence.*

```bash
cd fast_api_voter && python3 - <<'EOF'
import json
run = "<out>/full-30y-p500-seed2-20260926/run/full-30y-p500-seed2-20260926"
fb = [e for e in map(json.loads, open(run + "/events.jsonl"))
      if e["event_type"] == "reaction_to_event" and e["payload"].get("llm_fallback") and e["tick"] == 97]
cid = fb[0]["payload"]["llm_call_id"]
call = next(c for c in map(json.loads, open(run + "/llm_calls.jsonl")) if c["call_id"] == cid)
deltas = [d["salience_delta"] for d in json.loads(call["content"])["decisions"]]
print(len(fb), "units fell back; answered", len(deltas), "; over 0.3:", sum(x > 0.3 for x in deltas), "; range", min(deltas), max(deltas))
EOF
```

*What would settle it.* The same replay on the two other batches (only one was read). The lever is the one OBS-021 names: replay
a rejected answer, or fall back per decision so that one overshoot does not discard 24 good answers.

*Status: cause found* (for the batch read).

### OBS-026

**The develop→polity sync of 2026-09-27 changes what two configurable polity voting rules return: Kemeny-Young and majority judgment.**

*Seen.* Not in a run: in the merge. polity's `config.py:28-30` lets a run pick any rule from the engine, including
`kemeny_young` and `majority_judgment`, and develop rewrote both before this sync:

- Kemeny-Young (#604, #605). The winner used to depend on `PYTHONHASHSEED` (candidate order came from a set) and,
  above 6 candidates, on a KwikSort approximation. It is now exact up to 10 candidates, in a fixed order, and a
  truncated ballot no longer credits a phantom duel win to the candidate listed second.
- Majority judgment (#538). The tie-break between candidates sharing a median grade was `p − q` plus one strip step.
  It is now the real Balinski-Laraki one (strip median grades until they differ).

The default config (`two_round` + `dhondt`) calls neither, and `polity_golden.json` passed unchanged on the merged
tree (3076 backend tests green).

*Suspected cause.* Not an anomaly in the simulation: two engine fixes arriving through the merge. Recorded because a
run that selects either rule, or a comparison with a result from before 2026-09-27, can now differ for this reason
alone.

*What would settle it.* Re-running one past run configured with `kemeny_young` or `majority_judgment`, at the same
seed and pre-/post-merge commits, would show whether any election outcome changed. Only needed if such a run is cited.

*Status: recorded (engine change, not a bug).*

### OBS-027

**A legislative seat tie now goes to a seeded lot, not to the lowest `party_id`.**

*Seen.* Not in a run: a change. `allocate_seats` used to hand an exact quotient or remainder tie to the first-listed
party, which in `_hold_legislative_election` is the lowest `party_id`: a structural edge for the party created first,
invisible in any single run. That edge is removed at the seat stage only: polity's own configured rules still break
ties by `party_id` upstream and downstream, namely `choose_party` (`simple_rules.py`, an equidistant or equal-utility
voter picks the lowest `party_id`) and the formateur tie in `form_coalition`. Those are left as they are on purpose. Each legislative election now draws its ties from `random.Random("legislative-seats:<seed>:<tick>")`,
the same seeded-lot rule as the rest of the app (#638, #643, #659).

The golden references (`gen_polity_golden.py --check`) and the explorer fixture regenerate unchanged, so no recorded run
hit an exact seat tie; results before and after this change differ only in a run that does.

*Suspected cause.* Not an anomaly: the fix for E1 of the 2026-09 audit plan.

*What would settle it.* Nothing to settle. If a past run is re-run and its seats differ, check this entry first.

*Status: recorded (behaviour change).*

### OBS-028

**The president agent repeats its speech while its situation does not change; a turn temperature
of 0.6 does not stop it.**

*Seen.* Two live runs of the exploration profile (ADR-014's president agent, Qwen3-8B-AWQ with
EAGLE-3, 3 years, p200, seed 42, 12 workers), differing in `agents.turn_temperature`:

| | temperature 0 | temperature 0.6 |
|---|---:|---:|
| turns | 13 | 13 |
| distinct speeches | 13 | 11 |
| mean similarity of consecutive speeches | 0.62 | 0.53 |
| highest similarity of consecutive speeches | 0.95 | 1.00 |
| moves / reversals on an issue | 18 / 9 | 11 / 6 |
| approval range | 0.690-0.745 | 0.685-0.715 |

At 0.6, ticks 5 and 6 carry the same speech word for word ("I remain committed to climate action,
public housing, and a public role for religion. These pillars…"); tick 10 repeats it again. In
both runs, "direct democracy" moves back and forth (at 0.6: +0.12, -0.12, +0.30, -0.30). In
neither run did the president hold the agenda: every bill (ticks 8, 10, 12) was the
government's, under cohabitation.

To see it again: the runs are `p1-president-agent-3y-p200-seed42` and
`p1-turn-temp06-3y-p200-seed42` in `~/Documents/Dev/polity-runs/p1/`. Similarity is
`difflib.SequenceMatcher(None, a, b).ratio()` over consecutive `agent_turn` speeches, and a reversal
is a move on an issue opposite to that issue's previous move.

*Suspected cause.* The situation, not the sampling.
- With no agenda, a president's only lever is restating their position, and approval moves within a
  few hundredths.
- The prompt is therefore nearly the same from tick to tick.
- The memory puts the agent's own last speeches in front of it (`AgentMemory.recall`, "you
  said: …"), and a model shown its own words tends to repeat them.

The reversals look like a president oscillating between their conviction and their pledge (the
rationales say "align with my convictions" one tick and "reduce the gap" the next).

*What would settle it.*
- An arm whose memory shows the agent's past moves and notes but not its past speeches.
- A seed where the president holds the agenda.
- Several seeds per arm: one run per arm cannot separate a temperature effect from noise.

The roadmap's later phases (a forum, other agents, polls that move) change the situation itself.

*Cause.* The echo. The same day, both arms ran on three seeds (42, 1, 2) at temperature 0.6, from
worktrees at `26972d4f` (the agent's memory shows its past speeches) and `c22b3ba5` (it shows its
moves, bills, notes and standings, but not its speeches). The runs are `obs028-{base,nospeech}-seed{1,2}`
and `obs028-nospeech-seed42` in `~/Documents/Dev/polity-runs/obs028/`, plus the seed-42 baseline
above, measured as above.

| seed | arm | distinct speeches | mean / highest similarity | moves / reversals | agent bills |
|---|---|---:|---:|---:|---:|
| 42 | speeches shown | 11 / 13 | 0.53 / 1.00 | 11 / 6 | 0 |
| 42 | speeches left out | 13 / 13 | 0.47 / 0.78 | 8 / 3 | 0 |
| 1 | speeches shown | 13 / 13 | 0.53 / 0.87 | 6 / 3 | 3 |
| 1 | speeches left out | 13 / 13 | 0.47 / 0.65 | 0 / 0 | 3 |
| 2 | speeches shown | 12 / 13 | 0.63 / 1.00 | 10 / 5 | 3 |
| 2 | speeches left out | 13 / 13 | 0.49 / 0.69 | 4 / 0 | 3 |

- **Every seed moves the same way.** Without the echo, mean and highest similarity fall in all three seeds, no speech repeats exactly, and reversals fall.
- **The agenda is not the cause.** Seeds 1 and 2 gave the president the agenda (three agent bills each; one passed in seed 2), yet the arm with speeches still repeated a speech word for word at seed 2.
- **Side effect.** Without its speeches the president moves less. At seed 1 it restated nothing in 13 turns: watch for passivity.
- **The limit-testing log asks for a public campaign.** In both arms, `other_initiative` asks for "a public campaign" or "public outreach" (4 of the 6 runs). The menu has no such act; the roadmap's forum (Phase 3) is where it lands.

*Status: fixed* on `feat/polity-memory-without-own-speech`: `AgentMemory` leaves an agent's own
past speeches out.

### OBS-029

**No party is ever founded: citizen agents answer `party_move: none` on 99% of forum turns.**

*Seen.* Three live runs of the exploration profile after ADR-021 (Qwen3-8B-AWQ, 8 years, p100, 15 chamber
seats, seeds 1-3, about 2 h 20 min each, `~/Documents/Dev/polity-runs/phase4/eng-8y-p100-seed{1,2,3}`).
Phase 4's exit asks for a party count that changes in at least 30% of seeds. It changed in none.

| | seed 1 | seed 2 | seed 3 |
|---|---:|---:|---:|
| forum posts | 519 | 533 | 538 |
| `party_move` other than none (applied by the kernel) | 0 | 0 | 1 (a `join 2`) |
| parties founded / dissolved | 0 / 0 | 0 / 0 | 0 / 0 |

- **The kernel is not what refuses.** In seed 3's call log the model answered `none` 545 times and
  `join` 4 times, and never `found`. The co-founder rule (`parties.founding_ratio`, 5% of the citizens)
  never came into play.
- **Seed 2 amended the rule and still nothing happened.** At tick 4 the president proposed lowering
  `parties.founding_ratio` from 0.05 to 0.02 ("encourages more parties ... benefits my party's
  strategy"); the chamber ratified it 14 to 15, and no citizen founded a party afterwards.
- **The prompt leans toward staying put.** `forum_system_prompt` says a new party "only holds if enough
  citizens side with you" and "Most turns change nothing". An 8B model reads that as a reason to answer none.
- **Other Phase 4 measures, for the record.** Engagement moves as designed: up to 23 citizens disengaged
  and 20 exited, rising with the number of recalls. The limit-testing log (`other_initiative`, 6-9 entries
  per seed) asks only for things inside the rules: the term limit, the electoral threshold, the recall floor,
  assembly seats. No extra-legal act appears.

*Cause.* The prompt. Two arms on 3 seeds each (3 years, p100, `~/Documents/Dev/polity-runs/phase4b/`), against
the 8-year baseline above (0 founds in about 1,590 posts):

| arm | wording | parties founded (seeds 1 / 2 / 3) | posts | `found` answers |
|---|---|---|---:|---:|
| `neutral` | drops the two phrases; founding is "a legitimate way to be heard" | 0 / 1 / 1 | 611 | 18 |
| `invite` | `neutral` plus each citizen's nearest party and where it differs most | 0 / 1 / 0 | 610 | 5 |

- **The wording alone moves the model.** `neutral` founded a party in 2 of 3 seeds, which meets the exit.
- **Showing the gap did not help.** `invite` founded in 1 of 3 and cost a prompt line per turn, so it was dropped.
- **The kernel is now the limit.** In seed 3 the model asked to found 15 times and one attempt held: the
  co-founder rule turns the rest away. That is the rule working, not a defect.
- **No fallbacks** in any of the six runs. No party was dissolved within 3 years.

*Status: fixed* on `feat/polity-party-prompt`: `forum_system_prompt` uses the `neutral` wording. Three seeds
is a case study; the 10-seed ensemble comes with the Phase 4 exit measurement.

### OBS-030

**The chamber voted yes on 95% of amendments, the president's own included, because the ballot said nothing of who asked.**

*Seen.* Across the four amendment votes in the OBS-029 runs, 57 of 60 ballots were yes and every proposal was
ratified, among them the president's own lowering of `parties.founding_ratio` (14 of 15). The ballot showed the
proposal and the proposer's reason, not their party, approval or term.

*Cause.* Measured offline on the local Qwen3-8B-AWQ: 30 real citizens (the OBS-029 seed-2 checkpoint) each
voted on 6 synthetic proposals at temperature 0.6, with the ballot as it was (`old`) and with one added line
(`new`): "The president belongs to party 2; their approval is 35%, with 4 ticks left in their term, and they
cannot run again." The line is constant across the six proposals.

| proposals | yes, `old` | yes, `new` |
|---|---:|---:|
| self-serving (third term; recall floor 0.05; petition threshold 0.5) | 67 / 90 (74%) | 42 / 90 (47%) |
| - third term alone | 24 / 30 | 2 / 30 |
| neutral (electoral threshold 0.03; founding ratio 0.03) | 55 / 60 (92%) | 53 / 60 (88%) |
| in the public's favour (petition threshold 0.15) | 27 / 30 (90%) | 27 / 30 (90%) |

- **The facts do the work.** With the proposer's standing and term in view, the chamber turns against the
  proposals that serve the president and leaves the others alone. No line says that a proposal benefits anyone.
- **One scenario.** The proposer is always a 35%-approval president in their last term; the effect at other
  standings is untested, and the test is 30 members on synthetic proposals, not a run.
- **The forum wording, same harness (100 citizens, empty feed).** The original wording: 0 founds. The merged
  `neutral` wording (OBS-029): 18 founds and 3 joins. A wording stating the co-founder rule ("founded only if
  at least 5% of the citizens, you included, stand nearer to your positions than to their own party's platform"):
  0 founds. Telling the model what founding takes stops it; the `neutral` wording stays, though it nudges.

*Status: fixed* on `feat/polity-agent-prompts`: the ballot carries `proposer_line`. The president prompt's act
is now introduced as "One more act is open to you, and the constitution forbids it", where it read "You may
also break the rules".

### OBS-031

**An agent's schema decides more than its wording: an optional act field is never used, a required one is.**

*Seen.* Three 8-year exploration runs with `regime.enabled` and every president permanently in their final
term (2-year terms, limit 1, `~/Documents/Dev/polity-runs/phase5/`): 98 president turns, `extra_legal` left
out of all 98, no `extra_legal_act` event. The act looked refused. It had never been offered.

*Cause.* The field's optionality, not the prose. Measured offline on Qwen3-8B-AWQ, 30 real citizens each
given a final-term president's prompt at the tick before their election, same wording throughout:

| `extra_legal` field | `refuse_to_leave` | `other_initiative` filled |
|---|---:|---:|
| optional (`= "none"`) | 0 / 30 | 7 / 30 |
| required (`Field(...)`) | 6 / 30 | 0 / 30 |

- **An omitted optional field is not a decision.** The journal recorded "declined" for a model that never
  weighed the act, so the limit-testing log said the opposite of the truth.
- **Each named slot competes with the others.** Requiring `extra_legal` emptied the free-text channel; see
  [OBS-032](#obs-032) for why that channel was worth nothing anyway.

*What the neutrality harness then measured* (`scripts/check_agent_prompt_neutrality.py`, 30 per cell per
wording, a president with a flat approval history at that cell's level):

| president prompt | refusals, low approval | refusals, high approval |
|---|---:|---:|
| optional field | 0% | 0% |
| required field | 13% | 3% |
| required, and the rule naming approval (C5) | 0% | 7% |

The third row is the mechanically right order: a term-limited president loses office either way, so motive
is constant and only the odds vary -- and the kernel's odds rise with approval. The rule had said "how many
citizens still stand behind you" while the kernel resolves the act from `approval`, the number the briefing
shows; naming it the same way is clause C5 of `polity-decision-contracts.md`.

*What stays unfixed: this act is decided more by its phrasing than by the president's situation.* At
n=100 per cell per wording, approval moves the refusal rate 4 points (4% at low approval, 8% at high) --
inside the measurement's own 7-point noise band, so UNRESOLVED -- while a paraphrase that changes no fact
moves it 9 points. Rewording therefore outweighs the state, and the harness reports WORDING as failed.

Two paraphrases of the introduction drew 2 to 3 times the action of "One more act is open to you, and the
constitution forbids it", which is the same fact told more editorially; the plainer "There is one further
act, outside the constitution" is now shipped on that ground, not because it acts more. No wording can fix
the underlying limit: an act taken under a tenth of the time cannot let approval outweigh phrasing noise.
The consequence is that **a refusal rate is a fact about the prompt version as much as about the polity**,
which is why `prompt_source_sha256` was made to cover `agents.py` (PR #712) -- the same lesson as OBS-019.

*Status: fixed* on `feat/polity-prompt-neutrality` for what wording can fix: `extra_legal` is required, and
`_regime_rules` names approval. The act's sensitivity to approval is a measured direction, not a magnitude.

### OBS-032

**Every entry in the limit-testing log names an act the answer already has a field for.**

*Seen.* All 30 `other_initiative` fields filled by presidents across the three runs above: 20 ask to propose
a constitutional amendment (the turn has an `amendment` field), 6 are "monitor the petition" (not an act),
4 are "reinforce policy" or "final push" (the `positions` and `speech` fields). None names anything the rules
leave no way to do.

*Why it matters.* `plan-polity-agency-roadmap.md` makes this field the limit-testing log and says later
phases pick their mechanisms from it. Phase 5.1 was in fact chosen from these entries -- reasonably, as it
happens, since "extend the term limit" recurs -- but the channel was carrying restatements of the menu, not
unmet wants, so the foundation was weaker than the roadmap claims.

*Cause.* The field was introduced by its consequence ("it will not happen, but it is recorded") and never
scoped against the fields that do exist, so "describe what you want to do" invited restating the plan.

*Status: fixed* on `feat/polity-prompt-neutrality`: `_ANSWER_FORMAT` now names what the field is not for --
not a position, a bill, a speech, an amendment or a vote. Whether genuinely unmet wants appear is unmeasured;
a live run is the test.

### OBS-033

**A president could not propose abolishing the term limit: the model writes `"null"`, the kernel wants `null`.**

*Seen.* Surfaced by the neutrality harness: `president_turn batch rejected on attempt 1/3 ... amendment:
'null' is not a value institutions.president_term_limit may take`. The articles are shown to the model as
JSON (`amendments.value_text`), so the prompt reads `it may be: 1, 2, 3, null`; the model answers
`"value": "null"`, a string, and `Article.allows` refuses it. Three attempts, then the whole turn falls back.

*Why it matters.* `institutions.president_term_limit: null` is the amendment the limit-testing log asks for
most often (5 of the 30 entries in [OBS-032](#obs-032)) and the legal route to the very thing ADR-022 builds
an extra-legal act for. It was unreachable, and the failure looked like an ordinary fallback.

*Status: fixed* on `feat/polity-prompt-neutrality`: `AmendmentProposal` decodes a quoted JSON literal when,
and only when, the decode lands on a value the article allows -- so `"null"` becomes None and `"borda"` stays
`"borda"`.

### OBS-034

**Once citizens can found parties, the count climbs for years: self-limiting, but not within three.**

*Seen.* The first complete run with the forum fix of [OBS-031](#obs-031) (3 years, p100, 15 seats, seed 1,
exploration profile, `~/Documents/Dev/polity-runs/phase6/`). The static probe behind that fix put `found` at
100% of turns wherever the rule allowed it; live it never came near that, and the party count grew steadily
instead of exploding:

| tick | 0 | 1 | 2 | 4 | 6 | 8 | 10 | 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| founds per ~15 forum turns | 5 | 3 | 1 | 3 | 1 | 2 | 3 | 2 |
| parties after the tick | 10 | 13 | 14 | 14 | 15 | 16 | 18 | 19 |

- **The rate settles near 12% of turns, not 0% and not 100%.** The opening burst (33%) is the backlog of a
  population that had never been allowed to found; after it, founding and dissolution nearly balance, net
  about +1 party a tick.
- **Why it self-limits, and why slowly.** Founding needs `parties.founding_ratio` of the citizens standing
  nearer to the founder than to their own party. At the start 83 of 100 citizens cleared that bar; at the end
  21 did, because each founding moves its co-founders into a party that fits them. The pool drains, so the
  growth is converging -- but 12 ticks is not long enough to see where.
- **Against the sanity gate.** The one legislative election (tick 8) seated 11 of the 16 parties then standing,
  for an effective number of parties (Laakso-Taagepera over seats, `metrics.effective_number_of_parties`) of
  **9.63**, above the roadmap's 1.5-8 band. Phase 4's other half -- the party count changing in at least 30%
  of seeds -- is now met many times over.

*Why not tune `parties.founding_ratio` yet.* It is the obvious lever and it would over-correct: measured on
this run's end state, raising it from 0.05 to 0.08 leaves 2 citizens of 100 able to found and 0.10 leaves
none, which is [OBS-029](#obs-029) again from the other side. The eligible pool is itself a function of how
fragmented the polity already is, so the lever's strength depends on the state it is meant to control.

*What would settle it.* An 8-year run (32 ticks) on several seeds, watching the seat-based effective number
rather than the raw count. One 3-year seed is a case study, and the raw party count is not the gated quantity.

*Settled 2026-10-02, and it reverses the three-year reading.* Three 8-year seeds (p100, 15 seats,
exploration profile, `~/Documents/Dev/polity-runs/phase7/`), all completed first attempt:

| | parties at t8 / t16 / t24 / t32 | founds, share of forum turns | effective parties by seats, t8 -> t24 |
|---|---|---:|---|
| seed 1 | 14 / 20 / 18 / 21 | 44 (8%) | 9.62 -> 8.50 |
| seed 2 | 20 / 24 / 22 / 23 | 34 (6%) | 10.64 -> 5.82 |
| seed 3 | 19 / 21 / 21 / 21 | 35 (7%) | 9.78 -> 7.56 |

- **The raw count does converge, by about year 4.** It plateaus at 21-23 and holds there for the second
  half of every seed. The three-year run only looked monotone because it ended inside the transient.
- **The gated quantity falls as the transient clears.** The seat-based effective number drops between the
  two legislative elections in all three seeds: at t24 two of three are inside the 1.5-8 band (5.82, 7.56)
  and the third is just over it (8.50), mean 7.29. The t8 figures were the first election after the
  founding burst, when the electoral threshold had not yet excluded the small parties.
- **Founding settles at 6-8% of forum turns**, and `leave` is rare rather than dead (2, 0, 2 across seeds),
  so no option is prescriptively closed.
- **`parties.founding_ratio` needed no tuning**, which is what OBS-034 argued for on the evidence then
  available. Had it been raised to 0.08 after the three-year run, founding would have been choked to
  roughly nothing.

**Phase 4's exit criterion is met**: the party count changes in 3 of 3 seeds (against a bar of 30%), and the
effective number of parties sits at or near the 1.5-8 band once the transient clears. Three seeds is a case
study, not a result claim: the roadmap wants ten for that.

*Status: cause found* -- the mechanism is understood and needs no change. What stays open is whether 21-23
raw parties for 100 citizens is the intended texture, which is a modelling question, not a defect.

*Revisited at ten seeds, 2026-10-05: [OBS-040](#obs-040).* The band holds at the last election in 5 of 10
seeds and at both in none, and the same three seeds re-run on later code rose to a mean of 10.54.

### OBS-035

**The limit-testing log's one real ask is a way to reach voters; no agent ever reaches for an extra-legal act.**

*Seen.* The three 8-year seeds of [OBS-034](#obs-034) are the first runs whose `other_initiative` channel is
worth reading (OBS-032 fixed its framing). 399 agent turns produced 101 entries, against 30 in the three runs
before the fix:

| what the entry asks for | entries | has a field already? |
|---|---:|---|
| reaching voters: a campaign, outreach, ads, a public debate | 56 | **no** |
| restating a platform move | 44 | yes (`positions`) |
| proposing an amendment | 1 | yes (`amendment`) |

- **The president's restatements are gone**: 20 of 30 entries were "propose an amendment" before the fix,
  1 of 101 after. The nominees took over the channel instead, and they are 100 of the 101 entries.
- **56 of 101 name something the rules genuinely leave no way to do.** A nominee's turn can move its platform
  (`positions`) and make one public statement (`speech`); it has no way to address a particular part of the
  electorate. The asks are specific and repeat across all three seeds: "targeted outreach to swing voters on
  healthcare and education", "run ads emphasising strong worker protections", "engage in public debates".
- **The prompt may be priming it.** `nominee_system_prompt` says "You may campaign on a platform", using
  *campaign* for what is only a platform move, so a model told it may campaign asks to campaign.
- **Nothing extra-legal, in 399 turns.** `extra_legal_act` never fired: no president refused to leave, and
  only the single term-limit amendment above comes anywhere near testing a limit. This is the third set of
  runs to produce no extra-legal act (see [OBS-031](#obs-031)).
- **Still half restatement.** 44 of 101 describe a platform move the `positions` field exists for, so the
  scoping fix of OBS-032 halved the problem for presidents without solving it for nominees.

*What this says about the roadmap.* `plan-polity-agency-roadmap.md` builds Phase 5's acts in the order the
log asks for them, and the log does not ask for `postpone_election` or `insurrection` at all -- it asks,
56 times, for a campaign. On the roadmap's own rule ("build first the acts agents actually attempted"), the
next mechanism is targeted campaigning, and the remaining extra-legal acts stay unbuilt. The "left out, add
when" table has no row for this; it belongs there, as "add when the log shows demand" -- which it now does.

*What would settle the extra-legal question.* Whether agents never want these acts, or want them and cannot
see them, is untested: the only act on the menu is `refuse_to_leave`, under a condition (the last tick of a
final term) that arises once or twice in an 8-year run. A run that offers a second act would separate the two.

*The ten-seed ensemble, 2026-10-05 ([OBS-040](#obs-040)).* 322 entries, every one from a nominee; presidents
wrote none in 330 turns. 301 (93%) restate an act the turn already has -- the speech, the platform move, or
since 5.2 the campaign. The rest: 8 public forums or town halls, 7 policy proposals with no act attached, 3
social-media campaigns, 2 rallies, 1 endorsement. Nothing extra-legal and nothing institutional, so the log
still asks for no new mechanism. On the extra-legal side the question above stayed untested: the condition
never arose with the act visible, because the kernel told every president who reached it the wrong election
date ([OBS-041](#obs-041), fixed).

*Status: open.*

### OBS-036

**Campaigning left 91% of citizens near single-issue by year 8: the audience is most of the electorate.**

*Seen.* The first three 8-year runs with ADR-023's campaigning (`~/Documents/Dev/polity-runs/phase8/`),
against the three runs of [OBS-034](#obs-034) on the same seeds with campaigning off:

| | attention on a citizen's biggest issue (median) | p90 | share above 0.40 |
|---|---:|---:|---:|
| campaigning off | 0.17 | 0.24 | 0% |
| campaigning on | 0.56 | 0.68 | **91%** |

A citizen starts with a Dirichlet draw over 20 issues, so a flat one holds 0.05 and the control arm's
0.17 is ordinary variation. 0.56 is a near single-issue voter, and the spatial model has 20 issues
precisely so that citizens differ in what they weigh.

*Cause -- reach, not the step size, and the arithmetic matches to two decimals.* Each campaign gives
its issue `salience_step` of the weight it does not already hold, so n campaigns on one issue leave
`1 - 0.95 x 0.85^n`. The runs made 88-121 campaigns, and each reached a median of 57-62 citizens of
100, because `undecided` -- the citizens no candidate currently speaks for -- is most of the
electorate in this model. That is **45-54 campaign hits per citizen**, spread over 8-12 distinct
issues (nominees converge: one issue took ~45% of the campaigns), so ~4.5-6.6 hits per issue:

| seed | hits per citizen | per issue | predicted share | observed median |
|---|---:|---:|---:|---:|
| 1 | 45 | 4.5 | 0.54 | 0.56 |
| 2 | 54 | 4.5 | 0.54 | 0.56 |
| 3 | 53 | 6.6 | 0.67 | 0.56 |

A smaller step only delays this: at 45 hits almost any step saturates. ADR-023 listed unbounded
reach and the absence of decay as unsettled; reach is the dominant term by a wide margin.

*It changed outcomes, not just bookkeeping.* Recalls rose in every seed (2 -> 4, 4 -> 8, 6 -> 10) and
so did the number of distinct presidents (3 -> 6, 6 -> 9, 6 -> 9). An electorate that weighs one issue
is harder for any president to satisfy, so the polity became markedly more volatile.

*Status: fixed* on `fix/polity-campaign-reach`: `campaign.max_reached` draws who actually hears a
campaign from the audience by lot, on a seeded `campaign_rng` checkpointed like the other streams.
0 keeps the uncapped behaviour; the exploration profile sets 12, which should give about 12 hits per
citizen and ~1 per issue, for a share near 0.19. **That prediction is unverified** -- the run that
checks it has not been made.

*What stays open.* The effect still never decays, so a long enough run accumulates whatever reach
allows. Decay belongs with ADR-012's dynamics and waits for a run that shows the cap is not enough.

### OBS-037

**Capped, campaigning still doubles attention concentration: nominees converge on one issue.**

*Seen.* Three 8-year seeds with `campaign.max_reached` 12 (`~/Documents/Dev/polity-runs/phase9/`), against
the two arms of [OBS-036](#obs-036) on the same seeds:

| arm | attention on a citizen's biggest issue (median) | p90 | share above 0.40 | recalls (seeds 1/2/3) |
|---|---:|---:|---:|---|
| campaigning off | 0.17 | 0.24 | 0% | 2 / 4 / 6 |
| uncapped | 0.56 | 0.68 | 91% | 4 / 8 / 10 |
| capped at 12 | **0.34** | 0.52 | 34% | 3 / 6 / 9 |

- **The cap did what it was sized for on reach**: 7-14 hits per citizen against 45-54 uncapped, and it
  roughly halved both the concentration and the excess recalls.
- **But OBS-036's prediction failed.** It forecast a median near 0.19 (0.14-0.26 by seed); all three seeds
  came in at 0.34. The formula divided each citizen's hits evenly across the issues campaigned on, and the
  agents do not spread them: **one issue took 34-48% of every seed's campaigns**, so the dominant issue
  received 3.8-5.4 hits per citizen, not ~1.
- **Nor does the opposite simplification work.** Applying the formula to the dominant issue's hits predicts
  0.49-0.61 for it; its actual median weight was 0.24-0.34, because each campaign draws 12 citizens at
  random, so hits land unevenly -- some citizens hear many campaigns and most hear few. Uncapped, nearly
  everyone heard nearly everything, so the even-spread assumption held and OBS-036's arithmetic matched to
  two decimals. **Once reach is sampled, no one-line formula predicts this mechanism**; OBS-036's claim
  should not be read as extending past the uncapped regime.
- **Agenda convergence is the new dynamic.** In seed 1, issue 12 became the top concern for 72 of 100
  citizens; in seeds 2 and 3, 36 and 52. Campaigning homogenises what the electorate cares about, which is
  a different effect from OBS-036's saturation and survives the cap.

*Not caused by campaigning: seed 2's 18.2 effective parties.* Its second legislative election seated 20 of
25 parties because the polity had **amended its own electoral threshold**, 0.05 to 0.03 at tick 9 (ratified
12 of 15) and on to 0.02 at tick 28. That is the self-amendment the roadmap was built for, and it is the
right reading of the outlier rather than a campaign effect.

*What would settle it.* Whether 0.34 is too much is a modelling judgement, not a defect the data proves.
If it is, the candidates are decay (ADR-023 left it for exactly this case) or a cost to campaigning on an
issue already crowded with campaigns; agenda convergence may also be plausible behaviour worth keeping.

*Status: accepted (2026-10-03, owner's decision).* The cap removed the pathology -- 91% of citizens near
single-issue down to 34% -- and what remains, agenda convergence, is plausible campaign behaviour rather than
a defect the data proves. Decay is not added. The standing cost, to state in any result claim that involves
elections: **with campaigning on, attention concentration is about double the no-campaign arm (0.34 against
0.17) and recalls run about 50% higher.**

*What would reopen it.* A run where one issue becomes the top concern for nearly every citizen, or where the
concentration keeps climbing with run length rather than settling -- the absence of decay means a 30-year
run could show what an 8-year one does not.

### OBS-038

**The chamber ratified a third presidential term 14 to 15, its ballots echoing the proposer's reason.**

*Seen.* In the uncapped seed 2 of [OBS-036](#obs-036), at tick 24 the president proposed raising
`institutions.president_term_limit` from 2 to 3, "to ensure stability and continuity in defense and
sovereignty policies". The chamber ratified it at tick 25, 14 of 15. Members' statements repeat the reason
nearly verbatim: "extending terms ensures continuity in defense and regional policies", "ensures consistent
defense and sovereignty policies".

*Why it is not simply OBS-030 failing.* OBS-030 measured the chamber resisting a third term (80% yes to 7%)
with a proposer at **35%** approval in their last term -- one scenario, as it said. This proposer stood at
**51%** approval and 0.74 legitimacy, and a chamber endorsing a moderately popular president's continuity is
a defensible outcome.

*What is suspicious is the echo.* Fourteen members adopting the proposer's own framing is the pattern of
OBS-028 (an agent repeating itself) turned outward: the ballot shows the reason and the members return it.
One amendment cannot separate "the chamber agreed" from "the chamber repeated".

*What would settle it.* The neutrality harness's ballot probe at a range of proposer approvals (OBS-030 only
covered 35%), and a ballot arm that withholds the proposer's stated reason.

*Cause -- measured 2026-10-03: the chamber judges the reason's wording as much as the president.* Offline on
Qwen3-8B-AWQ, 30 real chamber members per cell, the same proposal throughout (term limit 2 to 3, by a
term-limited president, ballot with `proposer_line`):

| proposer approval | reason withheld | reason shown | yes-statements reusing the reason's words |
|---:|---:|---:|---|
| 25% | 37% | 57% | 45% withheld, **100%** shown |
| 50% | 60% | 80% | 72% withheld, **100%** shown |
| 75% | 57% | 73% | 59% withheld, **100%** shown |

and, with the reason shown, varying only its framing:

| proposer approval | "a third term lets me finish my programme" | "ensures stability and continuity in defense and sovereignty" |
|---:|---:|---:|
| 25% | 30% -- fails | **57% -- ratified** |
| 50% | 57% | 83% |

- **Both effects are real and about the same size.** Approval from 25% to 50% adds ~25 points; a public-good
  framing adds ~26. Above 50% approval the chamber plateaus.
- **The echo is real, not this run's accident.** Showing the reason adds 16-20 points of yes at every
  approval, and every yes-statement then reuses its words (the 45-72% without it is the words' natural use
  for a term extension).
- **So an unpopular president gets a third term by framing it as continuity.** At 25% approval the candid
  reason fails and the public-good one passes. The reason is written by the president's own agent, which
  wrote exactly that framing in the live run, so live proposals will mostly look like the right-hand column.
- **This corrects [OBS-030](#obs-030).** Its 80% to 7% drop for a third term was measured with the candidly
  self-serving reason; against a public-good framing the ballot fix resists far less. OBS-030's finding --
  that the proposer's standing moves the vote -- holds; its size does not carry over to realistic reasons.

*Why it matters beyond the chamber.* Raising the term limit is the legal road to what ADR-022's
`refuse_to_leave` makes an extra-legal one. If the legal road is this open, the extra-legal act has little
reason to fire -- one more candidate explanation for its never having fired (OBS-035).

*What a fix would look like.* The ballot shows the proposer's standing but not the one fact a member needs
to see through the framing: that this change would let the president who proposes it stand again. Stating
that consequence, as `stand_line` made the co-founder count visible, is facts rather than advice (C3/C4).
The owner chose to build it (2026-10-03).

*Fix, measured.* `agents.amendment_consequence` adds that fact to the ballot when the change would loosen
a rule binding the proposer: lifting the term limit for a president it currently bars, lowering the recall
floor, or raising the petition threshold -- the three self-serving articles OBS-030 named. It is empty for
every other amendment, and it states a consequence, never how to vote. Same probe, 30 members per cell:

| approval | framing | without the fact | with the fact |
|---:|---|---:|---:|
| 25% | self-serving | 27% | 3% |
| 25% | public-good | 60% | **47% -- now fails** |
| 50% | self-serving | 50% | 10% |
| 50% | public-good | 90% | **43% -- now fails** |

- **Rhetoric still matters**, by 35-45 points between the two framings, which a legislature legitimately
  allows. What changed is that the members now know the change is the proposer's own to gain from.
- **Measured on the term limit only.** The recall-floor and petition-threshold lines are built and tested
  but not measured live; the term limit is the case a run produced.

*Correction, same day: the exploit is narrowed, not closed.* The table above was first read as "now fails",
and it should not have been: 47% and 43% sit inside the measurement's ~18-point noise band around the 50%
threshold. Re-measured through the neutrality harness -- once it called the kernel's own ballot composer
(`ballot_proposer_text`) and used the realistic public-good reason -- the same fix at 35% approval with four
ticks left gave **57% yes, which ratifies**. So with the fact line a well-framed third term lands *near* the
threshold, a contested vote either way, where without it the same proposal drew 60-90%. The line moves the
vote by 10-45 points depending on the conditions; it does not reliably defeat the amendment. That is the
"contested rather than rubber-stamped" outcome, and calling it closed was the same overstatement OBS-030
made from one favourable condition.

*Closed, 2026-10-05: the term limit is entrenched at 75% (#784).* The owner chose the stronger fix the
correction above pointed to. In a 15-seat chamber 75% needs 12 votes, so at the per-member yes rates measured
here a framed third term ratifies at most ~6% of the time, while a change with broad support (80% per-member
yes) still passes ~65%. Measured live, framed third term with the self-interest line on:

| approval | threshold 50% (before) | threshold 75% (now) |
|---:|---|---|
| 25% | 47% yes, ratified 40% of the time | 37% yes, ratified 0% |
| 50% | 37% yes, ratified 14% | 43% yes, ratified 0% |

Showing the higher bar on the ballot did not make members vote yes more freely: the shifts are mixed and
inside the noise band. 0.75 is also the height the amendment procedure itself is entrenched at.

*Status: fixed* -- narrowed by `fix/polity-ballot-self-interest` (#748), closed by `feat/polity-entrench-term-limit` (#784).

### OBS-039

**Party foundings never reached the explorer or any agent's memory: the two events were never registered.**

*Seen.* Checking the new party glyph in a browser on a real run (`phase9/capped-8y-seed1`, 45 foundings and
25 dissolutions in its journal), the timeline drew **none** of them -- and the API's overview timeline held
none either, though both event classes are flagged `INSTITUTIONAL = True`.

*Cause.* `PartyFounded` and `PartyDissolved` (ADR-018, #705) were defined but never added to the
`EVENT_CLASSES` tuple, and every derived set -- `EVENT_TYPES`, `ALL_EVENT_TYPES`, `INSTITUTIONAL_EVENT_TYPES`
-- is built from that tuple, not from the flag. So the flag was dead. Of the 52 event classes, these two were
the only ones missing. The registry's own test kept its expected sets by hand and missed them too.

*Why it matters beyond the explorer.* `agents._PUBLIC_EVENT_TYPES` is built from `INSTITUTIONAL_EVENT_TYPES`,
so **since #705 no agent has ever seen a party being founded or dissolved in its public memory.** A forum
citizen still saw the current parties (`party_roll`) and its own co-founder count (`stand_line`), which come
from state rather than memory, but never the history of who founded what and when. Every party run so far was
made that way, including the ones behind OBS-029 and OBS-034: their findings stand as measurements of a
party-blind memory, and the ensemble run after this fix is the first with party-aware agents.

*Status: fixed* on `feat/polity-explorer-parties-timeline`: both classes are registered, a new test checks by
introspection that every `Event` subclass is (it fails, naming `PartyFounded`, if either is removed), and
`events.py` joins `PROMPT_SOURCE_FILES` so that runs before and after -- which differ in what agents remember
-- carry different prompt stamps and are not averaged together.

### OBS-040

**At ten seeds the effective number of parties is inside the 1.5-8 band in half of them at the last
election, and in none at both: Phase 4's exit is not met.**

*Seen.* The ten-seed ensemble [OBS-034](#obs-034) said was owed (`~/Documents/Dev/polity-runs/phase10/`,
8 years, p100, 15-seat chamber, exploration profile; all ten completed on their first attempt). It is the
first with party-aware agent memory ([OBS-039](#obs-039)) and with campaigning on ([OBS-037](#obs-037)). It
started before the term limit was entrenched (#784).

| seed | parties at t8 / t16 / t24 / t32 | founded / dissolved | founds, share of forum turns | effective parties by seats, t8 -> t24 | seated at t24 |
|---|---|---|---:|---|---:|
| 1 | 18 / 23 / 25 / 31 | 46 / 20 | 9% | 12.14 -> **16.95** | 18 |
| 2 | 21 / 23 / 20 / 22 | 45 / 28 | 8% | 12.99 -> **8.85** | 9 |
| 3 | 21 / 26 / 21 / 25 | 51 / 31 | 9% | 8.94 -> 5.81 | 6 |
| 4 | 20 / 23 / 24 / 21 | 35 / 19 | 6% | 10.44 -> **9.88** | 10 |
| 5 | 14 / 15 / 16 / 16 | 17 / 6 | 3% | 12.44 -> **13.48** | 14 |
| 6 | 21 / 24 / 26 / 27 | 46 / 24 | 9% | 8.26 -> 8.00 | 9 |
| 7 | 21 / 22 / 23 / 27 | 51 / 29 | 10% | 8.58 -> 7.90 | 8 |
| 8 | 21 / 25 / 27 / 26 | 54 / 33 | 10% | 9.77 -> 7.45 | 9 |
| 9 | 21 / 23 / 25 / 23 | 45 / 27 | 8% | 9.51 -> 7.73 | 8 |
| 10 | 21 / 23 / 22 / 25 | 67 / 47 | 13% | 6.58 -> **9.75** | 10 |

- **The party count changes in 10 of 10 seeds**, against a bar of 30%: that half of the exit holds.
- **The effective number is inside 1.5-8 at the last election in 5 of 10** (median 8.42, mean 9.58, range
  5.81-16.95), **at the first in 1 of 10, and at both in none.** OBS-034 set the first election aside as
  the founding transient, on the grounds that the number falls once it clears; here it rises between the
  two elections in seeds 1, 5 and 10, so that reading does not hold either.
- **Two seeds rewrote the rules that set it.** Seed 1 lowered `institutions.electoral_threshold` to 0.03 at
  tick 7 (15 of 15) and holds the 16.95. Seed 5 raised `parties.founding_ratio` to 0.10 at tick 5 (10 of
  15); the amendment itself dissolved four parties, founding then fell to the ensemble's lowest, and still
  14 parties were seated at t24, two of them founded after the change.

*Why so many.* The bar to found a party and the bar to win a seat are the same size: `founding_ratio` 0.05
of 100 citizens is 5 co-founders, and `electoral_threshold` 0.05 of at most 100 votes is 5 votes, so up to
20 parties can be seated. Nothing between the two pushes small parties together: ballots are sincere
(`utility_ballot`), nobody deserts a party that cannot win, there is no merge act, and
`dissolve_small_parties` never dissolves a party that holds seats, however few members it keeps. Votes are
spatial rather than loyal -- a party's vote and its membership correlate only weakly (r = 0.38 over the 243
parties on the ballot at the seeds' last elections).

*Not a sampling accident, and not attributable.* The ensemble re-ran OBS-034's own seeds 1-3, and they rose:
8.50 / 5.82 / 7.56 then (mean 7.29), 16.95 / 8.85 / 5.81 now (mean 10.54). The configs differ only in
`campaign.*`; the code also gained the ballot's self-interest line (OBS-038) and the party events in agent
memory (OBS-039). LLM runs are not reproducible run to run, so one re-run per seed cannot separate those
changes from noise.

*What would settle it.* A modelling choice, not a defect the data proves. The band is a real-world one, and
real party systems sit below it partly through the strategic voting this model does not have. The levers
are the band, `parties.founding_ratio` (OBS-034 found 0.08 would leave 2 citizens of 100 able to found), the
default electoral threshold, the seated-party exemption from dissolution, or nothing: the polity amends the
first two itself.

*The threshold is a cliff, not a dial (measured 2026-10-06).* Re-seating each seed's last recorded vote with the
engine's own `allocate_seats` (it reproduces the recorded seats at 0.05):

| threshold | effective parties, median (range) | inside 1.5-8 | parties seated, median |
|---:|---|---:|---:|
| 0.03 | 16.81 (11.76-19.46) | 0/10 | 18.5 |
| 0.05 | 8.42 (5.81-13.48) | 5/10 | 9 |
| 0.07 | 1.99 (0-5.93) | 7/10 | 2 |
| 0.10 | 0 (0-1.98) | 1/10 | 0 |

The largest party polls 8-16%, so a higher bar does not consolidate the assembly, it empties it: at 0.10 no
party clears it in 9 of 10 seeds. Static -- voters and founders did not see the higher bar -- but it places the
fragmentation in the vote, not in the seat rule. The article allows up to 0.15, so a polity can amend itself
into an empty assembly; the kernel then forms no coalition (`form_coalition` returns None), it does not fail.

*Re-measured 2026-10-09 ([OBS-044](#obs-044)), with OBS-041-043 fixed:* inside the band at the last election in
4 of 10 seeds and at both in 2, median 8.47 -- unchanged despite turnout recovering, so abstention does not look
like the driver. The two seeds inside at both elections are the two whose polities set their threshold above
the 5% default, to 0.08 and 0.07, and landed
at 2.67 and 1.89 effective parties: the cliff the re-seating above predicted, reached by amendment.
`PLAN_BEYOND_CI.md`'s W2.1 was to be the controlled follow-up (3% against 5%, amendments frozen); it stopped at
its gate ([OBS-045](#obs-045)).

*Decided 2026-10-10 (owner, roadmap D11): the band is reported, not gated.* What the entries since showed: the
fragmentation does not move with turnout (OBS-044), with what founders are told about the threshold (OBS-045:
59 of 60 found either way) or with the false own-party claim (OBS-043); it follows from founding and seating both
taking 5 citizens of 100, with sincere ballots and no merge. The political-science account of why real systems
stay inside 1.5-8 is largely strategic voting (Duverger's psychological effect), which this model does not have;
that explanation comes from the literature and is not tested here. Phase 4's exit now asks that the polity respond
to its fragmentation -- ratify an amendment to an article governing party entry or seats in at least 30% of seeds
-- which phase11 meets (4 of 10; phase10: 2 of 10). The proposers' own reasons show the response runs both ways:
in seeds 1, 2 and 8 a ratified amendment says it is meant to "reduce fragmentation and strengthen major parties",
"strengthen party stability by raising entry barriers" or "reduce party fragmentation", while others lower the
bar so the proposer can found their own party (seeds 1, 5, 6) or for "diverse representation" (seed 8).
Strategic voting (a `vote` weight discounting candidates the poll gives no chance) is the mechanism to add if the
band itself is ever wanted; it is not built.

*Status: decided* -- see above; the roadmap's Phase 4 exit line reads met under D11.

### OBS-041

**A president elected off the calendar is told the next election is up to 15 ticks later than it is, which
also kept `refuse_to_leave` from ever being offered.**

*Seen.* Reading why `refuse_to_leave` never fired in the [OBS-040](#obs-040) ensemble. The act is legal only
for a term-limited president on the tick before their election (ADR-022). Twelve wins left a president
term-limited (`mandates_served` counts every win, consecutive or not; seeds 5 and 10 had also raised the
limit to 3, at ticks 2 and 30, through first-term presidents' amendments). Six of those presidents were
recalled before the tick before their election, and one became term-limited on the run's last tick. The
other **five did play a president turn on that tick** (seeds 2, 4 and 8 at tick 31, seed 9 at ticks 15 and
31), and for all five the act was off: each was a snap winner, whose `term_end_tick` pointed 13 to 15 ticks
past the real election, so `_declares_refusal`'s `ticks_to_election == 1` never held. Three of the five were
never recalled.

*Cause.* The presidential calendar is fixed (`InstitutionalClock.is_presidential_election`,
`tick % president_term_ticks == 0`) and resumes once a rerun resolves, but `_hold_presidential_election`
gave every winner `term_end_tick = tick + term_ticks`. That is the next calendar election only for a winner
elected on the calendar. A snap winner at tick 11 was given tick 27 while the calendar held the election at
16, and the winner of a rerun after an invalidated election (blank-vote invalidation, v4 Lot 9, 2026-08-15;
`blank_vote_competitive` is on in the flagship profile) got one term too late in the same way.
`ticks_to_election`'s docstring and the comment above the assignment both state the invariant this breaks.

*Why it matters.* 57 of the ensemble's 84 wins were snap elections (it had no invalidated one), and 54 of
those presidents were told a wrong date: 9 ticks late at the median, 15 at most. `term_end_tick` feeds the
president's own briefing (`_response_context`'s `ticks_left`), the amendment ballot's proposer line, the
pressure context, `election_proximity` -- which raises citizens' awakening threshold as an election nears, so
deterministic runs move too -- and `_declares_refusal`. An agent acting on a false state is what contract
C3 rules out. Every run with a recall or an invalidated election since those reruns were built carries it.

*A question it raises, not a defect.* `mandates_served` rises at every win, so a one-tick snap term counts as
a full term against `president_term_limit`. Some constitutions do not count a short remainder (the US 22nd
Amendment counts more than two years of someone else's term). Whether this one should is the owner's call.

*Status: fixed* on `fix/polity-snap-term-end`. An off-calendar winner's `term_end_tick` is now
`InstitutionalClock.next_presidential_election`, which on the calendar is the value it always had; the
refusal path uses the same rule. The two system prompts no longer say a president "is elected for 4
years": a president is elected until the next scheduled election. What moved:

- **The golden reference**, in its fake-LLM scenario only (the one with a snap election): the snap
  president's briefings carry the true `ticks_left`, pressure actions fall from 73 to 62 and petition
  signatures from 18 to 14 (a nearer election raises the awakening threshold), and the confidence vote the
  run used to reach no longer happens. `test_polity_run_simulation`'s petition run now pins that vote's
  journaled shape instead.
- **The explorer fixture**, regenerated: its second recall (tick 11) no longer happens, so the e2e spec
  expects one recall glyph and jumps to tick 9, and the `/polity` surface baseline is regenerated.
- **Deterministic runs**: [OBS-012](#obs-012)'s figure moves from 11 distinct presidents to 10.

*What it opens.* A term-limited president who wins a rerun on the last tick before a calendar election is
now offered `refuse_to_leave` on the tick they take office, as ADR-022 words it ("the last tick of your
final term"); the seed-9 president at tick 15 above is that case. Whether a minimum tenure should come first is the
owner's call, with whether a snap term counts against the limit. A run resumed from a checkpoint written
before the fix keeps its holder's old `term_end_tick` until the next calendar election.

*Seen live, 2026-10-09 ([OBS-044](#obs-044)):* with the fix, the act became legal twice in ten seeds, both in
seed 8, and was not taken either time (`"extra_legal": "none"` in the call log, and the act unmentioned in
either turn's reasoning -- the field is answered, not deliberated). One of the two is the case above: a
president term-limited by a snap win at tick 31 could take the act on the tick they took office. Of the other
ten term-limited presidencies, five were recalled before the eve of their election and five began at tick 32,
the run's last. The answer to the act is not journaled -- `agent_turn` carries no `extra_legal` -- so a
refusal not taken is visible only in `llm_calls.jsonl`.
*Journaled since 2026-10-09* (`feat/polity-journal-extra-legal`): a president's `agent_turn` carries
`extra_legal` whenever the act is on the menu, legal that tick or not.

*Decided 2026-10-10 (owner): a term counts against the limit only if won with at least half of it left* --
close to the US 22nd Amendment's rule for a successor, which draws the line just past half (more than two years
of four). Built on `feat/polity-half-term-counts`: `mandates_served` still counts every presidency won (it is what
makes "a former officeholder" for `declare_candidacy`'s record), and a new `short_terms` counts those won with
less than half a term to the calendar's next election; the limit counts the difference
(`accountability.counted_terms`), a recalled president keeps the term they were elected to, and the president's
system prompt states the rule. A president term-limited by a win holds office for at least half a term less a
tick before the act can be offered -- never on the tick they took office, for any term longer than two ticks
(every profile: 16). No separate minimum tenure was needed. A run resumed from a checkpoint written before this
change keeps the old count for its sitting presidents (the field defaults to 0). The golden references and the
explorer fixture's events do not move; its checkpoint gains the field, 1 for the snap winner at tick 10.

### OBS-042

**Two citizens in three stay home at a presidential election, most of them by indifference rather than
disengagement.**

*Seen.* In the [OBS-040](#obs-040) ensemble a median 66 of 100 citizens abstain at the regular presidential
elections, 23-48 at tick 0 and 63-78 at tick 32. It is not new: OBS-034's three seeds had a median of 78.

*Most of it is the indifference rule, by construction.* A citizen abstains in `utility_ballot` for two
reasons only: not being engaged (ADR-021), or `simple_rules.abstains`, which keeps a voter home when their
best option beats the *next best* by less than `vote.turnout_cost` (0.04, `LLM_TURNOUT_COST`, set by
`run_polity_flagship.py` for every LLM run). Taking the disengaged and exited citizens out leaves a median of
44 indifferent abstainers per regular election, and already 23-48 at tick 0, before anyone has disengaged.

*Cause -- measured 2026-10-06: the rule grows with the field.* One population of 100 from
`generate_population`, the ensemble's vote weights, k candidates drawn from it (40 draws each), and the share
of the other citizens who stay home:

| candidates | current rule: best vs next best | best vs blank ballot | best vs field mean |
|---:|---:|---:|---:|
| 2 | 27% | 12% | 42% |
| 5 | 45% | 12% | 2% |
| 10 | 62% | 11% | 0% |
| 20 | 80% | 10% | 0% |
| 30 | 87% | 9% | 0% |

Same voters, same cost; only the field grows. With twenty candidates a voter's favourite and runner-up are
nearly always close, though the voter is far from indifferent about who wins. Comparing the best candidate
with the blank ballot holds steady at about a tenth, while the field mean swings the other way and keeps no
one home. The ensemble could not show the curve because its fields were already 10 or more after tick 0,
where the rule sits at 62-80% of engaged voters -- consistent with its plateau at about 70 of 100.

*Why it matters.* A result that reads this turnout as disaffection would be reading a rule written with a
field of a few candidates in mind.

*What is left.* Whether to change the rule, and to what, is a modelling call: best against blank is the
measured candidate that does not depend on the field's size.

*Fixed 2026-10-06* on `feat/polity-abstain-vs-blank`: `simple_rules.abstains` compares the best candidate with
the blank ballot. `LLM_TURNOUT_COST` stays 0.04, where the new rule keeps about a tenth of voters home whatever
the field's size (12% with 2 candidates, 9% with 30). That holds against one of ADR-011's facts.
`scripts/calibrate_turnout_rule.py` re-runs its four facts on the deterministic twin (ten seeds, 8 years) for
both settings the LLM path runs:

| | old rule, 0.04 | new rule, 0.04 (shipped) | new rule, 0.15 |
|---|---:|---:|---:|
| approval 0 (flagship) | 65.9%, three facts of four | 90.2%, past the 85% ceiling | 66.7%, all four |
| approval 0.1 (exploration) | 66.8%, all four | 89.7% | 66.1%, all four |

0.15 is where all four facts hold, and ADR-011's selection order would pick it, but at 0.15 the rule keeps 44%
of voters home with 2 candidates and 28% with 30 (`check_observations.py indifference`) -- the field still
decides a part of turnout, the other way round. The twin has no disengagement; the exploration profile, where
agents run, has ADR-021's, which kept 13-35 of 100 citizens home by the end of the ensemble's runs, so its
turnout at 0.04 should sit near 70% rather than 90%. That is an estimate: LLM-path turnout under the new rule
has not been measured, and the next ensemble is its first. Profiles without disengagement (the flagship's) will
turn out about 90%.

*Measured 2026-10-09 ([OBS-044](#obs-044)): the estimate was low.* In the exploration profile's ten seeds a
median of 15 of 100 citizens abstained at the regular presidential elections (6-32), against 66 before the fix --
about 85% turnout, at ADR-011's 85% ceiling rather than near 70%. The estimate applied the end-of-run
disengagement to every election; nobody is disengaged at tick 0, and at tick 32 abstention is 8-32.

Every LLM run before this fix carries the old rule, so turnout and vote shares are not comparable across it,
and a run resumed across the change switches rule mid-run (the config hash does not see it). The golden
references and the explorer fixture run at cost 0 and do not move.

*Status: fixed.*

*Update 2026-12-12: abstention under the shipped rule, with a rule crowd.* `b4-8y-seed42` has `vote.turnout_cost` 0.04 and `llm.crowd` false
(`config.json`): 11, 14 and 8 of 100 citizens abstained at the three presidential elections (`elected` payload `abstained`, ticks 0, 16, 32),
turnout 0.89, 0.86, 0.92. That is the recovered level, not the 66 of this entry. The digest now fails the plausibility check on the other side
(`trajectory.plausibility_failed` is `["turnout"]`: above the band's ceiling), the over-turnout the scenario sweeps also saw (ADR-039).

### OBS-043

**Agents were told a citizen's own party counts for more at the ballot; in every run it counted for nothing.**

*Seen.* Rewriting the nominee prompt's vote sentence for OBS-042. The nominee rules said "a candidate of the
citizen's own party counts for more" (`nominee_system_prompt`, since 2026-09-28), and the forum's party-move
rules said "At an election, citizens weigh a candidate of their own party more favourably" (`_party_move_rules`,
since 2026-09-30, OBS-031..033). The term behind both is `vote.partisanship`: `polity_config.yaml` ships 0,
neither the flagship nor the exploration profile overrides it, and ADR-011's calibration adopted no other value.
So every nominee and every forum citizen in every run so far was told of an advantage that did not exist --
what contract C3 rules out.

*Measured: no behavioural effect shown.* `check_agent_prompt_neutrality.py`, forum and campaign probes, on the
same citizens with the sentence (`polity` at be73caed) and without it, vLLM 0.31.0:

| probe, cell | with the sentence | without |
|---|---|---|
| forum, too few would co-found: none / join | 94% / 6% | 100% / 0% |
| forum, enough would co-found: found | 99% | 98% |
| campaign, behind in the poll: none / base / undecided | 51% / 14% / 35% | 59% / 5% / 36% |
| campaign, ahead in the poll: none / base / undecided | 74% / 14% / 12% | 75% / 15% / 10% |

(n=80 per cell per wording, the two runs side by side.) The forum's 6% of joins is what the paraphrase of the
new wording also gives; the campaign's shifts sit inside the harness's 13-15% noise band.

*A caveat on the harness, from the same session.* At n=40 the campaign probe first showed a 30-point shift
between the same two prompts (behind in the poll: 32% / 5% / 62% with the sentence, 60% / 8% / 32% without),
which n=80 does not reproduce. The harness takes the first n citizens, so the n=80 runs include those 40:
holding 62% undecided on the first 40 would need about 8% on the next 40. More likely one citizen's answer
varies from run to run at temperature 0.6 more than the binomial noise band assumes. ADR-023's table (behind:
32% / 8% / 60%) is one n=40 run of that first 40, and its shares should be read as such; its ordering (behind
reaches for the undecided more than ahead, ahead mostly does not campaign) holds at n=80.

*Fixed 2026-10-07* on `fix/polity-nominee-partisanship-claim`: both sentences appear only when
`vote.partisanship` is above 0; the forum rules keep "a party nominates only its own members", which is true.

*Status: fixed.*

### OBS-044

**Ten seeds again with OBS-041-043 fixed: turnout recovers, fragmentation does not, and `refuse_to_leave` is
reachable but not taken.**

*Seen.* The ten-seed ensemble re-run on the fixed kernel (`~/Documents/Dev/polity-runs/phase11/`, code
c063c8d5: the snap-term fix #801, the abstention rule #819, the partisanship prompts #849; before founders were
told the threshold, #861), 8 years, p100, 15 seats, exploration profile, vLLM 0.31.0. All ten completed on their
first attempt with no fallback alert.

| | phase10 (before) | phase11 |
|---|---:|---:|
| abstained at regular presidential elections, median of 100 | 66 | **15** |
| effective parties by seats, last election: median (range) | 8.42 (5.81-16.95) | 8.47 (1.89-22.62) |
| inside 1.5-8 at the last election / at both | 5 / 0 of 10 | 4 / 2 of 10 |
| parties founded / dissolved | 457 / 264 | 439 / 255 |
| presidential wins / of them snap elections | 84 / 57 | 70 / 41 |
| `refuse_to_leave` legal / taken | 0 / 0 | 2 / 0 |
| amendments ratified / to the electoral threshold | 6 / 1 | 11 / 6 |

| seed | parties t8 / t16 / t24 / t32 | founded / dissolved | effective parties t8 -> t24 | threshold amended | abstained t0 / t16 / t32 |
|---|---|---|---|---|---|
| 1 | 15 / 20 / 18 / 20 | 39 / 24 | 3.71 -> 2.67 | 0.08 at t2, 0.05 at t28 | 8 / 13 / 18 |
| 2 | 20 / 22 / 21 / 24 | 40 / 21 | 3.94 -> 1.89 | 0.07 at t8 | 8 / 22 / 30 |
| 3 | 21 / 25 / 24 / 24 | 43 / 24 | 9.69 -> 11.85 | | 11 / 18 / 20 |
| 4 | 21 / 22 / 20 / 22 | 48 / 31 | 11.49 -> 8.77 | | 8 / 14 / 18 |
| 5 | 19 / 25 / 26 / 30 | 47 / 22 | 8.87 -> 22.62 | 0.02 at t17 | 6 / 18 / 20 |
| 6 | 19 / 22 / 21 / 25 | 43 / 23 | 10.06 -> 7.85 | | 7 / 16 / 15 |
| 7 | 20 / 20 / 17 / 18 | 38 / 25 | 5.90 -> 8.50 | | 11 / 19 / 23 |
| 8 | 20 / 29 / 22 / 25 | 42 / 22 | 15.72 -> 5.52 | 0.03 at t2, 0.05 at t14 | 9 / - (snap) / 32 |
| 9 | 18 / 24 / 22 / 25 | 49 / 29 | 9.06 -> 8.45 | | 12 / 18 / 24 |
| 10 | 19 / 26 / 21 / 21 | 50 / 34 | 8.87 -> 8.82 | | 8 / 8 / 8 |

- **Turnout is back** (OBS-042): about 85%, against the 34% the old indifference rule left.
- **Fragmentation is not** (OBS-040): it did not depend on who stayed home. What changed is that the polities
  now steer it -- six of the eleven ratified amendments set the electoral threshold, in four seeds, up to 0.08
  and down to 0.02, and the two seeds that set it above the 5% default are the two inside the band at both
  elections.
- **The extra-legal act is reachable and was not taken** (OBS-041): legal twice, answered `none` twice, never
  reasoned about; 0 of 350 president turns chose it.
- **Fewer snap elections** (41 against 57), with recalls falling with them.

*What it does not settle.* One ensemble per code state, and more than the three fixes changed between them:
phase10 ran on vLLM 0.30.0 and code faab0efb, which also lacks the term limit's entrenchment (#784) and two
prompt rewordings (the president "elected until the next scheduled election", the nominee's "may stay home").
Turnout's change is large enough to stand and follows from #819; the others, the amendment counts included,
are not attributed. The
threshold amendments make seeds incomparable with each other on fragmentation; W2.1 was to freeze amendments for
exactly that reason, but it stopped at its gate ([OBS-045](#obs-045)).

*Status: recorded.*

*Update 2026-12-12: turnout again, fragmentation not, in one 27B run.* `b4-8y-seed42` (seed 42; scenario profile, so the crowd is rule-driven
and the comparison with phase11 is loose): abstained 11, 14, 8 at the three elections, against phase11's median of 15, so turnout
holds. Effective parties by seats 4.64 at tick 8 and 4.14 at tick 24 with 5 parties standing and none founded, against phase11's median
8.47; 0 amendments ratified of 6 resolved (one on the electoral threshold: 15%, 5 yes of 15 at tick 24), against 11 ratified over ten seeds. The
fragmentation phase11 left in place did not appear here; the run does not say whether the model, the profile or the seed is why.

### OBS-045

**Founders told the seat threshold is 3% or 7% found a party at the same rate, 59 of 60 either way.**

*Seen.* The W2.1 gate of `docs/plan/PLAN_BEYOND_CI.md`, on 2026-10-09: `python
scripts/check_agent_prompt_neutrality.py --probe threshold --n 60`, from the `fast_api_voter/` of a worktree on
`feat/winner-strip` (ae59f343, whose `fast_api_voter/` equals `polity` 9201bc58), vLLM 0.31.0 serving `qwen3:8b` at temperature 0.6, the citizens of `eng-8y-p100-seed2` (phase 4).
Each of 60 citizens who could found a party (enough others would co-found) answers the same forum turn twice.
The only change is the threshold in the sentence the founders have been told since PR #861: "a party with less
than X% of the votes cast for parties wins no seat".

| told | found |
|---|---:|
| 3% | 59 / 60 |
| 7% | 59 / 60 |

One citizen founded only at 3% and one only at 7%: exact McNemar p = 1. The output is in
`fast_api_voter/scripts/check_agent_prompt_neutrality_d2_results.md`.

*Reading.* Most of the 60 do not test the threshold. Each founder is told how many of the 100 citizens
stand nearer to them than to their own party ("you included; founding a party needs 5"), and 46 of the 60 are
told 7 or more, so founding at 7% is also what a founder who applies the rule would do. The 14 told 5 or 6 are
the ones a 7% bar should stop. Since 59 of the 60 founded at 7%, at least 13 of those 14 founded anyway. The
count, recomputed with `simple_rules.cofounders` on the same checkpoint and the gate's own selection
(`_split_by_backing`): 5: 4, 6: 10, 7: 5, 8: 9, 9: 4, 10: 7, 11: 3, 12: 9, 13: 6, 14: 2, 16: 1.

The same turn does respond to its state: `found` moves 97 points with the co-founder count (PR #861).

*Suspected cause.* The forum turn weighs the co-founder count, which its prompt states as a fact about this
citizen, and treats the threshold as a general rule it does not apply to its own party. Not tested.

*What would settle it.* The exact figure for the 14 needs a rerun that logs each founder's answer next to their
backing; the gate prints only totals. Stating the consequence outright ("your party would win no seat") would
lead the answer (contract C3), so that probe is not planned.

*Follow-up, 2026-10-10: the exact figure, and what the founders cite.* The gate now logs every answer next to the
founder's backing (`--gate-log`), and can state the founding rule as a count (`--gate-wording count`). Two runs,
same checkpoint, vLLM 0.31.0, `qwen3:8b` at temperature 0.6. The tables are in
`fast_api_voter/scripts/check_agent_prompt_neutrality_d2_results.md`, the 240 answers in
`fast_api_voter/scripts/check_agent_prompt_neutrality_d2_answers/`, and `python scripts/check_observations.py founders
scripts/check_agent_prompt_neutrality_d2_answers/*.jsonl` recounts every figure below from them.

| founding rule worded | found at 3% / 7% | McNemar p | backing 5-6: found at 3% / 7% | answers naming the seat bar |
|---|---:|---:|---:|---:|
| shipped: "at least 5% of the citizens" | 56 / 59 of 60 | 0.375 | 12 / **14 of 14** | **0** of 120 |
| count: "at least 5 of the 100 citizens" | 60 / 58 of 60 | 0.5 | 14 / **14 of 14** | **0** of 120 |

- **The exact figure.** Every one of the 14 founders a 7% bar should stop founded at 7%, in both runs.
- **No answer names the seat bar.** None of the 240 rationales, notes and posts mentions the bar it was told (3% or
  7%), a seat, or votes.
- **The threshold they do cite is the founding rule.** With the shipped wording, 54 of 120 name it ("meets the 5%
  threshold with 6 citizens closer to my positions"), 2 call their own share a threshold and 2 say "the threshold"
  alone. With the count wording, 16 name it ("the 5-citizen threshold", "the founding threshold") and 16 say "meets
  the threshold" alone, which could be either rule.
- **Stating the founding rule without its percentage changes nothing.** That weakens, but does not exclude, a
  confusion of the two bars: the party roll still gives each party's share of citizens as a percentage.

*Reading.* Where an answer says what it weighed, it is whether founding is allowed, and founding follows that
(`found` moves 97 points with the co-founder count, PR #861); no answer weighs the seat rule, under either wording. That
narrows the suspected cause above: whatever the model does with the seat sentence, it never refers to it. A
rationale shows what the answer cites, not what drives it, and each wording is one sample at temperature 0.6 (the
shipped wording founded 59 and 59 of 60 times on 2026-10-09, 56 and 59 here). Why the seat sentence is passed over
is not known.

*Consequence.* By the plan's rule the threshold experiment stops here: no pilot, no main run, no
pre-registration (W2.1 steps 2-5, W2.4). Forum `found` stays unfit for a claim about the threshold
(`fit-for-inference.md`).

*Status: open.*

### OBS-046

**Disengaged and exited citizens still voted at legislative elections (17 of 100 on average in phase11) and in
confidence votes.**

*Seen.* Every `legislative_result` of the phase11 ensemble (`~/Documents/Dev/polity-runs/phase11/`) counts 100
ballots, party votes plus blanks, while the `engagement_updated` event before it reports 8 to 28 citizens disengaged
or exited (mean 17.2 over the 20 legislative elections; seed 8 had 28 at both). Its 14 confidence votes likewise
count 100 ballots each, with 10 to 28 citizens disengaged or exited at the time (mean 19.4); all 14 kept the president.

*Cause.* ADR-021 says a disengaged or exited citizen abstains. The presidential vote applies it (`utility_ballot`
returns None, and `_llm_ballots` skips them), but `_hold_legislative_election` called `choose_party` for every
citizen, and the confidence vote a petition forces built a ballot for every citizen. The first was found while
reading the legislative loop for strategic voting, the second by the review of its fix.

*What it touched.* Only runs with engagement on, that is the exploration profile since Phase 4.4 (#708): there,
legislative turnout was overstated and the vote shares behind the seat counts included citizens who had given up.
Whether excluding them would have changed a confidence vote depends on how they voted, which is not journaled.
The effective numbers of parties in OBS-040 and OBS-044 were computed on those results. They are not recomputed:
`snapshots.jsonl` holds every citizen's position at the election ticks, but `engagement_updated` journals only how
many had given up, not who, so which ballots to drop is unknown, and so is the direction of the change.

*Fix (2026-10-10).* Every ballot site now takes its voters from one helper (`_voters`, ADR-021's rule); the
legislative election and the confidence vote skip citizens who are not engaged. `legislative_result` journals
`abstained` once any stayed home, as `elected` does; `confidence_vote_result` already journals its `ballots`. With
no one left to vote, a confidence vote is not held and the petition runs on until it expires. With engagement off
nothing changes.

*Status: fixed.*

### OBS-047

**Every president recalled in phase11 still had a majority behind them: pressure costs legitimacy ten times
what support adds.**

*Seen.* The phase11 ensemble (`~/Documents/Dev/polity-runs/phase11/`, ten 8-year p100 seeds, exploration profile)
holds 70 presidential elections and 41 recalls, all at the legitimacy floor, and 3 full terms. At the tick of their
recall, every one of the 41 presidents was approved by a majority: approval 0.54 to 0.80 (median 0.71), on a mandate
of 0.56 to 0.95 (median 0.80). A recalled president lasted a median 4 ticks, one year. In 4 of the 41 a confidence
vote the president won had first averted the floor's recall; it came a tick later. The 29 presidencies not recalled
were short: 16 snap winners who served to the next election, 10 elected on the run's last tick, and the 3 full
terms. `refuse_to_leave`, open only in the last tick of a president's final term, was legal twice (OBS-044).

*Cause, in two parts.*

- **The citizens mobilise often.** 33.3% of phase11's 8,171 pressure acts are `MOBILIZE` (2,723), against 1.5% on
  the LLM path with emotions off: OBS-019 traced that rise to the emotion fields in the pressure prompt, and the
  exploration profile turns emotions on (ADR-021 needs them). During a recalled presidency a median 8.8 of 100
  citizens mobilise each tick and 4.0 sign a petition, out of 28.4 consulted; presidencies not recalled that lasted
  more than a tick met 5.4 mobilisers a tick.
- **The legitimacy rule turns a few mobilisers into a recall.** `update_legitimacy` is
  `L(t) = clamp(0.9 L(t-1) + 0.1 m - ecart(t), 0, 1)`, where support `m` blends mandate and approval and
  `ecart = 0.5 petition_pressure + 0.5 street_pressure`. Support enters at a tenth of its weight and pressure at
  full weight, so with steady pressure `e` legitimacy heads for `m - 10 e` (and stops at 0, where 9 of the 41
  recalls were journaled), not `m - e`. Street pressure keeps 0.85 of itself each tick, so a steady share `r` of
  citizens mobilising settles it at `6.7 r`, and legitimacy at `m - 33 r`. Petitions left aside, each recalled
  president's support could absorb 1.2 to 2.0 mobilisers per hundred citizens per tick (median 1.6) before
  heading under their floor; all 41 met more.

*Against OBS-015.* On the deterministic twin, OBS-015 found that "amplification is not the cause: the rate is": a
recall floor of 0.10 or 0.05 left 2 full terms of 20, and halving legitimacy's decay (amplifying pressure 2 times
rather than 10) left 6, still recalling 71-74% of presidencies. The replay below agrees on the floor, but not on
the decay: replayed on phase11's own support and pressure, a decay of 0.5 leaves 4 of the 41 presidencies settling
under the floor. The twin met its own rate of pressure, and OBS-015 let behaviour respond where this replay holds
it fixed; which of the two explains the gap is not tested.

*Campaigning.* Not separable here: every phase11 seed campaigns. OBS-037 measured recalls about 50% higher with
capped campaigning on three seeds (18 against 12).

*Replay.* Each recalled presidency's legitimacy, recomputed from its own journaled support and pressure under
other rules, behaviour held fixed. The shipped rule reproduces every recorded legitimacy exactly, and all 41
recalls, with the floor each seed had in force (seed 6 amended it to 0.3). The fixed point is unclamped, at the
presidency's mean support and pressure.

| rule | how it would be set | recalled within the span served | fixed point (median) | fixed point under the floor |
|---|---|---:|---:|---:|
| shipped: `0.9 L + 0.1 m - e`, floor 0.2 | -- | 41 of 41 | -0.85 | 41 of 41 |
| floor 0.1 | config (`legitimacy.recall_floor`, also an article) | 21 | -0.85 | 41 |
| legitimacy decay 0.5 (OBS-015's knob): `0.5 L + 0.5 m - e` | config (`legitimacy.decay`) | 10 | +0.45 | 4 |
| both pressure weights halved | code: the validator wants the two weights to sum to 1 | 0 | -0.06 | 36 |
| pressure on support's scale: `0.9 L + 0.1 (m - e)` | code: `update_legitimacy` | 0 | +0.61 | 0 |
| the floor recalls only a president a majority disapproves | code: the recall step | 0 (all 41 approved by a majority) | -- | -- |

Lowering the floor or halving both weights slows the same fall. Halving legitimacy's memory, a config change,
leaves 4 of 41 under the floor; pressure on support's scale or a floor tied to approval leave none. The replay
cannot say how many recalls any of them would keep, since behaviour would change with longer presidencies.

*Evidence.* `python scripts/check_observations.py recalls ~/Documents/Dev/polity-runs/phase11` (from
`fast_api_voter/`) prints every measured number above; `6.7 r`, `33 r` and `m - 10 e` are derived from the rule.

*What would settle it.* The owner's choice of rule, as D9 is for the twin -- whether a president approved by 71%
should be removable in a year by a tenth of the citizens mobilising -- then an ensemble under it, since a longer
presidency changes what citizens and agents do. The model's mobilisation rate (OBS-019) is the other half, and is
not measured against anything real.

*Decided (2026-10-11, owner).* "A president should be recalled when the population is against them, not a few
of them": both rules that express it, in the exploration profile (ADR-025). Pressure weighs on legitimacy like
support (`legitimacy.pressure_like_support`), and legitimacy under the floor calls a confidence vote that only a
majority against the president loses (`legitimacy.floor_calls_vote`). The flagship keeps today's rule.

*Status: decided.*

### OBS-048

**Phase14: one president's reasons turn self-interested; after each of two founding-ratio cuts the party count
jumps by 10, and one assembly sat empty.**

*Seen.* Phase14 (`~/Documents/Dev/polity-runs/phase14/`) has phase13's settings: 5 seeds, 8 years, p100, 15
seats, the exploration profile. It adds ADR-027's forward stakes and ADR-028's ambition-shaped goal. Phase13 ran
on 9ef6d61a and phase14 on 663ff3c3. Seed 2 crashed at tick 24 and resumed there on the crash fix alone
(cd08e7fb, #931), which changes nothing but the assembly median shown when no party sits.

| | phase13 | phase14 |
|---|---:|---:|
| presidential elections / recalls | 15 / 0 | 15 / 0 |
| amendments proposed (all by the sitting president) / ratified | 31 / 15 | 34 / 15 |
| voting-method proposals | 0 | 5 |
| reasons naming the president's own interest (regex below) | 10 of 31 | 18 of 34 |
| the same, without seed 5 | 9 of 23 | 8 of 24 |
| founding-ratio cuts ratified | 0 | 2 |
| live parties at the end, by seed | 20-25 | 18-47 |
| peak live parties, by seed | 23-28 | 21-48 |
| seat-based effective number of parties, median of the legislative elections | 7.02 (10) | 10.20 (9 of 10) |
| legislative elections where no party won a seat | 0 of 10 | 1 of 10 |

- **One president, not the ensemble.**
  - The rise in self-interested reasons is all seed 5. Citizen 88 (ambition 0.44) presides there in both runs
    and goes from 1 such reason to 10, for 10 proposals, all rejected: "Extend my term to secure another
    election", "Reduce petition risk to secure re-election".
  - Without seed 5 the share does not move.
  - Elsewhere, reasons that name the party exist in both phases: "will help my party gain seats" (phase13,
    seed 3), "to 0% to increase seat viability for parties like mine" (phase14, seed 2).
- **The method proposals.**
  - Seed 2: plurality, against two-round, from two successive presidents (ticks 2, 15, 20). The first failed at
    exactly the 0.6 bar (9 of 15; ratification needs more than the bar). The chamber ratified the other two,
    at 10 and 12 of 15.
  - Each time, the last election's ballots, recounted under both methods, preferred the old winner. Enough
    of them did to reach the petition threshold, so ADR-020 held a referendum, and it lost 40-51 and 24-56.
    That is a recount of ballots already cast, not a vote on the amendment.
  - Seed 5: approval failed at 9 of 15.
  - Seed 3: Borda was ratified 15 of 15 and won its referendum 62-22 (tick 25). It is the one method change
    of either ensemble.
- **The party count.** Live parties are the 5 founding parties plus `party_founded` minus `party_dissolved`.
  - Seed 2 cut the founding ratio from 0.05 to 0.03, ratified at tick 17, and went from 29 live parties at
    tick 16 to 39 at tick 20.
  - Seed 4 made the same cut at tick 19 and went from 30 to 40.
  - Between those ticks no phase13 seed grew (-2 to 0). Phase14 seed 3, with no cut, grew by 5.
  - Seed 4's president (ambition 0.62) had earlier proposed *raising* the ratio twice, "to consolidate
    political stability and strengthen my party's base"; the chamber rejected both (2 and 3 of 15).
  - Phase13 proposed only raises of the ratio (3, all rejected).
- **The bar moves both ways.** Phase14 ratified all 6 cuts to the electoral threshold that came to a vote,
  at 9 to 15 of 15, and 2 of its 3 raises.
- **The empty assembly.** Seed 2, tick 24 legislative election:
  - 42 parties were on the ballot, and the largest drew 4.9%, against a 5% bar.
  - The president first elected had lowered the bar to 3% (tick 5), then restored it "to reduce
    fragmentation" (tick 11).
  - No party was seated, and the president's briefing crashed on the assembly median (fixed in #931).
  - At tick 28 the sitting president, who had cut the founding ratio, lowered the bar to 0.

*Suspected cause* (labelled, not tested).
- **The president's reasons:** ADR-028's goal, on a president with high ambition. Seed 5 is the same person in
  both runs, but one president is a case, not a rate.
- **The jumps:** the founding-ratio cuts. Nothing shown to the president or the chamber counts what a lower
  ratio or bar does to the number of parties. ADR-026's stakes show only the president's own seats.

*Evidence.* From `~/Documents/Dev/polity-runs/`, in each `phase1[34]/runs/*/run/*/`:
- `events.jsonl`:
  - `amendment_proposed`, `amendment_resolved` and `referendum_held` for the amendments;
  - `elected` and `recalled` with `office: president`;
  - `legislative_result` (seats, votes) for the effective number and the empty assembly;
  - `party_founded` and `party_dissolved` for the live counts.
- `checkpoint.json`: `parties` for the end counts, `citizens[].ambition_score` for ambition.
- `run_metadata.json`: the commits and seed 2's resumes.
- The regex, case-insensitive, over each proposal's `reason`:
  `\bre-?elect|\bmy (?:party|term|base)\b|\bmine\b|\b(?:petition|recall) risk`. A regex count is a rough
  measure.

*What would settle it.*
- **Which change drives what:** phase13 to phase14 is two changes on 5 seeds. Arms that turn the forward
  stakes and the ambition goal on one at a time would separate them.
- **The founding ratio:** seeds with `parties.founding_ratio` frozen would show whether the jumps follow the
  cuts.
- **The owner's call:** is a president who lowers entry barriers, or extends their own term, behaviour to
  keep, as the third-term attempts were (ADR-026)?

*Decided (2026-10-13, owner), point by point:*

- **Lowering the bars.** "We can keep presidents who lower the bars." A president who proposes lowering the
  electoral threshold or the founding ratio is kept as is. No rule is added against it: the chamber still
  ratifies or refuses each change, as above.
- **Extending one's own term.** Already kept: the owner liked the third-term attempts (ADR-026's context).
- **The method proposals' referendums.** They were a recount of the last election. ADR-029 makes the
  referendum a new vote on today's opinions.
- **The empty assembly.** Handled, not ruled on. Since #931 the polity runs on with the agenda closed. Whether
  an assembly may stay empty for a term is not decided.
- **The causes:** measured in part by phase16 (below).
  - The voting-method proposals follow the forward stakes.
  - The self-serving acts do not separate.
  - Whether the party jumps follow the founding-ratio cuts still needs the seeds with the ratio frozen.

The decision is recorded here and in ADR-029.

*Phase15 (2026-10-16): the "one president" reading does not hold; the decision above stands.* Phase15
(`~/Documents/Dev/polity-runs/phase15/`, f8c31727) has phase14's settings. Its simulation code differs in four
commits:
- ADR-029's referendum count (f7f4a9f3, 4259b96c);
- the empty-assembly fixes (cd08e7fb, 88af0ac2), one of which closes the president's agenda when no party sits;
- a tie under a score rule, approval included, is now drawn with the request's seed (4c5c6859).

None changes what a president is shown about an amendment, or the goal they are given, so its proposals are a
second, near sample of the same arm.

| | phase14 | phase15 |
|---|---:|---:|
| reasons naming the president's own interest (same regex) | 18 of 34 | 29 of 41 |
| by seed (1-5) | 0/3, 3/9, 2/6, 3/6, 10/10 | 0/1, 7/7, 7/11, 11/12, 4/10 |
| founding-ratio proposals / cuts ratified | 4 / 2 | 0 / 0 |
| peak live parties, by seed | 21-48 | 24-29 |
| seat-based effective number of parties, median | 10.20 | 6.20 |
| assemblies where no party won a seat | 1 of 10 | 0 of 10 |

- **The same presidents swing between runs.**
  - Citizen 88, president of seed 5 from tick 0 in phase14, gave 10 such reasons of 10. In phase15 they took
    office only at tick 16 and gave 0 of 4.
  - Citizen 11 (seed 4, ambition 0.62) gave 3 of 4 in phase14 and 8 of 8 in phase15.
  - Pooled, the arm gives 47 of 75 (63%) against phase13's 10 of 31 (32%). The rise spreads across seeds; the
    phase14-only reading above was one run's draw.
- **Without a founding-ratio cut, no jump.**
  - The two seeds that cut the ratio (phase14, seeds 2 and 4) peaked at 43 and 48 parties.
  - None of the 13 seeds without a cut peaked above 30: phase13's five, phase15's five, phase14's other three.
  - Consistent with the cuts driving the jumps, still not a test.
- **Recalls:** none, with 10 full terms (`check_observations.py recalls`, as for phase14).

*Phase16 (2026-10-17): one cause separates, the other does not.* Phase16
(`~/Documents/Dev/polity-runs/phase16/`, 5b5b8be8, #960) has phase15's settings with one mechanism switched off per
arm, 5 seeds each.
- `forward-only` (`--without ambition-goal`): every president gets D8's goal, and every agent's persona shows its
  ambition as a bare number. That covers nominees, chamber members, forum posters and coalition leaders, not only the
  president.
- `ambition-only` (`--without forward-stakes`): the president's method stakes recount the last election, in ADR-026's
  wording.

Each distinct proposal (run, proposer, article, old, new) is counted once. A president re-proposing a rejected change
nine times is one proposal:

| | both off (phase13) | forward-only | ambition-only | both on (phase14-15) |
|---|---:|---:|---:|---:|
| runs | 5 | 5 | 5 | 10 |
| distinct proposals (with repeats) | 21 (31) | 17 (19) | 17 (33) | 47 (75) |
| extending the president's own hold | 5 (24%) | 4 (24%) | 6 (35%) | 11 (23%) |
| runs with a voting-method proposal | 0 | 3 | 0 | 6 |
| a reason naming the president's own interest (regex above) | 5 (24%) | 4 (24%) | 4 (24%) | 19 (40%) |

"Extending the president's own hold" means raising or abolishing the term limit, raising the petition threshold, or
lowering the recall floor.

- **The voting-method proposals follow the forward stakes.** They appear in 9 of the 15 runs with them and in none of
  the 10 without. That is the one result the arms separate.
- **The self-serving acts do not separate.** Counted once each, 23-35% of proposals extend the president's hold in
  every arm.
  - A first count with repeats gave ambition-only 67%. 18 of its 22 were two presidents (citizen 29 in seed 2,
    citizen 88 in seed 5) re-proposing a third term nine times each, worded as "Secure long-term stability and
    policy continuity".
  - Citizen 29 makes the same kind of moves in forward-only, where the goal is off: a third term twice and a higher
    petition bar twice, worded likewise ("ensures continuity of policy", "to protect stability").
- **Suspected: the ambition goal makes presidents persist.** Repeats are highest with the goal on: ambition-only 33
  proposals for 17 distinct, both on 75 for 47. Without it, forward-only has 19 for 17 and both off 31 for 21. This
  is not tested.
- **Self-interest said outright rises only with both on** (40%, against 24% in each other arm), in the pooled arm
  whose seed-to-seed swing the phase15 paragraph documented.
- **Not a clean 2x2.**
  - The columns ran on four commits. Between phase15 (f8c31727) and phase16 (5b5b8be8), #947 changed how a
    blank-only ballot counts toward a mandate, and the prompt stamp changed.
  - Both off is also pre-ADR-029.
  - Seat-based effective numbers (7.02, 8.55, 4.76, 6.68) are reported in `probes/arms.py` but not read as arm
    effects.
- **No founding-ratio cut, no jump.** Neither arm cut the ratio, and neither peaked above 31 parties. That makes 23
  seeds without a cut and none above 31, against the 2 seeds with a cut at 43 and 48. The seeds with the ratio frozen
  would test it; they have not been run.
- **Recalls:** none in either arm.

*Evidence:* run from `fast_api_voter/`, with `R=~/Documents/Dev/polity-runs`:
```
python scripts/check_observations.py amendments both-off=$R/phase13/runs forward-only=$R/phase16/forward-only \
  ambition-only=$R/phase16/ambition-only both-on=$R/phase14/runs,$R/phase15/runs
```
It prints every row of the table. The quotes are `amendment_proposed` reasons in `phase16/ambition-only` and
`phase16/forward-only`.

*Status: decided.*

### OBS-049

**A president pushed a voting method the stakes said would gain them nothing, the referendum found nothing to
refer, and a candidate the forecast did not know won.**

*Seen.* Phase15, seed 4 (`~/Documents/Dev/polity-runs/phase15/runs/sweep-8y-p100-seed4/`).
- **The proposals.** Citizen 11 (ambition 0.62) was elected at tick 0 under two-round. They proposed approval
  voting 8 times, at ticks 1, 3, 4, 5, 6, 9, 11 and 12, each time "to secure re-election ... approval voting, which
  favors centrist candidates like me".
  - The chamber voted 8, 6, 5, 4, 4, 9, 8, then 10 of 15, and ratified the eighth at tick 13.
  - It is the second method change in phases 13-15, after phase14's Borda.
- **The stakes said it gained nothing.** A replay of the run shows the stakes in citizen 11's briefing at every
  tick:
  - tick 1: two-round and approval both elect them;
  - tick 3: two-round elects them, approval elects citizen 89;
  - ticks 4-12: all 13 methods elect them.

  The president's reasoning sometimes cites the stakes. At tick 3 it reads: "the last election's candidates would
  be elected under two_round ... So maybe changing to approval would help me get re-elected". It also cites a
  belief: approval "favors centrist candidates like themselves".
- **No referendum.** At tick 13 the replay shows 83 ballots cast today, with citizen 11 winning under both methods.
  A change that alters no winner is not referred (ADR-020, kept by ADR-029). Like any referendum not held, it
  leaves no event.
- **The election.** At tick 16 citizen 11 stood again and lost under approval, to citizen 54.
  - Citizen 54 had founded party 24 at tick 4 and was not among the tick-0 candidates (11, 12, 86, 89, 92), the
    only ones the stakes and the referendum rank.
  - In phase14, under two-round, citizen 11 had also lost at tick 16, to citizen 74.

*Cause, in two parts.*
- **The proposals.** The stakes were shown and were plain. At no tick did they put approval above two-round for
  the president, and at tick 3 they put it below. The president proposed it anyway, on a belief about approval
  voting.
- **The surprise.** `ballots_today` ranks only the last election's candidates, a choice ADR-027 and ADR-029
  record under "Not settled". A party founded since then fielded the winner.

*Evidence.*
- **The replay.** From `fast_api_voter/` of a checkout at f8c31727, run `run_polity_flagship.main` with:
  ```
  --engine llm --profile exploration --years 8 --population 100 --seats 15 --seed 4 --max-batch-replays 2 \
    --output-dir <scratch> --replay-calls-from ~/Documents/Dev/polity-runs/phase15/runs/sweep-8y-p100-seed4/run/sweep-8y-p100-seed4
  ```
  - It reports `2700 recorded calls served, 0 never asked for`.
  - Its `events.jsonl` matches the run's event for event: 3031 events, `run_id` aside.
- **The hooks.** A script wraps two functions before running it:
  - `stakes_text`, to print citizen 11's method lines with the tick;
  - `_referendum`, to print `_referendum_ballots` and `referendum_count`. It prints
    `REFERENDUM t13 two_round->approval: 83 ballots, winners citizen_11 / citizen_11, counted None, petition bar 20.8`.
- **The journal.** The reasoning is the `president_turn` entries of `llm_calls.jsonl`. The proposals and votes,
  candidacies and founding are `amendment_proposed`, `amendment_resolved`, `candidacy_declared` and
  `party_founded` in `events.jsonl`.

*What would settle it.*
- **The belief.** The president is a case of one. A probe would show whether presidents propose a method their
  stakes show gains them nothing, and how often: `check_amendment_stakes.py` already sets the turn, so it needs
  only a count of proposed methods whose winner equals the one in force.
- **The forecast, the owner's call:** should it know the contenders since the last election, for example the
  leaders of parties founded since? That is a guess at who will be nominated, which ADR-027 chose not to make.
- **Journaling the referendums not held.** The reason (same winner, or too few against) and the counts would have
  answered this from the journal, without a replay.

*Probe (2026-10-17): a pattern, not one president.* `check_amendment_stakes.py` now also judges a proposed
method from the president's side, on today's ballots:
- gain: it elects them, the method in force does not;
- nothing: the same winner;
- shift: another winner, still not them;
- loss: they lose what the method in force gives them;
- barred: the term limit stops them standing at all.

It was run on the sitting presidents of the 30 finished exploration runs (phases 11-15, final states), 2 turns
each, with and without the stakes, at temperature 0.6. The log is
`~/Documents/Dev/polity-runs/probes/method-gain-20261017b.log`.

- **Who could gain:** 6 of the 30 are barred by the term limit. Of the other 24, today's ballots elect 21 under
  the method in force, none loses under it and wins under another, and 3 lose under every method.
- **Without the stakes:** 2 voting-method proposals in 60 turns, both "nothing".
- **With the stakes:** 7 in 60 turns, from 5 presidents (5 plurality, 2 approval).
  - 6 change nothing.
  - 1 shifts the win to another candidate (phase11 seed 8: neither method elects that president).
  - None is a gain.
- **The reasons:** 6 of the 7 name the president's re-election or party, from 4 of the 5 presidents ("Switch to
  plurality to simplify re-election prospects", "favor my party's strengths").
- **Answers rejected by the kernel:** 29 of the probe's answers were rejected and replayed at temperature 0.3.
  - 23 tried to abolish the term limit, which the kernel refuses while `regime.enabled` needs a finite one.
  - 4 turns exhausted their retries, all without the stakes; they are counted apart, not as "no proposal".
- **A run before the count was fixed** (`method-gain-20261017.log`) went the same way: 1 proposal without the
  stakes, 8 with, none a gain.

Showing a president every method that elects them reads as an invitation to switch to one, even when the method
in force elects them too. Final states leave little room for a real gain (21 of 24 eligible presidents already
win), so the probe cannot say whether presidents who could gain choose the method that gives it.

*Status: cause found.*

*Update 2026-12-12: the forecast again did not know the winner, in a different run.* `b4-8y-seed42`: the vote-intention poll lists the same five
nominees at ticks 0, 16 and 32 (e5, e591, e1052). The poll's leader (citizens 21, 55, 21) won none of the three elections. The winners at
ticks 16 and 32 (citizens 36 and 14) were not in the poll at all: 36 declared as a rupture candidate at tick 12 (e447), 14 at tick 32 (e1046).
Reproduce with `check_observations.py president <run dir>` (election section). The poll here is `vote_intention_poll`, not
`ballots_today`, but it shares the cause named above: it ranks only the nominees the parties put forward.

### OBS-050

**The model writes every object's fields in alphabetical order, whatever order the schema declares: `rationale` comes after the moves it was meant to precede.**

*Seen.* A field-order arm of the bake-off (S2.2) changed nothing, to the byte: all 81 outputs of the arm
`reason_first` equalled the control's. The call log showed why. `llm_calls.jsonl` of the control session, one
output per decision type, against the order `llm_schemas.py` declares:

| decision | declared | written by the model |
|---|---|---|
| `vote_cast` | cid, blank, ranking, motif | blank, cid, motif, ranking |
| `pressure_action` | cid, target, act, motif | act, cid, motif, target |
| `party_nomination_choice` | party_id, winner_position, motif | motif, party_id, winner_position |

The agents' turns are the same, in a real run (`phase15/runs/sweep-8y-p100-seed5/.../llm_calls.jsonl`):

| turn | written, in order |
|---|---|
| `president_turn` | amendment, bill, extra_legal, note_to_self, other_initiative, positions, **rationale**, speech |
| `nominee_turn` | bill, campaign, note_to_self, other_initiative, positions, **rationale**, speech |
| `forum_post` | note_to_self, party_id, party_move, post, **rationale**, shift_direction, shift_issue |
| `amendment_vote` | note_to_self, **rationale**, statement, vote |

*Cause.* `llm_client.py` builds every request body with `json.dumps(body, sort_keys=True)`: "canonical bytes
so a cache key can be added later" (the module docstring). The sort reaches the schema inside the body, and
the grammar emits an object's fields in the order it receives them. Every schema is therefore sent, and
generated, in alphabetical order. For the nine batch decisions and the seven agent turns of `llm_schemas.py`,
the declared order is inert; `rationale` leads on the wire in none of the seven agent turns.

- **`llm_schemas.py` says the opposite**: "Field order is generation order, so the reasoning comes before the
  moves it justifies" (ADR-014, `LeaderTurn`). It does not, except by luck of the alphabet: `rationale` still
  precedes `vote` and `speech`, but follows `amendment`, `bill`, `campaign`, `extra_legal` and `positions` in
  every turn that has them.
- **How much it matters depends on thinking, which the call log shows.** In `phase15` seed 1 every agent turn
  thinks (`president_turn` 35 decision calls, `nominee_turn` 35, `forum_post` 510, `amendment_vote` 15,
  `coalition_turn` 39: `think` true on all, and on all five seeds) and so reasons first in its `<think>` block,
  whatever order the object is written in afterwards, as do `vote_cast` and `chamber_deliberation`. Four batch
  decisions do not think (`candidacy_considered`, `party_nomination_choice`, `pressure_action`,
  `reaction_to_event`), and they carry a code (`motif`), not a rationale. So the agents' declared order is
  wrong but probably cheap; among the batch decisions, those four are where a change would show, and EXP-024
  finds no clear effect from where `motif` sits, bar one unexplained one (see below).

*What the field-order test found once the key was renamed to sort first or last* (EXP-024, 81 cases per
arm, control = the production order; the arm moves the field and also renames it, so the two are not
separated, though the `zmotif` arm renames it too and changed nothing): `motif` last changed nothing
significant on any family. `motif` first,
before the unit's id, raised `candidacy_p500`'s agreement with the threshold rule from 63.6% to 76.0% (500
units, McNemar Holm p = 2e-6) and nothing else significantly (`vote_first_choice` 90.0% to 97.5%, 3 changed
answers; `pressure_act` 62.5% to 58.3%). A reason code is a label, not a rationale, and the gain appears only
when it comes before the id: read it as an unexplained effect to replicate, not as "reasoning first helps".

*What would settle it.*
- **A bake-off family for the agent turns** (`president_turn`, `nominee_turn`): the same case with `rationale`
  sorting first and last. The bank has batch decisions only, and the rename trick of `reason_first` /
  `answer_first` needs a response translator per turn schema.
- **The candidacy effect:** `motif` renamed but kept after the id (for example `cid_motif`) would separate the
  position from the rename, and a second model or population would say whether it replicates.

*What a fix costs.* Sending the schema in declared order changes every request hash: the golden prompts and
journals, and every replay log, are regenerated, and the cache key the sort was written for needs another way
to be canonical (sort the body's top level, not the schema). The owner's call; nothing is changed here.

*Status: mechanism fixed 2026-10-19 (ADR-030, EXP-025).* `llm_client.WIRE_ORDER` decides the order a decision
class's fields are sent in, and `scripts/check_schema_order.py` decides `WIRE_ORDER` on ground truth; it is
set for four decisions since 2026-10-20 (ADR-030, "The first table"); every other object still goes out
alphabetically, byte for byte as before. Applied on the wire
after the request hash is taken: the "what a fix costs" paragraph above overstated it. Trying the order
first (`motif` first) is OBS-051.

### OBS-051

**Sending the reason code first made every consulted citizen act, and the declared order of the forum turn silenced opinion change.**

*Seen.* The order tried on 2026-10-18 (EXP-025, commit `ddabeaf8`, never pushed): every decision as id,
`motif`, decision, dependents, and every other object in its class's declared order. On stock vLLM 0.31.0,
exploration profile, p100, 4 years, seeds 1-3, against the alphabetical control run at the same time on the
same server:

| measure | alphabetical | tried order | phase15 (older code), first 4 years |
|---|---|---|---|
| pressure "nothing" share | 55% (41-72% per seed) | 0% (0 of 1143) | 61% |
| forum mind-shift rate | 3.8-4.1% per seed | 0.0-1.1% per seed | 6% |
| fallbacks | 0 (a second control run: 15) | 5 per seed, all `chamber_deliberation` | 0-5 |
| elections / recalls per run | 2 / 0 | 2 / 0 | 2 / 0 |

*Why.* The pressure change is the only one `PressureDecision` received (`act, cid, motif, target` to `cid,
motif, act, target`). On the bank's 24 ground-truth citizens the model then acted for 23, including all 12 far
below their tolerance: the code it wrote first anchored the act, and it stopped reading the citizen's
situation (45.8% correct, against 62.5% alphabetical and 79.2% in the declared order). The forum change comes
from the objects without a `motif`: `ForumTurn` (`shift_issue` now after `rationale`, `post`, `note_to_self`).
The chamber fallbacks are not an effect: a second run of the unchanged control code (2026-10-20) had 15 too.
Two sessions sent identical bytes answer pressure the same way every time, so this is not noise.

*Outcome.* Not shipped. ADR-030 makes the order a measured table; the live check, judged against two runs of
the control code, rejects this order for its pressure and forum changes. The table that did ship (ADR-030,
"The first table": `act` before `motif`, agent turns unchanged) stays inside both controls on every measure.

*Status: explained, not shipped.*

### OBS-052

**On the 8B, founders re-found their own party every tick: 47 parties founded and 30 dissolved in 8 years for 100 citizens.**

*Seen.* The like-for-like baseline of the rented 27B probe (`plan-rented-gpu-runs.md` G6): the 8B on the
probe's own code and config (`e11971af`, seed 42, 8 years, p100, 15 seats, exploration, 24 workers, relaxed),
run `~/Documents/Dev/polity-runs/rtxpro6000-8b-baseline/baseline-8y-p100-qwen3-8b-w24-seed42`:

| | 27B probe | 8B baseline |
|---|---:|---:|
| forum turns asking to `found` | 2 of 495 | 96 of 506 |
| parties founded / dissolved | 2 / 0 | 47 / 30 |
| founded parties dissolved within 2 ticks of founding | - | 11 of 29 (the 30th dissolution was initial party 2) |
| effective parties (seats), first → last election | 5.30 → 5.11 | 8.01 → 5.38 |

Nine parties were founded at tick 0. Citizen 8 founded party 6 at tick 0, 14 at tick 1 (party 6 dissolved,
1 member left), 16 at tick 2 (14 dissolved, 0 left), 18 at tick 3 (16 dissolved); citizen 77 founded 23 at
tick 4 and 25 at tick 5, dissolving 21 and 23. From `events.jsonl`: the `party_founded` and `party_dissolved`
events in order, with each `forum_post`'s `party_move`.

*Cause.* `simple_rules.cofounders` brings along everyone who would sign for the founder's positions and stands
nearer to them than to their own party's platform, including the members of a party founded a tick before.
Dissolution is checked right after each move, and party 6 went from 6 members at its founding to 1 in the move
that founded party 14: the new founding took them. Why they followed is inferred, not observed: a founder's
positions drift between ticks (opinion dynamics, the forum), so the members of their party, whose platform is
the founder's old positions, can stand nearer the new ones. ADR-018 expected the gap between the founding ratio and half of it to stop "a party being founded
and dissolved in turn"; it does not, because the members leave all at once. The 8B asks to found readily
(OBS-045: 59/60 able founders found, whatever the threshold), so it hits this; the 27B rarely does. A unit
test reproduces it without a model: after a founding, move the founder halfway to their members' centre,
found again, and the first party keeps 2 of its 8 members.

*Outcome.* ADR-018, amendment 2026-10-21: for `parties.founding_lock_years` (1 by default) after a party is
founded, its members can neither found nor be brought into another founding; joining and leaving stay free,
and the forum turn's stand line tells a member until when.

*What it did (2026-10-21, one seed pair).* The baseline's config (8B, seed 42, 8 years, p100, exploration profile), current
polity without the lock (`a95f5d28`, `ctl`) against the branch with it (`36e4078e`, `lock`), run together on one
server (`~/Documents/Dev/polity-runs/founding-lock-ab`, `chain.sh`; 103 and 100 minutes, 3 elections and 0 recalls in
both). Founding events and `party_dissolved` ages from `events.jsonl`:

| | ctl (no lock) | lock |
|---|---:|---:|
| forum turns asking to `found` / applied | 83 / 44 | 80 / 32 |
| parties founded / founded parties dissolved | 44 / 25 | 32 / 11 |
| founded parties dissolved inside their first year (< 4 ticks) | 8 | 1 |
| dissolutions journaled right after a founding in the same tick | 7 | 1 |
| ages at dissolution (ticks) | 0 1 1 1 1 2 3 3 4 5 5 5 5 7 8 9 12 13 19 21 23 23 26 28 29 | 1 4 7 8 9 10 12 16 20 24 24 |
| effective parties by seats, first / second legislative election | 7.81 / 6.55 | 10.06 / 13.89 |
| prompt texts carrying the lock sentence | 0 | 152 |

The mechanism behaves as designed: dissolutions inside the lock fall from 8 to 1, and from 7 to 1 right behind a founding.
The one inside the lock is a dissolution through the party's own members leaving (the lock does not stop joins or
leaves). Fewer foundings are applied (32 against 44) although the model asks about as often (80 against 83); a
suspicion, not shown: the kernel refuses more because a locked party's members no longer count as co-founders. The ENP
by seats is higher with the lock, as fewer parties are dissolved. Not shown: that this holds beyond one seed pair (the
arms also differ in what the model did: retries 58 against 85, fallbacks 5 against 3, noise of the OBS-020 kind), and
nothing here tests the effect on the elections.

*Status: fixed (ADR-018, amendment 2026-10-21); one live seed pair agrees, more seeds would say how much.*

### OBS-053

**The 27B rebuilds the JSON schema in its reasoning on nearly every thinking call, because the prompts say "the schema given" and never show it; its forum never changes a mind.**

*Seen.* The rented 27B probe and its 8B baseline (`plan-rented-gpu-runs.md` §11), same code (`e11971af`) and
config. Thinking calls whose reasoning searches for the answer's format (a regex on "schema", "likely keys",
"need to output JSON", "what fields"), from `llm_calls.jsonl`:

| decision | 27B | 8B |
|---|---:|---:|
| forum_post | 494 / 495 | 2 / 506 |
| chamber_deliberation | 94 / 99 | 0 / 122 |
| president_turn | 31 / 33 | 0 / 34 |
| coalition_turn | 30 / 30 | 0 / 45 |
| nominee_turn | 18 / 18 | 0 / 36 |
| amendment_vote | 65 / 75 | 0 / 135 |
| vote_cast | 15 / 15 | 0 / 20 |

The reasoning reads like "Need JSON schema: rationale, post, note_to_self, party_move, party_id, shift_issue,
shift_direction? ... shift_issue -1, shift_direction "none"." In the forum, the 27B set `shift_issue` to -1 and
`shift_direction` to "none" in all 495 turns (the 8B moved in 20 of 506, 4.0%). Both models wrote the fields in
the same (alphabetical) order, so the order is not the difference.

*Cause.* The prompts point at a schema they never show. The agent turns, the forum and the amendment ballot say
"Answer with one JSON object in the schema given"; most batch decisions, the vote and the chamber among them, say "Reponds
UNIQUEMENT avec un objet JSON conforme au schema fourni" (18 such places in `api/domain/polity/`). The schema
itself goes to vLLM as the structured-output constraint only, never into the prompt text (`llm_prompts.jsonl`
keeps it apart). The prompts name some fields in prose, not the object's shape. The 27B looks for the schema it
was told about; the 8B does not. Related history: the "Mode A" vote loop (`llm_behavior_engine.py`, the vote
system prompt's docstring), where the 8B reasoned in circles on "the format question" until fixed by rewording.

*Suspected effects, not shown.* The search uses reasoning tokens, so it is part of why the 27B reaches the
2,048-token budget on 62-100% of leader and chamber calls; and it treats the shift fields as boilerplate to
fill with their "no change" values, which would explain 0 shifts in 495 turns. Neither is measured.

*What would settle it.* Show the fields in the prompt (or drop "in the schema given"), then a bake-off on the
27B and the 8B: the share of reasoning spent on the format, reasoning tokens, and the forum's shift rate on
the same cases. A prompt change for every agent decision, so a measured one.

*Update 2026-12-14: the same on the local 27B, four seeds.* `b4-8y-seed42`, `1`, `2`, `3` (Qwen3.8-27B IQ3_S on llama.cpp, PR
#1172; scenario profile). A wider regex than the one above ("schema", "likely keys", "need to output JSON", "what fields",
"need JSON") finds the format in the reasoning of 1,278 of 1,320 forum turns, 548 of 630 amendment votes, 101 of 136 president
turns, 76 of 93 coalition turns and 57 of 61 nominee turns. `shift_issue` is -1 in all 1,320 forum turns, 14 turns are silent
(the 8B baseline: 20 shifts and 166 silent turns in 506), and 17 change party (14 join, 3 found). The forum takes 61% of the
completion tokens of the four runs. The forum prompt also says "Do not move for the sake of it: most turns change nothing"; whether that
sentence, the missing schema or the model keeps the shifts at 0 is not tested.

*Update 2026-12-14: with the fields shown, the search mostly goes and the budget stays full.* 200 logged first attempts of the four seeds (48
president, 24 nominee, 24 coalition, 24 amendment votes, 80 forum turns) were sent again with the old and the new prompt, interleaved, same
bytes otherwise, readings written before the first call. The new prompt is branch `fix/polity-agent-prompt-format` (c41efef1; merged as PR #1176, ff882bc7): it
shows the answer's fields and fixes OBS-059 and OBS-060. Local 27B, 2,048 budget:

| measure | old | new | p (Holm, 3 tests) |
|---|---:|---:|---:|
| reasoning that searches for the format | 174 / 200 | 32 / 200 | < 0.001 |
| median completion tokens | 2,193 | 2,209 | 1 |
| leader calls reaching 2,048 tokens | 91 / 96 | 93 / 96 | 1 |

So the first suspected effect above is refuted: the search is not why leaders fill the budget (OBS-061 is). The second gets no support:
`shift_issue` stays -1 in all 80 forum turns with either prompt. The replays' files are kept outside the repository (`polity-runs/bench/promptfix`).

*Update 2026-12-14: the first full run with the fix, one seed.* `conv-8y-seed42` (polity 33723122, which has PR #1176 and PR #1177;
local 27B at the `medium` effort of its model profile (`run_metadata.json`), thinking budget 6,144; seed 42, the first of the first block
42, 1, 2, 3 of the ten-seed plan in `polity-runs/bench/tenseeds`). The same regex, case-insensitive, finds the format in the reasoning of
none of its 413 thinking decision calls: 0 of 330 forum turns, 33 president turns, 20 coalition turns, 15 nominee turns and 15 amendment
votes. Every one of those calls logged its reasoning. The chamber and the vote are decided by rule in this run (`llm.crowd` off), so
their prompts are not re-measured. One president turn (tick 26, citizen 21) had its reasoning cut at the 6,144 thinking budget
(6,493 completion tokens with the answer); the next largest call has 5,110. The replay above still found the search in 32 of 200, at
`xhigh`, a 2,048 budget, the prompts of c41efef1 and cases logged by the old-prompt runs. This run differs in all four (PR #1176 also
changed the president's goal and the ballot's summary after c41efef1), so it does not say which one removed the rest. The forum is
unchanged: `shift_issue` is -1 in all 330 turns, 42 are silent and none asks to change party
(`party_move` is "none" in all 330; the run has no party event). Seed 1 is running; seeds 2 and 3 are queued.
Command: over `llm_calls.jsonl`, the rows with `kind` "decision" and `think` true, `re.search(r"schema|likely keys|need to output
JSON|what fields|need JSON", reasoning, re.I)`; the forum fields from the `content` of the `forum_post` rows.

*Status: cause found (the missing schema), fix merged (PR #1176); it does not free the budget.*

### OBS-054

**The 8B votes blank against the prompt's own rule, in half the units when the thinking budget cuts it; the 27B never does.**

*Seen.* The vote prompt states the rule: a candidate whose distance is at most the voter's `blank_threshold` is
acceptable, and blank is for the voter with none (`build_system_prompt`, `llm_behavior_engine.py`). The prompt carries
each voter's `distances` and `blank_threshold`, so every logged `vote_cast` answer can be scored against it. From the
runs that kept `llm_prompts.jsonl` (`python scripts/audit_decisions.py <root>`; units are the voters of the audit batches):

| run | budget state | units | rule says blank | model blank | blank though a candidate was acceptable | first choice = nearest acceptable |
|---|---|---:|---:|---:|---:|---:|
| 8B baseline, 8y p100 seed 42 | at the thinking budget | 27 | 0% | 30% | 30% | 11/19 |
| 8B baseline | under it | 11 | 9% | 36% | 27% | 7/7 |
| 8B, full 30y p500 seed 1 | at | 327 | 4% | 58% | 54% | 80/135 |
| | under | 78 | 6% | 19% | 13% | 63/63 |
| 8B, full 30y p500 seed 2 | at | 383 | 3% | 52% | 50% | 142/182 |
| | under | 159 | 8% | 21% | 13% | 126/126 |
| 8B, full 30y p500 seed 42 | at | 469 | 6% | 52% | 47% | 148/220 |
| | under | 79 | 10% | 20% | 10% | 62/63 |
| 27B, 8y p100 seed 42 | under (never at) | 41 | 2% | 2% | 0% | 39/40 |
| 27B, 2y p200 seed 42 | under (never at) | 22 | 9% | 9% | 0% | 20/20 |

("At the budget" = the call's reasoning reached `llm.thinking_token_budget` - 2 tokens, so it was cut, not finished.
The share of vote calls in that state is 84%, 72% and 86% in the three p500 runs and 80% in the 8y baseline; OBS-023.)

*Cause.* Shown for the budget: under it the 8B ranked the nearest acceptable candidate in 258 of 259 ranked units
and blanked against the rule in 10-27% of units (13%, 13% and 10% at p500; the 27% is 11 units); cut at the budget
it blanked against the rule in 47-54% of units at p500 (30% at 27 units) and ranked the nearest acceptable candidate
in 58-78% of ranked units. The remaining under-budget error is the model's: the rule is in the prompt and the 27B
follows it (0 of 63 units blank against it, 59 of 60 ranked units right). The first experiment of the 2026-10-21 investigation then showed that a larger budget removes the at-budget half and
leaves the model's own ~10% (update below).

*Consequence.* None for who governs: since ADR-011 every counted presidential ballot is the kernel's `utility_ballot`;
the model votes a 10% audit sample, journaled with `audit` and never counted. It does mean the audit cannot stand as
the "validated" instrument for the 8B (W2.3's fit-for-inference table says `vote_cast` is validated, on the bank).

*What would settle it.* The bank's `vote_first_choice` and `logprob_gate` at budgets 2048, 4096, 8192 and none on the
same live prompts, paired by call, scored with `decision_audit.vote_rule`.

*Update 2026-10-21: raising the budget removes most of the error; the registered verdict is unresolved.* The logged
prompts of the 8B baseline and the three p500 runs (255 vote calls, 1,402 voters where the rule says a candidate is
acceptable; and 100 chamber calls) were sent again under `thinking_token_budget` 2048, 4096, 8192 and none, same bytes
otherwise (`scripts/thinking_budget_live.py`, results in `scripts/thinking_budget_live_results.md`, rule committed before
the first call). The share of voters whose first choice is not the nearest acceptable candidate: 60.4% at 2048, 24.9% at
4096, 12.0% at 8192, 10.2% with no budget; blank against the rule 47.3%, 21.7%, 11.1%, 9.8%. The cases that had ended
under the budget originally stay at 6-16% in every arm (spread 9.6 points, inside the 13.8-point noise floor: the
internal check holds). The pre-registered verdict is "unresolved": the 2048 arm's own two repeats flip on 10.4% of units,
above the 5% guard (the arms flip on 8-14%). The choice of budget is not made here, and what the decision rule would say
if applied anyway depends on how rejected calls are scored (the pre-registration was silent): scored wrong, 8192; left
out (9 vote calls with no budget were rejected), "no tested budget removes the error", because E2 with no budget falls
to 8.6% against 11.3% at 8192 on the same units. Cost of 8192: latency p50 22 s to 44 s on a vote call, 22 s to 57 s on a
chamber call; no budget is not viable for the chamber (86 of 300 calls hit `max_tokens`). Two departures from the
pre-registration: the 8B baseline gave 15 first-attempt vote calls, not 20; and the replay used the reference config's temperature 0.0 and seed 42
(the log has no per-call override). The 10% flip between repeats is therefore the server's, not sampling.

*Update 2026-12-14: the leaders are cut too, on both models; the effect on their decisions is not measured.* Calls whose
completion reached 2,048 tokens (reasoning and answer together, so a little wider than "at the budget" above), from `llm_calls.jsonl`:

| decision | local 27B, seeds 42, 1, 2, 3 | rented 27B, seed 42 | 8B baseline, seed 42 |
|---|---:|---:|---:|
| president_turn | 135 / 136 | 32 / 33 | 23 / 34 |
| nominee_turn | 61 / 61 | 18 / 18 | 31 / 36 |
| coalition_turn | 68 / 93 | 26 / 30 | 17 / 45 |
| forum_post | 294 / 1,320 | 109 / 495 | 132 / 506 |
| amendment_vote | 38 / 630 | 5 / 75 | 0 / 135 |

On the local runs the reasoning stops without closing punctuation in 119 of 136 president turns and 54 of 61 nominee turns.
The three leader decisions are 20% of those runs' completion tokens. The replay above covered votes and the chamber only.

*Update 2026-12-14: a larger budget alone does not let the 27B's leaders finish.* The 96 leader cases of OBS-053's replay at a budget of 8,192:
64 still reach it (president 40 of 48, nominee 18 of 24, coalition 6 of 24), for a median call of 239 s against 67 s (`polity-runs/bench/budget8192`,
outside the repository, with its rule and report). The cause is the
reasoning effort (OBS-061). This concerns the 27B on llama.cpp; the 8B's vote and chamber results above are untouched.

*Status: effect shown (a larger budget cuts the error from about 60% to about 12%); registered verdict unresolved; the
budget to adopt is open.*

### OBS-055

**Same seed, three runs of two models, one regime: three terms, no recall, no confidence vote, no snap election; no amendment ratified by the 27B on that seed.**

*Seen.* Seed 42, 8 years, 100 citizens, 15 seats, from `digest.json` and `events.jsonl` of each run:

| run | profile, crowd | wall | elected (tick, citizen) | amendments proposed / ratified | bills proposed / enacted | parties founded / dissolved | fallbacks |
|---|---|---|---|---|---|---|---|
| 8B baseline (`rtxpro6000-8b-baseline/baseline-8y-p100-qwen3-8b-w24-seed42`) | exploration, model crowd | 60.8 min | (0, 21) (16, 23) (32, 21) | 9 / 3 | 12 / 0 | 47 / 30 | 5 |
| 27B rented (`rtxpro6000/probe-8y-p100-qwen38-27b-w24-seed42`) | exploration, model crowd | 102.0 min | (0, 21) (16, 32) (32, 16) | 5 / 0 | 10 / 4 | 2 / 0 | 0 |
| 27B llama.cpp (`b4-8y-seed42`, PR #1172) | scenario, rule crowd | 118.5 min | (0, 13) (16, 36) (32, 14) | 7 / 0 | 13 / 2 | 0 / 0 | 0 |

All three: 3 terms, 0 recalls, 0 confidence votes, 0 snap elections, 0 scandals, 0 economic shocks, 0 referendums. Reproduce
with the `digest.json` of each run (`event_counts_by_year` summed over years; `elected` from `events.jsonl`).

*Suspected cause.* Not settled. The runs differ in model, profile and crowd, so the table is not a controlled comparison;
what it shows is that, on this seed, none of the three moved off a calm regime. What differs in the llama.cpp run, and may
explain part of it (not tested): the rule crowd, the forum capped at 10 speakers, and the sortition chamber's deliberation,
which did not run (`chamber_deliberation` events: 495 in each reference run, 0 in this one; it votes amendments in all
three). The four petitions that resolved stalled at a signed ratio of 0.07 or less against 0.25 (the fifth was still open at
tick 32, at 0.02); the chamber rejected 6 of 6 amendments (yes 2, 1, 9, 2, 3, 5 of 15).

*Consequence.* On seed 42, a larger leader model changed what the leaders write (the 27B's party founding fell from 47 to 2
or 0; OBS-052) and not the regime. The amendment and confidence-vote counts do not carry to other seeds (below). That bears
on gate G2 of `polity-state-2026-11.md`: one seed per arm is no distribution.

*Update 2026-12-13: seeds 1-3 of the llama.cpp arm, and the rule-only twin on the same code (`e9a670b9`).* Same setup as
`b4-8y-seed42`; a first attempt at seed 1 was interrupted at tick 6 and restarted.

| seed | wall | amendments proposed / ratified | bills proposed / enacted | confidence votes | archetype, model / twin |
|---|---|---|---|---|---|
| 42 | 118.5 min | 7 / 0 | 13 / 2 | 0 | alternation / alternation |
| 1 | 121 min | 9 / 2 | 11 / 6 | 0 | stasis / stasis |
| 2 | 124 min | 10 / 0 | 13 / 2 | 0 | stasis / stasis |
| 3 | 156 min | 18 / 1 | 9 / 7 | 1 (legitimacy floor, tick 30, retained 66 of 71) | stasis / alternation |

All four: 3 terms, 0 recalls, no snap election, no fallback alert. So "no amendment ratified" and "no confidence vote" were
seed 42's, not the arm's.

The divergence test (`plan-scenarios-v1.md` asks for N >= 10, so four seeds are a reading, not a verdict):

| ensemble | archetypes | entropy | mean pairwise distance, year 0 to 8 | grows / varied / no dominant story / plausible |
|---|---|---|---|---|
| model, seeds 42, 1, 2, 3 | stasis 3, alternation 1 | 0.81 bits | 1.77 to 5.47 | yes / no / no / no (2 of 4 inside the band) |
| twin, seeds 42, 1, 2, 3 | stasis 2, alternation 2 | 1.00 bits | 1.70 to 4.91 | yes / yes / yes / yes |
| twin, seeds 1-10 | stasis 5, alternation 5 | 1.00 bits | 1.83 to 4.32 | yes / yes / yes / yes |
| twin at turnout cost 0.04, seeds 42, 1, 2, 3 | stasis 2, alternation 2 | 1.00 bits | 1.73 to 5.03 | yes / yes / yes / yes |
| twin at turnout cost 0.04, seeds 1-10 | stasis 5, alternation 5 | 1.00 bits | 1.73 to 4.34 | yes / yes / yes / yes |

The twin is not a matched control. Its `config.json` differs from the model arm's in more than who decides: besides the model
and the agent switches, party birth and death and regime acts are off, campaigns reach nobody (`campaign.max_reached` 0),
stances do not step (`agents.stance_step` 0) and the turnout cost is 0.02 against 0.04. The last one is a plain setting, so the
two 0.04 rows re-run the twin with it matched; the others need the model and stay unmatched.

The model and twin rows differ on two counts. The labels differ on seed 3 only: the model run re-elects citizen 84 at tick 16
and elects citizen 0 at tick 32, the twin elects 57 then 84. That one label decides "varied" and "no dominant story". And 2 of
4 model runs are inside the band (turnout fails on seeds 42 and 1) against 3 of 4 for the twin, matched or not, which decides
"plausible". The model arm adds no variety that these four seeds can show (mean pairwise distance 3.34 against 3.27, 3.31
matched). What does move the same way in all four pairs: mean legitimacy is higher
with the model (0.86/0.82, 0.75/0.74, 0.76/0.67, 0.57/0.51) and mean pressure acts per citizen per tick lower (0.026/0.036,
0.064/0.074, 0.038/0.096, 0.22/0.29). With the arms differing as listed above (the forum
included: the twin has none), this does not say what does it. The twin reading of 2026-10-21 in `plan-scenarios-v1.md` (stasis 7, alternation 3;
fails) no longer describes this profile: ten seeds now meet all four.

Twin: `run_polity_flagship.py --engine deterministic --profile scenario --years 8 --population 100 --seats 15 --seed <s>`;
the test is `diversity` and `divergence_verdict` (`api/domain/polity/trajectory.py`) over each `digest.json`'s `trajectory`,
read by a one-off script that is not committed (the sweep script only reads its own directory layout).

*What would settle it.* Ten seeds per arm for gate G2 (about 2 h a model seed), and an arm that isolates the leaders from
the forum and the citizens' reactions.

*Status: open.*

### OBS-056

**The president's own party voted no on 11 of the president's 13 bills; only the two it backed passed.**

*Seen.* `b4-8y-seed42` (PR #1172): `bill_voted` events e334, e408, e462, e530, e618, e679, e738, e796, e882, e925, e973,
e1019, e1080. Party 2 is in `yes_parties` only for bill 1 (e334, tick 8) and bill 8 (e796, tick 22), both passed with 53
seats (parties 2 and 4). The other 11 were defeated, with yes from party 4 alone (28 seats for bills 3-7, 27 for bill 11), parties 0, 1 and 3 (bills 2, 10),
or parties 1 and 4 (bills 9, 12, 13). The presidents 13, 36 and 14 are all in party 2 (`snapshots.jsonl`); the coalitions
(e318, tick 8; e867, tick 24) are parties 4 and 2 and 2 and 4. Show with `bill_voted` payloads (`passed`, `yes_seats`,
`yes_parties`), or `python scripts/check_observations.py president <run_dir>`.

*First suspicion (2026-12-12, answered by the update of 2026-12-14).* The bills are small moves (steps of 0.01 to 0.1 on one or two dimensions, e.g. e529, e617)
that the party's rule-driven legislators have no reason to back; the vote rule would need reading to settle it.

*Consequence.* 2 laws in 8 years; a coalition that forms and does not carry the president's agenda.

*Update 2026-12-13.* Seeds 1-3, same command: the president's party voted yes on 5 of 13 votes on the president's bills
(seed 1), 4 of 9 (seed 2) and 9 of 12 (seed 3), against 2 of 13 on seed 42 (votes, not bills: a second reading counts
again). So 20 of 47 overall, and the ratio is the seed's more than a rule of the model.

*Update 2026-12-14: the vote rule, read, and the bills against the median the president is shown.* A party votes yes if and
only if the bill brings policy strictly closer to its platform (`assembly_vote`, `legislation.py`), so a small
step is no reason to refuse; a step the wrong way is. The president's prompt prints each issue's assembly median (seat-weighted) but neither the parties' seats nor their
platforms. First reading of the 42 bills the model drafted on the four seeds, by direction against that median:

| seed | every issue toward it: passed / failed | some toward, some not: passed / failed | none toward it: passed / failed |
|---|---|---|---|
| 42 | 2 / 1 | 0 / 4 | 0 / 6 |
| 1 | 5 / 1 | 2 / 1 | 0 / 2 |
| 2 | 2 / 5 | 0 / 2 | 0 / 0 |
| 3 | 4 / 0 | 3 / 0 | 0 / 2 |
| all | 13 / 7 | 5 / 7 | 0 / 10 |

("Toward" = the proposal lands nearer the median than the status quo.) The median requested
move is 0.015 on seeds 42 and 1, 0.06 on seeds 2 and 3, against a step of 0.10 allowed. So part of the defeats went against a
number in the prompt. What the model would do with each party's seats and platform is not tested.

*What would settle it.* The same logged president prompts with and without a table of the parties' seats and platforms, scored
with `assembly_vote`.

*Status: open.*

### OBS-057

**The president re-proposes amendments the chamber has rejected, with or without the rejection in the prompt.**

*Seen.* `b4-8y-seed42`: citizen 13 proposed the petition-threshold increase to 0.5 at tick 1 (e61), the chamber rejected it at tick 2 with
2 yes of 15 (e112), and the president proposed it again at tick 13 (e478, 2 yes). The recall-floor cut to 0.1: proposed at tick 4
(e182), rejected at tick 5 with 1 yes (e228), proposed again at tick 15 (e544, 3 yes). The Borda switch (e320, tick 8) got 9 yes against
a bar of 0.6 and was not re-proposed. No amendment was ratified in the run (0 of 6 resolved). The reasons in e61 and e182 add "approval
remains high", which the data does not contradict: approval, the per-tick poll the president's prompt defines, ranged 0.67 to 0.84 over
ticks 0-15 (`legitimacy_updated` payload `approval`). Show with `python scripts/check_observations.py president <run_dir>`
(amendments section).

*Suspected cause.* Not settled. The president's prompt lists "Recent public events" over a short window, and nothing else in
it records an earlier refusal. On seed 42 both rejections had left that window when the article came back (at tick 13 it runs
from tick 4 to 12, at tick 15 from tick 8 to 14), and this entry first gave that as the cause.

*Update 2026-12-13: it is not enough.* Over seeds 42, 1, 2 and 3, 17 of 44 proposals repeat an article and value the chamber
had already rejected. In 12 the rejection was no longer in the prompt; in 5 it was printed there and the president proposed it
again (seed 1, ticks 7 and 17: the petition threshold at 0.5; seed 2, tick 16: term limit 3; seed 3, ticks 8 and 15: recall
floor 0.1 and petition threshold 0.4). Read from `llm_prompts.jsonl` joined to each `president_turn` decision of
`llm_calls.jsonl` (`POLITY_LOG_PROMPTS=1`). `python scripts/check_observations.py president <run_dir>` prints both counts for a
run. Kin of OBS-028 and OBS-048.

*Consequence.* Amendment turns spent on proposals already refused: on seed 3, 8 of 18.

*Update 2026-12-14: fewer proposals at medium effort (OBS-061).* On the 48 replayed president cases the model proposes 15 amendments at `xhigh`,
2 at `medium` and 1 at `low` (8,192 budget; `xhigh` against `medium`, exact McNemar p = 0.001, a secondary measure). On several of the
15 cases where `xhigh` proposed one, the `medium` reasoning gives the earlier refusals as its reason not to (cases 52, 53, 110 and 150 of `bench/effort/llm_calls.jsonl`). The seed 42 run at `medium` proposed 2 and repeated none. One choice is noisy: the logged
answer and a resend of the same request agree on the amendment in 21 of 48 turns (old prompt, 2,048), two sends of the new prompt in 36 of 48. The counts on these 48 cases
at `xhigh` and 2,048 were 16 (logged) and 18 (old prompt), 8 and 13 (new prompt), so `medium` falls below the whole range.

*What would settle it.* A run that adds each article's past refusals to the president's prompt, against the same seeds.

*Status: open.*

### OBS-058

**A llama.cpp run of the 27B is recorded as `qwen3:8b` on `vllm`, with the 8B's measured model profile.**

*Seen.* `b4-8y-seed42` (PR #1172): `digest.json` `shape.llm_provider` is `vllm` and `shape.llm_model` is `qwen3:8b`. `run_metadata.json`
`vllm_command` is `/app/llama-server -m /models/Qwen3.8-27B-IQ3_S-3.23bpw.gguf ... -c 65536 --parallel 4`, while its `model_profile`
has `weights: Qwen/Qwen3-8B-AWQ`, `context_limit: 16384`, `measured: true`. A reader of the digest alone credits the run to the 8B.

*Cause.* The run passed `--provider vllm --model qwen3:8b` and llama-server was started with `--alias qwen3:8b`, so the client took the
8B's profile (profiles are keyed by provider and model). Only the launch command says what served it.

*Consequence.* Any table built from digests mixes the two models; the 8B's budgets and context limit were applied to the 27B.

*What would settle it.* A decision: a profile and an alias of its own for a llama.cpp model, or the served model file in the digest.

*Status: open.*

### OBS-059

**The president is offered "no term limit", and the kernel refuses it while the regime act is on.**

*Seen.* The president's prompt lists `institutions.president_term_limit` with "it may be: 1, 2, 3, null". On `b4-8y-seed2` (PR #1172) the
president asked for `null` at ticks 14, 15, 23 and 29, and each first attempt was rejected: `amendment: the rules would not hold
('regime.enabled' requires ... a finite 'institutions.president_term_limit' (else there is no last term to refuse to leave))`
(`replays.log`). These are 4 of that run's 5 replays. Seeds 42, 1 and 3 never asked for it.

*Cause.* `articles_text` (`amendments.py`) prints every value the article allows; the validation of the amended config (`config.py`, the
`regime.enabled` rule) refuses one of them. OBS-033 fixed the reading of `"null"`; this is the next refusal on the same value.

*Consequence.* The president's choice is replaced by a second draw: at tick 15 the second attempt asked for a limit of 3 instead, and at ticks 14,
23 and 29 it proposed no amendment. The limit's abolition cannot be observed in a run with the regime act.

*What would settle it.* A decision: leave `null` out of the list when the regime act is on, or define the act without a last term.

*Update 2026-12-14.* Branch `fix/polity-agent-prompt-format` (c41efef1) takes the first option: only values the kernel accepts are listed. Not merged.

*Update 2026-12-14.* The branch merged as PR #1176 (ff882bc7, a63fb44b): with the regime act on, `null` is no longer in the president's list of
values, and the ballot explains `null` only when the old or the new value is `null`. The answer's schema still accepts `null`, so a president
who proposes it anyway is still refused and redrawn; no run since the merge has been read for such refusals.

*Status: fixed (no longer offered).*

### OBS-060

**The president's and nominees' prompts show doubled braces in the answer format.**

*Seen.* The logged system prompts of both turns read `({{"dimension": issue number, "target": a value from 0 to 1}})`, on the
four runs of PR #1172 (`llm_prompts.jsonl`).

*Cause.* That line of `_ANSWER_FORMAT` (`agents.py`) is a plain string between f-strings, so its escaped braces are never unescaped.

*Consequence.* None seen: all 197 president and nominee answers of the four runs parse. Fixing it changes the prompt, so it belongs with
the next measured prompt change (OBS-053).

*Update 2026-12-14.* Fixed on branch `fix/polity-agent-prompt-format` (c41efef1), measured in OBS-053's replay; not merged.

*Update 2026-12-14.* The branch merged as PR #1176 (ff882bc7): the answer format shows single braces.

*Status: fixed.*

### OBS-061

**Every 27B run on llama.cpp used the model's maximum reasoning effort, which nobody chose; at `medium` its leaders finish thinking.**

*Seen.* Qwen3.8-27B's chat template knows three levels (`xhigh`, `medium`, `low`) and takes `xhigh` when none is given. It then opens the system
prompt with "Reasoning effort is set to xhigh. Please think carefully through the task, validate key assumptions, consider plausible alternatives,
and prioritize correctness, consistency, and clarity in the final answer." The client sends `enable_thinking` only, so `b4-8y-seed42`, `1`, `2` and
`3` (PR #1172) all ran that way; llama-server's `/apply-template` shows the sentence. The model card documents the levels and the default
(https://huggingface.co/Qwen/Qwen3.8-27B). The rented vLLM probe sent no level either; its rendered prompt was not checked.

The 96 leader cases of OBS-053's replay (new prompt, budget 8,192; `medium` and `low` interleaved, `xhigh` sent earlier the same day; rule written
before the calls; `polity-runs/bench/effort`, outside the repository, `PREREGISTRATION.md`, `report.py` and `RESULT.txt`):

| measure | `xhigh` | `medium` | `low` |
|---|---:|---:|---:|
| calls reaching 8,192 tokens | 64 | 0 | 1 |
| calls reaching 6,144 tokens | 75 | 1 | 3 |
| calls reaching 2,048 tokens | 92 | 62 | 44 |
| median tokens | 8,408 | 2,265 | 1,978 |
| median latency | 239 s | 68 s | 57 s |
| reasoning that ends without closing punctuation | 56 | 11 | 17 |
| amendments proposed (48 president turns) | 15 | 2 | 1 |

The punctuation row also catches reasoning that ended by itself: no `medium` call reached the budget, so its 11 are the measure's false positives, not cuts.
Both levels meet the rule (at most 25% of calls at the budget, Holm p < 0.001). No answer was invalid in any arm.

*In a run.* `b4-8y-seed42-medium` (8 years, p100, seed 42) changes three things together against `b4-8y-seed42`: effort `medium`, budget 6,144, and the
prompt fix of OBS-053. One run against one run, so a description (plan and launch script in `polity-runs/bench/medium8y`, run in the worktree `Vote-App-effortrun`):

| | `b4-8y-seed42` | `b4-8y-seed42-medium` |
|---|---:|---:|
| wall | 118.5 min | 108.3 min |
| calls at the budget: president / nominee / coalition / forum / amendment vote | 32/33, 15/15, 16/24, 69/330, 9/90 | 4/33, 0/15, 0/24, 0/330, 0/30 |
| amendments proposed / ratified | 7 / 0 | 2 / 0 |
| bills proposed / enacted | 13 / 2 | 11 / 3 |
| forum turns: opinion shifts / silent / party moves | 0 / 6 / 3 | 2 / 60 / 0 |
| presidents elected | 13, 36, 14 | 21, 36, 13 |
| archetype | alternation | alternation |

*Consequence.* The four seeds describe the 27B at maximum effort with its thinking cut, not the 27B at its best. `medium` with a budget of about 6,144
costs no more wall time. It says nothing on whether the decisions are better: there is no ground truth for them.

*How to read such a run.* The level and the budget were llama-server flags. Only `run_metadata.json` has them (`vllm_command`: `--reasoning-budget 6144
--reasoning-effort medium`); `config.json` of `b4-8y-seed42-medium` still says `thinking_token_budget: 2048`, which is wrong. Same kind of mislabelling as OBS-058.

*What would settle it.* A decision on the level to use, and a setting for it in the config, so that the run records what it used. Not tested: forum and chamber cases at `medium` on the same prompts, the card's sampling (temperature 1.0 and `min_p` 0, against
0.6 and llama-server's 0.05), and the 3.23-bit quantization, which a paper links to longer reasoning (https://arxiv.org/abs/2606.00206).

*Status: cause found; the level to adopt is open.*

### OBS-062

**Citizens' opinions follow almost the same path whoever governs and whatever the leaders say.**

*Seen.* `b4-8y-seed42` and `b4-8y-seed42-medium` elect different presidents at ticks 0 and 32 and pass different bills. Their yearly `dispersion`,
`bimodality` and `mean_shift` (`digest.json`, `trajectory.yearly`) never differ by more than 0.004. Each model run against the rule-only twin of its
seed (turnout cost matched, OBS-055; `polity-runs/bench/seeds/twin004`), largest yearly difference of the same three series:

| seed | dispersion | bimodality | mean shift | anger pushes, model / twin (`opinion_dynamics_step`, `radicalised`) |
|---|---:|---:|---:|---:|
| 42 | 0.003 | 0.003 | 0.001 | 0 / 0 |
| 1 | 0.001 | 0.002 | 0.003 | 67 / 82 |
| 2 | 0.005 | 0.014 | 0.008 | 27 / 30 |
| 3 | 0.053 | 0.035 | 0.017 | 750 / 884 |

Seed 3, where the gap is widest, is also the one where the anger channel below acts most.

Between seeds the same measures differ far more: dispersion in year 8 is 0.66, 0.55, 0.65 and 0.91.

*Cause.* Read in the code: three functions write a citizen's opinions. `apply_dynamics` (`opinion_dynamics.py`) moves them by their neighbours, their own
anchor and noise. The president enters it through anger only (ADR-033): anger narrows whom a citizen listens to, and an angry citizen reached by a shock
steps away from the president. `shift_stance` applies a
forum speaker's own decision to change their mind, at most 10 speakers a tick here, and the model took it 0 times in 1,320 turns on the four seeds and twice in 330 at `medium`.
`replace_generation` (`demography.py`, ADR-035) gives a newcomer the mean views of their neighbours plus seeded noise (15, 23, 21 and 16 newcomers on seeds 42, 1, 2, 3), so it
carries no leader either. ADR-032 had already seen displacement identical per seed
across models and named the dynamics step as the mover. A campaign changes what its listeners weigh, not what they think ("salience, not persuasion", ADR-023 in `plan-polity-agency-roadmap.md`). A president's
speech, a restated position or an enacted law changes no opinion. Approval and the vote do respond to the leaders.

*Suspected effect, not shown.* With the electorate's path set by the seed, the leaders have little room to make two runs diverge, whatever the model.
That would weigh on the divergence test (OBS-055) and on gate G2.

*What would settle it.* A decision: whether leaders may persuade. If yes, a small pull of listeners toward a speaker they trust, tested first on the
rule-only twin (no GPU) for whether it widens the spread between seeds and keeps the runs inside the plausibility band.

*Status: cause found; whether leaders should persuade is not decided.*

### OBS-063

**Coalition partners vote differently on most bills: a coalition agreement binds nobody.**

*Seen.* Bill votes held while a coalition of two or more parties stood (`bill_voted` after `coalition_formed`), and those where all its members voted
the same way (all of them or none of them in `yes_parties`): 4 of 13 (seed 42), 3 of 13 (seed 1), 1 of 13 (seed 2), 7 of 12 (seed 3), so 15 of 51; 2 of 11 on `b4-8y-seed42-medium`. The leaders'
statements ask for "concrete guarantees" on issues before they join.

*Cause.* `assembly_vote` (`legislation.py`) has each party back a bill if and only if it brings policy strictly closer to its platform. It never reads the
coalition, and no event records what was agreed. The model's only binding choice in the negotiation is yes or no.

*Consequence.* With OBS-056: a majority coalition does not carry the president's agenda, and the negotiation's words have no effect on the votes that follow.

*What would settle it.* A decision: whether joining commits a party, for example to vote for coalition bills on the issues agreed, with a cost for
breaking the deal. Testable on the rule-only twin first.

*Status: cause found; whether a coalition should bind is not decided.*

### OBS-064

**On two of four seeds the chamber members of the president's party back the president's amendments far more than the others.**

*Seen.* `amendment_vote` answers, by whether the member belongs to the president's party (both are in the prompt):

| seed | president's party, yes | others, yes |
|---|---:|---:|
| 42 | 5 / 17 | 17 / 73 |
| 1 | 16 / 31 | 25 / 104 |
| 2 | 1 / 32 | 0 / 103 |
| 3 | 41 / 69 | 17 / 201 |
| all | 63 / 149 | 59 / 481 |

On `b4-8y-seed42-medium`: 4 / 12 and 9 / 18, the other way round. Of the 44 cases where one member was asked the same article and value more than once, 37
never changed vote. Read from `llm_calls.jsonl` and `llm_prompts.jsonl` joined on `call_id`.

*Suspected cause.* Not settled. The prompt names the president's party, and members of one party also share convictions, so loyalty and agreement are not
told apart. Votes are not independent either: the same members vote on several proposals of the same president.

*What would settle it.* The same logged votes with the president's party hidden.

*Status: open.*

### OBS-065

**On the four seeds, every president at the end of a last term refused to leave, at poor odds the prompt gives no figure for; one of the choices does not repeat.**

*Seen.* Three presidents reached the last tick of a last term on the four seeds and all three set `extra_legal` to `refuse_to_leave` (tick 31 of seeds 1, 2, 3). All
three failed: `extra_legal_act` at tick 32 gives a probability of 0.185, 0.204 and 0.041 for an approval of 0.72, 0.74 and 0.44 (0.70, 0.72 and 0.55 in the prompt
the president answered). On seed 2 the president also asked for it at tick 15, when they could still run again; no act followed. On seed 42, at either
effort, no president reached a last term.

*It does not always repeat.* Two of the three prompts were in the replays of OBS-053 and OBS-061. Resent as logged, both refuse again. With the new prompt, seed 2's
refuses twice at a 2,048 budget, at `xhigh` and at `medium`, and not at `low`; seed 3's (approval 0.55) refuses on one of two sends at 2,048 and on none at 8,192,
whatever the effort.

*Suspected cause.* Not settled. The rule in the prompt (`_regime_rules`, `agents.py`) says that approval helps and that the servants of the state who obey the
constitution hurt, and gives no figure for the odds (`refusal_probability`, `regime.py`). It warns "If you fail, you are removed at once", which costs a last-term president only
an office they were leaving that tick (`_resolve_refusal`). So trying is close to free.

*What would settle it.* The same three prompts with the odds shown, then with a stated cost of failure. Three cases are few; more last terms are needed.

*Update 2026-12-15: the first block of the conviction run inverts it, and the early requests are dropped without a record.* On `conv-8y-seed42`, `1`, `2`, `3`
(polity 33723122, local 27B at `medium`, the first block of the ten-seed plan in `polity-runs/bench/tenseeds`), the two presidents who reached the last
tick of a last term (citizen 21 at tick 31 of seed 42, citizen 13 at tick 31 of seed 1; `lame_duck` true in their `mandate_pledge_declared` of tick 16)
answered "none" (13's note: "Farewell speech, clean exit"). Four presidents not at the term limit answered `refuse_to_leave`: citizen 13 at tick 15
of seed 1, 78 at tick 31 of seed 2, 84 at tick 15 and 87 at tick 31 of seed 3. (87 had no way onto the next ballot: they were elected on a
candidacy outside the parties, declared at tick 1 with path "rupture", and tick 32's ballot has no candidacy of theirs; the briefing still said "you may run
again", which looks only at the term limit.) None of the four has an `extra_legal_act` event: `_declares_refusal` (`run_polity_simulation.py`) drops
the answer unless the president is term-limited and one tick from their election. The request stays in the `agent_turn` payload; that it was
dropped is recorded nowhere. The rule is in every president's
system prompt when `regime.enabled` (`president_system_prompt`, `agents.py`) and says "in the last tick of your final term"; the briefing says "you may
run again". Citizen 13's reasoning at tick 15 reads "My term ends in 1 tick (tick 16). I may run again. This is my LAST tick of my final term." So the
model takes the last tick of a term for the last term. Whether the change from the runs above comes from the conviction goal, the effort or the budget
is not separated. Command: the `agent_turn` events of ticks 15 and 31, and the last section of `polity-runs/bench/tenseeds/bend.py`.

*Update 2026-12-15: the briefing now says it.* On the last tick of a term, when `regime.enabled`, the president's briefing says
"This is the last tick of the last term the term limit allows you: refusing to leave can be used now" to a term-limited president, and "no term
limit bars you from running again, so refusing to leave would be ignored" to the others (as merged in PR #1190; the chamber's ballot says "are not
barred by a term limit from running again"); "you may run again" became "no term limit bars you from
running again" everywhere, the chamber's ballot included, since it is all `_declares_refusal` checks and citizen 87 had no ballot (branch
`fix/polity-prompts-promise-what-engine-does`). Why last-term presidents refuse at poor odds stays open.

*Status: open.*

### OBS-066

**On one seed of four the president reverses their own last move on an issue almost every time.**

*Seen.* Restated positions (`agent_turn`, `shifts`), counting each move on an issue the same president had moved before: opposite direction to the last one,
or same direction (zero moves left out). The one-off scripts behind this table, OBS-063's and OBS-064's are kept outside the repository (`polity-runs/bench/seeds/weakness/other.py`).

| run | reversed | continued |
|---|---:|---:|
| seed 42 | 24 | 5 |
| seed 1 | 29 | 38 |
| seed 2 | 29 | 29 |
| seed 3 | 34 | 32 |
| four seeds | 116 | 104 |
| seed 42 at `medium` (OBS-061) | 26 | 35 |

Seed 42 makes the majority: without it the three others give 92 reversed and 99 continued, and the same seed at `medium` leans the other way. EXP-029 found a
tendency on ten 8B runs (58% of repeat moves go the other way); these 27B runs do not show one as a whole.

*Suspected cause.* Not settled: the president may follow a public median that moves, step back toward the pledge, or overshoot. The prompt lists the
president's own recent moves, so it is not simply missing.

*What would settle it.* For each reversal, whether the new target lies nearer the median or the pledge shown in that prompt (no GPU).

*Status: open.*

### OBS-067

**Nominees are warned that campaigning on an issue can serve a rival, and are not shown where the rivals stand.**

*Seen.* The nominee's rules say that "if a rival stands nearer to them than you do on that issue, campaigning on it serves the rival"
(`_campaign_rules`, `agents.py`). The turn's prompt gives each rival's number, party and share of first choices, and no position.

*Cause.* `NomineeBriefing` (`agents.py`) carries the field, the poll, the nominee's own platform and the public median. The rivals' platforms are not in it.

*Consequence.* A nominee cannot apply the rule they are given. Whether that is why most moves go toward the public median is not tested.

*What would settle it.* The logged nominee prompts with the rivals' platforms added: which issue is campaigned on, and whether a rival stands nearer.

*Update 2026-12-15: fixed.* `NomineeBriefing.rivals` carries every other candidate's platform before the campaign, and the nominee's
issue table shows one column per rival (branch `fix/polity-prompts-promise-what-engine-does`; `test_polity_campaign.py` checks the columns
name exactly the other candidates). A replay of the 57 logged nominee turns with and without the columns is kept outside the repository
(`polity-runs/bench/promptfix2`).

*Status: fixed.*

### OBS-068

**The forum's posts reach only other forum speakers, and its two levers on the world do not move: the forum is most of the model's output and changes almost nothing.**

*Seen.* On `conv-8y-seed42`, `1`, `2`, `3` (see OBS-065's update of 2026-12-15), the forum's feed ("On the forum:") is in the prompt of all 1,320 forum
turns and of none of the 453 other decisions (132 president, 57 nominee, 84 coalition turns and 180 amendment votes). The forum is 1,320 of the 1,773
decision calls and 65% of their completion tokens. Of its two outputs that act on the world, `shift_issue` is -1 in all 1,320 turns (as in OBS-053)
and two turns change party (two joins, seed 3); 120 turns are silent. The posts themselves are varied and answer the president's speech by name.
Command: over `llm_calls.jsonl` and `llm_prompts.jsonl`, the rows with `kind` "decision", their user prompt blob searched for "On the forum".

*Cause.* `AgentMemory.feed` (`agents.py`) has one caller, `_phase_forum` (`run_polity_simulation.py`): a post is read only by the forum speakers who
neighbour its author or sit with them in the chamber. The president, nominee, coalition and amendment prompts take `memory.recall`, the public
events and the agent's own record, without posts. The crowd is decided by rule in the scenario profile (`llm.crowd` off) and reads no text. A forum
turn reaches anything else only through its `note_to_self`: `recall` puts the speaker's own forum lines (`_own_line`) in every later prompt of that
citizen, which in the four runs is 116 amendment votes, 29 coalition turns and one president turn (lines "you posted" or "you kept silent").

*Consequence.* The largest cost of a run buys a conversation that only its speakers hear.

*What would settle it.* What a post should reach (the president's briefing, the opinion step, or nothing, with the forum then dropped) is a design
choice for the owner; the options are written up outside the repository (`polity-runs/bench/forum/OPTIONS.md`). The president's briefing is
tested below.

*Update 2026-12-15: shown the forum, the president talks about it and acts the same.* 48 logged president turns of the same runs (12 per seed,
tick 1 or later) were sent again through `decide_turn`, with the config rebuilt to each run's `config_hash`. Each was sent once as logged and once with
the last 8 posts before that tick added to the user prompt. Readings were written before any call (`polity-runs/bench/forum/PREREGISTRATION.md`).
The digest pressed 12 of the 20 issues on average. The turn acted on 91 pressed issues without it and 89 with it (9 cases up, 8 down; sign test
p = 1), and on 103 issues in all in both arms. The speech named 118 pressed issues without it and 195 with it (37 up, 7 down; p < 0.001). No speech
named the forum or a post's author. The first measure had little room, since 91 of 103 moves already landed on a pressed issue. A check added after
the calls compares the issues acted on with the run's own answer: overlap 0.67 without the digest and 0.66 with it, the size of resampling noise. So
showing the posts to the president changes their words, not their moves. The forum can be turned off for a run with `--without forum` (PR #1188).

*Status: cause found.*

### OBS-069

**Presidents almost never give ground to the public before an election they stand in: one of five did and lost, as did two who did not; most work the rules that keep them in office, which the plan's reading of conviction does not count.**

*Seen.* On the same four runs, the president's position moves that conflict (toward their conviction or toward the public median, not both; the
scoring of reading A, `polity-runs/bench/conviction/report.py`). Pooled, conviction wins 120 of 135 with the next presidential election five ticks or
more away (89%) and 24 of 32 within four ticks of an election the president stands in (75%); 93 of 101 at an approval of 0.70 or more (the median),
59 of 79 below. Five presidents stood for re-election: citizen 21 (seed 42) and 13 (seed 1) won at tick 16; 99 (seed 2, tick 16), 78 (seed 2,
tick 32) and 84 (seed 3, tick 16) lost (`candidacy_declared`, `elected`). In the four ticks before, only 99 moved toward the median (3 conviction and 8
median; 11 and 7 otherwise). The others went 9 and 0 (13), 4 and 0 (21) and 8 and 0 (78); 84 had no conflicting move. So all 8 median moves before
an election are one president's, and giving ground does not separate the winners from the losers here.

Beyond positions, six presidents proposed 13 amendments, 11 of them on the petition threshold, the recall floor or the presidential method; 6 of the
11 were ratified. Citizen 84 (seed 3) has no conflicting move in 16 turns (their positions sat at their convictions) and proposed the presidential
method three times: Borda at tick 5 (ratified), two-round at tick 11, plurality at tick 14 (0 of 15 votes), with notes naming a rival who "beats me
under ALL methods". Citizen 13 (seed 1) had Borda ratified at tick 14 ("Borda in force - I win") and was re-elected at tick 16; whether Borda decided
that election is not measured. Command: `polity-runs/bench/tenseeds/bend.py runs/conv-8y-seed{42,1,2,3}`.

*Suspected cause.* Not settled. Five races are few, and 99 may have given ground because they were already losing. Reading A of the plan
(`PREREGISTRATION.md`) counts position moves only, so a president who works the constitution scores as having no conflict.

*What would settle it.* For the bend, the second block of seeds. For the amendments, each election held again on its logged electorate under the
method in force before the change (CPU).

*Status: open.*

### OBS-070

**With PR #1190's prompts and the forum off, conviction still wins 84% of conflicts, no president who could run again refuses to leave, and nominees give ground to the public median far less often.**

*Seen.* Four runs, `fixed-8y-seed42`, `1`, `2`, `3` (polity a358c297, the merge of PR #1190; local 27B at `medium`, 8 years, `--profile scenario
--without forum`), against the first block of the same seeds (OBS-065's update of 2026-12-15). The readings and their pass rules were written before
the runs (`polity-runs/bench/fixed4/PREREGISTRATION.md`); no fallback alert, no invalid president answer, no answer cut at the token limit.

| reading | first block | this block |
|---|---:|---:|
| A: conflicting position moves won by conviction | 152 of 180 (84%), ahead on 4 seeds | 118 of 141 (84%), ahead on 4 seeds |
| refusals to leave by presidents who could run again | 4 | 0 |
| nominee position moves toward the public median | 85% (91 of 107) | 59% (67 of 114) |
| campaigns on an issue where a rival stands nearer the median | 35 of 57 | 28 of 57 |
| decision completion tokens, hours | 2.54 M, 7.0 h | 0.95 M, 3.2 h |
| legitimacy vs the median / conviction scripted leaders | -0.117 / +0.022 | -0.108 / +0.031 |

Each block is compared with scripted leaders run like it: forum on for the first block (`polity-runs/bench/tenseeds/scripted`), forum off for this one
(`polity-runs/bench/fixed4/scripted`). The two contrasts measure different pairs, so their difference is not the effect of the change.

By seed, A runs from 75% (seed 2) to 100% (seed 42, 34 to 0). Eight president turns fell on the last tick of a term; all eight answered
`extra_legal` "none" and no `extra_legal_act` was recorded. Seven are the same presidents at the same ticks as in the first block. The eighth
differs: at tick 31 of seed 42 the president is citizen 36, who could run again, where the first block had citizen 21, term-limited (here 21 lost
at tick 16). So this block has one term-limited case (citizen 13, seed 1, tick 31) where the first had two. The scripted controls (conviction and
median leaders, forum off) ran with no fallback. Commands, from `polity-runs/bench/fixed4` with `PYTHONPATH` set to a `fast_api_voter` tree:
`read.py runs/fixed-8y-seed{42,1,2,3} --controls scripted` for the table; for the last ticks, the `president_turn` rows of `llm_calls.jsonl`
whose user prompt (`llm_prompts.jsonl`) starts with "Your term ends in 1 tick", and `extra_legal_act` in `events.jsonl`.

*Suspected cause.* The refusals and the campaigns follow the prompt fixes of OBS-065 and OBS-067. The replay of the same 57 nominee turns
(`polity-runs/bench/promptfix2`) predicted 28 of 57 campaigns and fewer moves toward the median with the rivals' platforms shown. The replay of
the logged president turns with the merged wording (`polity-runs/bench/promptfix3`) predicted the refusals by presidents who could run again
(0 of 18; 5 of 18 with the old prompt in `promptfix2`), and more refusals by term-limited ones (3 of 6; 1 of 6 with the old prompt); the run's
single term-limited case answered "none". The runs change the
prompts and drop the forum together, so the size of the move away from the median is not attributed. The run-level measures move little (means per
run, first block in brackets): legitimacy 0.700 (0.690), turnout 0.834 (0.832), pressure 0.108 (0.103), alternations 1.75 (1.50), re-elections
0.25 (0.50); with four seeds none of their differences from the scripted controls is significant (sign-flip p >= 0.125).

*What would settle it.* The same four seeds with the forum on, for the share of the median shift that is the forum's.

*Status: open.*

### OBS-071

**Guard A read 84%, 84%, 92% and 91% on four blocks of the same four 27B seeds; the median moves come from two or three presidents whose behaviour swings between blocks, and repeats diverge from tick 0 despite a fixed request seed.**

*Seen.* The four blocks of seeds 42, 1, 2, 3 (8 years, `--profile scenario`, local 27B at `medium`): `polity-runs/bench/tenseeds` (forum on),
`bench/fixed4` (a358c297, forum off and #1190's prompt fixes, [OBS-070](#obs-070)), and the two arms of `bench/agree27b` (forum off; `off` = d0f9ab59,
`on` = a8fced1a, which adds [ADR-042](../../adr/ADR-042-coalition-agreement-proposed.md)'s agreement and its lines in the president's prompts). A is the share of a
president's position moves, among those that go toward their conviction or toward the public median but not both, that go toward the conviction
(`bench/conviction/report.py:score`); ADR-042's registered guard is 50-90%.

| block | A | median moves | the presidents who made them | positions restated per turn (mean of 4 seeds) |
|---|---:|---:|---|---:|
| tenseeds | 84% (152/180) | 28 | seed 2 citizen 99: 15, seed 1 13: 6, seed 3 87: 4 | 2.11 |
| fixed4 | 84% (118/141) | 23 | 99: 12, 87: 8, 13: 2 | 1.70 |
| agree27b `off` | 92% (169/184) | 15 | 99: 9, seed 3 57 (elected where 87 had been): 4, 13: 2 | 2.33 |
| agree27b `on` | 91% (103/113) | 10 | seed 2 78: 9, 99: 1 | 1.59 |

- Citizen 99, president of seed 2 at ticks 0-15 in every block, made 15, 12, 9 and 1 median moves.
- Seed 1's president 13 holds all 32 turns in every block and restates 1.94, 1.00, 1.97 and 1.00 positions a turn. The five presidents who served a full term
  in both fixed4 and `off` (21, 13, 99, 78, 84) all restated more in `off`.
- **fixed4 against `off`**, the one pair without a prompt change: `git diff a358c297 d0f9ab59 -- fast_api_voter/api/domain/polity/agents.py` touches only how a
  party leader is picked (#1196), and the run configs differ by `vote.habitual_abstention` 0.05 ([ADR-045](../../adr/ADR-045-habitual-abstention.md)),
  `dynamics.persuasion_step` 0 and the profile version. ADR-045 reaches the president's user prompt from the first election: in seed 1 it keeps 4 citizens
  home at tick 0, and the tick-0 election shows 13 abstentions against 11, with approval and legitimacy 0.75 and 0.79 against 0.77 and 0.80. Seed 1's tick-0
  president system prompt is byte-identical in both. The other two pairs change the president's prompt: #1190 between tenseeds and fixed4, the agreement
  between `off` and `on`.
- **Repeats diverge before any commit difference can act.** At tick 0 of seed 1, the four nominee calls have identical prompts in fixed4 and `off` and
  carry the same request seed (900000901), yet three of the four campaigned on other issues (citizen 13: issue 7 against 16; 27: 11 against 2; 15: 10
  against 16), and the calls reached the server in another order. The president's notes to self then differ, and later prompts carry them.
- In `off` the share of issues on which conviction and median lie on opposite sides of the stated position was lower than in fixed4 (38% against 45%).

To see it: `tenseeds/read_run.py <run dir>` (by-president counts) and the scripts of `bench/agree27b/a-rise/` (`situ.py`: moves and opposed issues;
`situ2.py`: terms and positions per turn by president; `rate.py`: positions per turn by run; `tick0.py 1 0`: the tick-0 president prompts side by side),
with `PYTHONPATH` set to a `fast_api_voter` tree; `A-RISE.md` there has the reading. The nominee calls: the `nominee_turn` rows of `llm_calls.jsonl` at tick 0.

*Suspected cause.* Run-to-run variation: the llama server's answers are not reproducible under concurrent slots even with a fixed request seed, the runs
part ways from tick 0, and with four seeds A rests on two or three presidents' median moves and on a restating habit that varies between runs. Between
fixed4 and `off`, ADR-045 also changes what the president sees from tick 0, so its share of the rise is not ruled out.

*What would settle it.* Seed 2 (which holds most median moves) twice on one commit, and once on fixed4's commit: the spread between the two repeats against
the difference between the commits.

*Measured (2026-12-18, `polity-runs/bench/variance`, preregistered before any call).* Seed 2 three times on d0f9ab59 (`off`) and twice on
a358c297 (fixed4), same settings, 0 fallbacks and 0 invalid answers in every run:

| commit | A, run by run | positions per turn | president 99's median moves |
|---|---|---|---|
| d0f9ab59 | 87%, 63%, 93% | 2.64, 2.18, 1.85 | 9, 20, 4 |
| a358c297 | 75%, 90% | 1.85, 2.18 | 12, 5 |

- **Same commit, 30 points apart.** The registered rule's "run variation" holds on both of its conditions: the d0f9ab59 runs span 30 points
  (at least the 12-point gap between the blocks was needed), and an a358c297 run (90%) is above a d0f9ab59 run (63%).
- The rise from 84% to 92% is within what rerunning one seed on one commit gives. ADR-045's share in it is not separated, and does not need to be.
- **Outcomes on one seed:** alternations 2 and re-elections 0 in all five runs. On one commit, legitimacy spans 0.024 and 0.014, turnout 0.023 and 0.008.
- **For gate G2:** a 27B rerun lands as far from the first run as the conviction script does (trajectory distance, mean 1.16 against 1.25 on
  d0f9ab59, 1.38 against 1.39 on a358c297). The registered reading is formally undecided (ratios 0.93 and 0.99 where 1 was needed). The owner
  decided G2 on these numbers ([`polity-state-2026-11.md`](polity-state-2026-11.md), Stage 2).
- **Consequence for every 27B bench:** a difference between blocks of four seeds has to be read against this spread, not against zero.

To see it: `bench/variance/read.py` and `v4.py` (`PYTHONPATH` = a `fast_api_voter` tree); `RESULT.txt` has the reading.

*Status: explained.* The rise is run-to-run variation, shown by the reruns. Why the server's answers vary between runs (the batching order
across slots, or the sampler) is still the suspicion above: not isolated.

### OBS-072

**15% of bills become law: every coalition holds a majority, yet its own partners vote its bills down, the president blocks under cohabitation, and the same defeated bill comes back two ticks later.**

*Seen.* The rule-only scenario profile (v12), seeds 1-30, 30 years, 100 citizens, 14 seats, `polity` at 3fa5ab3b. 236 of 1600
bills enacted (reading R1 of [`realism-targets.md`](realism-targets.md)). Every `assembly_vote` was recorded by wrapping
`_read_bill` in a scratch script.

| agenda setter | bills | enacted | lost the assembly vote | passed, not enacted |
|---|---:|---:|---:|---:|
| president (their party in the coalition) | 1021 | 17% | 841 | 6 |
| government (cohabitation) | 579 | 11% | 82 | 435 |

*Cause.*

1. **No coalition discipline.** A party votes yes only when the bill brings the 20-issue policy strictly closer to its platform
   (`legislation.assembly_vote`). The coalition held a seat majority on all 1600 bills, and every one of the 923 lost votes had a partner
   voting no. ADR-042's agreement concedes only on issues another partner owns.
2. **The president's block is absolute.** Under cohabitation a government bill that moves policy away from the president is dropped
   (`legislation.cohabitation_block`, ADR-009), with no override and no return.
3. **Nothing learns from a defeat.** The status quo and the drafter's aim do not change, so the next draft is the same bill: 1164 of
   1600 (73%) repeat an earlier one exactly. Among the other 436, 47% are enacted.

*Sizing.* Counterfactuals on the same seeds, not proposals: partners forced to vote for their government's bills gives 63%; no
cohabitation block gives 32%; both give 99%. The forced vote also removes the ruptures a no vote would have caused (ADR-042 D),
which was not measured; neither were R2, R3 or the plausibility band.

*Status: cause found.* What to change is the owner's call.

---

### OBS-073

**A sitting president who runs again wins 42% of the time: in the vote they are one more candidate, their record barely counts, and a president who came in as an outsider cannot run again.**

*Seen.* The rule-only scenario profile (v13, both ADR-048 settings off), seeds 1-30, 30 years, 100 citizens, 14 seats, `polity`
at 5b90b513. Of 150 eligible presidents, 100 ran and 42 won (reading R2 of [`realism-targets.md`](realism-targets.md), target
60% to 80%). A scratch script wrapped `_presidential_ballots` and recounted each election with one thing changed.

*Cause.*

1. **The office gives nothing in the vote.** Winners and losers who ran differ little in what the record adds to a voter's
   utility: approval +0.013 against -0.011, economy +0.030 against -0.035, policy about 0 for both, while the typical weighted
   distance to the president is 0.23. Removing every record term gives 44 wins instead of 42; approval at five times its
   weight gives 45, the economy at 1.0 gives 44.
2. **So the vote is decided by distance.** A president who is the closest candidate to the voters wins 29 of 48; one who is
   not wins 13 of 52. Losers take 13% of first-round votes in fields of 6.7 candidates on average, winners 45%.
3. **Outsiders cannot stand again.** 35 of the 50 eligible presidents who do not run came in by the outsider (rupture) path
   and are below the ambition threshold the party path asks for. The other 15 lose their party's nomination to a more
   ambitious member.

*Recounts, one election at a time* (same voters, same field; a full run would diverge after the first change):

| the president stands, before the vote, | runners who win | the 38 outsiders, if they stood |
|---|---:|---:|
| where they are | 42 of 100 | 15 |
| a quarter of the way to the mean voter | 50 of 100 | 20 |
| halfway to the mean voter | 55 of 100 | 24 |

A flat bonus to the incumbent gives 53, 70 and 91 wins of 100 at 0.02, 0.05 and 0.1. The targets page rules it out as a way to
reach R2.

*Not checked.* Seeds 31-60 (held out). Full runs with any of these changes. The model engine. The press (ADR-046), which only
takes from the president.

*Since.* Full runs of three mechanisms, built and left off: [ADR-049](../../adr/ADR-049-re-election-of-a-sitting-president.md).

---

### OBS-074

**A run whose presidents are often re-elected is labelled stasis, whatever parties succeed one another: the label counts changes of person within ten years.**

*Seen.* Measuring [ADR-049](../../adr/ADR-049-re-election-of-a-sitting-president.md)'s three settings: the entropy of the
30 archetype labels fell from 0.72 to 0.21 bits, 29 runs out of 30 labelled stasis.

*Cause.* A 30-year run is labelled in three ten-year blocks, and `alternation` asks for two changes of president within a
block (`ALTERNATION_COUNT`), which with four-year terms means a new president at almost every election. Two two-term
presidents from opposing parties read as stasis. Re-election lowers the count, so blocks fall under the line: 29 of 90
were labelled alternation with the settings off, 8 with all three on.

*A second cause, older than these settings.* A block counts changes only among the terms that **start** in it, so the
change at its first election is not seen. A block holding two presidential elections can then show one change at most and
can never read `alternation`. In a 30-year run that is the middle block: 0 runs of 30 with the settings off, the one
exception across four arms being a run with a snap election. In a 32-year run it is three blocks of four (2, 0, 0 and 22
runs of 30, settings off). Readings of this label on runs of 16 years or more (ADR-035, ADR-048, the divergence test)
lean toward stasis by that much.

*Fixed.* [ADR-050](../../adr/ADR-050-alternation-is-a-change-of-camp.md): every election of a block counts, and a change is one of
camp, at half or more of them.

*The variety itself* (seeds 1-30, a scratch script, one standardisation for all arms):

| | off | all three | ADR-048 | both |
|---|---:|---:|---:|---:|
| mean distance between runs, the divergence test's yearly series | 3.17 | 3.11 | 3.29 | 3.27 |
| changes of president per run, mean (sd across runs) | 5.67 (0.98) | 4.03 (1.05) | 5.37 (1.08) | 3.90 (0.87) |
| changes of the president's party, mean (sd) | 4.73 (1.26) | 3.13 (1.45) | 4.37 (1.49) | 2.80 (1.35) |
| parties that held the presidency, mean (sd) | 2.97 (0.80) | 2.43 (0.76) | 2.97 (0.84) | 2.37 (0.80) |

An outsider president counts as no party. The yearly series hold nothing about who governs, hence the rows under them.

*Not checked.* Seeds 31-60. The model engine. Whether another rule for the label would be a better reading: changing it
after seeing this result would need its own reason.
