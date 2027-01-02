// challenges.ts — the three goals checked on the visitor's own electorate
// (PREDICT_THEN_REVEAL.md, P7-2b). Only the engine's own functions: no counting rule here.
import {
  computeRanks,
  condorcetWinnerIdx,
  fieldWinnerName,
  pluralityCounts,
  type NamedPt,
  type Pt,
} from './playgroundVoting';

export const CHALLENGES = ['spoiler', 'majority', 'squeeze'] as const;
export type ChallengeId = (typeof CHALLENGES)[number];

/** The names and the share a met goal's sentence quotes. */
export type Facts = Record<string, string | number>;

/** What each goal finds on this field, or null where it does not hold. `added` names the
 * candidates the visitor added: only one of them can be "the spoiler you add". */
export function checkChallenges(
  voters: Pt[],
  cands: NamedPt[],
  added: readonly string[]
): Record<ChallengeId, Facts | null> {
  const ranks = computeRanks(voters, cands);
  const first = pluralityCounts(
    ranks,
    cands.map(() => true),
    cands.length
  );
  const pct = (i: number) => (100 * first[i]) / ranks.length;

  const winner = fieldWinnerName(voters, cands, 'plurality');
  let spoiler: Facts | null = null;
  for (const c of cands) {
    if (spoiler || c.name === winner || !added.includes(c.name)) continue;
    const without = fieldWinnerName(
      voters,
      cands.filter((o) => o !== c),
      'plurality'
    );
    if (winner && without && without !== winner) spoiler = { spoiler: c.name, winner, without };
  }

  let majority: Facts | null = null;
  const m = first.findIndex((n) => n * 2 > ranks.length);
  if (m >= 0) {
    const borda = fieldWinnerName(voters, cands, 'borda');
    if (borda && borda !== cands[m].name) {
      majority = { majority: cands[m].name, pct: pct(m), winner: borda };
    }
  }

  let squeeze: Facts | null = null;
  const champion = condorcetWinnerIdx(ranks, cands.length);
  if (champion >= 0 && first[champion] * 4 < ranks.length) {
    const irv = fieldWinnerName(voters, cands, 'irv');
    if (irv && irv !== cands[champion].name) {
      squeeze = { champion: cands[champion].name, pct: pct(champion), winner: irv };
    }
  }

  return { spoiler, majority, squeeze };
}

type Placed = { name: string; x: number; y: number; z?: number };
export type FieldEdit =
  { kind: 'move' | 'add'; name: string } | { kind: 'rename'; from: string; name: string };

const samePlace = (a: Placed, b: Placed) => a.x === b.x && a.y === b.y && (a.z ?? 0) === (b.z ?? 0);

/** The one thing the visitor did between two fields: moved, added or renamed one candidate.
 * Anything else (a preset, a link, a removal, nothing) is null and earns no tick. */
export function fieldEdit(prev: readonly Placed[], next: readonly Placed[]): FieldEdit | null {
  if (next.length === prev.length + 1) {
    const fresh = next.filter((n) => !prev.some((p) => p.name === n.name && samePlace(p, n)));
    return fresh.length === 1 && !prev.some((p) => p.name === fresh[0].name)
      ? { kind: 'add', name: fresh[0].name }
      : null;
  }
  if (next.length !== prev.length) return null;
  const changed = next.flatMap((n, i) =>
    n.name === prev[i].name && samePlace(n, prev[i]) ? [] : [i]
  );
  if (changed.length !== 1) return null;
  const [before, after] = [prev[changed[0]], next[changed[0]]];
  if (before.name === after.name) return { kind: 'move', name: after.name };
  return samePlace(before, after) ? { kind: 'rename', from: before.name, name: after.name } : null;
}
