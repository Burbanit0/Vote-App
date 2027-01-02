# How long coalitions last, and whether narrow winners hold on

> **status:** read on 2027-01-02 (DATA-16), definitions written first ([readings](#readings)). Two readings, **no
> target and no verdict**. A coalition government lasts **2.6 years** of a 4-year term (2.9 without those
> that broke in the quarter they formed). A narrow winner's party holds
> the presidency one term later more often than a narrow loser's: **36% against 25%**.

## The runs

The **200 runs of the [budget test](budget-test.md) at version 23's settings** (arm `half-weak+block`, seeds
4001-4200): rule engine, 30 years, 100 citizens, 14 seats, the coalition rules on.

The line asked for existing runs. Their rows were kept (`/data/polity-runs/budget-test/`), not their journals, and
the rows hold neither a coalition's dates nor a vote's margin. So these are **replays of the recorded runs**, from the
same seeds and settings, by `fast_api_voter/scripts/polity_coalitions_close_wins.py`. It compares each replayed run's
whole row with the stored one and stops at the first that differs. No setting and no seed is new.

## Definitions

**Coalition.** A government of **two or more parties**. A single party with a majority, and no majority at all, are
counted apart.

- **A government's life** runs from its formation to the next formation or failure to form: the next legislative
  election at the latest, even if the same parties return, or earlier when a partner leaves (ADR-042). This is the
  usual way cabinets are counted.
- **Left out:** the government formed at the election on the run's last tick, which never governs. (Legislative
  elections fall every four years from year 2, the last one at the end of the run.)
- **A partnership** is the same set of parties in office without a break, across elections. One still standing at the
  end counts with the length it has, so the mean is a lower bound. Still standing: the same parties form the
  government at that last election.

**Narrow.** In the deciding count of a presidential election (the runoff, or the first round when one candidate has
more than half), the winner leads the second candidate by **under 10 points of the votes cast for the two**: less than
55% against 45%. Also printed at 5 points. A runoff against the Blank has no losing candidate and is left out.

**Hold power one term later.** The president elected at the **next presidential election** belongs to the party of
the narrow winner, or to the party of the narrow loser. The party, not the person. Elections with no next one in the
run are left out, as are candidates with no party. All that is left out is counted.

**Added after the first replay, which stopped on it before any figure was computed:** winner and second candidate can
belong to the same party. Such an election is left out too, since one party cannot be told apart from itself.

**Reading.** For each narrow election, did the winner's party hold the presidency after the next one, and did the
loser's party? The two shares, and winner less loser.

**Margins.** Each figure pools all runs and has a 95% interval from 10,000 resamples of the seeds, the run being the
unit.

## Readings

2027-01-02, scenario profile **version 23**, 200 runs (seeds 4001-4200), 30 years. Every replayed run's row is
identical to its stored one. Replayed at commit 7b880bc6; output and rows in
`/data/polity-runs/coalitions-close-wins-2027-01-02/`.

### How long coalitions last

| reading | figure | 95% interval | cases |
|---|---:|---|---|
| share of the time under a coalition, from year 2, the first assembly | 97% | 96% to 98% | 200 runs |
| share under one party; with no majority | 1.7%; 1.3% | 1.0% to 2.6%; 0.9% to 1.7% | 200 runs |
| **a coalition government's life, years** | **2.59** | 2.52 to 2.65 | 2101 governments |
| governments a partner left before the next election | 36% | 35% to 38% | 2101 |
| the same partners unbroken, across elections, years (lower bound) | 2.92 | 2.82 to 3.03 | 1858 partnerships |
| partnerships still standing at the run's end | 2.7% | 2.0% to 3.4% | 1858 |

A legislative term is four years, and about a third of governments lose a partner before it ends.

**Many governments last no time at all** (added after the first reading, from the code review). 242 of the 2101 lose a
partner in the quarter they form, and count above as lasting 0 years; so do 228 of the 1858 partnerships. The
definition did not foresee it and is kept; without them:

| reading, those of no length left out | figure | 95% interval | cases |
|---|---:|---|---|
| a coalition government's life, years | 2.92 | 2.86 to 2.99 | 1859 |
| governments a partner left before the next election | 28% | 26% to 30% | 1859 |
| partnership, years (dropped, neighbours not re-joined) | 3.33 | 3.23 to 3.45 | 1630 |

### Do narrow winners hold on

1616 presidents were elected. Left out: 200 with no next election (the last of each run), 86 where the winner and the
second candidate share a party, 3 with no second candidate. **1327 are read**, median lead 19.5 points.

| after the next presidential election | lead under 10 points (349 cases, 167 runs) | lead under 5 points (180 cases, 121 runs) |
|---|---|---|
| the narrow winner's party holds the presidency | 36% (31% to 41%) | 36% (29% to 43%) |
| the narrow loser's party holds it | 25% (20% to 29%) | 24% (18% to 30%) |
| **winner less loser** | **+11 points (+3 to +19)** | **+12 points (+1 to +24)** |

- **In these runs a narrow winner's party holds power one term later more often than a narrow loser's.** The two
  intervals of the difference are above zero, the one at 5 points only just.
- **Both are under half:** in 138 of the 349 close cases (40%), neither holds it; another party takes the
  office. No party is founded or dissolved in these rule runs.
- **"One term later" is the next presidential election.** In 30 of the 1327 it came before the four years were out.
- **It is not a measure of what office gives.** Winner and loser of a close vote may differ in other ways, and no
  such difference was looked at.
- **No target and no real-world figure:** none was checked, so none is given.

**A correction after the first write-up** (spec check). The script counted the government formed on the run's last
tick, which never governs, as a partnership, and marked up to three partnerships of one run as still standing. It read 2013 partnerships
of 2.70 years, 17% still standing, and 383 of no length. The government figures and the close votes did not change.
The meaning of "still standing" above was written with this correction, after the first figures. Counting every
partnership in office up to the last tick, whatever that election then formed, would give 10% (187 of 1858).
