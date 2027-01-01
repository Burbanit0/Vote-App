import { describe, it, expect } from 'vitest';
import { countWithLot, drawsByRule, type LotDraw } from './lotDraws';
import { mulberry32, ruleWinnerFromRanks, type NamedPt, type Rule } from './playgroundVoting';
import { drawName, withDraws } from './tieLot';
import { buildTraceFromBallots } from './voteTrace';
import { explainWinner } from './explainWinner';
import { LEADER_RULES, winnersByRule } from './scorecard';
import { sincerityProbe, strategicVote } from './playgroundSincerity';

const WHO = ['Ann', 'Ben', 'Cal', 'Dee'];
/** `[ranking, how many]` → one ballot per voter. */
const ballots = (...boxes: [number[], number][]): number[][] =>
  boxes.flatMap(([r, n]) => Array.from({ length: n }, () => r));
const draws = (ranks: number[][], m: number, rule: Rule, scores?: number[][]) =>
  countWithLot(ranks, m, rule, scores, WHO.slice(0, m)).draws;

describe('countWithLot — a draw is told when it decided something', () => {
  it('a winner drawn among two, then among three', () => {
    for (const m of [2, 3]) {
      const ranks = WHO.slice(0, m).map((_, i) => [
        i,
        ...[0, 1, 2].slice(0, m).filter((c) => c !== i),
      ]);
      const { winner, draws: made } = countWithLot(
        ranks,
        m,
        'plurality',
        undefined,
        WHO.slice(0, m)
      );
      expect(made).toEqual([{ place: 'winner', tied: WHO.slice(0, m), picked: WHO[winner] }]);
    }
  });

  it('a clear count tells nothing, nor does a tie below the winner', () => {
    expect(draws(ballots([[0, 1, 2], 3], [[1, 2, 0], 1], [[2, 1, 0], 1]), 3, 'plurality')).toEqual(
      []
    );
    expect(draws([], 3, 'plurality')).toEqual([]);
  });

  it('two tied for first both reach the runoff: their order is not a draw', () => {
    // Ann 3, Ben 3, Cal 1; Cal's voter settles the runoff.
    const ranks = ballots([[0, 1, 2], 3], [[1, 0, 2], 3], [[2, 0, 1], 1]);
    expect(draws(ranks, 3, 'two_round')).toEqual([]);
  });

  it('a runoff place drawn among two, then the runoff decided by votes', () => {
    const ranks = ballots([[0, 1, 2], 4], [[1, 0, 2], 3], [[2, 0, 1], 3]);
    const made = draws(ranks, 3, 'two_round');
    expect(made).toEqual([
      { place: 'runoff', tied: ['Ben', 'Cal'], picked: drawName(['Ben', 'Cal']) },
    ]);
  });

  it('three tied for two places: each place is a draw, and so is a tied runoff', () => {
    const ranks = ballots([[0, 1, 2], 1], [[1, 2, 0], 1], [[2, 0, 1], 1]);
    const made = draws(ranks, 3, 'two_round');
    expect(made.map((d) => [d.place, d.tied.length])).toEqual([
      ['runoff', 3],
      ['runoff', 2],
    ]);
    // Two voters, one each: no majority, a runoff, tied too.
    expect(
      draws(
        [
          [0, 1],
          [1, 0],
        ],
        2,
        'two_round'
      ).map((d) => d.place)
    ).toEqual(['winner']);
  });

  it('STAR: a place by lot, and a runoff tied on votes and on stars', () => {
    const ranks = ballots([[0, 1, 2], 2]);
    const place = draws(ranks, 3, 'star', [
      [1, 0.4, 0.4],
      [1, 0.4, 0.4],
    ]);
    expect(place).toEqual([
      { place: 'runoff', tied: ['Ben', 'Cal'], picked: drawName(['Ben', 'Cal']) },
    ]);
    const win = draws(
      [
        [0, 1],
        [1, 0],
      ],
      2,
      'star',
      [
        [1, 0],
        [0, 1],
      ]
    );
    expect(win.map((d) => d.place)).toEqual(['winner']);
    expect(draws(ranks, 3, 'star')).toEqual([]); // no scores: plurality, and a clear one
  });

  it('the lottery’s stand-in draws nothing', () => {
    expect(
      draws(
        [
          [0, 1],
          [1, 0],
        ],
        2,
        'random_ballot'
      )
    ).toEqual([]);
  });

  it('keeps nothing from one count to the next', () => {
    const tie = [
      [0, 1],
      [1, 0],
    ];
    const [, outer] = withDraws(() => {
      const [, inner] = withDraws(() => ruleWinnerFromRanks(tie, 2, 'plurality'));
      expect(inner).toHaveLength(1);
      expect(() =>
        withDraws(() => {
          throw new Error('mid-count');
        })
      ).toThrow('mid-count');
      drawName(['Ann', 'Ben']);
      drawName(['Ann']); // one name: nothing was drawn
    });
    expect(outer).toHaveLength(1); // its own draw, not the inner count's
    drawName(['Ann', 'Ben']); // outside any count: recorded nowhere
    expect(outer).toHaveLength(1);
    expect(draws(ballots([[0, 1], 2]), 2, 'plurality')).toEqual([]);
  });

  // Renaming the candidates redraws every lot and changes no vote: a winner that moves was
  // drawn, and one the engine says it did not draw must never move. Ranked pairs and River
  // also order equal duels by lot, without a draw of a name; they are not told.
  const renamed = (ranks: number[][], rule: Rule, scores: number[][]) => {
    const winners = new Set<number>();
    let told = 0;
    let toldWinner = 0;
    for (let k = 0; k < 40; k++) {
      const names = WHO.map((n) => `${n}${k}`);
      const count = countWithLot(ranks, 4, rule, scores, names);
      expect(count.winner).toBe(ruleWinnerFromRanks(ranks, 4, rule, scores, names));
      winners.add(count.winner);
      if (count.draws.length) told++;
      const won = count.draws.filter((d) => d.place === 'winner');
      if (won.length) toldWinner++;
      for (const d of won) expect(d.picked).toBe(names[count.winner]);
    }
    return { winners: winners.size, told, toldWinner };
  };

  it('tells a draw exactly when the winner depends on the names, on tie-heavy boxes', () => {
    const rnd = mulberry32(11);
    const rules = LEADER_RULES.filter(
      (r) => !['random_ballot', 'ranked_pairs', 'river'].includes(r)
    );
    for (let box = 0; box < 40; box++) {
      const ranks = Array.from({ length: 2 + Math.floor(rnd() * 5) }, () =>
        [0, 1, 2, 3]
          .map((i) => [rnd(), i])
          .sort((a, b) => a[0] - b[0])
          .map(([, i]) => i)
      );
      const scores = ranks.map((r) => [0, 1, 2, 3].map((c) => (r.indexOf(c) < 2 ? 1 : 0)));
      for (const rule of rules) {
        const { winners, told, toldWinner } = renamed(ranks, rule, scores);
        const label = `${rule} ${JSON.stringify(ranks)}`;
        if (told === 0) expect(winners, label).toBe(1);
        if (toldWinner === 40) expect(winners, label).toBeGreaterThan(1);
      }
    }
  });
});

describe('what the Playground and the replay say', () => {
  const CANDS: NamedPt[] = WHO.slice(0, 3).map((name, i) => ({ name, x: i, y: 0 }));
  const scores = (ranks: number[][]) =>
    ranks.map((r) => [0, 1, 2].map((c) => 1 - r.indexOf(c) / 2));
  const trace = (ranks: number[][], rule: Rule) =>
    buildTraceFromBallots(CANDS, ranks, scores(ranks), rule);

  it('the explanation gives the draw as the reason', () => {
    const ranks = [
      [0, 1, 2],
      [1, 0, 2],
    ];
    const t = trace(ranks, 'plurality');
    const picked = CANDS[t.winner].name;
    expect(explainWinner(t, CANDS)).toEqual({
      key: 'lot.winner',
      params: { names: ['Ann', 'Ben'], winner: picked, picked },
    });
    expect(t.frames.at(-1)!.lot).toEqual(t.draws);
  });

  it('the draw is the reason under a pairwise method too', () => {
    // Ann and Ben tie head to head: no weighing of the duels separated them.
    const t = trace(
      [
        [0, 1, 2],
        [1, 0, 2],
      ],
      'condorcet'
    );
    expect(t.family).toBe('pairwise');
    expect(explainWinner(t, CANDS).key).toBe('lot.winner');
  });

  it('a runoff place is told with the finalists and at the end', () => {
    const t = trace(ballots([[0, 1, 2], 4], [[1, 0, 2], 3], [[2, 0, 1], 3]), 'two_round');
    expect(t.frames.map((f) => f.lot?.length ?? 0)).toEqual([0, 1, 1]);
    expect(explainWinner(t, CANDS).key).not.toBe('lot.winner');
  });

  it('a clear count says nothing more', () => {
    const t = trace(ballots([[0, 1, 2], 3], [[1, 0, 2], 1]), 'two_round');
    expect(t.draws).toEqual([]);
    expect(t.frames.every((f) => f.lot === undefined)).toBe(true);
  });

  it('keeps the draws of each rule apart, and of the strategic ballots', () => {
    // Ann and Ben stand on one spot: every score ties them, no ranking does exactly.
    const cands: NamedPt[] = [
      { name: 'Ann', x: 0, y: 0 },
      { name: 'Ben', x: 0, y: 0 },
      { name: 'Cal', x: 0.9, y: 0.9 },
    ];
    const voters = [-0.3, -0.2, -0.1, 0, 0.1].map((x) => ({ x, y: 0 }));
    const lots: Parameters<typeof winnersByRule>[4] = {};
    winnersByRule(voters, cands, ['score', 'plurality'], undefined, lots);
    expect(Object.keys(lots)).toEqual(['score']);
    for (const behavior of ['sincere', 'strategic'] as const)
      expect(strategicVote(voters, cands, 'score', behavior)!.draws).toEqual(lots.score);
  });
});

describe('drawsByRule', () => {
  it('names a method once when it reports one draw for two of its counts', () => {
    const draw: LotDraw = { tied: ['Ann', 'Ben'], picked: 'Ann', place: 'winner' };
    const out = drawsByRule(['borda', 'score'], { borda: [draw, draw], score: [draw] });
    expect(out.map((o) => o.rules)).toEqual([['borda', 'score']]);
  });
});

describe('sincerityProbe — a lie that wins by lot', () => {
  it('tells the draw behind the winner a burying lie reaches', () => {
    const at = (x: number, y: number) => ({ x, y });
    const cands: NamedPt[] = [
      { name: 'Ann', ...at(-0.5, 0.25) },
      { name: 'Ben', ...at(-1, 0.75) },
      { name: 'Cal', ...at(-0.25, -0.5) },
      { name: 'Dee', ...at(-0.25, -0.25) },
    ];
    const others = [
      at(-0.5, 0.25),
      at(-0.5, 0.5),
      at(0.25, -0.25),
      at(0.5, 0.25),
      at(-0.25, -0.5),
      at(-0.5, -0.5),
      at(-0.5, 0.5),
    ];
    const { verdicts } = sincerityProbe(at(0.5, -1), 0.3, others, cands);
    const approval = verdicts.find((v) => v.rule === 'approval')!;
    expect(approval.temptation).toEqual({ type: 'burying', voteFor: 'Cal', newWinner: 'Dee' });
    expect(approval.draws).toEqual([
      { tied: ['Ann', 'Cal', 'Dee'], picked: 'Dee', place: 'winner' },
    ]);
  });
});
