import { describe, it, expect } from 'vitest';
import {
  computeRanks,
  computeScores,
  mulberry32,
  ruleWinnerFromRanks,
  type NamedPt,
  type Pt,
  type Rule,
} from './playgroundVoting';
import { drawName } from './tieLot';
import { compressRanks, manipulationProbe } from './scorecard';
import { shakeWinRates } from './playgroundDynamics';
import { buildTrace, type VoteTrace } from './voteTrace';
import { explainWinner } from './explainWinner';
import { blankVerdict } from './blankVote';
import { backtest, type RealElection } from './realElections';
import { iterateDynamics } from './candidateDynamics';
import { CAMPAIGN_SCENARIOS, driftOf } from './campaignScenarios';
import { ballotSpace, orderOf, pipsFrom, PAPER_NAMES } from './ballotLanguages';
import { campLeader, yourRankOf } from './votePlay';

// The analyses around the counting rules: listing the candidates the other way round
// changes no name, and where an analysis restates a rule it names the rule's winner.

const FIELD: NamedPt[] = [
  { name: 'Ann', x: -0.5, y: 0 },
  { name: 'Ben', x: 0.5, y: 0 },
  { name: 'Cal', x: 0, y: 0.5 },
  { name: 'Dee', x: 0, y: -0.5 },
];
const REVERSED = [...FIELD].reverse();
/** `counts[name]` voters standing exactly on that candidate. */
const crowd = (counts: Record<string, number>): Pt[] =>
  FIELD.flatMap((c) => Array.from({ length: counts[c.name] ?? 0 }, () => ({ x: c.x, y: c.y })));
/** Ben and Cal tie exactly for second place. */
const TIED_SECOND = crowd({ Ann: 3, Ben: 2, Cal: 2 });

const names = (cands: NamedPt[]) => cands.map((c) => c.name);
const byName = (cands: NamedPt[]) => [...cands].sort((a, b) => a.name.localeCompare(b.name));
const winnerName = (voters: Pt[], cands: NamedPt[], rule: Rule) => {
  const ranks = computeRanks(voters, cands);
  const scores = rule === 'star' ? computeScores(voters, cands) : undefined;
  return cands[ruleWinnerFromRanks(ranks, cands.length, rule, scores, names(cands))].name;
};

/** A replay with every index turned into a name. */
const named = (trace: VoteTrace, cands: NamedPt[]) => ({
  winner: cands[trace.winner]?.name,
  highlights: trace.frames.map((f) => (f.highlight ?? []).map((i) => cands[i].name).sort()),
  explanation: explainWinner(trace, cands),
});

describe('analyses on exact ties, candidates listed both ways', () => {
  it('compression takes the same two frontrunners', () => {
    const run = (cands: NamedPt[]) =>
      compressRanks(computeRanks(TIED_SECOND, cands), cands.length, names(cands)).ranks.map((r) => [
        cands[r[0]].name,
        cands[r[r.length - 1]].name,
      ]);
    expect(run(REVERSED)).toEqual(run(FIELD));
  });

  it('the coalition probe tries the same challengers', () => {
    // Ben leads; Ann, Cal and Dee tie for the second challenger's place.
    const voters = crowd({ Ann: 2, Ben: 4, Cal: 2, Dee: 2 });
    for (const rule of ['plurality', 'two_round', 'irv', 'borda'] as Rule[])
      expect(manipulationProbe(voters, REVERSED, rule), rule).toEqual(
        manipulationProbe(voters, FIELD, rule)
      );
  });

  it('“shake” puts first the lot’s pick of two equal win rates', () => {
    const two = FIELD.slice(0, 2);
    const shake = (cands: NamedPt[], seed: number) =>
      shakeWinRates(cands, 'plurality', 11, seed, 'random', 2);
    const seed = Array.from({ length: 50 }, (_, i) => i).find(
      (s) => shake(two, s).rates.Ann === 0.5
    )!;
    expect(shake(two, seed).top).toBe(drawName(['Ann', 'Ben']));
    expect(shake([...two].reverse(), seed).top).toBe(shake(two, seed).top);
    expect(shake([], seed).top).toBeNull();
  });

  it('the replay and its explanation name the same candidates', () => {
    for (const rule of ['two_round', 'plurality', 'random_ballot', 'irv', 'star'] as Rule[]) {
      const run = (cands: NamedPt[]) => named(buildTrace(TIED_SECOND, cands, rule), cands);
      expect(run(REVERSED), rule).toEqual(run(FIELD));
      expect(run(FIELD).winner, rule).toBe(winnerName(TIED_SECOND, FIELD, rule));
    }
  });

  it('the lottery caption names the engine’s ballot when first places tie', () => {
    const voters = crowd({ Ann: 2, Ben: 2 });
    for (const cands of [FIELD, REVERSED]) {
      const trace = buildTrace(voters, cands, 'random_ballot');
      expect(trace.frames.at(-1)!.caption.params?.cand).toBe(cands[trace.winner].name);
    }
  });

  it('the blank-vote reading takes plurality’s leader', () => {
    const leader = (who: string[]) =>
      who[blankVerdict([0.4, 0.4], 0.2, 'france_today', undefined, who).winner!];
    expect(leader(['Ann', 'Ben'])).toBe(drawName(['Ann', 'Ben']));
    expect(leader(['Ben', 'Ann'])).toBe(drawName(['Ann', 'Ben']));
  });

  it('a best-response campaign moves each candidate the same way', () => {
    const voters = crowd({ Ann: 9, Ben: 9, Cal: 9, Dee: 9 });
    const run = (cands: NamedPt[]) => byName(iterateDynamics(cands, voters, 'borda').at(-1)!);
    expect(run(REVERSED)).toEqual(run(FIELD));
  });

  it('every campaign scenario drifts each candidate the same way', () => {
    const target = { x: 0.1, y: 0.1 };
    for (const sc of CAMPAIGN_SCENARIOS) {
      const run = (cands: NamedPt[]) => {
        const ctx = { voters: TIED_SECOND, candidates: cands, rule: 'plurality' as Rule };
        const drift = driftOf(sc, { ...ctx, dims: 2, strength: 0.6 })!;
        return byName(drift(cands, target, 0.5, 0.6));
      };
      expect(run(REVERSED), sc.id).toEqual(run(FIELD));
    }
  });

  it('a voter’s own tie on the “your turn” page', () => {
    const affinity = [0.7, 0.7, 0.2, 0.2];
    const ranked = (who: string[], a: number[]) => orderOf(a, who).map((i) => who[i]);
    expect(ranked([...PAPER_NAMES].reverse(), [...affinity].reverse())).toEqual(
      ranked([...PAPER_NAMES], affinity)
    );
    expect(orderOf(affinity).map((_, k) => yourRankOf(affinity, orderOf(affinity)[k]))).toEqual([
      1, 2, 3, 4,
    ]);
  });

  it('the paper’s other ties follow that order too', () => {
    // The last three liked alike: the lot's first is the last listed of them.
    const alike = [0.1, 0.5, 0.5, 0.5];
    const first = orderOf(alike)[0];
    expect(first).toBe(3);
    for (const lang of ['one', 'points'] as const)
      expect(ballotSpace(alike, lang)[0].rank[0], lang).toBe(first);
    expect(ballotSpace(alike, 'approve')[1].score![first]).toBe(1);
    // Two pips over three equal shares go to the first two of the voter's order.
    const pips = pipsFrom([1, 1, 1], 2);
    expect(orderOf([1, 1, 1]).map((i) => pips[i])).toEqual([1, 1, 0]);
    // A field longer than the paper's still has an order.
    expect([...orderOf([1, 1, 1, 1, 1, 1])].sort()).toEqual([0, 1, 2, 3, 4, 5]);
  });

  it('the leading camp is plurality’s winner of the first choices', () => {
    const camps = [4, 4, 1, 1];
    const ballots = camps.flatMap((n, i) => Array.from({ length: n }, () => [i]));
    expect(campLeader(camps)).toBe(
      ruleWinnerFromRanks(ballots, 4, 'plurality', undefined, PAPER_NAMES)
    );
  });
});

describe('the real-ballot backtest agrees with the engine’s rules', () => {
  const WHO = ['Ann', 'Ben', 'Cal', 'Dee'];
  const METHODS: Rule[] = ['plurality', 'two_round', 'irv', 'condorcet', 'minimax'];

  it('same winner on small ballot boxes full of ties, whatever the listing', () => {
    const rnd = mulberry32(5);
    for (let box = 0; box < 300; box++) {
      const ranks = Array.from({ length: 2 + Math.floor(rnd() * 6) }, () =>
        [0, 1, 2, 3]
          .map((i) => [rnd(), i])
          .sort((a, b) => a[0] - b[0])
          .map(([, i]) => i)
      );
      // The box with the candidates listed in `order` (names by index of WHO).
      const election = (order: number[]): RealElection => ({
        id: 'x',
        title: 'x',
        titleEn: 'x',
        source: 'x',
        candidates: order.map((i) => WHO[i]),
        voters: ranks.length,
        ballots: ranks.map((r) => ({ n: 1, groups: r.map((i) => [order.indexOf(i)]) })),
      });
      const listed = backtest(election([0, 1, 2, 3])).results.map((r) => r.winner);
      const engine = METHODS.map(
        (rule) => WHO[ruleWinnerFromRanks(ranks, 4, rule, undefined, WHO)]
      );
      expect(listed, JSON.stringify(ranks)).toEqual(engine);
      const reversed = backtest(election([3, 2, 1, 0])).results.map((r) => r.winner);
      expect(reversed, JSON.stringify(ranks)).toEqual(listed);
    }
  });
});
