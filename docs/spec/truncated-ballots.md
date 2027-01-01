# Truncated ballots and equal ranks: what each engine does today

> **status:** measured; the convention was decided on 2026-12-25 and is built on both engines. Work order P3-5 of
> [`WORK_ORDERS_2026-11.md`](../plan/vote-app/WORK_ORDERS_2026-11.md), Phase 3 of
> [`PLAN_GLOBAL_2026-11.md`](../plan/vote-app/PLAN_GLOBAL_2026-11.md) (2026-11-15). The page says
> what the two engines do now. The convention they follow (question D4) is at the end. **Every table cell is parsed and compared with a test's
> measurement**: `voter-app/src/lib/truncatedBallots.test.ts` (the client's side, and this page) against
> the fixture `voter-app/src/lib/__fixtures__/truncatedBallots.json`, which
> `fast_api_voter/scripts/gen_truncated_ballots.py` generates from the backend's own rules and
> `fast_api_voter/api/tests/test_truncated_ballots_fixture.py` keeps in step; the backend's readings
> are also pinned on literal ballots in `fast_api_voter/api/tests/test_truncated_ballots_as_is.py`. The
> prose around the tables is explanation, and is not machine-checked.

## What was measured

A **truncated ballot** is a ranking that lists only some of the candidates (a bullet vote `[A]`, a
two-place ballot `[B, C]`). An **equal rank** is a voter exactly as near to two candidates as to each
other. The experiments below set the two engines' readings side by side.

1. **The "duel" probe**, on the 21 ordinal rules the engines share: `[[A], [A], [A], [B, C], [B, C]]`,
   three bullet votes for A and two ballots B then C; nobody ranks D. On the backend
   no winner depends on the seed (the generator refuses one that does), anti-plurality apart, whose
   tie there is drawn at the default seed. The client's cell lists every winner it gives over all 24 listings of the
   four candidates (`A, B, C, D` means the winner depends on the order the candidates are listed in).
2. **60 short-ballot profiles** of 5 to 9 ballots over A, B, C, D, each ballot ranking 1 to 4 of them.
   *Disagree on* counts the profiles where the two winners differ. These counts include ties each
   engine draws by lot (the client always at seed 0), so they size the gap; they do not say why.
   **60 profiles with an unranked candidate** are counted the same way, the four candidates named to
   the backend as on offer: two picked so that the unranked A wins (under Coombs, under
   anti-plurality), 58 drawn from only two or three of A, B, C, D, 3 to 9 ballots each.
3. **Equal ranks**: nine voters, several exactly equidistant from A and B or from C and D, turned
   into ballots by each engine's own way (the backend's `rankings_from_utilities`, the client's
   `computeRanks`), the candidates listed as given and reversed. One electorate only. *Follows the
   listing* says whether reversing the order changes the winner.
4. **The "field" probe**: `[[D, B], [C, D], [B, C]]`, a profile on which nobody ranks A.
5. **A cut score ballot** (five score rules): the backend's `project_ballot` ("rank_truncated", the top
   2 scored 1.0 and 0.5, the rest 0) on seven voters, handed to both engines as the same matrix, a
   matrix on which the winner is the same under every seed.
6. **A cut grade ballot** (approval, majority judgment): nine voters' 0 to 5 grades (multiples of 0.2),
   in full and cut to their top 1 and top 2, read as grades by majority judgment and as 0/1 approvals
   (grade 0.6 or more) by approval. Each engine derives these two from utility its own way
   (`CLAUDE.md`), so the ballot is shared as in the parity harness. The client has no truncation: it
   only forwards `ballot.truncate_at` to the backend's profile endpoint.
7. **Equal scores**: two candidates every voter grades alike, the field listed as given and reversed,
   for the seven non-ordinal rules.

## The 21 ordinal rules

| Rule | Family | Duel probe: backend elects | client elects | Same? | 60 profiles: engines disagree on | Unranked candidate, 60 profiles: engines disagree on | Equal ranks: backend follows the listing | client follows the listing | Same winners? |
|---|---|---|---|---|---|---|---|---|---|
| `plurality` | rank-reading | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `two_round` | rank-reading | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `irv` | rank-reading | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `bucklin` | rank-reading | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `dowdall` | rank-reading | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `coombs` | rank-reading | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `anti_plurality` | veto | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `borda` | positional | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `nanson` | positional | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `baldwin` | positional | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `condorcet` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `minimax` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `schulze` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `ranked_pairs` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `kemeny` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `black` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `raynaud` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `benham` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `river` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `smith_irv` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |
| `split_cycle` | pairwise | A | A | yes | 0/60 | 0/60 | no | no | yes |

(`condorcet` is the client's name for Copeland's method, `kemeny` for the backend's `kemeny_young`.)

## The field probe

| Rule | Backend elects (across seeds) | Backend, default seed | Client elects | Same? |
|---|---|---|---|---|
| `anti_plurality` | B, D | D | D | yes |
| `coombs` | B, C, D | C | C | yes |

## The other seven rules

A cut ballot, five score rules (the backend's `rank_truncated` at 2 places, one matrix for both):

| Rule | Backend elects | Client elects | Same? |
|---|---|---|---|
| `score` | C | C | yes |
| `star` | C | C | yes |
| `cumulative` | C | C | yes |
| `maximin` | B | B | yes |
| `nash` | B | B | yes |

A ballot in full, cut to 1 place, cut to 2 places (approval and majority judgment, the shared ballot):

| Rule | Whole ballot | Top 1 | Top 2 | Both engines alike? |
|---|---|---|---|---|
| `approval` | C | D | B | yes |
| `majority_judgment` | C | D | B | yes |

Equal scores (A and B graded alike by everyone; listed, then reversed), the winner on each engine:

| Rule | Backend | Client | Same? |
|---|---|---|---|
| `score` | A, A | A, A | yes |
| `star` | A, A | A, A | yes |
| `cumulative` | A, A | A, A | yes |
| `maximin` | A, A | A, A | yes |
| `nash` | A, A | A, A | yes |
| `approval` | A, A | A, A | yes |
| `majority_judgment` | A, A | A, A | yes |

So on a ballot both engines are handed alike, the seven agree, and a tie in scores is drawn the same way
whichever way the candidates are listed. What differs for approval and majority judgment is the step
before: how each engine turns a voter's utility into the ballot, and that only the backend can cut it.
That step is not measured on this page.

## The readings, one family at a time

**Rank-reading rules** (plurality, two-round, IRV, Bucklin, Dowdall, Coombs): they read a ballot from its
top (Coombs also from its last place, below), and a short ballot ends where it ends. The engines agree on the
duel probe and on all 60 profiles.

**The Blank in a two-round runoff.** A ballot that ranks the candidate named `Blank` above both finalists
counts for neither of them, on both engines (backend `get_two_round_winner`, client `runoffCounts`);
when the Blank is itself a finalist it is counted like one. The finalist with more votes wins, however
many ballots counted as blank. A ballot that ranks no Blank is counted as before.

**The last place** (anti-plurality, Coombs). A ballot that ranks every candidate has its last ranked
one. A short ballot's last place goes to one of the candidates it leaves out, drawn by the voter's own
lot: each engine reads the ballot as its ranked candidates, then the others in that voter's lot order
(backend `_read_from_the_bottom`, client `readFromTheBottom`; `test_tie_lot.py` and `tieLot.test.ts`
pin the same orders). So a bullet vote never vetoes its own choice. A voter is their `voter_id`, else
their place in the list of ballots, so reordering short ballots can change the winner. A ballot that
ranks nobody has no last place. On the duel probe two candidates are vetoed as little as each other,
and the lot draws A on both sides at the default seed.

**Positional** (Borda, Nanson, Baldwin). Both engines count points over the field: on `m` candidates a
ranked one gets `m - 1 - p` at place `p`, so a bullet vote `[A]` gives A `m - 1`, and a candidate a
ballot leaves out gets nothing. In Nanson and Baldwin, `m` is the candidates still standing. The
backend's field is the candidates its caller names, else those the ballots name; a name outside a
named field is struck off. Polity's election tally names its nominees, and the Blank when it is a
choice. Nanson and Baldwin can then miss the Condorcet winner of short ballots, which they cannot on
full ones: a left-out candidate's points no longer follow from its duels.

**When no ballot ranks anyone**, the engines differ: the backend elects nobody, and the client, which
never gets such a ballot, draws a candidate.

**Pairwise.** Both engines read one duel count (backend `_pairwise_wins`, client `pairwise()`): a
candidate a ballot leaves out is **below every ranked one**, a ballot that ranks neither of two
candidates casts **no vote** in their duel, and a candidate defeats another when more ballots prefer it,
however many say nothing. On `[[A, B], [C]]`, A beats B once, A beats C once, and C beats A and B once.
Minimax weighs a defeat by its margin on both sides. Black and Split Cycle fall back on Borda, counted
as above.

**The field.** The candidates on offer, so one that no ballot ranks is in the count and can win. The
client counts all `m`. A backend rule cannot know who was on offer unless its caller says so
(`candidates=`): without that, it reads the field off the ballots. Naming the field matters to the
seven rules that take it. Borda, Nanson, Baldwin, Black and Split Cycle count points over it.
Anti-plurality and Coombs can elect a candidate nobody ranks, and are the only rules that can
(Coombs rarely: it takes several candidates leaving at once, or a lot among all those left). The other fourteen give such a
candidate no first place and no duel won, so they take no field. Polity's election tally names its
nominees; no other caller in the app hands one of the seven short ballots. On the field probe A can
be vetoed like any candidate a ballot leaves out, and neither engine elects it. The seeds move the
backend's winner there: the lot also draws ties between candidates.

**Equal ranks.** Neither engine's rules ever see a tie: both turn equal utilities into a strict ranking
first, and both order a voter's own tie by one lot, seeded with the voter's index (the backend since
#662; the client's `computeRanks`, its twin, since D4). On this electorate reversing the listing moves
nothing in any of the 21 rules, and the two engines elect the same candidate.

## Questions for the owner (D4)

These were the disagreements work order P3-6 (one convention) waited on. **Answered by the owner on
2026-12-25**: 1, the backend's reading (below every ranked candidate, no duel between two unranked);
2, points by the field; 3, the candidates on offer; 4, a client twin of the backend's per-voter lot;
5, no truncated ballots in the live playground for now. Asked separately the same day: in
anti-plurality and Coombs, a short ballot's last place goes to one of the unranked candidates, drawn
by the voter's lot. P3-6 landed this in steps and both engines now follow all of it. The tables above
show the engines as they are. The questions below are as they were asked, before those answers.

1. **A candidate a ballot leaves out, in a duel.** Below every ranked candidate and no duel between two
   unranked ones (the backend)? Or abstention for both? The client's reading depends on the listing,
   which breaks the invariant of `LISTING_ORDER_TIES.md`, so it is not a candidate. Seven rules share the
   backend's count; Minimax and Schulze, and the fallbacks of Black (Borda) and Benham (IRV), would each
   need the same decision of their own.
2. **A candidate a ballot leaves out, in Borda-type points** (Borda, Nanson, Baldwin; Black falls back
   on Borda). Points by the ballot's own length (the backend: a bullet vote is worth nothing), by the field
   (the client: it is worth `m - 1`), or do the unranked share the leftover points evenly?
3. **The field.** The candidates the ballots name (the backend), or the candidates on offer (the client)?
   It decides whether a candidate nobody ranks can win, in anti-plurality and Coombs on the probes.
4. **A voter's own tie, on the client.** `computeRanks` follows the listing in all 21 rules, which breaks
   the invariant of `LISTING_ORDER_TIES.md` (it is recorded there as open): the same per-voter lot as the
   backend (which needs a client twin of `tie_lot.ranking`), or another way?
5. **Truncation on the client.** Does the client get truncated ballots at all? Today the playground's
   ballot type is only sent to the backend, so the live winner always reads full ballots.
6. **Equal scores.** Nothing to decide today: both engines draw a tie in scores the same way, and the
   listing does not move it. Recorded so that P3-6 does not reopen it.
