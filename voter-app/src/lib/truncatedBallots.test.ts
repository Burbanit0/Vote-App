// What the CLIENT does with a truncated ballot and with equal ranks, today, set beside the backend's.
//
// The duels, the Borda points, the field, the last place and a voter's own tie follow the convention
// decided for D4 (docs/spec/truncated-ballots.md). The backend's answers are in __fixtures__/truncatedBallots.json, which
// fast_api_voter/scripts/gen_truncated_ballots.py generates from its own rules (and
// api/tests/test_truncated_ballots_fixture.py keeps in step); the client's are computed here. The
// page's tables are parsed at the bottom and checked cell by cell against both, so a number in them
// is one a test measured.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, it, expect } from 'vitest';
import fixtureJson from './__fixtures__/truncatedBallots.json';
import {
  computeRanks,
  condorcetWinnerIdx,
  pairwise,
  ruleWinnerFromRanks,
  type Rule,
} from './playgroundVoting';

interface Fixture {
  candidates: string[];
  truncated: { profiles: string[][][]; backend: Record<string, string[]> };
  unranked: { profiles: string[][][]; backend: Record<string, string[]> };
  probes: {
    duel: { ballots: string[][]; backend: Record<string, string> };
    field: {
      ballots: string[][];
      backend: Record<string, string[]>;
      atDefaultSeed: Record<string, string>;
    };
  };
  equalRanks: {
    candidates: Record<string, [number, number]>;
    voters: Array<[number, number]>;
    listings: Record<'listed' | 'reversed', string[]>;
    backend: Record<'listed' | 'reversed', Record<string, string>>;
  };
  scores: { ballots: number[][]; backend: Record<string, string> };
  shared: {
    approvalGrade: number;
    cases: Array<{ places: number; grades: number[][]; backend: Record<string, string> }>;
  };
  scoreTies: {
    grades: number[][];
    listings: Record<'listed' | 'reversed', string[]>;
    backend: Record<'listed' | 'reversed', Record<string, string>>;
  };
}
const fixture = fixtureJson as unknown as Fixture;
const NAMES = fixture.candidates;
const ORDINAL = Object.keys(fixture.truncated.backend);
const GRADED = ['approval', 'majority_judgment'];
const PLACES = [4, 1, 2];
const SEVEN = ['score', 'star', 'cumulative', 'maximin', 'nash', 'approval', 'majority_judgment'];

/** Per rule: on how many of the 60 short-ballot profiles the two engines elect different people. */
const DISAGREEMENTS: Record<string, number> = {
  plurality: 0,
  two_round: 0,
  irv: 0,
  bucklin: 0,
  dowdall: 0,
  coombs: 0,
  anti_plurality: 0,
  borda: 0,
  nanson: 0,
  baldwin: 0,
  condorcet: 0,
  minimax: 0,
  schulze: 0,
  ranked_pairs: 0,
  kemeny: 0,
  black: 0,
  raynaud: 0,
  benham: 0,
  river: 0,
  smith_irv: 0,
  split_cycle: 0,
};

/** The rules that read one shared duel count (backend `_pairwise_wins`; client `pairwise()`). */
const PAIRWISE = [
  'condorcet',
  'minimax',
  'schulze',
  'ranked_pairs',
  'kemeny',
  'black',
  'raynaud',
  'benham',
  'river',
  'smith_irv',
  'split_cycle',
];
const POSITIONAL = ['borda', 'nanson', 'baldwin'];

/** The client's winner when ranks list only the named candidates, the field listed as `order`. */
function clientWinner(
  ballots: string[][],
  rule: string,
  order: string[] = NAMES,
  scores?: number[][]
): string {
  const ranks = ballots.map((ballot) => ballot.map((name) => order.indexOf(name)));
  return order[ruleWinnerFromRanks(ranks, order.length, rule as Rule, scores, order)];
}

function permutations<T>(items: T[]): T[][] {
  if (items.length <= 1) return [items];
  return items.flatMap((x, i) =>
    permutations([...items.slice(0, i), ...items.slice(i + 1)]).map((rest) => [x, ...rest])
  );
}

/** Every winner the client gives for the probe, over all 24 listings of the field. */
function winnersOverListings(ballots: string[][], rule: string): string[] {
  const all = permutations(NAMES).map((order) => clientWinner(ballots, rule, order));
  return [...new Set(all)].sort();
}

function disagreements(set: Fixture['truncated'], rule: string): number {
  return set.profiles.filter((profile, i) => clientWinner(profile, rule) !== set.backend[rule][i])
    .length;
}

/** A score ballot's ranks (best to worst), which the cardinal rules ignore but the call needs. */
const ranksOf = (scores: number[][]): number[][] =>
  scores.map((s) => [0, 1, 2, 3].sort((a, b) => s[b] - s[a]));

/** The client's winner of a score matrix whose columns are the field listed as `order`. */
function clientScoreWinner(rule: string, scores: number[][], order: string[] = NAMES): string {
  return order[ruleWinnerFromRanks(ranksOf(scores), order.length, rule as Rule, scores, order)];
}

const approvals = (grades: number[][]): number[][] =>
  grades.map((row) => row.map((g) => (g >= fixture.shared.approvalGrade ? 1 : 0)));

/** The client's winner for the equal-ranks voters, with the candidates listed in `order`. */
function equalRankWinners(order: string[]): Record<string, string> {
  const voters = fixture.equalRanks.voters.map(([x, y]) => ({ x, y }));
  const cands = order.map((n) => ({
    name: n,
    x: fixture.equalRanks.candidates[n][0],
    y: fixture.equalRanks.candidates[n][1],
  }));
  const ranks = computeRanks(voters, cands);
  return Object.fromEntries(
    ORDINAL.map((rule) => [
      rule,
      order[ruleWinnerFromRanks(ranks, 4, rule as Rule, undefined, order)],
    ])
  );
}

/** The seven rules' winners when A and B are graded alike, the field listed as `order`. */
function clientTieWinners(label: 'listed' | 'reversed'): Record<string, string> {
  const order = fixture.scoreTies.listings[label];
  const grades = fixture.scoreTies.grades.map((row) => order.map((n) => row[NAMES.indexOf(n)]));
  return Object.fromEntries(
    SEVEN.map((rule) => [
      rule,
      clientScoreWinner(rule, rule === 'approval' ? approvals(grades) : grades, order),
    ])
  );
}

describe('short ballots: the client, against the backend, rule by rule', () => {
  it('covers the 21 ordinal rules over 60 profiles', () => {
    expect(ORDINAL).toHaveLength(21);
    expect(Object.keys(DISAGREEMENTS).sort()).toEqual([...ORDINAL].sort());
    expect(fixture.truncated.profiles).toHaveLength(60);
  });

  it.each(ORDINAL)('%s', (rule) => {
    expect(disagreements(fixture.truncated, rule)).toBe(DISAGREEMENTS[rule]);
  });
});

/** The rules under which a candidate nobody ranks can win: it is on no short ballot's last place
 *  unless a voter's lot puts it there. Every other rule gives it nothing to win with. */
const LAST_PLACE = ['anti_plurality', 'coombs'];

describe('a candidate on offer that no ballot ranks: the engines agree', () => {
  const { profiles, backend } = fixture.unranked;

  it('every one of the 60 profiles leaves a candidate unranked', () => {
    expect(profiles).toHaveLength(60);
    for (const profile of profiles) expect(new Set(profile.flat()).size).toBeLessThan(NAMES.length);
  });

  it.each(ORDINAL)('%s', (rule) => {
    expect(disagreements(fixture.unranked, rule)).toBe(0);
    const unrankedWins = profiles.filter(
      (profile, i) => !profile.flat().includes(backend[rule][i])
    ).length;
    expect(unrankedWins > 0).toBe(LAST_PLACE.includes(rule));
  });
});

describe('the "duel" probe: every rule elects A on both engines', () => {
  // Three bullet votes for A, two ballots B then C: [[A], [A], [A], [B, C], [B, C]].
  const { ballots, backend } = fixture.probes.duel;

  it.each(ORDINAL)('%s: every listing of the field elects A, as the backend does', (rule) => {
    expect(winnersOverListings(ballots, rule).join('')).toBe('A');
    expect(backend[rule]).toBe('A');
  });

  it('the pairwise rules: both engines elect A, a left-out candidate being below every ranked one', () => {
    // [A, B] then [C]: nothing is said between two candidates a ballot leaves out.
    expect(pairwise([[0, 1], [2]], 4)).toEqual([
      [0, 1, 1, 1],
      [0, 0, 1, 1],
      [1, 1, 0, 1],
      [0, 0, 0, 0],
    ]);
    for (const rule of PAIRWISE) expect(backend[rule], rule).toBe('A');
    // The panels' Condorcet winner (scorecard, criteria, campaign, leader canvas) reads it too.
    expect(condorcetWinnerIdx([[0], [0], [0], [1, 2], [1, 2]], 4)).toBe(0);
  });

  it('Borda, Nanson and Baldwin give a bullet vote the points of a first place on the whole field', () => {
    for (const rule of POSITIONAL) {
      expect(backend[rule], rule).toBe('A');
      expect(clientWinner(ballots, rule), rule).toBe('A');
    }
  });
});

describe('the "field" probe: a candidate no ballot ranks', () => {
  const { ballots, backend } = fixture.probes.field;

  // The field is named to both engines, so A can be vetoed like any candidate a ballot leaves out.
  it.each(LAST_PLACE)(
    "%s: the client elects the backend's winner at the default seed, and not the unranked A",
    (rule) => {
      expect(ballots.flat()).not.toContain('A');
      expect(clientWinner(ballots, rule)).toBe(fixture.probes.field.atDefaultSeed[rule]);
      expect(backend[rule]).not.toContain('A');
    }
  );
});

it.each(ORDINAL)('%s: ballots that rank nobody still elect on the client', (rule) => {
  expect(NAMES).toContain(clientWinner([[], []], rule));
});

describe("equal ranks: neither engine follows the listing, and a voter's lot is the same", () => {
  const listed = equalRankWinners(fixture.equalRanks.listings.listed);
  const reversed = equalRankWinners(fixture.equalRanks.listings.reversed);

  it.each(ORDINAL)('%s', (rule) => {
    const { backend } = fixture.equalRanks;
    expect(listed[rule]).toBe(backend.listed[rule]);
    expect(reversed[rule]).toBe(backend.reversed[rule]);
    expect(listed[rule]).toBe(reversed[rule]);
  });
});

describe('a truncated score ballot: the five score rules count the zeros the same way', () => {
  it.each(Object.keys(fixture.scores.backend))('%s', (rule) => {
    expect(clientScoreWinner(rule, fixture.scores.ballots)).toBe(fixture.scores.backend[rule]);
  });
});

it('the shared ballots are the whole ballot, then cut to 1 and to 2 places', () => {
  expect(fixture.shared.cases.map((c) => c.places)).toEqual(PLACES);
});

describe('a ballot cut to its top places, handed to approval and majority judgment as 0/1 and grades', () => {
  it.each(GRADED)('%s: both engines read it alike', (rule) => {
    for (const { grades, backend } of fixture.shared.cases) {
      const ballot = rule === 'approval' ? approvals(grades) : grades;
      expect(clientScoreWinner(rule, ballot)).toBe(backend[rule]);
    }
  });
});

describe('equal scores: a tie between A and B is drawn alike, whichever way the field is listed', () => {
  const tied = { listed: clientTieWinners('listed'), reversed: clientTieWinners('reversed') };
  it.each(SEVEN)('%s', (rule) => {
    const { backend } = fixture.scoreTies;
    expect(tied.listed[rule]).toBe(backend.listed[rule]);
    expect(tied.reversed[rule]).toBe(backend.reversed[rule]);
    expect(backend.listed[rule]).toBe(backend.reversed[rule]);
  });
});

describe('docs/spec/truncated-ballots.md says what ran', () => {
  const doc = readFileSync(
    resolve(__dirname, '../../../docs/spec/truncated-ballots.md'),
    'utf8'
  ).replace(/\r\n/g, '\n');
  const rows = (pattern: RegExp): string[][] =>
    doc
      .split('\n')
      .map((line) => pattern.exec(line))
      .filter((m): m is RegExpExecArray => m !== null)
      .map((m) => m.slice(1));
  const yes = (b: boolean) => (b ? 'yes' : 'no');
  const listed = equalRankWinners(fixture.equalRanks.listings.listed);
  const reversed = equalRankWinners(fixture.equalRanks.listings.reversed);
  const clientListed = clientTieWinners('listed');
  const clientReversed = clientTieWinners('reversed');
  const list = (xs: string[]) => xs.join(', ');

  const ordinalTable = rows(
    /^\| `(\w+)` \| [^|]+ \| ([A-D]) \| ([A-D](?:, [A-D])*) \| (yes|no) \| (\d+)\/60 \| (\d+)\/60 \| (yes|no) \| (yes|no) \| (yes|no) \|$/
  );
  const fieldTable = rows(
    /^\| `(anti_plurality|coombs)` \| ([A-D](?:, [A-D])*) \| ([A-D]) \| ([A-D]) \| (yes|no) \|$/
  );
  const scoreTable = rows(
    /^\| `(score|star|cumulative|maximin|nash)` \| ([A-D]) \| ([A-D]) \| (yes|no) \|$/
  );
  const gradedTable = rows(
    /^\| `(approval|majority_judgment)` \| ([A-D]) \| ([A-D]) \| ([A-D]) \| (yes|no) \|$/
  );
  const tieTable = rows(/^\| `(\w+)` \| ([A-D]), ([A-D]) \| ([A-D]), ([A-D]) \| (yes|no) \|$/);
  const ruleNames = (table: string[][]) => table.map((r) => r[0]).sort();

  it('the tables have a row for every rule', () => {
    expect(ruleNames(ordinalTable)).toEqual([...ORDINAL].sort());
    expect(ruleNames(fieldTable)).toEqual(['anti_plurality', 'coombs']);
    expect(ruleNames(scoreTable)).toEqual(Object.keys(fixture.scores.backend).sort());
    expect(ruleNames(gradedTable)).toEqual([...GRADED].sort());
    expect(ruleNames(tieTable)).toEqual([...SEVEN].sort());
  });

  it.each(ordinalTable)(
    'ordinal row %s: every cell is what the tests above measured',
    (rule, backendDuel, clientDuel, sameDuel, disagree, disagreeUnranked, ...equal) => {
      const { duel } = fixture.probes;
      const measuredClient = winnersOverListings(duel.ballots, rule);
      const backend = fixture.equalRanks.backend;
      expect(backendDuel).toBe(duel.backend[rule]);
      expect(clientDuel).toBe(list(measuredClient));
      expect(sameDuel).toBe(yes(measuredClient.length === 1 && measuredClient[0] === backendDuel));
      expect(disagree).toBe(String(disagreements(fixture.truncated, rule)));
      expect(disagreeUnranked).toBe(String(disagreements(fixture.unranked, rule)));
      expect(equal).toEqual([
        yes(backend.listed[rule] !== backend.reversed[rule]),
        yes(listed[rule] !== reversed[rule]),
        yes(backend.listed[rule] === listed[rule] && backend.reversed[rule] === reversed[rule]),
      ]);
    }
  );

  it.each(fieldTable)(
    'field row %s: the winners across seeds, and both engines at the default seed',
    (rule, drawn, backend, client, same) => {
      expect(drawn).toBe(list(fixture.probes.field.backend[rule]));
      expect(backend).toBe(fixture.probes.field.atDefaultSeed[rule]);
      expect(client).toBe(clientWinner(fixture.probes.field.ballots, rule));
      expect(same).toBe(yes(backend === client));
    }
  );

  it.each(scoreTable)(
    'score row %s: the winner both engines elect on the cut ballot',
    (rule, backend, client, same) => {
      expect(backend).toBe(fixture.scores.backend[rule]);
      expect(client).toBe(clientScoreWinner(rule, fixture.scores.ballots));
      expect(same).toBe(yes(backend === client));
    }
  );

  it.each(gradedTable)(
    'graded row %s: the winner for the whole ballot, cut to 1 and to 2',
    (rule, whole, top1, top2, same) => {
      const byPlaces = Object.fromEntries(fixture.shared.cases.map((c) => [c.places, c]));
      const backend = PLACES.map((p) => byPlaces[p].backend[rule]);
      const client = PLACES.map((p) =>
        clientScoreWinner(
          rule,
          rule === 'approval' ? approvals(byPlaces[p].grades) : byPlaces[p].grades
        )
      );
      expect([whole, top1, top2]).toEqual(backend);
      expect(same).toBe(yes(backend.join() === client.join()));
    }
  );

  it.each(tieTable)(
    'equal-scores row %s: the tie, listed and reversed, on both engines',
    (rule, bl, br, cl, cr, same) => {
      const { backend } = fixture.scoreTies;
      expect([bl, br]).toEqual([backend.listed[rule], backend.reversed[rule]]);
      expect([cl, cr]).toEqual([clientListed[rule], clientReversed[rule]]);
      expect(same).toBe(yes(bl === cl && br === cr));
    }
  );
});
