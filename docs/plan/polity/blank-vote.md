# The blank vote with consequences: the count, the studies, the questions

> **status:** written 2026-12-27; the owner answered the same day ([section 7](#7-the-owners-answers-and-what-is-still-open)). **The first step is built** ([section 8](#8-the-first-step-some-of-those-who-stay-home-vote-blank), [ADR-051](../../adr/ADR-051-blank-return.md)). Its [test plan](#test-plan) is run: the owner picked 25% of both groups, it is [confirmed on new seeds](#results-of-steps-4-and-5), and since 2026-12-28 it is [on in the scenario profile's rule runs](#turned-on-in-the-scenario-profiles-rule-runs) (version 19). The consequences (the chamber's bill, the weaker mandate) wait for the list of reasons. The count below is a description, not a confirmatory test. [Item 4 of the 0.4.0 features](features-0.4.0.md) has the choices already made (2026-12-25): enough blank votes make the citizen chamber examine the issue and weaken the leader's mandate, up to a cap; voters pick a reason from a list the chamber writes, with "other"; blanks are tested inside and outside the valid votes, at 5%, 10% and 20%.

## In short

- **In the scenario profile almost nobody voted blank** (at the count, version 17, before the first step was on): 1.0 to 1.9% of voters in the presidential first round, 0.5 to 0.7% at legislative elections. A 10% threshold is reached in 1 to 3 presidential elections out of about 240 (3 to 8 counted "outside") and at no legislative one; 20% never.
- **That is not satisfaction.** About 20% of citizens stay home there, and a third to a half of those would have found nobody acceptable had they voted: 6 to 10% of all citizens. Most of these have left politics for good.
- **In the flagship profile** (the runner's default, where nobody abstains) blanks are common: 7.7% to 13.5% in the presidential first round.
- **So the reasons come first**, as item 4 foresaw and the owner chose: with today's rules, consequences at 10% or 20% would almost never fire in scenario runs. The list of reasons waits for a model chamber, so the first step is about who votes blank.
- **The first step, tested:** 0.25 of those who left, alone or with those who gave up, takes the blank to about 4% (100 citizens) and 3% (500) and passes the turnout rule; 0.5 or more of them fails it ([for you to choose](#for-you-to-choose)). The owner picked 0.25 of both; it [passes on new seeds too](#results-of-steps-4-and-5) and is [on in rule runs](#turned-on-in-the-scenario-profiles-rule-runs). No new label appears across ten seeds, but at 100 citizens the blank splits them.

## 1. What a blank does today

Checked in the code at `7357368a`.

| | today |
|---|---|
| Who votes blank | A citizen for whom no candidate (or no party) is within their own tolerance (`blank_threshold`): distance on the issues, which some profiles correct for the incumbent's record. This is the only reason simulated. |
| Presidential, first round | The blank is a candidate like any other: it counts in the majority ("inside") and can reach the runoff. |
| The 50% rule | More than 50% blank first choices cancels the election; it is held again without those candidates. A scheduled election can be cancelled three times, a snap election twice; the next rerun is then accepted whatever the blank share. **Off in `polity_config.yaml`, on in the flagship, exploration and scenario profiles** (`blank_vote_competitive`). |
| Presidential, runoff | There is no second ballot: each first-round ranking is counted for the finalist it ranks higher, and counts as blank, for neither, when it ranks the blank above both (since 2026-12-30; before, it went to the finalist it ranked higher). The finalist with more votes wins, however many ballots counted as blank. The blank itself can win only as a finalist. If it does, nobody is elected. In the three profiles the vacant office is then voted on again the next quarter (`snap_election_on_recall`), **with the same candidates allowed and no limit on repeats**. |
| The winner's starting mandate | The share of ballots that rank the winner above the blank. A blank voter is not in it, so each blank already weakens the mandate. |
| Legislative | Blanks get no seat and are left out of the 5% seat threshold ("outside"). Nothing else follows. |
| The citizen chamber | It exists. On the rule engine its only power is to suspend a bill; it cannot put a subject on the agenda. |

## 2. The count

Rule engine, 30 years, seeds 1-30 (fixed before the first run; 61-90 are left for confirmation), profiles `flagship` (version 11) and `scenario` (version 17), at 100 citizens (the size of the [realism readings](realism-targets.md)) and at 500 (the runner's default, and the published reference runs). Engine code of `7357368a`; the counting script is new with this page.

```bash
cd fast_api_voter
PYTHONHASHSEED=0 python scripts/polity_blank_count.py                                    # 100 citizens
PYTHONHASHSEED=0 python scripts/polity_blank_count.py --population 500 --seats 75        # 500 citizens
```

From scenario version 19 [the profile brings some citizens back to vote blank](#turned-on-in-the-scenario-profiles-rule-runs): add
`--set vote.blank_return_gave_up=0 --set vote.blank_return_left=0` to leave it out, as in this count. From version 21
also add `--set citizens.orient_issues=false` ([ADR-055](../../adr/ADR-055-oriented-issues.md)), here and in the commands below,
and from version 23 `--set budget.enabled=false` ([ADR-053](../../adr/ADR-053-budget-money-and-journal.md)).

**Words used.** *Voters* cast a ballot, blank included. *Registered* is every citizen of the run, including those who stay home. *Candidate votes* are voters minus blanks. "Inside" is blank / voters; "outside" is blank / candidate votes (French practice: blanks are counted apart from the valid votes).

### Share of blank votes

| | flagship, 100 | flagship, 500 | scenario, 100 | scenario, 500 |
|---|---|---|---|---|
| **Presidential, first round** (elections) | 1214 | 1104 | 243 | 240 |
| of voters, pooled | 13.5% | 7.7% | 1.9% | 1.0% |
| of registered | 13.5% | 7.7% | 1.5% | 0.8% |
| of candidate votes ("outside") | 15.7% | 8.4% | 2.0% | 1.1% |
| per election: median, maximum | 11.0%, 46.0% | 7.4%, 15.0% | 0%, 13.7% | 0%, 12.4% |
| per seed: lowest to highest | 4.7 to 23.4% | 5.0 to 10.0% | 0.4 to 3.8% | 0.6 to 2.2% |
| **Legislative** (elections) | 240 | 240 | 240 | 240 |
| of voters, pooled | 4.7% | 4.6% | 0.5% | 0.7% |
| of registered | 4.7% | 4.6% | 0.4% | 0.5% |
| of party votes ("outside") | 5.0% | 4.8% | 0.5% | 0.7% |
| per election: lowest to highest | 0 to 9.0% | 2.4 to 7.4% | 0 to 5.5% | 0 to 6.9% |
| per seed: lowest to highest | 0 to 9.0% | 2.4 to 7.4% | 0.2 to 1.8% | 0.2 to 2.4% |
| **Runoff, as counted then** (of voters) | 8.3% | 0% | 0% | 0% |
| **Runoff: neither finalist acceptable** (of voters) | 26.0% | 21.2% | 7.0% | 7.0% |

The last line is what a runoff blank would be **if the ballot allowed one**. It does since 2026-12-30 (flagship and exploration version 13, scenario 22): the runoff counts those ballots as blank, and `polity_blank_count.py` now prints one runoff line. **Every figure in this note from a run with a runoff was measured before:** a runoff that now elects someone else changes the rest of its run, so first rounds, turnout and recalls can move too.

### How many rule runs the runoff count changes

Counted on 2026-12-30: rule runs of 30 years, 100 citizens, 14 seats, seeds 1-30, each run twice on the same code, the second time with no ballot label read as the Blank (`get_two_round_winner`'s default set to `None`, the old count). A run differs when some presidential election ends differently (`elected`, `election_no_winner` or `election_invalidated`, or another winner).

| profile | runs that differ | election ticks that differ |
|---|---|---|
| scenario | 7 of 30 | 32 of 245 |
| flagship | 18 of 30 | 571 of 1390 |
| exploration | 12 of 30 | 45 of 240 |

### How often each threshold is reached

Number of elections at or above the threshold (strictly above for 50%). Where "outside" differs from "inside", it is in brackets.

| | elections | 5% | 10% | 20% | 50% |
|---|---|---|---|---|---|
| Presidential first round, flagship 100 | 1214 | 1139 | 789 | 247 (317) | 0 (2) |
| Presidential first round, flagship 500 | 1104 | 1009 (1031) | 191 (284) | 0 | 0 |
| Presidential first round, scenario 100 | 243 | 37 | 3 (8) | 0 | 0 |
| Presidential first round, scenario 500 | 240 | 20 (21) | 1 (3) | 0 | 0 |
| Legislative, flagship 100 | 240 | 112 | 0 | 0 | 0 |
| Legislative, flagship 500 | 240 | 80 (104) | 0 | 0 | 0 |
| Legislative, scenario 100 | 240 | 2 | 0 | 0 | 0 |
| Legislative, scenario 500 | 240 | 4 | 0 | 0 | 0 |
| Runoff as counted, flagship 100 | 1203 | 188 | 188 | 188 | 121 (182) |
| Runoff, neither acceptable, flagship 100 | 1203 | 1203 | 1201 | 796 (991) | 121 (201) |
| Runoff, neither acceptable, flagship 500 | 1104 | 1104 | 1104 | 612 (866) | 0 (47) |
| Runoff, neither acceptable, scenario 100 | 222 | 114 (121) | 54 (61) | 9 (18) | 0 |
| Runoff, neither acceptable, scenario 500 | 238 | 113 (123) | 56 (61) | 5 (16) | 0 |

The other runoffs as counted never reach any of them.

### Blank and abstention

- **Flagship:** nobody abstains, so blank is the only way to refuse.
- **Scenario:** 19 to 22% of citizens stay home, most of them having left for good ([ADR-021](../../adr/ADR-021-engagement.md): a citizen may give up and come back, or leave; a few are only indifferent, ADR-039). All figures below are shares of registered citizens; "nobody" means they would have found nobody acceptable had they voted.

| | presidential, 100 | presidential, 500 | legislative, 100 | legislative, 500 |
|---|---|---|---|---|
| Stay home | 21.0% | 19.1% | 21.7% | 20.5% |
| Left for good (of whom: nobody) | 14.7% (7.7%) | 13.6% (5.6%) | 16.5% (9.4%) | 15.4% (9.1%) |
| Gave up, may return (of whom: nobody) | 4.6% (0.8%) | 4.6% (0.4%) | 5.2% (0.6%) | 5.2% (0.5%) |
| Indifferent (of whom: nobody) | 1.7% (0.7%) | 0.9% (0.4%) | 0% | 0% |
| **Stay home and nobody acceptable** | **9.2%** | **6.4%** | **10.1%** | **9.6%** |

The rules send those citizens to abstention, not to a blank.

### What the numbers hide

- **Most of the flagship's presidential elections are new votes on an empty office:** 1027 of 1214 at 100 citizens (865 after a recall, 162 after an election nobody won) and 907 of 1104 at 500 (all after a recall). The scheduled elections alone give 10.3% at 100 citizens (13.5% overall) and 7.8% at 500.
- **The number of citizens changes the flagship's figures** (13.5% at 100, 7.7% at 500), so a threshold calibrated at one size does not carry to the other. One visible difference is the field: a median of 5 candidates against 7.
- **In the flagship the 240 legislative elections are only 30 different values:** neither voters nor parties change there, so each society's eight elections give the same blank share.
- **The blank won 167 runoffs** in the flagship at 100 citizens (46 of them on an exact tie, drawn by lot), and none anywhere else.
- **In the scenario profile blanks fade with time:** 3.3% of presidential voters in the first ten years and 0.7% in the last ten at 100 citizens, 2.4% and 0.1% at 500.

## 3. What the studies say

Every link was opened on 2026-12-27. This is a short search, not a systematic review. Several entries are summaries or abstracts, not the full paper.

| Study | Finds | Supports here | Does not support |
|---|---|---|---|
| Kouba and Lysek, review of 54 studies on invalid ballots ([abstract](https://www.cambridge.org/core/journals/government-and-opposition/article/abs/what-affects-invalid-voting-a-review-and-metaanalysis/00EB9C6CA93CDA2F0C0B8223E20D7C17)) | Invalid voting goes with compulsory voting, low democratic quality, the number of parties and closeness; the field contradicts itself | Several causes, not one | It covers invalid ballots broadly, not blanks alone |
| Singh, individual survey data from American democracies ([abstract](https://ideas.repec.org/a/cup/pscirm/v7y2019i01p107-123_00.html)) | Where voting is compulsory, invalid ballots come from the uninformed, uninterested, distrustful and disaffected | A distrust reason and a "gave up" reason | Voluntary voting, which is what the runs have |
| Driscoll and Nelson, survey after Bolivia's 2011 judicial elections ([summary](https://www.research.fsu.edu/media/1680/driscoll_what-can-we-learn-from-blank-and-invalid-voting.pdf)) | 60% of votes blank or spoiled; both driven by political concerns, spoiling by sophisticated voters | Blank as a political act, not only ignorance | A presidential or party election |
| Troupel, survey between the rounds of France 2017, not representative ([article](https://www.umontpellier.fr/en/articles/vote-blanc-nul-porte-voix-a-faible-resonance)) | Blank was the preferred way to express frustration with elected officials and hopes for change; some groups called for it | A reason against those in power; organised calls | Any share of the population |
| Superti, essay ([PDF](https://www.almendron.com/tribuna/wp-content/uploads/2018/04/blankasprotest-final.pdf)) | Blank and spoiled voting is often protest, sometimes mobilised by parties, sometimes spontaneous | Group instructions exist | A measured share for each motive |
| Ujhelyi, Chatterjee and Szabó, India's "none of the above" ([working paper](https://www.uh.edu/~aszabo2/nota18.pdf)) | About two thirds of those who chose it would otherwise have abstained; turnout rose; the winner changed in under 0.5% of elections | An explicit option can bring abstainers out | Consequences: the option has none there |
| Ambrus, Greiner and Zednik, survey and lab experiments ([abstract](https://ideas.repec.org/p/wiw/wus055/7522.html)) | The option raises turnout and draws votes from protest choices; in the lab, establishment candidates then propose more unfair policies | Behaviour of voters and candidates can change | A legal consequence |
| Colombia, Constitutional Court ruling [SU221/15](https://www.corteconstitucional.gov.co/relatoria/2015/SU221-15.htm) | A blank majority of valid votes forces one repeat, without the same candidates; first round only for the presidency | The shape of the 50% rule; blank inside the valid votes | Lower thresholds, or a weaker mandate |
| Colombia, organised blank campaigns ([El Heraldo, 2014](https://www.elheraldo.co/politica/2014/02/08/el-dilema-del-voto-en-blanco-142172/)) | Registered promoters of the blank can be reimbursed their campaign costs | A consequence attracts organisers | How often they win |
| Peru 2000 ([Wikipedia](https://en.wikipedia.org/wiki/2000_Peruvian_general_election)) | The challenger asked supporters to spoil ballots; about 30% were blank or invalid in the runoff | A group instruction can move a large share at once | Blank and spoiled are not separated |
| France: the [2014 law as described in the Senate](https://www.senat.fr/leg/ppl14-372.html); [2017 runoff](https://www.publicsenat.fr/actualites/politique/un-nombre-de-bulletins-blancs-et-nuls-sans-precedent-pour-une-presidentielle-60195) | Blanks are counted apart, outside the valid votes; 8.5% of voters voted blank in the 2017 runoff | "Outside"; a runoff is where real blanks rise | Any effect of counting them apart |

**Not found:** any study of a 5, 10 or 20% threshold, of a mandate formally weakened by blanks, or of a citizens' chamber taking up the reasons. Those parts have no evidence behind them: they are a design choice to test.

## 4. Expected effects in the simulation

For the shape suggested in section 6. All on the rule engine, scenario profile unless said.

| # | Expected | What would show it wrong |
|---|---|---|
| E1 | With today's voters the consequences rarely fire: at 10%, about 1% of presidential elections and no legislative one; at 5%, 8 to 15% of presidential ones | A run with the mechanism on fires much more often than the table of section 2: the consequences feed back on the blank share |
| E2 | A president elected over the threshold starts with a lower mandate, by no more than the cap; elections under it are unchanged | Any change in a run where no election reaches the threshold |
| E3 | No visible change in recalls, confidence votes or the realism readings at 10 or 20%. Legitimacy sits far above the recall floor (median starting mandate 88 to 89%, floor 0.2) | Recalls or readings move beyond the spread between seeds |
| E4 | The blank share itself does not move: rule voters do not vote blank for its effect | The share per seed moves beyond today's spread |
| E5 | Turnout does not move, unlike in India and the experiments, unless a new rule brings abstainers out | Turnout moves without such a rule |
| E6 | **If** some citizens who stay home come back to vote blank, blank and turnout rise together: figures in [section 8](#8-the-first-step-some-of-those-who-stay-home-vote-blank) | See section 8 |
| E7 | **If** the chamber can put the most-cited issue to a bill: policy moves toward the median on it, and fewer citizens cite it at the next election than at the one that triggered the bill | The share citing it does not fall |

**Diversity measurement.** A new mechanism needs one ([the period's rules](polity-state-2026-11.md#4-the-plan)): ten seeds on one commit with it on, the runs compared to each other (block labels and the distance between trajectories, as `trajectory.py` reads them). **Expected for the consequences at 10 or 20%: no new kind of run**, since they rarely fire. A mechanism under which the ten runs do not differ on it adds rules and no variety. Step 1's measurement is in section 8.

## 5. The 50% rule

**Suggestion: keep it as it is.** It is close to Colombia's rule (which repeats once, where the engine allows two or three), it costs nothing, and it never fired in these runs (highest first-round share: 46% in the flagship, 14% in the scenario profile).

One thing does not match. A blank that wins the **runoff** also leads to a new vote, but with the same candidates allowed and no limit: in the flagship at 100 citizens, 162 new votes followed an election nobody won. Colombia gives the blank no legal effect in a second round, so it offers no model for this case.

## 6. What the capped effect adds to the mandate

Today, with `b` the blank share, the mandate is the share of ballots that rank the winner above the blank. Each blank voter is already missing from it, **exactly like a supporter of a loser who finds the winner unacceptable**. Blank voters are only 7 to 14% of those missing in the scenario profile (23 to 32% in the flagship).

- **Suggested:** when `b` is at or above the threshold `t`, take `min(cap, b − t)` off the starting mandate, once. With `t` = 10%, `b` = 14% and a cap of 10 points: the 14 points are already missing today, and 4 more are taken. Nothing changes under the threshold.
- **Be clear that this gives a blank above the threshold a second weight.** A mandate "weaker than today" cannot be had otherwise; the threshold and the cap limit it.
- **To count each blank only once** instead: measure the mandate over candidate votes only, then take `min(cap, b)` off above the threshold. The cost: under the threshold a president's mandate is **higher** than today.
- **The bite is small either way.** In the scenario profile the mandate is half of a president's support (the other half is approval), so 4 points off the mandate lower long-run legitimacy by about 2.

## 7. The owner's answers, and what is still open

Answered 2026-12-27. Q2 is in the owner's own words; the others are the option picked.

| # | Question | Answer | What it changes |
|---|---|---|---|
| Q1 | Reasons before consequences? | "Reasons first" | The order of work, [section 9](#9-the-order-of-work-after-it) |
| Q2 | May a citizen with nobody acceptable vote blank instead of staying home? (offered: both groups, only those who gave up, neither) | "If blank vote is in the result, people would go voted more but I do expect a part of them to stay home still I am not sure which group thought" | Read here as: **some come back and vote blank, some still stay home**; which group is to be tested. Confirmed by S2 below. Section 8 |
| Q3 | Who writes the list of reasons? | "Wait for a model chamber": the 25 December choice stays as it is | **The suggested fixed list of four is not adopted.** The reasons need model runs on the GPU, so that part waits |
| Q4 | What does the examination do? | "Put a bill to a vote": the chamber puts a bill on the most-cited issue before the assembly, voted on like any other | A new power for the chamber; [ADR-009](../../adr/ADR-009-ordinary-legislation.md) changes when it is built |

**The first step's questions, answered 2026-12-27** (the option picked):

| # | Question | Answer |
|---|---|---|
| S1 | What makes the blank "count in the result"? | "Counted in valid votes": presidential elections only, for now |
| S2 | Is Q2 read right, with a share for each group? | "Yes, test both groups": both start at 0, 25%, 50% and 75% are tested, and the owner chooses a value after the results. Asked with the estimate that at 50% for both, 13 of 30 societies go above the realistic turnout range |
| S3 | What does a returner's ballot carry into a runoff? | "Stays blank": it does not help choose between the finalists |
| S4 | Do the consequences wait for the list too? | "Wait for the list": **the suggestion was not taken.** The chamber's bill and the weaker mandate come after the list a model chamber writes |

S5 (which issue the examination could use before a list exists) falls with S4 for now. S6 (the confirmation seeds) was not put to the owner: **the manager chose 121-150**, then 1001-1030 when 121-150 turned out to have been used before ([steps 4 and 5](#steps-4-and-5-what-was-fixed-before-their-first-run)). S7 (the 50% rule) was not asked: the rule stays because nothing changes it, not because the owner decided it.

**Not answered. The suggestions below are not agreed.** Q5 to Q8 and Q10 to Q11 concern the consequences, so they can wait with them.

| # | Question | Suggestion |
|---|---|---|
| Q5 | Which formula for the weaker mandate, and what cap? | `min(cap, b − t)` with a **cap of 10 points**, 5 tested too |
| Q6 | Which elections and round trigger what? | Presidential first round: both consequences. Legislative: the chamber only, since no leader's mandate comes from it. Not the runoff |
| Q7 | Inside or outside the valid votes? | Test both, as decided; **default inside**, which is how the engine counts a majority today. At 5% the two differ little; at 10% "outside" is reached up to three times as often (3 against 8 elections in the scenario profile) |
| Q8 | Which threshold by default? | Decide after Q2 is measured. Expect **20% never to fire**, and 10% rarely |
| Q9 | A blank that wins the runoff already brings a new vote, with the same candidates and no limit. Bar them, as the 50% rule does? | **Yes**: bar them and count it as one of the cancellations allowed |
| Q10 | A blank in the runoff for those who accept neither finalist? | **Not in the first version**: it can change who wins. It is where real blank shares are highest. **Decided later, 2026-12-30: count it as blank** (both voting engines) |
| Q11 | Organised groups, mistakes, blanks cast only to reach a threshold? | **Leave out of the first version** and say so on screen. Organised calls would be the first to add |
| Q12 | Rule runs only? | Yes for everything but the list. **It cannot hold for the list**: Q3 has a model write it, so that part needs model runs |

## 8. The first step: some of those who stay home vote blank

Built 2026-12-27, off; on in the scenario profile's rule runs since 2026-12-28 ([ADR-051](../../adr/ADR-051-blank-return.md)). It needs no model and no list of reasons.

### The condition: "blank counts in the result"

It can mean that the blank is counted inside the valid votes, that it can change who is elected, or that it has item 4's new consequences. **Taken here: the blank is a choice counted inside the valid votes** (`institutions.blank_vote_enabled`). Today that is so at the presidential first round, where it can also force a runoff, reach it or cancel the election. It is not so at the legislative election, where a blank gets no seat and is left out of the threshold. So **step 1 is presidential only**, and in item 4's "outside" test nobody would come back. The condition is a rule of the run: citizens decide before the count, so no threshold is read.

### Who comes back

A citizen comes back at a presidential election when all of these hold:

- they are `disengaged` (gave up) or `exited` (left for good), [ADR-021](../../adr/ADR-021-engagement.md);
- their own ballot over this election's candidates would put the blank first: nobody acceptable, judged by the same utility as every voter's, record included;
- ADR-045's habitual abstention does not keep them away (it is 0 on the rule engine);
- their draw is under the share set for their group.

The others stay home: those who would find someone acceptable, the rest of the two groups, and the **indifferent** of [ADR-039](../../adr/ADR-039-turnout-cost.md). The indifferent see too little difference between their best candidate and the blank to make the trip; some of them have nobody acceptable (0.4 to 0.7% of registered), and ADR-039 is left as it is. Its test is run on engaged citizens only: it is not run again on a returner.

**What they cast:** a blank and nothing else, so in a runoff they count for no candidate (for the blank, when the blank is a finalist).

**What else stays ADR-021's:** their state does not change. They sign no petition and cast no legislative, confidence or referendum vote, and leaving is still final as a state. Only "a disengaged or exited citizen abstains" is amended.

### How many

Two settings, shares from 0 to 1, **0 by default**: `vote.blank_return_gave_up` and `vote.blank_return_left`. That gives the three variants: only those who gave up (s, 0), only those who left (0, s), both (s, s). Each citizen's draw is fixed, from the run's seed and their id, as ADR-046 draws who reads the press: the same people return at every election, a larger share keeps the smaller share's returners, and no other random stream moves. A newcomer who takes a citizen's place (ADR-035) takes their draw with the id.

**No study gives the share of abstainers who would come back to vote blank.** The nearest figure is India's "none of the above": about two thirds of those who chose it would otherwise have abstained. That is a share of blank voters, not of abstainers, the option has no consequence there, and nobody in that study has "left politics". Read as "two thirds of blank voters are returners", it would mean a share of about a quarter to a third here (0.36 at 100 citizens, 0.28 at 500), a transfer too weak to set a default on. **Values to test: 0 (today), 0.25, 0.5, 0.75.** Not 1: the owner expects a part to stay home.

### At 0, what stays identical

At 0, a run journals what it journaled before: no new key, no random draw, **no golden journal moved**. What does move is the config hash (two new settings): the three profiles take a new version (flagship 12, exploration 12, scenario 18), the fingerprints and the explorer fixture's manifest are regenerated, and a checkpoint from before does not resume.

On: the presidential outcome (`elected`, `election_no_winner` or `election_invalidated`) records `returned_blank`, only when some did, and `abstained` and `abstained_by.gave_up` drop by the same number. Refused with `vote.mode: llm`. Nobody comes back while the blank is not a choice. The forecasts a president or a referendum reads (today's ballots) do not count returners. In a run with model agents, the count is part of the public record they are told.

### Expected effects

A first-order estimate printed by the count script of section 2 (scenario profile, seeds 1-30, 243 and 240 elections): each election gets `share × those of the group with nobody acceptable` more blank voters. **It is not a run**: nothing feeds back.

| group, share | blank, 100 / 500 | presidential turnout, 100 / 500 | elections at 10% or more, 100 / 500 | runs with mean turnout above 0.85, of 30, 100 / 500 |
|---|---|---|---|---|
| none (today) | 1.9 / 1.0% | 79.0 / 80.9% | 3 / 1 | 4 / 4 |
| gave up, 0.5 | 2.4 / 1.3% | 79.5 / 81.1% | 4 / 1 | 4 / 5 |
| gave up, 0.75 | 2.7 / 1.4% | 79.7 / 81.2% | 4 / 1 | 4 / 5 |
| left, 0.5 | 6.5 / 4.4% | 82.9 / 83.7% | 32 / 1 | 13 / 12 |
| both, 0.25 | 4.5 / 2.8% | 81.2 / 82.4% | 11 / 1 | 8 / 7 |
| both, 0.5 | 6.9 / 4.6% | 83.3 / 83.9% | 39 / 1 | 13 / 13 |
| both, 0.75 | 9.2 / 6.3% | 85.4 / 85.4% | 96 / 19 | 20 / 21 |

20% is reached in at most 8 elections of 243 (both, 0.75, 100 citizens) and never at 500.

| Expected | What would show it wrong |
|---|---|
| Those who gave up are too few to matter: under 1 point of blank | They add more |
| With those who left, at shares of 0.25 to 0.75, blank rises by about 2 to 7 points and presidential turnout by 1.5 to 6.5 | Turnout rises without the blank, or by more than the returners |
| **With those who left, the turnout band breaks from a share of about 0.5:** more than a third of runs above 0.85, against [ADR-039](../../adr/ADR-039-turnout-cost.md)'s rule that two thirds stay inside | At 0.5, two thirds or more stay inside |
| The winner's starting mandate drops by a few points (4 to 5% of itself for both at 0.5), and no recall comes of it | Recalls move beyond the spread between seeds |
| The blank wins no presidential election | It reaches runoffs and wins them |

### Diversity measurement

Ten seeds (1-10) on one commit at the value chosen: block labels, their entropy, the largest label's share and the mean distance between trajectories, the runs compared to each other. **Expected: no new kind of run**, since the share is the same in every run and seeds differ as before. It would be wrong if the ten split on it, the blank reaching 10% or a runoff in some and never in others.

### Test plan

Written before step 1 was merged; all five steps are run ([steps 1 to 3](#results-of-steps-1-to-3), [steps 4 and 5](#results-of-steps-4-and-5)). Rules fixed here, before any run:

1. Scenario profile, rule engine, 30 years, 100 and 500 citizens, **seeds 1-30**: today, then 0.25, 0.5 and 0.75 for each of the three variants.
2. Read: blank share, thresholds reached, turnout, mandate, recalls, runoffs the blank reaches and wins.
3. **A value may enter the scenario profile if**, at both sizes, at least two thirds of the 30 runs keep their mean presidential turnout inside 0.5 to 0.85. No data says which share is right, so the test shows what each does; the owner picks.
4. The value picked is read once on **seeds 1001-1030**, same rule. This rule first named seeds 121-150: [why it changed](#steps-4-and-5-what-was-fixed-before-their-first-run).
5. Diversity: seeds 1-10 at the value picked, as above.

```bash
cd fast_api_voter
# today (from version 19, add --set vote.blank_return_gave_up=0 --set vote.blank_return_left=0)
PYTHONHASHSEED=0 python scripts/polity_blank_count.py --profile scenario --out today.json
# one arm: S and L are 0.25, 0.5 or 0.75, or 0 for the group left out
PYTHONHASHSEED=0 python scripts/polity_blank_count.py --profile scenario \
    --set vote.blank_return_gave_up=S --set vote.blank_return_left=L --out gave-up-S-left-L.json   # one file per arm and size
# 500 citizens: add --population 500 --seats 75
# confirmation: add --first-seed 1001
# diversity: add --seeds 10
```

| Read | Line the script prints |
|---|---|
| Blank share and thresholds | `president, first round` |
| Turnout and the band | `runs: ... inside the 0.5-0.85 band` |
| Mandate | `winners: ... mandate` |
| Recalls, cancellations | `recalls:` |
| Runoffs the blank reaches and wins | `runoffs: ... Blank a finalist in ... Blank won` |
| How many came back | `blank voters who came back` |
| Diversity | `diversity:` |

#### How the plan is read (fixed before the first run)

Rules 1 to 3 are taken as written: a **value** is one arm (a variant and a share), and it passes with at least 20 of the 30 runs inside the band at 100 citizens **and** at 500. The expectations above are looser, so their reading is fixed here:

- **Blank and turnout rises** are in points, against today's arm of the same size: blank pooled over elections as a share of voters, turnout as 1 minus the abstainers' share of registered.
- **"Those who gave up are too few to matter"** holds if each gave-up-only arm adds under 1 point of blank at both sizes.
- **"With those who left"** means every arm that brings them back: left only and both. The ranges (2 to 7 points of blank, 1.5 to 6.5 of turnout) are taken without tolerance. The falsifier is read apart: turnout up with blank not up, or turnout up by more points than the returners are of registered.
- **"The band breaks from 0.5"** is marked on the left-only and both arms at 0.5: held with more than 10 of 30 runs above 0.85, wrong with 20 or more inside.
- **The mandate** is the mean over winners, as a drop relative to today's (the median is reported too). **"Recalls move beyond the spread between seeds"** means the arm's mean recalls per run differ from today's by more than the standard deviation of today's 30 runs.
- **"The blank wins no presidential election"** is wrong if it wins one, in any arm at either size.
- In section 4, only **E6** concerns this step; E1 to E5 and E7 are about consequences that are not built.
- The script prints a diversity line on every arm. It is not step 5 (seeds 1-10 at the value picked) and is not read here.

### Results of steps 1 to 3

Run on 2026-12-27, 20:20 to 20:54 (UTC-5), all twenty arm-and-size runs at commit `c08a2af7` (the code of #1317; that commit adds only the reading rules above to this page). Outputs are in `/data/polity-runs/blank-return-results-2026-12-27/`: `commands.log` has each command as run, `<arm>-<size>.txt` what the script printed, `.json` its rows, `table.py` and `markdown.py` what made the tables, `SHA256SUMS` the rows' checksums. The commands are the plan's, with those file names. Seeds 121-150 were not read.

**Today's arm gives the figures already published:** 243 and 240 elections, blank 1.9 and 1.0% of voters, the threshold counts of section 2, abstention 21.0 and 19.1%, turnout 79.0 and 80.9% with 4 of 30 runs above 0.85.

**In the tables:** a value is the share that comes back in the named group (both: the same share in each). Blank is a share of voters and turnout a share of registered, pooled over elections. "At 5%" to "at 50%" count elections at or above the threshold (strictly above for 50%), blank counted inside, with "outside" in brackets where it differs. Recalls are totals over the 30 runs. No election was cancelled by the 50% rule in any arm, and no run's mean turnout fell under 0.5, so every run outside the band is above 0.85. A value passes with 20 runs inside at both sizes. "Came back" sums the returns over all elections. Each arm held 222 to 230 runoffs at 100 citizens and 235 to 238 at 500.

**100 citizens** (243 presidential elections in every arm)

| value | blank | came back (of registered) | turnout | runs inside the band | at 5% | at 10% | at 20% | at 50% | mandate, mean (median) | recalls | blank in a runoff / wins | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| today | 1.9% | 0 (0.0%) | 79.0% | 26/30 | 37 | 3 (8) | 0 | 0 | 85.9% (88.8%) | 3 | 0 / 0 |  |
| gave up, 0.25 | 2.2% | 60 (0.2%) | 79.4% | 26/30 | 40 | 5 (10) | 0 | 0 | 85.7% (88.3%) | 3 | 0 / 0 | yes |
| gave up, 0.5 | 2.4% | 95 (0.4%) | 79.5% | 26/30 | 41 | 6 (11) | 0 | 0 | 85.6% (88.2%) | 3 | 0 / 0 | yes |
| gave up, 0.75 | 2.7% | 153 (0.6%) | 79.6% | 26/30 | 48 | 5 (11) | 0 | 0 | 85.3% (87.9%) | 3 | 0 / 0 | yes |
| left, 0.25 | 4.0% | 421 (1.7%) | 80.7% | 25/30 | 70 (74) | 13 (22) | 0 | 0 | 83.8% (86.4%) | 3 | 0 / 0 | yes |
| left, 0.5 | 6.1% | 869 (3.6%) | 82.5% | 19/30 | 145 (152) | 30 (46) | 1 (3) | 0 | 82.0% (83.3%) | 3 | 1 / 0 | **no** |
| left, 0.75 | 8.1% | 1299 (5.3%) | 84.3% | 13/30 | 184 (189) | 74 (93) | 3 (9) | 0 | 80.1% (81.7%) | 3 | 6 / 0 | **no** |
| both, 0.25 | 4.2% | 468 (1.9%) | 80.8% | 25/30 | 80 (86) | 11 (21) | 0 | 0 | 83.7% (86.2%) | 3 | 0 / 0 | yes |
| both, 0.5 | 6.6% | 965 (4.0%) | 82.9% | 17/30 | 158 (167) | 37 (52) | 1 (3) | 0 | 81.6% (83.2%) | 3 | 2 / 0 | **no** |
| both, 0.75 | 8.8% | 1448 (6.0%) | 84.9% | 11/30 | 197 (200) | 88 (116) | 3 (13) | 0 | 79.5% (81.1%) | 3 | 6 / 0 | **no** |

**500 citizens** (240 presidential elections in every arm)

| value | blank | came back (of registered) | turnout | runs inside the band | at 5% | at 10% | at 20% | at 50% | mandate, mean (median) | recalls | blank in a runoff / wins | passes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| today | 1.0% | 0 (0.0%) | 80.9% | 26/30 | 20 (21) | 1 (3) | 0 | 0 | 86.1% (87.9%) | 0 | 0 / 0 |  |
| gave up, 0.25 | 1.2% | 131 (0.1%) | 81.0% | 25/30 | 20 (21) | 1 (3) | 0 | 0 | 86.0% (87.8%) | 0 | 0 / 0 | yes |
| gave up, 0.5 | 1.3% | 256 (0.2%) | 81.1% | 25/30 | 20 (21) | 1 (3) | 0 | 0 | 85.8% (87.6%) | 0 | 0 / 0 | yes |
| gave up, 0.75 | 1.4% | 354 (0.3%) | 81.1% | 25/30 | 20 (21) | 1 (3) | 0 | 0 | 85.7% (87.4%) | 0 | 0 / 0 | yes |
| left, 0.25 | 2.8% | 1776 (1.5%) | 82.3% | 23/30 | 28 (30) | 1 (3) | 0 | 0 | 84.3% (85.6%) | 0 | 0 / 0 | yes |
| left, 0.5 | 4.4% | 3405 (2.8%) | 83.7% | 18/30 | 78 (88) | 3 (7) | 0 | 0 | 82.8% (84.0%) | 0 | 1 / 0 | **no** |
| left, 0.75 | 6.0% | 5068 (4.2%) | 85.2% | 13/30 | 149 (159) | 18 (29) | 0 | 0 | 81.5% (82.5%) | 0 | 6 / 0 | **no** |
| both, 0.25 | 3.0% | 1906 (1.6%) | 82.4% | 23/30 | 28 (31) | 1 (3) | 0 | 0 | 84.2% (85.5%) | 0 | 0 / 0 | yes |
| both, 0.5 | 4.7% | 3696 (3.1%) | 84.0% | 18/30 | 89 (101) | 3 (11) | 0 | 0 | 82.6% (83.4%) | 0 | 1 / 0 | **no** |
| both, 0.75 | 6.3% | 5424 (4.5%) | 85.5% | 11/30 | 162 (170) | 23 (35) | 0 | 0 | 81.2% (82.4%) | 0 | 6 / 0 | **no** |

**Passes:** gave up only at 0.25, 0.5 and 0.75; left only at 0.25; both at 0.25. **Fails:** left only and both, at 0.5 and 0.75 (left only at 0.5 misses by one run at 100 citizens and two at 500).

#### The registered expectations

| Expected | Verdict | Numbers, 100 / 500 citizens |
|---|---|---|
| Those who gave up are too few to matter: under 1 point of blank | **Held** | Blank up 0.3, 0.5, 0.8 points / 0.1, 0.3, 0.4 |
| With those who left, blank up about 2 to 7 points and turnout 1.5 to 6.5 | **Held at 100, wrong at 500** | At 100: blank +2.1 to +6.9, turnout +1.6 to +5.8. At 500: +1.8 to +5.2 and +1.4 to +4.5, under the range at 0.25 (left: blank +1.78, turnout +1.40; both: blank +1.91) |
| Its falsifier: turnout up without the blank, or by more than the returners | **Crossed at 500, by a hair** | Never up without the blank. At 500, turnout rose by more points than the returners are of registered in three arms (both 0.5, left 0.75, both 0.75), by 0.02 to 0.03 |
| With those who left, more than a third of runs above 0.85 from a share of 0.5 | **Held** | Above 0.85 at 0.5: left 11 / 12, both 13 / 12, of 30 (left at 100 by one run) |
| The winner's mandate drops by a few points, 4 to 5% of itself for both at 0.5 | **Held at 500, wrong at 100** on the size | Mean -5.1% (-4.4 points) / -4.0% (-3.5 points). Medians -6.3% / -5.1% |
| No recall comes of it | **Held** | 3 / 0 recalls in every arm, as today. Today has no recall at 500, so there any recall would have counted; none happened |
| The blank wins no presidential election | **Held** | 0 in all 18 arm-and-size runs. With those who left it is a finalist once or twice at 0.5 and 6 times at 0.75 (of 228 to 236 runoffs), never at 0.25; with only those who gave up, never |
| E6: blank and turnout rise together | **Held** | In all 18 |

The first-order estimate above was close: for example both at 0.5 gives blank 6.6 / 4.7% against 6.9 / 4.6% estimated, and 13 / 12 runs above 0.85 against 13 / 13.

### For you to choose

Five values pass the turnout rule. In plain words:

| Value | What it does |
|---|---|
| **Only those who gave up**, 0.25, 0.5 or 0.75 | **Almost nothing**, even at 0.75: blank goes from 1.9 to 2.7% at most (100 citizens) and from 1.0 to 1.4% (500), turnout up less than 1 point. At 500, as many elections reach 5, 10 and 20% as today. Few who gave up would find nobody acceptable |
| **Only those who left**, 0.25 | A small but visible blank vote: 4.0 / 2.8% of voters instead of 1.9 / 1.0%. About 1.5 to 2 more citizens in a hundred come to vote. The new president starts with about 2 points less mandate. No more recalls, and the blank never reaches a runoff |
| **Both groups**, 0.25 | The same, a little more: 4.2 / 3.0% |

**My suggestion: both groups, 0.25.** It passes at both sizes (25 and 23 runs of 30 inside the band, 20 needed). It has a visible effect, which "gave up only" has not. And it is closest to what you said: some come back, the rest (three in four of those who gave up or left and would find nobody acceptable) still stay home, without choosing between the two groups, since no data says which. "Left only" at 0.25 gives nearly the same figures, if you would rather those who only gave up stayed home.

**For the later consequences it depends on the threshold.** At 0.25 for both, a **5%** threshold is reached by 80 of 243 presidential elections at 100 citizens (37 today, so a third instead of 15%) and by 28 of 240 at 500 (20 today). A **10%** threshold is still rarely reached, by 11 (3 today) and by 1 (1 today), and **20%** by none. A bigger blank vote (0.5 or more of those who left) fails the rule, because turnout goes over 0.85 in too many runs. Shares between 0.25 and 0.5 were not tested.

**After your choice:** step 4 reads it once on seeds 1001-1030, and step 5 measures diversity on seeds 1-10 ([both done](#results-of-steps-4-and-5)). The setting was [turned on](#turned-on-in-the-scenario-profiles-rule-runs) after them.

### Steps 4 and 5: what was fixed before their first run

**The owner's choice, 2026-12-27:** 25% of both groups (`vote.blank_return_gave_up` and `vote.blank_return_left` at 0.25). They were told: "Your choice is then checked on 30 new simulated societies; nothing is turned on until you have seen that result."

**The confirmation seeds are 1001-1030, not 121-150** (the manager's decision, taken before any result on either block had been seen; 121-150 was the manager's choice, not the owner's). This page said no test page named 121-150. That was wrong: seeds 101-160 built the populations of an LLM test of the order of nomination lists ([OBS log](observations.md), `scripts/check_nomination_position_bias.py`, [EXP-024](../../exploration/EXP-024-bakeoff-position-bias-wording-field-order.md)), and seeds 101-140 gave a Blank win rate under an old configuration ([distribution plan](plan-distribution-positions-seeds.md)). Neither involved this mechanism or the choice of 0.25. **How 1001-1030 was checked as unused:** no seed of that block and no range reaching past 1000 in any tracked file (`git grep` over this branch, and over `docs/` and `fast_api_voter/` of every remote branch), and none in the notes, scripts, logs, run manifests or folder names under `/data/polity-runs/`. The highest block recorded below the catalogue's 100,000 is 601-1000 (press). The pass rule is unchanged. **1001-1030 is read once:** if the value fails there, it is not confirmed, and 121-150 is not gone back to.

**Step 4.** 30 years, 100 and 500 citizens, seeds 1001-1030: 0.25/0.25, and today's rules (0/0) on the same seeds. The value is **confirmed** if at least 20 of 30 runs keep their mean presidential turnout inside 0.5 to 0.85 **at both sizes**. Today's arm only shows what the value changes; it does not enter the rule. All four runs are made before any is read.

**Step 5.** Seeds 1-10, both sizes, 0.25/0.25 and today's rules, one commit. These seeds are not new (the plan fixes them), and the diversity line of today's rules on seeds 1-30 was seen in steps 1 to 3; that of 0.25/0.25 was not read.

- The measurement is that of the ten runs with the value on, compared to each other: run labels (`trajectory.py`'s), their entropy, the largest label's share, mean pairwise distance, and the engine's divergence thresholds (entropy at least 1 bit, largest share at most half).
- **A new kind of run** is a label some run has with the value on that no run of today's rules has, same seeds and size.
- **More varied than today's rules** needs both, at both sizes: higher label entropy, and a mean pairwise distance at least 10% higher, the two sets of ten standardised together (the script's line standardises each set by itself, so its two distances do not compare). Anything less is "not shown". 10% is a choice, not a finding, and ten runs cannot resolve a small difference. The comparison with today's rules is context the manager asked for; [the period's rule](polity-state-2026-11.md#4-the-plan) compares runs to each other.
- **The plan's falsifier, "the ten split on it",** is met if, with the value on, between one and nine of the ten runs have the blank at 10% or more of voters in some presidential first round, or in some runoff. Today's rules can split the same way, so their count is given beside it.

### Results of steps 4 and 5

**Confirmed: 0.25 of both groups passes on the new seeds**, with 22 of 30 runs inside the turnout band at 100 citizens and 23 of 30 at 500 (20 needed). No profile had it then; the owner [turned it on](#turned-on-in-the-scenario-profiles-rule-runs) the next day. **Diversity: no new label and not shown to be more varied, but the registered expectation is wrong at 100 citizens**, where the ten split on the blank.

Run on 2026-12-27, 22:05 to 22:15 (UTC-5), all eight runs at commit `51507028` (the code of `polity` after #1321; that commit changes only this page). Outputs are in `/data/polity-runs/blank-return-confirmation-2026-12-27/`: `commands.log` has each command as run, `.txt` what the script printed, `.json` its rows, `analyze.py` and `results.txt` the readings below, `SHA256SUMS` the rows' checksums.

**Step 4, seeds 1001-1030.** Read as in the tables of steps 1 to 3.

| | 100, today | 100, 0.25 | 500, today | 500, 0.25 |
|---|---|---|---|---|
| Runs inside the band, of 30 | 26 | **22** | 27 | **23** |
| Runs above 0.85 | 4 | 8 | 3 | 7 |
| Presidential turnout | 80.3% | 82.5% | 80.3% | 81.8% |
| Blank, of voters | 1.7% | 4.3% | 1.0% | 2.8% |
| Came back (of registered) | 0 | 522 (2.1%) | 0 | 1749 (1.5%) |
| Elections at 5% (outside) | 31 (32) | 86 (97) | 23 | 28 |
| Elections at 10% (outside) | 4 (6) | 9 (12) | 1 (3) | 1 (3) |
| Elections at 20%, at 50% | 0, 0 | 0, 0 | 0, 0 | 0, 0 |
| Winner's mandate, mean (median) | 87.2% (89.9%) | 84.6% (87.0%) | 86.5% (89.7%) | 84.8% (87.5%) |
| Recalls | 3 | 3 | 0 | 0 |
| Runoffs; blank a finalist; blank won | 209; 0; 0 | 218; 0; 0 | 239; 0; 0 | 239; 0; 0 |
| Presidential elections | 243 | 243 | 240 | 240 |

The changes in blank and turnout are close to those of seeds 1-30. The cost in the band at 100 citizens is larger: 4 runs leave it (26 to 22), against 1 there (26 to 25), so 2 runs are to spare instead of 5. At 500 it is 4 runs (27 to 23) against 3 (26 to 23).

**Step 5, seeds 1-10.**

| | 100, today | 100, 0.25 | 500, today | 500, 0.25 |
|---|---|---|---|---|
| Run labels | alternation 10 | alternation 10 | alternation 10 | alternation 10 |
| Label entropy; largest share | 0 bits; 100% | 0 bits; 100% | 0 bits; 100% | 0 bits; 100% |
| Mean pairwise distance, each set by itself | 3.40 | 3.41 | 3.13 | 3.11 |
| Mean pairwise distance, standardised together | 3.34 | 3.46 (+3.5%) | 3.13 | 3.11 (-0.5%) |
| Runs with the blank at 10% or in a runoff | 1 (seed 8) | 4 (seeds 3, 6, 7, 8) | 0 | 0 |

- **No new label:** every seed keeps its own.
- **Not shown to be more varied:** the entropy is the same, and the distance moves by less than the 10% bar.
- **The plan's falsifier is met at 100 citizens:** the ten split on the blank, 4 runs reaching 10% and 6 never. So the expectation is **wrong at 100** and held at 500. Today's rules split there too (1 run of 10), so the value widens a split more than it makes one.
- **The ten runs do not differ in kind, with or without it:** all ten are "alternation", below the engine's divergence thresholds (at least 1 bit, no label over half). That is a fact about today's rules on these seeds, not about the returners.

### Turned on in the scenario profile's rule runs

**2026-12-28, the owner's call:** the scenario profile sets both shares to 0.25 on the rule engine, and goes from version 18 to 19.

- **Rule runs only.** A run with a model keeps both at 0: the setting is untested with a model, and there the count is part of what agents are told. As for the coalition rules (ADR-048), the profile sets it by engine. Flagship and exploration keep their versions.
- **Old scenario checkpoints no longer resume**, a model run's included: the profile's version is part of the resume check, though a model run's rules are unchanged.
- **The three reference runs** ([`docs/runs/`](../../runs/README.md), and the site's export) stay as they are: they record version 10. A rerun is not required. Step 5 ran seeds 1 and 2 at the reference size on version 18: their turnout, 0.867 and 0.854 (already above 0.85), goes to 0.877 and 0.869 with the value. Seed 42 was not run.
- **Measured since, on 2026-12-28:** the [realism readings](realism-targets.md#results-at-version-19). On seeds 61-90 fewer runs pass the band (6 of 30 instead of 11) and 16 of 30 keep turnout inside it; R1 to R3 are not told apart from their values without the returners.
- **Published figures that describe an older profile**, not recomputed: the [coalition rules' tests](coalition-rules-tests.md) and the [failure signs](failure-signs.md), the count of section 2 and the tests of this section, the reference runs, and the catalogue of scenarios ([EXP-033](../../exploration/EXP-033-institutional-catalogue-ten-seeds.md)), with the figures that [features 0.4.0](features-0.4.0.md) and [STATUS](../../STATUS.md) quote from them.

## 9. The order of work after it

The owner's "Reasons first" and "Wait for the list" (S4) set it:

1. Step 1, built and tested: 25% of both groups, confirmed, and on in the scenario profile's rule runs since 2026-12-28.
2. **The list of reasons**, written by a model chamber, with "other". It needs model runs on the GPU. A rule voter cannot read a written list, so either voters are model-cast too, or the list is limited to what rules read (issues, the incumbent's record).
3. **Then the consequences:** the 5, 10 and 20% thresholds, the capped effect on the mandate (Q5 to Q8 open) and the chamber's bill (Q4).

For later, when the examination is designed: the rule engine could count an issue for each blank voter before any list exists (the one they weigh most, `issue_priorities`, or closer to why they voted blank, the one with the largest weighted gap to their best candidate). Under S4 nothing waits on that.
