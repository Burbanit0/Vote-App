import { describe, it, expect } from 'vitest';
import { sampleVoters } from './playgroundVoting';
import { checkChallenges, fieldEdit } from './challenges';
import { DEFAULT_CONFIG } from '../stores/useElectionStore';

// The Playground's default electorate, where each goal was measured (PREDICT_THEN_REVEAL.md).
const voters = sampleVoters(
  DEFAULT_CONFIG.num_voters,
  DEFAULT_CONFIG.seed,
  DEFAULT_CONFIG.ideology,
  2
);
const [alice, bob, carol] = DEFAULT_CONFIG.candidates;
const dana = (x: number, y: number) => ({ name: 'Dana', x, y });
const all = () => voters;

describe('checkChallenges', () => {
  it('meets none of the three at load', () => {
    expect(checkChallenges(all, DEFAULT_CONFIG.candidates, [])).toEqual({
      spoiler: null,
      majority: null,
      squeeze: null,
    });
  });

  it('spoiler: only a candidate the visitor added, who loses and changes the winner', () => {
    const field = [alice, bob, carol, dana(-0.1, -0.7)];
    expect(checkChallenges(all, field, ['Dana']).spoiler).toEqual({
      spoiler: 'Dana',
      winner: 'Carol',
      without: 'Alice',
    });
    // The same field, as a preset would bring it: nobody was added by the visitor.
    expect(checkChallenges(all, field, []).spoiler).toBeNull();
  });

  it('spoiler: "without them" is counted with the voters who would vote without them', () => {
    // Without Dana only the first 40 voters turn out, and among those Carol still wins or not:
    // the sentence has to name that count's winner, never one from the ballots Dana drew.
    const field = [alice, bob, carol, dana(-0.1, -0.7)];
    const few = (cands: { name: string }[]) =>
      cands.length === 4 ? voters : voters.filter((v) => v.x < -0.4);
    expect(checkChallenges(few, field, ['Dana']).spoiler).toMatchObject({ without: 'Alice' });
    const other = (cands: { name: string }[]) =>
      cands.length === 4 ? voters : voters.filter((v) => v.x > 0.4);
    expect(checkChallenges(other, field, ['Dana']).spoiler).toMatchObject({ without: 'Bob' });
  });

  it('majority: over half put one first and Borda elects another', () => {
    const met = checkChallenges(all, [alice, bob, { ...carol, x: -0.9, y: -0.9 }], []).majority;
    expect(met).toEqual({ majority: 'Bob', winner: 'Alice', pct: 51 });
  });

  it('squeeze: a champion under a quarter of first choices, rejected by instant runoff', () => {
    const met = checkChallenges(all, [alice, bob, carol, dana(0.05, 0.1)], []).squeeze;
    expect(met).toMatchObject({ champion: 'Dana', winner: 'Carol' });
    expect(met?.pct).toBeCloseTo(20.7, 1);
  });
});

describe('fieldEdit', () => {
  const field = [
    { name: 'A', x: 0, y: 0 },
    { name: 'B', x: 1, y: 0 },
  ];
  const [a, b] = field;
  const c = { name: 'C', x: 0.5, y: 0.5 };

  it('names one move, one added candidate or one rename', () => {
    expect(fieldEdit(field, [a, { ...b, y: 0.2 }])).toEqual({ kind: 'move', name: 'B' });
    expect(fieldEdit(field, [a, { ...b, z: 0.2 }])).toEqual({ kind: 'move', name: 'B' });
    expect(fieldEdit(field, [a, b, c])).toEqual({ kind: 'add', name: 'C' });
    expect(fieldEdit(field, [a, { ...b, name: 'Bo' }])).toEqual({
      kind: 'rename',
      from: 'B',
      name: 'Bo',
    });
  });

  it('is null for anything else: nothing, a removal, or a field replaced', () => {
    expect(fieldEdit(field, [...field])).toBeNull();
    expect(fieldEdit(field, [a])).toBeNull();
    expect(
      fieldEdit(field, [
        { ...a, x: 0.1 },
        { ...b, x: 0.9 },
      ])
    ).toBeNull();
    expect(fieldEdit(field, [a, { name: 'Z', x: 0.3, y: 0 }])).toBeNull();
    expect(fieldEdit(field, [{ ...a, x: 0.1 }, b, c])).toBeNull();
    expect(fieldEdit(field, [a, b, { ...a, x: 0.4 }])).toBeNull();
  });
});
