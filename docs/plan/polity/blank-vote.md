# The blank vote with consequences: the count, the studies, the questions

> **status:** written 2026-12-27 for the owner to decide from. **Nothing is built or agreed**: no setting, no test, no ADR. The count below is a description, not a confirmatory test. [Item 4 of the 0.4.0 features](features-0.4.0.md) has the choices already made (2026-12-25): enough blank votes make the citizen chamber examine the issue and weaken the leader's mandate, up to a cap; voters pick a reason from a list the chamber writes, with "other"; blanks are tested inside and outside the valid votes, at 5%, 10% and 20%.

## In short

- **In the scenario profile almost nobody votes blank:** 1.0 to 1.9% of voters in the presidential first round, 0.5 to 0.7% at legislative elections. A 10% threshold is reached in 1 to 3 presidential elections out of about 240 (3 to 8 counted "outside") and at no legislative one; 20% never.
- **That is not satisfaction.** About 20% of citizens stay home there, and a third to a half of those would have found nobody acceptable had they voted: 6 to 10% of all citizens. Most of these have left politics for good.
- **In the flagship profile** (the runner's default, where nobody abstains) blanks are common: 7.7% to 13.5% in the presidential first round.
- **So the reasons come first**, as item 4 foresaw: with today's rules, consequences at 10% or 20% would almost never fire in scenario runs.

## 1. What a blank does today

Checked in the code at `7357368a`.

| | today |
|---|---|
| Who votes blank | A citizen for whom no candidate (or no party) is within their own tolerance (`blank_threshold`): distance on the issues, which some profiles correct for the incumbent's record. This is the only reason simulated. |
| Presidential, first round | The blank is a candidate like any other: it counts in the majority ("inside") and can reach the runoff. |
| The 50% rule | More than 50% blank first choices cancels the election; it is held again without those candidates. It can be cancelled three times; the third rerun is accepted whatever the blank share. **Off in `polity_config.yaml`, on in the flagship, exploration and scenario profiles** (`blank_vote_competitive`), so the reference page ("off by default") and item 4 ("on in every profile") were both right. |
| Presidential, runoff | There is no second ballot: each first-round ranking is counted for the finalist it ranks higher. A voter can vote blank in the runoff only if the blank is itself a finalist. If the blank wins, nobody is elected. In the three profiles the vacant office is then voted on again the next quarter (`snap_election_on_recall`), **with the same candidates allowed and no limit on repeats**. |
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
| **Runoff, as counted today** (of voters) | 8.3% | 0% | 0% | 0% |
| **Runoff: neither finalist acceptable** (of voters) | 26.0% | 21.2% | 7.0% | 7.0% |

The last line is what a runoff blank would be **if the ballot allowed one**; today those ballots go to one of the two finalists.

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
| E6 | **If** citizens who stay home with nobody acceptable vote blank instead: bringing back only those who gave up moves presidential blanks from 1-2% to about 1.5-3%, so 10% still almost never fires. Including those who left: at most 8 to 12% of presidential voters and 11 to 12% of legislative ones; 10% would sometimes be reached, 20% rarely | Blank rises by more than these, or abstention does not fall by the same voters |
| E7 | **If** the chamber can put the most-cited issue to a bill: policy moves toward the median on it, and fewer citizens cite it at the next election than at the one that triggered the bill | The share citing it does not fall |

**Diversity measurement.** A new mechanism needs one ([the period's rules](polity-state-2026-11.md#4-the-plan)): ten seeds on one commit with it on, the runs compared to each other (block labels and the distance between trajectories, as `trajectory.py` reads them). **Expected: no more varied than today at 10 or 20%**, since it rarely fires; if anything varies, it is where Q2 makes blanks common. Societies that stay as alike as today would mean the mechanism adds rules and no variety.

## 5. The 50% rule

**Suggestion: keep it as it is.** It is close to Colombia's rule (which repeats once, where the engine allows three times), it costs nothing, and it never fired in these runs (highest first-round share: 46% in the flagship, 14% in the scenario profile).

One thing does not match. A blank that wins the **runoff** also leads to a new vote, but with the same candidates allowed and no limit: in the flagship at 100 citizens, 162 new votes followed an election nobody won. Colombia gives the blank no legal effect in a second round, so it offers no model for this case.

## 6. What the capped effect adds to the mandate

Today, with `b` the blank share, the mandate is the share of ballots that rank the winner above the blank. Each blank voter is already missing from it, **exactly like a supporter of a loser who finds the winner unacceptable**. Blank voters are only 7 to 14% of those missing in the scenario profile (23 to 32% in the flagship).

- **Suggested:** when `b` is at or above the threshold `t`, take `min(cap, b − t)` off the starting mandate, once. With `t` = 10%, `b` = 14% and a cap of 10 points: the 14 points are already missing today, and 4 more are taken. Nothing changes under the threshold.
- **Be clear that this gives a blank above the threshold a second weight.** A mandate "weaker than today" cannot be had otherwise; the threshold and the cap limit it.
- **To count each blank only once** instead: measure the mandate over candidate votes only, then take `min(cap, b)` off above the threshold. The cost: under the threshold a president's mandate is **higher** than today.
- **The bite is small either way.** In the scenario profile the mandate is half of a president's support (the other half is approval), so 4 points off the mandate lower long-run legitimacy by about 2.

## 7. Questions for you

| # | Question | Suggestion |
|---|---|---|
| Q1 | Reasons before consequences? Today there is one reason, and in scenario runs almost nobody uses it | **Yes.** First a step on who votes blank and why, then the consequences, then the screen |
| Q2 | Once blank counts, may a citizen with nobody acceptable vote blank **instead of giving up or leaving**? Those who only gave up are too few to matter (E6) | **Yes, for both**, as its own setting, off by default, with its own test. It changes [ADR-021](../../adr/ADR-021-engagement.md), where anger ends in silence only |
| Q3 | Which reasons in the first list? | Four: **no one is close to me on issue X** (the issue they weigh most), **I reject those in power**, **I reject all the parties**, **other**. The first exists (the issue is not recorded), the next two need a rule from record and anger. No mistakes, no lack of information: the model has neither. **This departs from your 25 December choice** (a list the chamber writes, with "other"): the rule engine cannot write one, so the list would be ours and "other" would stay empty until a model chamber writes it |
| Q4 | What does "the chamber examines the issue" do? | It **puts a bill on the most-cited issue** before the assembly, like any bill. This gives the chamber a power it does not have ([ADR-009](../../adr/ADR-009-ordinary-legislation.md) would change). The cheaper form, a report only, changes nothing in a run |
| Q5 | Which formula for the weaker mandate, and what cap? | `min(cap, b − t)` with a **cap of 10 points**, 5 tested too |
| Q6 | Which elections and round trigger what? | Presidential first round: both consequences. Legislative: the chamber only, since no leader's mandate comes from it. Not the runoff |
| Q7 | Inside or outside the valid votes? | Test both, as decided; **default inside**, which is how the engine counts a majority today. At 5% the two differ little; at 10% "outside" is reached up to three times as often (3 against 8 elections in the scenario profile) |
| Q8 | Which threshold by default? | Decide after Q2 is measured. Expect **20% never to fire**, and 10% rarely |
| Q9 | A blank that wins the runoff already brings a new vote, with the same candidates and no limit. Bar them, as the 50% rule does? | **Yes**: bar them and count it as one of the three cancellations |
| Q10 | A blank in the runoff for those who accept neither finalist? | **Not in the first version**: it can change who wins. It is where real blank shares are highest |
| Q11 | Organised groups, mistakes, blanks cast only to reach a threshold? | **Leave out of the first version** and say so on screen. Organised calls would be the first to add |
| Q12 | Rule runs only? | **Yes**, like the coalition rules: no model run can test it now. The chamber writing the list (Q3) would then wait for model runs |
