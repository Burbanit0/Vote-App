import { describe, it, expect } from 'vitest';
import { drawName } from './tieLot';
import {
  ruleWinner,
  ruleWinnerFromRanks,
  runoffCounts,
  condorcetWinnerIdx,
  fieldWinnerName,
  winRegionGrid,
  computeRanks,
  randomBallotShares,
  randomBallotProbGrid,
  sampleVoters,
  applyTurnout,
  applyBlankVote,
  smithSet,
  pluralityCounts,
  argmax,
  RULE_LABELS,
  KEMENY_EXACT_CAP,
  type NamedPt,
  type Pt,
  type Rule,
} from './playgroundVoting';

/** Expand grouped ballots ([count, ranking]) into a flat ranks array. */
function ranksOf(groups: [number, number[]][]): number[][] {
  const out: number[][] = [];
  for (const [n, r] of groups) for (let i = 0; i < n; i++) out.push(r.slice());
  return out;
}

// Build a spatial electorate whose 1-D layout reproduces the textbook
// plurality-vs-IRV split: a large bloc nearest A, two smaller blocs whose
// transfers coalesce on C.
function blocs(): { voters: Pt[]; cands: NamedPt[] } {
  const cands: NamedPt[] = [
    { name: 'A', x: -0.9, y: 0 },
    { name: 'B', x: 0.0, y: 0 },
    { name: 'C', x: 0.9, y: 0 },
  ];
  const voters: Pt[] = [];
  const push = (n: number, x: number) => {
    for (let i = 0; i < n; i++) voters.push({ x, y: 0 });
  };
  push(42, -0.95); // nearest A, then B, then C
  push(26, 0.05); //  nearest B, then C
  push(32, 0.92); //  nearest C
  return { voters, cands };
}

describe('playgroundVoting rules', () => {
  it('plurality elects the largest first-preference bloc (A)', () => {
    const { voters, cands } = blocs();
    expect(fieldWinnerName(voters, cands, 'plurality')).toBe('A');
  });

  it('IRV transfers B to C, so C overtakes A', () => {
    const { voters, cands } = blocs();
    // A=42, B=26, C=32 → eliminate B; its 26 go to C (nearer) → C=58 > A=42.
    expect(fieldWinnerName(voters, cands, 'irv')).toBe('C');
  });

  it('a centrist Condorcet winner beats both flanks pairwise', () => {
    const cands: NamedPt[] = [
      { name: 'L', x: -0.8, y: 0 },
      { name: 'M', x: 0.0, y: 0 },
      { name: 'R', x: 0.8, y: 0 },
    ];
    const voters: Pt[] = [];
    for (let i = 0; i < 40; i++) voters.push({ x: -0.7, y: 0 });
    for (let i = 0; i < 25; i++) voters.push({ x: 0.0, y: 0 });
    for (let i = 0; i < 40; i++) voters.push({ x: 0.7, y: 0 });
    // M is nobody's plurality winner but beats L and R head-to-head.
    expect(ruleWinner(voters, cands, 'condorcet')).toBe(1);
    expect(ruleWinner(voters, cands, 'plurality')).not.toBe(1);
  });

  it('winRegionGrid returns a full grid with valid winner indices', () => {
    // Two flanks + a centrist cloud → an entrant in the empty centre wins (entry
    // region non-empty), and every cell maps to a real candidate or the entrant.
    const cands: NamedPt[] = [
      { name: 'L', x: -0.8, y: 0 },
      { name: 'R', x: 0.8, y: 0 },
    ];
    const voters = sampleVoters(200, 1, 'centrist');
    const grid = winRegionGrid(voters, cands, 'plurality', 8);
    expect(grid.n).toBe(8);
    expect(grid.cells).toHaveLength(64);
    expect(grid.cells.every((w) => w >= 0 && w <= cands.length)).toBe(true);
    expect(grid.cells.some((w) => w === cands.length)).toBe(true);
  });
});

describe('Tier B extras (client-only)', () => {
  // B (index 1) is the Condorcet winner: beats A 5–4 and C 7–2.
  const cw = ranksOf([
    [4, [0, 1, 2]],
    [3, [1, 2, 0]],
    [2, [2, 1, 0]],
  ]);
  // A perfect Condorcet cycle A>B>C>A, no Condorcet winner.
  const cycle = ranksOf([
    [1, [0, 1, 2]],
    [1, [1, 2, 0]],
    [1, [2, 0, 1]],
  ]);

  it('smithSet is the singleton {Condorcet winner} when one exists', () => {
    expect(smithSet(cw, 3)).toEqual([1]);
  });

  it('smithSet is the whole cycle when there is no Condorcet winner', () => {
    expect(smithSet(cycle, 3)).toEqual([0, 1, 2]);
  });

  it('Condorcet-consistent extras elect the Condorcet winner', () => {
    for (const rule of [
      'black',
      'smith_irv',
      'split_cycle',
      'kemeny',
      'benham',
      'river',
      'raynaud',
    ] as Rule[])
      expect(ruleWinnerFromRanks(cw, 3, rule)).toBe(1);
  });

  it('a score rule given no scores falls back to plurality', () => {
    const ranks = [
      [1, 0, 2],
      [1, 2, 0],
      [0, 1, 2],
    ];
    for (const rule of [
      'approval',
      'star',
      'majority_judgment',
      'score',
      'cumulative',
      'maximin',
      'nash',
    ] as const)
      expect(ruleWinnerFromRanks(ranks, 3, rule), rule).toBe(1);
  });

  it('STAR with a single candidate elects them', () => {
    expect(ruleWinnerFromRanks([[0], [0]], 1, 'star', [[0.4], [0.9]])).toBe(0);
  });

  it('maximin elects the least-bad option for the unhappiest voter (Rawlsian)', () => {
    // A and B are each loved by a bloc but rated 0 by the other; C is everyone's
    // decent second choice. C has the highest minimum rating → maximin winner. (C at
    // 0.55, not 0.6: at 0.6 C's sum ties A's 3, and a tie is drawn by lot.)
    const scores = [
      [1, 0, 0.55],
      [1, 0, 0.55],
      [1, 0, 0.55],
      [0, 1, 0.55],
      [0, 1, 0.55],
    ];
    const ranks = scores.map((s) => [0, 1, 2].sort((a, b) => s[b] - s[a]));
    expect(ruleWinnerFromRanks(ranks, 3, 'maximin', scores)).toBe(2);
    // Score voting (utilitarian sum) instead rewards a loved-by-many candidate.
    expect(ruleWinnerFromRanks(ranks, 3, 'score', scores)).not.toBe(2);
  });

  it('Nash punishes zero ratings (proportional welfare, between sum and min)', () => {
    // A: sum-leader (3.0) but rated 0 by one voter → product collapses. C: 0.5 for all.
    const scores = [
      [1, 0, 0.5],
      [1, 0, 0.5],
      [0, 1, 0.5],
      [1, 1, 0.5],
    ];
    const ranks = scores.map((s) => [0, 1, 2].sort((a, b) => s[b] - s[a]));
    expect(ruleWinnerFromRanks(ranks, 3, 'score', scores)).toBe(0); // sum: A=3, B=2, C=2
    expect(ruleWinnerFromRanks(ranks, 3, 'nash', scores)).toBe(2); // product: only C avoids a 0
  });

  it('extras still return a valid candidate on a Condorcet cycle', () => {
    for (const rule of ['black', 'split_cycle'] as Rule[]) {
      const w = ruleWinnerFromRanks(cycle, 3, rule);
      expect(w).toBeGreaterThanOrEqual(0);
      expect(w).toBeLessThan(3);
    }
  });

  it('anti-plurality elects the candidate ranked last by no one', () => {
    // C (index 2) is the middle choice of everyone → never last → veto winner,
    // even though it is nobody's first choice.
    const ballots = ranksOf([
      [3, [0, 2, 1]],
      [3, [1, 2, 0]],
    ]);
    expect(ruleWinnerFromRanks(ballots, 3, 'anti_plurality')).toBe(2);
  });

  it('dowdall follows the first-preference leader (harmonic weights)', () => {
    // A leads on first prefs; 1st place (1.0) outweighs lower ranks (½, ⅓).
    const ballots = ranksOf([
      [3, [0, 1, 2]],
      [2, [1, 2, 0]],
    ]);
    expect(ruleWinnerFromRanks(ballots, 3, 'dowdall')).toBe(0);
  });
});

describe('extended method set (29 rules)', () => {
  it('every rule has a label and resolves to a winner', () => {
    const cands: NamedPt[] = [
      { name: 'A', x: -0.5, y: 0 },
      { name: 'B', x: 0.0, y: 0.1 },
      { name: 'C', x: 0.5, y: 0 },
    ];
    const voters = sampleVoters(120, 3, 'random');
    for (const rule of Object.keys(RULE_LABELS) as Rule[]) {
      expect(RULE_LABELS[rule]).toBeTruthy();
      const w = ruleWinner(voters, cands, rule);
      expect(w).toBeGreaterThanOrEqual(0);
      expect(w).toBeLessThan(cands.length);
    }
  });

  it('every Condorcet method elects the Condorcet winner; plurality does not', () => {
    // 1-D: M (index 1) beats both flanks pairwise but is nobody's plurality lead.
    const cands: NamedPt[] = [
      { name: 'L', x: -0.8, y: 0 },
      { name: 'M', x: 0.0, y: 0 },
      { name: 'R', x: 0.8, y: 0 },
    ];
    const voters: Pt[] = [];
    for (let i = 0; i < 40; i++) voters.push({ x: -0.7, y: 0 });
    for (let i = 0; i < 25; i++) voters.push({ x: 0.0, y: 0 });
    for (let i = 0; i < 40; i++) voters.push({ x: 0.7, y: 0 });
    for (const rule of [
      'condorcet',
      'minimax',
      'schulze',
      'nanson',
      'baldwin',
      'ranked_pairs',
    ] as Rule[]) {
      expect(ruleWinner(voters, cands, rule)).toBe(1);
    }
    expect(ruleWinner(voters, cands, 'plurality')).not.toBe(1);
  });

  it('Ranked Pairs resolves a top-cycle by locking the strongest margins', () => {
    // Cycle A>B>C>A with margins B>C=7 (strongest), A>B=5, C>A=1 (skipped).
    // Locking the first two leaves A as the source → A (index 0) wins.
    const ranks = [
      ...Array(6).fill([0, 1, 2]), // A > B > C
      ...Array(4).fill([1, 2, 0]), // B > C > A
      ...Array(3).fill([2, 0, 1]), // C > A > B
    ];
    expect(ruleWinnerFromRanks(ranks, 3, 'ranked_pairs', undefined)).toBe(0);
  });

  it.each(['ranked_pairs', 'river'] as Rule[])(
    '%s locks equal majorities in the lot order, whatever the listing',
    (rule) => {
      // A>B>C>A, each majority 2-1: which two to lock is the lot's to say. Seed 0 draws B
      // (test_ranked_rules_tie_lot.py pins the same winner on the backend).
      const ballots = [
        ['A', 'B', 'C'],
        ['B', 'C', 'A'],
        ['C', 'A', 'B'],
      ];
      const perms = [
        ['A', 'B', 'C'],
        ['A', 'C', 'B'],
        ['B', 'A', 'C'],
        ['B', 'C', 'A'],
        ['C', 'A', 'B'],
        ['C', 'B', 'A'],
      ];
      for (const listing of perms) {
        const ranks = ballots.map((b) => b.map((n) => listing.indexOf(n)));
        expect(listing[ruleWinnerFromRanks(ranks, 3, rule, undefined, listing)]).toBe('B');
      }
    }
  );

  it('Random ballot returns the most-probable winner (modal first choice)', () => {
    const ranks = [...Array(3).fill([0, 1, 2]), [1, 0, 2]]; // A first ×3, B first ×1
    expect(ruleWinnerFromRanks(ranks, 3, 'random_ballot', undefined)).toBe(0);
  });

  it('STAR runoff can overturn the score leader', () => {
    // Score leader = B (broad), but A wins the automatic top-2 runoff 6–5.
    const ranks = [...Array(6).fill([0, 1, 2]), ...Array(5).fill([2, 1, 0])];
    const scores = [...Array(6).fill([1.0, 0.8, 0.0]), ...Array(5).fill([0.0, 0.6, 1.0])];
    expect(ruleWinnerFromRanks(ranks, 3, 'score', scores)).toBe(1); // B leads on sum
    expect(ruleWinnerFromRanks(ranks, 3, 'star', scores)).toBe(0); // A wins the runoff
  });

  it('majority judgment ranks by median grade, not mean', () => {
    // A: grades [5,5,0] median 5; B: [4,4,4] median 4 but higher mean.
    const ranks = [
      [0, 1],
      [0, 1],
      [1, 0],
    ];
    const scores = [
      [1.0, 0.7],
      [1.0, 0.7],
      [0.0, 0.7],
    ];
    expect(ruleWinnerFromRanks(ranks, 2, 'majority_judgment', scores)).toBe(0);
    expect(ruleWinnerFromRanks(ranks, 2, 'score', scores)).toBe(1); // mean favours B
  });

  it('Bucklin elects a first-round majority', () => {
    const ranks = [
      [0, 1, 2],
      [0, 1, 2],
      [0, 2, 1],
      [1, 0, 2],
      [1, 2, 0],
    ];
    expect(ruleWinnerFromRanks(ranks, 3, 'bucklin', undefined)).toBe(0); // A: 3/5 firsts
  });

  it('Coombs eliminates the most-rejected candidate (≠ plurality)', () => {
    // A leads first prefs but is last for a majority → Coombs elects B.
    const ranks = [
      ...Array(4).fill([0, 1, 2]),
      ...Array(3).fill([1, 2, 0]),
      ...Array(2).fill([2, 1, 0]),
    ];
    expect(ruleWinnerFromRanks(ranks, 3, 'plurality', undefined)).toBe(0);
    expect(ruleWinnerFromRanks(ranks, 3, 'coombs', undefined)).toBe(1);
  });
});

describe('random ballot (lottery) helpers', () => {
  const cands: NamedPt[] = [
    { name: 'A', x: -0.9, y: 0 },
    { name: 'B', x: 0.0, y: 0 },
    { name: 'C', x: 0.9, y: 0 },
  ];

  it('randomBallotShares are first-preference shares summing to 1', () => {
    const voters: Pt[] = [
      ...Array.from({ length: 3 }, () => ({ x: -0.95, y: 0 })), // nearest A
      ...Array.from({ length: 1 }, () => ({ x: 0.92, y: 0 })), // nearest C
    ];
    const shares = randomBallotShares(voters, cands);
    expect(shares).toEqual([0.75, 0, 0.25]);
    expect(shares.reduce((s, x) => s + x, 0)).toBeCloseTo(1, 9);
  });

  it('randomBallotProbGrid is a valid probability field in [0,1]', () => {
    const voters = sampleVoters(200, 4, 'random');
    const grid = randomBallotProbGrid(voters, cands, 8, 2);
    expect(grid.rows).toBe(8);
    expect(grid.cells).toHaveLength(64);
    expect(grid.cells.every((v) => v >= 0 && v <= 1)).toBe(true);
    // An entrant somewhere wins a non-trivial slice of first preferences.
    expect(Math.max(...grid.cells)).toBeGreaterThan(0);
  });
});

describe('dimensionality (1/2/3-D)', () => {
  it('sampleVoters collapses unused axes and keeps x identical across dims', () => {
    const d1 = sampleVoters(50, 9, 'random', 1);
    const d2 = sampleVoters(50, 9, 'random', 2);
    const d3 = sampleVoters(50, 9, 'random', 3);
    // 1-D: y and z are exactly 0.
    expect(d1.every((p) => p.y === 0 && (p.z ?? 0) === 0)).toBe(true);
    // 2-D: z is 0 but y varies.
    expect(d2.every((p) => (p.z ?? 0) === 0)).toBe(true);
    expect(d2.some((p) => p.y !== 0)).toBe(true);
    // 3-D: z genuinely varies.
    expect(d3.some((p) => (p.z ?? 0) !== 0)).toBe(true);
    // The dimension only ADDS axes — x is the same first draw for all dims.
    expect(d1.map((p) => p.x)).toEqual(d2.map((p) => p.x));
    expect(d2.map((p) => p.x)).toEqual(d3.map((p) => p.x));
  });

  it('distance uses the 3rd axis (a z-separated rival can lose voters)', () => {
    // Two candidates at the same x,y; one offset in z. Voters sit at z=0,
    // so the z=0 candidate wins everyone under plurality.
    const voters: Pt[] = Array.from({ length: 20 }, (_, i) => ({ x: (i - 10) / 20, y: 0, z: 0 }));
    const cands: NamedPt[] = [
      { name: 'Near', x: 0, y: 0, z: 0 },
      { name: 'Far', x: 0, y: 0, z: 0.9 },
    ];
    expect(fieldWinnerName(voters, cands, 'plurality')).toBe('Near');
  });

  it('winRegionGrid is a 1-row strip in 1-D and an n×n grid otherwise', () => {
    const voters = sampleVoters(80, 1, 'random', 1);
    const cands: NamedPt[] = [
      { name: 'L', x: -0.6, y: 0, z: 0 },
      { name: 'R', x: 0.6, y: 0, z: 0 },
    ];
    const g1 = winRegionGrid(voters, cands, 'plurality', 8, 1);
    expect(g1.rows).toBe(1);
    expect(g1.cells).toHaveLength(8);
    const g2 = winRegionGrid(sampleVoters(80, 1, 'random', 2), cands, 'plurality', 8, 2);
    expect(g2.rows).toBe(8);
    expect(g2.cells).toHaveLength(64);
  });
});

describe('applyTurnout (electorate realism)', () => {
  const cands: NamedPt[] = [
    { name: 'L', x: -0.6, y: 0 },
    { name: 'R', x: 0.6, y: 0 },
  ];

  it('full turnout keeps everyone (rate 1)', () => {
    const voters = sampleVoters(100, 3, 'random');
    const out = applyTurnout(voters, cands, 'full', 0.8);
    expect(out.rate).toBe(1);
    expect(out.voters).toBe(voters);
  });

  it('alienation drops voters far from every candidate, more as intensity rises', () => {
    // A cloud spread across the plane; candidates only on the left/right of x.
    const voters = sampleVoters(400, 5, 'random');
    const mild = applyTurnout(voters, cands, 'alienation', 0.3).rate;
    const harsh = applyTurnout(voters, cands, 'alienation', 0.9).rate;
    expect(harsh).toBeLessThan(mild);
    expect(harsh).toBeLessThan(1);
  });

  it('indifference drops voters torn between their top two', () => {
    // Voters near the x=0 midline are equidistant from L and R → abstain.
    const voters: Pt[] = Array.from({ length: 200 }, (_, i) => ({ x: (i - 100) / 100, y: 0 }));
    const out = applyTurnout(voters, cands, 'indifference', 0.8);
    expect(out.rate).toBeLessThan(1);
    // The survivors lean clearly toward one side (|x| not tiny).
    expect(out.voters.every((v) => Math.abs(v.x) > 0.05)).toBe(true);
  });

  it('never empties the electorate (falls back to full)', () => {
    const voters = sampleVoters(50, 1, 'random');
    const out = applyTurnout(voters, cands, 'alienation', 1);
    expect(out.voters.length).toBeGreaterThanOrEqual(2);
  });

  it('differential turnout can flip the winner', () => {
    // A leads on raw plurality, but its voters are alienated extremists who
    // abstain at high intensity, handing it to the centrist M.
    const c: NamedPt[] = [
      { name: 'A', x: -0.95, y: 0 },
      { name: 'M', x: 0.1, y: 0 },
    ];
    const voters: Pt[] = [
      ...Array.from({ length: 45 }, () => ({ x: -0.99, y: 0.9 })), // far from both (alienated)
      ...Array.from({ length: 40 }, () => ({ x: 0.12, y: 0 })), // close to M
    ];
    const full = fieldWinnerName(voters, c, 'plurality');
    const filtered = applyTurnout(voters, c, 'alienation', 0.95).voters;
    const withAbstention = fieldWinnerName(filtered, c, 'plurality');
    expect(full).toBe('A');
    expect(withAbstention).toBe('M');
  });
});

describe('applyBlankVote (live blank-vote lever)', () => {
  const cands: NamedPt[] = [
    { name: 'L', x: -0.6, y: 0 },
    { name: 'R', x: 0.6, y: 0 },
  ];

  it('disabled or zero intensity is a no-op passthrough', () => {
    const voters = sampleVoters(100, 3, 'random');
    const off = applyBlankVote(voters, cands, false, 0.8);
    expect(off.blankCount).toBe(0);
    expect(off.blankShare).toBe(0);
    expect(off.expressed).toBe(voters);
    const zero = applyBlankVote(voters, cands, true, 0);
    expect(zero.blankCount).toBe(0);
    expect(zero.expressed).toBe(voters);
  });

  it('blanks out voters far from every candidate, more as intensity rises', () => {
    const voters = sampleVoters(400, 5, 'random');
    const mild = applyBlankVote(voters, cands, true, 0.3).blankShare;
    const harsh = applyBlankVote(voters, cands, true, 0.9).blankShare;
    expect(harsh).toBeGreaterThan(mild);
  });

  it('never blanks out the whole electorate (falls back to no-op)', () => {
    const voters = sampleVoters(50, 1, 'random');
    const out = applyBlankVote(voters, cands, true, 1);
    expect(out.expressed.length).toBeGreaterThanOrEqual(2);
  });

  it('a large blank bloc can flip the winner among the expressed ballots', () => {
    // R leads on raw plurality, but its voters are far from both candidates
    // (protest bloc) and go blank at high intensity, handing it to L.
    const voters: Pt[] = [
      ...Array.from({ length: 45 }, () => ({ x: 0.95, y: 0.9 })), // far from both → blank
      ...Array.from({ length: 40 }, () => ({ x: -0.55, y: 0 })), // close to L
    ];
    const full = fieldWinnerName(voters, cands, 'plurality');
    const { expressed } = applyBlankVote(voters, cands, true, 0.95);
    const withBlank = fieldWinnerName(expressed, cands, 'plurality');
    expect(full).toBe('R');
    expect(withBlank).toBe('L');
  });
});

describe('sampleVoters', () => {
  it('is deterministic for a fixed seed and stays in [-1,1]²', () => {
    const a = sampleVoters(50, 7, 'random');
    const b = sampleVoters(50, 7, 'random');
    expect(a).toEqual(b);
    expect(a).toHaveLength(50);
    expect(a.every((p) => p.x >= -1 && p.x <= 1 && p.y >= -1 && p.y <= 1)).toBe(true);
  });

  it('polarized produces a wider economic spread than centrist', () => {
    const spread = (pts: Pt[]) =>
      Math.max(...pts.map((p) => p.x)) - Math.min(...pts.map((p) => p.x));
    expect(spread(sampleVoters(400, 1, 'polarized'))).toBeGreaterThan(
      spread(sampleVoters(400, 1, 'centrist'))
    );
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// The spatial helpers, asserted on VALUES rather than on shape.
//
// The tests above already covered these — but only as "returns 64 cells" and
// "every value is in [0, 1]". Mutation testing showed what that buys: 46 mutants
// survive across randomBallotProbGrid (21), applyTurnout (10), winRegionGrid (9)
// and applyBlankVote (6), because you can flip the sign of a coordinate, invert
// a comparison or change a radius and still return a correctly-shaped grid of
// in-range numbers.
//
// These fix the geometry to hand-computable answers instead.
// ─────────────────────────────────────────────────────────────────────────────
describe('spatial helpers — exact values', () => {
  // With n = 2 the cell centres are the four points (±0.5, ±0.5):
  //   x = ((c + 0.5) / n) * 2 - 1   →  c=0 → -0.5,  c=1 → +0.5
  //   y = 1 - ((r + 0.5) / n) * 2   →  r=0 → +0.5,  r=1 → -0.5   (y descends)
  // so row-major order is  (-0.5,+0.5) (+0.5,+0.5) (-0.5,-0.5) (+0.5,-0.5).
  const CELL_CENTRES: Pt[] = [
    { x: -0.5, y: 0.5 },
    { x: 0.5, y: 0.5 },
    { x: -0.5, y: -0.5 },
    { x: 0.5, y: -0.5 },
  ];

  it('randomBallotProbGrid places cells on the exact grid centres', () => {
    // One voter sitting on cell 0's centre, one candidate on cell 1's centre.
    // The voter is 1.0 from the candidate, so a hypothetical entrant is its
    // nearest option in every cell except the far diagonal (distance √2).
    const voters: Pt[] = [CELL_CENTRES[0]];
    const cands: NamedPt[] = [{ name: 'A', x: 0.5, y: 0.5 }];

    const grid = randomBallotProbGrid(voters, cands, 2, 2);

    // Flipping either axis, or transposing row-major to column-major, permutes
    // this vector — which is the point of asserting it rather than its length.
    expect(grid.cells).toEqual([1, 1, 1, 0]);
    expect(grid.rows).toBe(2);
    expect(grid.n).toBe(2);
  });

  it('randomBallotProbGrid ties go to the entrant (strictly-nearer wins)', () => {
    // Cell 1's centre IS the candidate's position: the entrant ties, and the
    // rule is dist(v, cand) < dh — strict, so a tie leaves H nearest.
    const voters: Pt[] = [CELL_CENTRES[0]];
    const cands: NamedPt[] = [{ name: 'A', x: 0.5, y: 0.5 }];

    expect(randomBallotProbGrid(voters, cands, 2, 2).cells[1]).toBe(1);
  });

  it('randomBallotProbGrid divides by the electorate, not the cell count', () => {
    // Three voters on cell 0's centre, one far away and firmly the candidate's.
    // Cell 0 therefore wins exactly 3 of 4 first preferences.
    const voters: Pt[] = [CELL_CENTRES[0], CELL_CENTRES[0], CELL_CENTRES[0], { x: 0.99, y: -0.99 }];
    const cands: NamedPt[] = [{ name: 'A', x: 0.95, y: -0.95 }];

    expect(randomBallotProbGrid(voters, cands, 2, 2).cells[0]).toBeCloseTo(0.75, 12);
  });

  it('a 1-D grid is a single row, not an n x n square', () => {
    const voters = sampleVoters(20, 3, 'random', 1);
    const cands: NamedPt[] = [{ name: 'A', x: 0.5, y: 0 }];

    const prob = randomBallotProbGrid(voters, cands, 6, 1);
    expect(prob.rows).toBe(1);
    expect(prob.cells).toHaveLength(6);

    const win = winRegionGrid(voters, cands, 'plurality', 6, 1);
    expect(win.rows).toBe(1);
    expect(win.cells).toHaveLength(6);
  });

  it('the win region and the probability field share one cell geometry', () => {
    // Head-to-head against a single incumbent, an entrant wins a cell under
    // plurality exactly when it holds more than half the first preferences
    // there — which is what randomBallotProbGrid reports for the same cell.
    //
    // Asserting the two agree cell-for-cell pins BOTH grids to the same
    // coordinate mapping. Shifting a half-cell in one of them (the mutation
    // that a "the entrant wins everywhere" assertion cannot see, because it
    // stays true wherever the cells are) desynchronises the pair.
    const voters = sampleVoters(101, 7, 'random'); // odd: no 50/50 cell
    const cands: NamedPt[] = [{ name: 'A', x: 0.4, y: -0.3 }];

    const win = winRegionGrid(voters, cands, 'plurality', 6, 2);
    const prob = randomBallotProbGrid(voters, cands, 6, 2);

    expect(win.cells).toHaveLength(prob.cells.length);
    const entrant = cands.length;
    win.cells.forEach((w, i) => {
      expect(w === entrant).toBe(prob.cells[i] > 0.5);
    });
    // …and the entrant genuinely wins somewhere and loses somewhere, so the
    // invariant above is not satisfied by a constant grid.
    expect(win.cells.some((w) => w === entrant)).toBe(true);
    expect(win.cells.some((w) => w !== entrant)).toBe(true);
  });

  it("randomBallotShares draw a distance tie by the voter's lot, not by the listing", () => {
    // Forty voters on the midpoint: each is exactly as near to A as to B.
    const voters: Pt[] = Array.from({ length: 40 }, () => ({ x: 0, y: 0 }));
    const a: NamedPt = { name: 'A', x: -1, y: 0 };
    const b: NamedPt = { name: 'B', x: 1, y: 0 };

    const [shareA, shareB] = randomBallotShares(voters, [a, b]);
    expect(randomBallotShares(voters, [b, a])).toEqual([shareB, shareA]);
    expect(shareA).toBeGreaterThan(0);
    expect(shareB).toBeGreaterThan(0);
  });
});

describe('turnout and blank vote — exact thresholds', () => {
  const oneCandidate: NamedPt[] = [{ name: 'A', x: 0, y: 0 }];

  // alienation radius = (1 - k) * 1.5 + 0.2, so k = 1 gives exactly 0.2.
  const nearAndFar: Pt[] = [
    { x: 0.1, y: 0 },
    { x: 0.15, y: 0 },
    { x: 0.9, y: 0 },
    { x: 0.9, y: 0 },
  ];

  it('alienation abstains beyond the radius the intensity sets', () => {
    const out = applyTurnout(nearAndFar, oneCandidate, 'alienation', 1);

    expect(out.voters).toHaveLength(2);
    expect(out.rate).toBe(0.5);
    expect(out.voters.every((v) => v.x <= 0.2)).toBe(true);
  });

  it('alienation keeps a voter sitting exactly on the radius', () => {
    // ds[0] <= radius is inclusive; at k = 1 the radius is 0.2 and this voter
    // is at 0.2. Two more inside, so the "never empty the electorate" floor
    // does not mask the result.
    const onTheLine: Pt[] = [
      { x: 0.2, y: 0 },
      { x: 0.05, y: 0 },
      { x: 0.05, y: 0 },
      { x: 0.9, y: 0 },
    ];

    expect(applyTurnout(onTheLine, oneCandidate, 'alienation', 1).voters).toHaveLength(3);
  });

  it('indifference abstains when the top two are too close together', () => {
    // margin = k * 0.4, so 0.2 at k = 0.5. A voter votes only when the gap
    // between its two nearest candidates EXCEEDS the margin.
    const cands: NamedPt[] = [
      { name: 'L', x: -1, y: 0 },
      { name: 'R', x: 1, y: 0 },
    ];
    const voters: Pt[] = [
      { x: -0.9, y: 0 }, // gap 1.8  -> votes
      { x: 0.9, y: 0 }, //  gap 1.8  -> votes
      { x: 0, y: 0 }, //    gap 0    -> abstains, perfectly torn
      { x: 0.05, y: 0 }, // gap 0.1  -> abstains, under the margin
    ];

    const out = applyTurnout(voters, cands, 'indifference', 0.5);

    expect(out.voters).toHaveLength(2);
    expect(out.rate).toBe(0.5);

    // NOTE: `ds[1] - ds[0] > margin` versus `>= margin` is an EQUIVALENT mutant
    // here, and deliberately left alive. Separating them needs a voter whose gap
    // equals the margin exactly, and the margin is k * 0.4 — a value with no
    // exact binary representation. A voter placed to sit "on the line" lands at
    // 0.20000000000000007 against a margin of 0.2 and votes either way. The
    // boundary is unreachable with real inputs, so a test that appeared to cover
    // it would only be testing floating-point noise.
  });

  it('turnout never empties the electorate', () => {
    // Only one voter survives the radius, so the model hands the full
    // electorate back rather than running an election on a single ballot.
    const mostlyFar: Pt[] = [
      { x: 0.1, y: 0 },
      { x: 0.9, y: 0 },
      { x: 0.9, y: 0 },
      { x: 0.9, y: 0 },
    ];

    const out = applyTurnout(mostlyFar, oneCandidate, 'alienation', 1);

    expect(out.voters).toHaveLength(4);
    expect(out.rate).toBe(1);
  });

  it('a full-turnout model leaves the electorate untouched', () => {
    const out = applyTurnout(nearAndFar, oneCandidate, 'full', 1);

    expect(out.voters).toBe(nearAndFar);
    expect(out.rate).toBe(1);
  });

  it('zero intensity leaves the electorate untouched', () => {
    expect(applyTurnout(nearAndFar, oneCandidate, 'alienation', 0).rate).toBe(1);
  });

  it('blank vote splits on the same radius and reports its share', () => {
    const out = applyBlankVote(nearAndFar, oneCandidate, true, 1);

    expect(out.expressed).toHaveLength(2);
    expect(out.blankCount).toBe(2);
    expect(out.blankShare).toBe(0.5);
  });

  it('blank vote never blanks out the whole electorate', () => {
    const mostlyFar: Pt[] = [
      { x: 0.1, y: 0 },
      { x: 0.9, y: 0 },
      { x: 0.9, y: 0 },
      { x: 0.9, y: 0 },
    ];

    const out = applyBlankVote(mostlyFar, oneCandidate, true, 1);

    expect(out.expressed).toHaveLength(4);
    expect(out.blankCount).toBe(0);
    expect(out.blankShare).toBe(0);
  });

  it('a disabled blank vote expresses everyone', () => {
    const out = applyBlankVote(nearAndFar, oneCandidate, false, 1);

    expect(out.expressed).toBe(nearAndFar);
    expect(out.blankCount).toBe(0);
  });
});

// ────────────────────────────────────────────────────────────────────────────
// The branches no test reached.
//
// Stryker reported nine mutants with NO covering test at all, in a file whose
// line coverage sits above 85%. Every one of them guards a degenerate or
// defensive case: the electorate is empty, the field is empty, or an
// elimination round wipes out every remaining candidate at once.
//
// These are the cases a real user hits by dragging the last candidate off the
// map, or by loading a saved URL whose rule no longer exists. Leaving them
// unasserted means the app's behaviour there is whatever the code happens to do.
// ─────────────────────────────────────────────────────────────────────────────
describe('degenerate cases — no winner, empty field, unknown rule', () => {
  // A perfect 3-way Condorcet cycle: every candidate is first once, last once,
  // and beaten by exactly one other. Nothing distinguishes them, so an
  // elimination round condemns all three at the same time.
  const CYCLE = ranksOf([
    [1, [0, 1, 2]], // A > B > C
    [1, [1, 2, 0]], // B > C > A
    [1, [2, 0, 1]], // C > A > B
  ]);

  // All four rules guard the same case (`if (doomed.length >= remaining) ...`,
  // without it they'd eliminate the whole field and index into an empty set), and
  // resolve it the same way, matching their backend twins: the survivors cannot be
  // separated, so the seeded lot draws one over their NAMES (tieLot.ts). irv and coombs
  // used to return -1 ("no winner") here, and smith_irv/benham the lowest index (Lot
  // 4.3); none of that survives #926. Ann, Bob, Cat: the lot draws Bob (index 1), neither
  // the first listed nor the alphabetically first.
  const NAMES = ['Ann', 'Bob', 'Cat'];
  it.each(['irv', 'coombs', 'smith_irv', 'benham'] as const)(
    '%s draws a winner by lot when a round would eliminate every survivor',
    (rule) => {
      expect(ruleWinnerFromRanks(CYCLE, 3, rule, undefined, NAMES)).toBe(
        NAMES.indexOf(drawName(NAMES))
      );
      expect(NAMES.indexOf(drawName(NAMES))).toBe(1);
      // The same names in another order draw the same candidate, wherever it now sits.
      const shuffled = ['Cat', 'Ann', 'Bob'];
      const idx = ruleWinnerFromRanks(CYCLE, 3, rule, undefined, shuffled);
      expect(shuffled[idx]).toBe('Bob');
    }
  );

  // NOTE: `doomed.length >= remaining` versus `> remaining` is an EQUIVALENT
  // mutant for all four rules above. doomed is a subset of the alive set, so
  // `>` is never true; without the early exit the round eliminates everyone,
  // remaining falls to 0, the while loop exits, and findIndex finds no
  // survivor either way. The guard is a short-circuit and a piece of
  // documentation, not a behaviour. No test can separate the two, and one
  // that appeared to would be asserting something else.

  it('a cycle has no Condorcet winner, but the condorcet RULE still elects one', () => {
    // The premise of the four cases above: none of them can short-circuit to a
    // Condorcet winner, because the cycle has none.
    expect(condorcetWinnerIdx(CYCLE, 3)).toBe(-1);

    // The rule the UI labels "condorcet" is Copeland — pairwise wins minus
    // losses, Borda as tie-break — so it always resolves a cycle rather than
    // reporting no winner. Worth pinning: the helper and the rule share a name
    // and answer different questions.
    expect(ruleWinnerFromRanks(CYCLE, 3, 'condorcet')).toBeGreaterThanOrEqual(0);
  });

  it('an empty field has no winner', () => {
    expect(ruleWinnerFromRanks([], 0, 'plurality')).toBe(-1);
    expect(ruleWinnerFromRanks(CYCLE, 0, 'plurality')).toBe(-1);
  });

  it('an empty ballot box has no winner', () => {
    expect(ruleWinnerFromRanks([], 3, 'plurality')).toBe(-1);
  });

  it('a spatial election with no candidates has no winner', () => {
    const voters: Pt[] = [{ x: 0, y: 0 }];
    expect(ruleWinner(voters, [], 'plurality')).toBe(-1);
  });

  it('a spatial election with no voters has no winner', () => {
    const cands: NamedPt[] = [{ name: 'A', x: 0, y: 0 }];
    expect(ruleWinner([], cands, 'plurality')).toBe(-1);
  });

  // The guards above answer "is this degenerate?". Asserting only the
  // degenerate side lets the threshold slip by one and still return -1 for an
  // empty field — because an empty field returns -1 further down anyway. These
  // pin the SMALLEST valid election, which a slipped guard would wrongly call
  // degenerate.
  it('the smallest valid election still elects its only candidate', () => {
    const oneBallot = ranksOf([[1, [0]]]);
    expect(ruleWinnerFromRanks(oneBallot, 1, 'plurality')).toBe(0);

    const oneVoter: Pt[] = [{ x: 0, y: 0 }];
    const oneCand: NamedPt[] = [{ name: 'A', x: 0.2, y: 0 }];
    expect(ruleWinner(oneVoter, oneCand, 'plurality')).toBe(0);
  });

  it('an unknown rule id falls back to plurality rather than crashing', () => {
    // The dispatch switch covers every member of the Rule union, so this branch
    // is unreachable through the type system — but rule ids also arrive from
    // saved URLs and stored state, where nothing checks them. The fallback is a
    // runtime guard, and this pins what it does instead of leaving it to chance.
    const clear = ranksOf([
      [3, [0, 1, 2]],
      [1, [1, 0, 2]],
      [1, [2, 1, 0]],
    ]);

    const fallback = ruleWinnerFromRanks(clear, 3, 'not_a_real_rule' as Rule);

    expect(fallback).toBe(ruleWinnerFromRanks(clear, 3, 'plurality'));
    expect(fallback).toBe(0); // A, on 3 of 5 first preferences
  });
});

// ─────────────────────────────────────────────────────────────────────────────
// Anonymity: shuffling the ballots must never change the winner.
//
// The result must depend on WHICH ballots were cast, never on the ORDER they
// were counted in. The backend engine failed this on 13 of its 26 rules (see
// fast_api_voter/api/tests/test_anonymity.py); the client failed it on one —
// winDowdall, where summing 1/(rank+1) as floats is not associative, so two
// candidates who tie exactly could land ~1e-16 apart and argmax would pick by
// ballot order.
//
// The parity harness cannot catch this: strict_winner() detects the instability
// and DISCARDS the scenario rather than reporting it.
// ─────────────────────────────────────────────────────────────────────────────
describe('anonymity — ballot order must not decide', () => {
  const ALL_RULES: Rule[] = [
    'plurality',
    'two_round',
    'borda',
    'irv',
    'coombs',
    'condorcet',
    'minimax',
    'schulze',
    'bucklin',
    'nanson',
    'baldwin',
    'ranked_pairs',
    'kemeny',
    'black',
    'anti_plurality',
    'dowdall',
    'raynaud',
    'benham',
    'river',
    'smith_irv',
    'split_cycle',
  ];

  /** Deterministic PRNG so a failure is reproducible from the seed alone. */
  function lcg(seed: number): () => number {
    let s = seed;
    return () => {
      s = (s * 1103515245 + 12345) & 0x7fffffff;
      return s / 0x7fffffff;
    };
  }

  it.each(ALL_RULES)('%s elects the same winner whatever the ballot order', (rule) => {
    const rnd = lcg(20260824);
    const shuffle = <T>(a: T[]): T[] => {
      const out = a.slice();
      for (let i = out.length - 1; i > 0; i--) {
        const j = Math.floor(rnd() * (i + 1));
        [out[i], out[j]] = [out[j], out[i]];
      }
      return out;
    };

    // Small electorates, where exact ties are common enough to hit.
    for (let trial = 0; trial < 60; trial++) {
      const ranks = Array.from({ length: 3 + Math.floor(rnd() * 4) }, () => shuffle([0, 1, 2]));
      const expected = ruleWinnerFromRanks(ranks, 3, rule);
      for (let s = 0; s < 15; s++) {
        expect(ruleWinnerFromRanks(shuffle(ranks), 3, rule)).toBe(expected);
      }
    }
  });

  it('two_round draws its second finalist, then the runoff, over the names (not by index)', () => {
    // Each candidate has one first choice, so all three tie: the lot draws the first finalist,
    // then the second among the other two. With Ann, Bob, Cat that is Bob, then Cat, and Bob
    // beats Cat in the runoff. A second finalist taken by index (Ann) would elect Ann instead.
    const cycle = ranksOf([
      [1, [0, 1, 2]],
      [1, [1, 2, 0]],
      [1, [2, 0, 1]],
    ]);
    const names = ['Ann', 'Bob', 'Cat'];
    expect(names[ruleWinnerFromRanks(cycle, 3, 'two_round', undefined, names)]).toBe('Bob');
    // The same names in another order, and the ballots reversed: the same candidate wins.
    const shuffled = ['Cat', 'Bob', 'Ann'];
    const remapped = cycle.map((r) => r.map((i) => shuffled.indexOf(names[i])));
    expect(
      shuffled[ruleWinnerFromRanks(remapped.slice().reverse(), 3, 'two_round', undefined, shuffled)]
    ).toBe('Bob');
  });

  it('condorcet (Copeland) breaks a score tie by total wins before the lot', () => {
    // B and D both score +1 (wins minus losses), but D wins two duels to B's one: D, whatever
    // the names (no draw is involved). The Python engine pins the same profile.
    const ranks = [
      [0, 1, 3, 2],
      [2, 1, 3, 0],
      [1, 0, 3, 2],
      [3, 0, 1, 2],
      [3, 2, 1, 0],
      [2, 1, 3, 0],
      [0, 2, 1, 3],
      [3, 0, 1, 2],
    ];
    for (const names of [
      ['Ann', 'Bob', 'Cat', 'Dee'],
      ['Dee', 'Cat', 'Bob', 'Ann'],
    ]) {
      expect(ruleWinnerFromRanks(ranks, 4, 'condorcet', undefined, names)).toBe(3);
    }
  });

  it('dowdall keeps an exact tie exactly tied', () => {
    // A and B swap the top two seats once each: their Dowdall totals are equal
    // to the last bit only if the 1/(rank+1) shares are summed exactly. As
    // floats the two orders differ by ~1e-16 and argmax follows the noise.
    const tied = ranksOf([
      [1, [0, 1, 2]],
      [1, [1, 0, 2]],
    ]);

    // A true tie goes to the lot over the names, whatever order the ballots come in: the draw
    // between Ann and Cat is Cat. (Float noise would instead hand it to whichever candidate the
    // noise favoured, ignoring the names.)
    for (const [names, expected] of [
      [['Ann', 'Cat', 'Zed'], 1],
      [['Cat', 'Ann', 'Zed'], 0],
    ] as const) {
      expect(ruleWinnerFromRanks(tied, 3, 'dowdall', undefined, names)).toBe(expected);
      expect(ruleWinnerFromRanks(tied.slice().reverse(), 3, 'dowdall', undefined, names)).toBe(
        expected
      );
    }
  });
});

describe('listing order — a score-rule tie is drawn over names, not positions (#667)', () => {
  const NAMES = ['Ann', 'Ben', 'Cy'];
  const SCORE_RULES: Rule[] = [
    'score',
    'star',
    'majority_judgment',
    'cumulative',
    'maximin',
    'nash',
  ];

  it.each(SCORE_RULES)(
    '%s elects the same candidate with the candidates listed in reverse',
    (rule) => {
      let s = 20261009;
      const rnd = () => {
        s = (s * 1103515245 + 12345) & 0x7fffffff;
        return s / 0x7fffffff;
      };
      // Small electorates on a 5-step grade scale, where exact ties are common.
      for (let trial = 0; trial < 1000; trial++) {
        const scores = Array.from({ length: 2 + Math.floor(rnd() * 4) }, () =>
          NAMES.map(() => Math.floor(rnd() * 5) / 4)
        );
        const ranks = scores.map((u) => [0, 1, 2].sort((a, b) => u[b] - u[a]));
        const w = ruleWinnerFromRanks(ranks, 3, rule, scores, NAMES);
        const r = ruleWinnerFromRanks(
          ranks.map((o) => o.map((i) => 2 - i)),
          3,
          rule,
          scores.map((u) => u.slice().reverse()),
          NAMES.slice().reverse()
        );
        expect(NAMES[2 - r]).toBe(NAMES[w]);
      }
    }
  );
});

/**
 * Kemeny-Young's exact path is a DP over candidate subsets, replacing a brute
 * force over the m! orderings. The parity fixture checks it against the backend,
 * but only up to 3 candidates where ties are concerned: its sampled blocks drop
 * every profile whose winner moves under relabelling — every tied optimum, which
 * is where a DP tie-break goes wrong — and its exhaustive block, which keeps
 * them, stops at 3 candidates. This checks the DP against brute force up to 7,
 * ties included.
 */
describe('kemeny exact DP', () => {
  /** Brute-force Kemeny over all m! orderings, returning every candidate that heads
   *  an optimal ordering: the winner is the lot's pick among them. */
  function bruteKemeny(ranks: number[][], m: number): Set<number> {
    const b: number[][] = Array.from({ length: m }, () => new Array(m).fill(0));
    for (const r of ranks) {
      const pos = new Array(m).fill(0);
      r.forEach((c, rank) => (pos[c] = rank));
      for (let i = 0; i < m; i++)
        for (let j = i + 1; j < m; j++) {
          if (pos[i] < pos[j]) b[i][j] += 1;
          else b[j][i] += 1;
        }
    }
    let leaders = new Set<number>();
    let bestScore = -1;
    const permute = (chosen: number[], left: number[]): void => {
      if (left.length === 0) {
        let s = 0;
        for (let i = 0; i < m; i++) for (let j = i + 1; j < m; j++) s += b[chosen[i]][chosen[j]];
        if (s > bestScore) {
          bestScore = s;
          leaders = new Set([chosen[0]]);
        } else if (s === bestScore) leaders.add(chosen[0]);
        return;
      }
      for (const c of left)
        permute(
          [...chosen, c],
          left.filter((x) => x !== c)
        );
    };
    permute(
      [],
      Array.from({ length: m }, (_, i) => i)
    );
    return leaders;
  }

  /** The winner is one of the candidates that head an optimal ordering, and the one when alone. */
  function expectAnOptimalLeader(ranks: number[][], m: number): void {
    const leaders = bruteKemeny(ranks, m);
    const winner = ruleWinnerFromRanks(ranks, m, 'kemeny');
    expect(leaders.has(winner)).toBe(true);
    if (leaders.size === 1) expect(winner).toBe([...leaders][0]);
  }

  // A mulberry32 PRNG: seeded so a failure is reproducible, unlike Math.random.
  function rng(seed: number): () => number {
    let a = seed;
    return () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  it('agrees with brute force over the m! orderings, ties included', () => {
    const rand = rng(20260918);
    let tiedProfiles = 0;
    for (let m = 2; m <= 7; m++) {
      for (let trial = 0; trial < 12; trial++) {
        const nb = 1 + Math.floor(rand() * 7);
        const ranks: number[][] = [];
        for (let v = 0; v < nb; v++) {
          const perm = Array.from({ length: m }, (_, i) => i);
          for (let i = m - 1; i > 0; i--) {
            const j = Math.floor(rand() * (i + 1));
            [perm[i], perm[j]] = [perm[j], perm[i]];
          }
          ranks.push(perm);
        }
        // Mirroring every ballot ties every ordering, so the lot decides.
        if (trial % 3 === 0) {
          tiedProfiles += 1;
          ranks.push(...ranks.map((r) => r.slice().reverse()));
        }
        expectAnOptimalLeader(ranks, m);
      }
    }
    expect(tiedProfiles).toBeGreaterThan(0);
  });

  it('draws among equally good rankings by lot, whatever the listing', () => {
    // A>B>C>A, each majority 2-1: A>B>C, B>C>A and C>A>B all score 5, so every candidate heads an
    // optimal ranking. Seed 0 draws C (test_kemeny_young.py pins the same winner on the backend).
    const ballots = [
      ['A', 'B', 'C'],
      ['B', 'C', 'A'],
      ['C', 'A', 'B'],
    ];
    const listings = [
      ['A', 'B', 'C'],
      ['A', 'C', 'B'],
      ['B', 'A', 'C'],
      ['B', 'C', 'A'],
      ['C', 'A', 'B'],
      ['C', 'B', 'A'],
    ];
    for (const listing of listings) {
      const ranks = ballots.map((b) => b.map((n) => listing.indexOf(n)));
      expect(listing[ruleWinnerFromRanks(ranks, 3, 'kemeny', undefined, listing)]).toBe('C');
    }
  });

  it('draws only among the candidates that head an optimal ranking', () => {
    // Ann and Cat tie for first, Zed trails: two leaders out of three. Seed 0 draws Cat over those
    // two names (the backend's test pins the same), and Zed never wins, in any listing.
    const ballots = [
      ...Array(3).fill(['Ann', 'Cat', 'Zed']),
      ...Array(3).fill(['Cat', 'Ann', 'Zed']),
    ];
    const listings = [
      ['Ann', 'Cat', 'Zed'],
      ['Zed', 'Cat', 'Ann'],
      ['Cat', 'Zed', 'Ann'],
    ];
    for (const listing of listings) {
      const ranks = ballots.map((b) => b.map((n: string) => listing.indexOf(n)));
      expect(listing[ruleWinnerFromRanks(ranks, 3, 'kemeny', undefined, listing)]).toBe('Cat');
    }
  });

  it('elects the Condorcet winner when one exists, at every width up to the cap', () => {
    // 3 ballots A>B>...>rest against 2 reversed: candidate 0 wins every duel 3-2,
    // so Kemeny, being Condorcet-consistent, must elect it.
    for (let m = 2; m <= 10; m++) {
      const asc = Array.from({ length: m }, (_, i) => i);
      const ranks = [asc, asc, asc, asc.slice().reverse(), asc.slice().reverse()];
      expect(ruleWinnerFromRanks(ranks, m, 'kemeny')).toBe(0);
    }
  });

  it('falls back to Borda above the exact cap', () => {
    // 11 candidates, one ballot: Borda's winner is its first choice.
    const m = KEMENY_EXACT_CAP + 1;
    const order = Array.from({ length: m }, (_, i) => (i + 3) % m);
    expect(ruleWinnerFromRanks([order], m, 'kemeny')).toBe(order[0]);
  });

  it('returns no winner for an empty field instead of candidate 0', () => {
    // The DP's mask loop never runs at m = 0, so a zero-filled lead array would
    // have made this a confident-looking index 0.
    expect(ruleWinnerFromRanks([], 0, 'kemeny')).toBe(-1);
  });
});

// Two primitives every round-based rule goes through. Diff-mutation testing
// (CI plan, phase 6) found both could be broken without any test noticing.
describe('pluralityCounts / argmax', () => {
  it('gives each ballot to its best candidate still standing', () => {
    const ranks = [
      [0, 1, 2],
      [1, 0, 2],
      [0, 2, 1],
    ];
    expect(pluralityCounts(ranks, [true, true, true], 3)).toEqual([2, 1, 0]);
    // Candidate 0 out: its ballots move to their next choice.
    expect(pluralityCounts(ranks, [false, true, true], 3)).toEqual([0, 2, 1]);
  });

  it('counts a ballot with no candidate standing for nobody', () => {
    const counts = pluralityCounts(
      [
        [0, 1],
        [1, 0],
      ],
      [false, false],
      2
    );
    expect(counts).toEqual([0, 0]);
    // Only the candidate slots exist: nothing was tallied under a missing index.
    expect(Object.keys(counts)).toEqual(['0', '1']);
  });

  it('breaks an exact tie toward the lowest index', () => {
    expect(argmax([1, 5, 5, 2])).toBe(1);
    expect(argmax([3, 3])).toBe(0);
    expect(argmax([0, 2, 7])).toBe(2);
  });
});

describe('computeRanks without names', () => {
  it("still draws a voter's tie, over the indices", () => {
    const tied = Array.from({ length: 40 }, () => ({ x: 0, y: 0 }));
    const firsts = computeRanks(tied, [
      { x: -1, y: 0 },
      { x: 1, y: 0 },
    ]).map((r) => r[0]);

    expect(new Set(firsts)).toEqual(new Set([0, 1]));
  });
});

describe('two-round: the Blank in the runoff (get_two_round_winner)', () => {
  const names = ['A', 'B', 'Blank', 'C'];
  const [A, B, X, C] = [0, 1, 2, 3];
  const times = (n: number, r: number[]) => Array.from({ length: n }, () => r);
  // A leads round one 4 to 3; C's two voters rank the Blank above A and B, and prefer B to A.
  const ranks = [...times(4, [A, B, X, C]), ...times(3, [B, A, X, C]), ...times(2, [C, X, B, A])];

  it('counts a ballot that ranks the Blank above both finalists for neither', () => {
    // Counted for the finalist placed higher, the two C ballots would give B the runoff, 5 to 4.
    expect(ruleWinnerFromRanks(ranks, 4, 'two_round', undefined, ['A', 'B', 'no', 'C'])).toBe(B);
    expect(ruleWinnerFromRanks(ranks, 4, 'two_round', undefined, names)).toBe(A);
    expect(runoffCounts(ranks, A, B, names)).toEqual([4, 3, 0, 0]);
  });

  it('counts the Blank like any finalist when it is one', () => {
    const r = [...times(4, [X, A, B]), ...times(3, [A, X, B]), ...times(2, [B, X, A])];
    expect(runoffCounts(r, 2, 0, ['A', 'B', 'Blank'])).toEqual([3, 0, 6]);
  });
});
