# Realism targets for the simulated society

> **status:** written 2026-12-24, before any change made to reach them. The owner accepted the ranges on 2026-12-24.

**Why.** Before the next release the owner wants a more realistic society. The plausibility band
(`trajectory.PLAUSIBILITY_BAND`) checks effective parties, turnout level, volatility and how stable views are. It says
nothing about whether governments can legislate or incumbents survive. These targets add three readings, fixed before any
tuning, so that a change is judged by numbers chosen in advance.

## Targets

| | reading | target | now (seeds 1-30) |
|---|---|---|---|
| R1 | executive bills (president's and government's) that are enacted, pooled | **60% to 85%** | 15% (236 of 1600) |
| R2 | an eligible sitting president who runs again is re-elected, pooled | **60% to 80%** | 42% (42 of 100) |
| R3 | legislative turnout, mean of the last two elections minus the first two, median over runs | **-0.10 to 0.00** | -0.075 (in range) |

**Since 2026-12-27** the coalition rules (ADR-048) are on in the profile's rule runs: R1 is 59% on seeds 1-30 and 62% on 61-90, R2 49% and 55%
([test](coalition-rules-tests.md)). The "now" column is the profile before them. Seeds 31-60 were used by the failure signs, so 61-90 served as the holdout.
Since 2026-12-28 (version 19) some citizens also come back to vote blank ([ADR-051](../../adr/ADR-051-blank-return.md)):
no reading on this page includes them.

**Reported, no target:** the share of eligible presidents who run (67%, 100 of 150). A president the party does not
nominate has not "run", so R2 alone can be met by dropping weak incumbents: a change that lowers this share to reach R2
does not count. No published figure was found for it.

The band stays as it is. Now 10 of 30 runs pass all four of its checks.

## Where the ranges come from

| | figure | source |
|---|---|---|
| R1 | parliamentary governments see roughly 80% of their proposals adopted; in presidential regimes roughly 65% of government bills become law | Saiegh, "Lawmaking", Oxford Handbook chapter, [PDF](https://pages.ucsd.edu/~ssaiegh/chapter_oxford.pdf) |
| R1 | the lower house approves 74.2% of chief executives' bills on average (99% interval 72.3 to 76.1) | Saiegh, *Journal of Politics*, [PDF](https://pages.ucsd.edu/~ssaiegh/jop.pdf) |
| R2 | incumbents who stand again win 70% of the time, 2,230 contested presidential elections, 1788-2008 | Przeworski (2015: 104), as cited by Heyl and Llanos, GIGA Focus 2020, [PDF](https://d-nb.info/1238078796/34) |
| R3 | global turnout went from 76% (1980s) to 66% (2011-15); established European democracies fell by about 10% from the end of the 1980s | Solijonov, *Voter Turnout Trends around the World*, International IDEA 2016, p. 25, [PDF](https://www.idea.int/sites/default/files/publications/voter-turnout-trends-around-the-world.pdf) |

**Limits of these figures.**

- The ranges are wider than the sources' point values, on purpose: the polity is a president with a coalition and a drawn
  chamber, which matches neither regime in the sources.
- R1 counts enactment. The 74.2% counts approval by the lower house, which a later block or veto does not undo.
- R2's source covers two centuries and includes contests in regimes that were not democracies. It is cited second-hand.
  The same GIGA Focus gives a higher rate for Latin America, late 1970s to 2017: 24 of 27 (89%), above the range.
- R3's source is lower-house turnout, so R3 is read on the legislative elections. It says "about 10 per cent" without
  saying points, stops in 2015, and covers about 25 years against the runs' 30. Presidential turnout in the runs falls
  further (about 0.14 on the same seeds, first two elections against last two); no target is set for it.
- None of the sources was chosen by a systematic review.

## How they are measured

```bash
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_realism.py            # the baseline seeds, 1-30
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_realism.py --first-seed 31   # the holdout
```

The rule-only scenario profile (v12 when written), 30 years, 100 citizens, 14 seats. CPU, under a minute.

## Re-reading at version 19: what is read, and how

Written on 2026-12-28, before the first run. A re-reading of the published figures, **not a test**: nothing passes or
fails by it, and no setting is changed or tuned whatever it gives. **Neither block of seeds is new**: 1-30 and 61-90
were read for the [coalition rules](coalition-rules-tests.md), and the blank return's [own test](blank-vote.md#results-of-steps-1-to-3)
read the turnout band on 1-30.

- **Read:** R1, R2, R3, the share of eligible presidents who run, the runs inside the band, and the runs failing each
  of its four checks, at the page's size, on seeds 1-30 and 61-90.
- **Two arms, one commit:** the profile as it is (version 19), and the same with both blank-return shares at 0. What
  differs between them is put down to the blank return.
- **Check of the arm at 0:** it is compared with the [figures published for the coalition rules](coalition-rules-tests.md#results).
  A difference is traced to its cause, or reported as unexplained.
- **A target is read as met** only if both blocks are in range, as in the coalition rules' test.
- **Spread:** a run is the unit. Each figure gets a 95% interval from 10,000 resamples of its 30 runs, and each
  difference between the arms one from resampling seeds in pairs. A difference whose interval holds 0 is reported as
  not told apart from nothing on these runs.

```bash
cd fast_api_voter && export PYTHONHASHSEED=0
ZERO="--set vote.blank_return_gave_up=0 --set vote.blank_return_left=0"
for first in 1 61; do
    python scripts/polity_realism.py --first-seed $first --out v19-$first.json
    python scripts/polity_realism.py --first-seed $first $ZERO --out zero-$first.json
done
```

## Rules for reaching them

- A change is a mechanism with a reason that does not mention the target. A setting that fixes the number directly (for
  example a bonus to incumbents) does not count.
- Every change reports all three readings, the reported share and the band, not only the one it aims at.
- Work on seeds 1-30. A target is met only when seeds 31-60, not looked at until then, are also in range.
- A target that cannot be reached without breaking another is reported to the owner, not tuned around.
- Changing a range after seeing a result is a dated amendment here, with the reason.

## Not covered

- The model arm: these are read on the rule engine, which is the instrument (gate G2).
- Other facts worth a target later: how long coalitions last, how often a government falls, party birth and death.
