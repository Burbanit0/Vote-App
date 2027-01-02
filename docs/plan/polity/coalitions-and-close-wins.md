# How long coalitions last, and whether narrow winners hold on

> **status:** definitions written on 2027-01-02, before any run was read (DATA-16). Two readings, **no target and no
> verdict**.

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
- **Left out:** governments formed in a run's last assembly term, which the end of the run cuts off.
- **A partnership** is the same set of parties in office without a break, across elections. One still standing at the
  end counts with the length it has, so the mean is a lower bound.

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
