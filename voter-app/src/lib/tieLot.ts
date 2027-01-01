// tieLot — exact ties in a voting rule are drawn by lot, never by the order the
// candidates were listed in (docs/plan/vote-app/LISTING_ORDER_TIES.md: decided
// 2026-10-09).
//
// The twin of fast_api_voter/api/engine/utils/tie_lot.py: FNV-1a (32-bit) over the UTF-8
// bytes of the seed and the tied names in code-point order, joined by U+001F, finalised
// with murmur3's fmix32; the index is that hash modulo the number of tied names. Finalised
// because the raw hash's low bit is only a parity: two tied names would alternate with the
// seed's. Keep the two in step: tieLot.test.ts and test_tie_lot.py pin the same values.
// `edgeKey` is the same hash over the seed, "edge", a majority's winner and its loser (in that
// order): it orders equal majorities when ranked pairs and River lock them.

const SEP = '\u001f';

function fnv1a(bytes: Uint8Array): number {
  let h = 0x811c9dc5;
  for (const b of bytes) h = Math.imul(h ^ b, 0x01000193) >>> 0;
  return h;
}

/** murmur3's finaliser: every bit of `h` is mixed into every other. */
function fmix32(h: number): number {
  h = Math.imul(h ^ (h >>> 16), 0x85ebca6b) >>> 0;
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35) >>> 0;
  return (h ^ (h >>> 16)) >>> 0;
}

/** Code-point order, as Python's `sorted` on str (UTF-16 order differs past U+FFFF). */
function byCodePoint(a: string, b: string): number {
  const x = Array.from(a, (c) => c.codePointAt(0)!);
  const y = Array.from(b, (c) => c.codePointAt(0)!);
  for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] - y[i];
  return x.length - y.length;
}

const ENCODER = new TextEncoder();

/** One draw the lot made: the tied names and the one it picked. */
export interface Draw {
  tied: string[];
  picked: string;
}

let recording: Draw[] | null = null;

/** `count()` and the draws it made. The recorder is put back on the way out, so one count's
 * draws never reach another's. */
export function withDraws<T>(count: () => T): [T, Draw[]] {
  const outer = recording;
  const draws: Draw[] = [];
  recording = draws;
  try {
    return [count(), draws];
  } finally {
    recording = outer;
  }
}

/** One of `tied`, drawn by the seeded lot over their names. */
export function drawName(tied: readonly string[], seed = 0): string {
  const names = [...tied].sort(byCodePoint);
  const picked =
    names[fmix32(fnv1a(ENCODER.encode([String(seed), ...names].join(SEP)))) % names.length];
  if (names.length > 1) recording?.push({ tied: names, picked });
  return picked;
}

// The key of a (seed, winner, loser) never changes, and a ranking sort asks for it on every
// comparison: a property test or a Monte-Carlo sweep calls ranked pairs and River thousands of
// times on a handful of names. Remembered, then, with a cap so that renaming candidates for ever
// cannot grow it without bound (it is simply emptied when full).
const EDGE_KEYS = new Map<string, number>();
const EDGE_KEYS_CAP = 4096;

/** The lot's place for one pairwise majority `winner` over `loser`: the key that orders equal
 * majorities (same margin, same support) when ranked pairs and River lock them, as tie_lot.py's
 * `edge_key`: FNV-1a of the seed, "edge" and the two names, finalised. */
export function edgeKey(winner: string, loser: string, seed = 0): number {
  const id = `${seed}${SEP}${winner}${SEP}${loser}`;
  let key = EDGE_KEYS.get(id);
  if (key === undefined) {
    if (EDGE_KEYS.size >= EDGE_KEYS_CAP) EDGE_KEYS.clear();
    key = fmix32(fnv1a(ENCODER.encode([String(seed), 'edge', winner, loser].join(SEP))));
    EDGE_KEYS.set(id, key);
  }
  return key;
}

/** `pool` (indices into `names`) in one voter's own lot order: tie_lot.py's `ranking` of names that
 * all tie, seeded with the voter. */
export function voterLotOrder(
  pool: readonly number[],
  names: readonly string[],
  voter: number
): number[] {
  const key = (i: number) => fmix32(fnv1a(ENCODER.encode([String(voter), names[i]].join(SEP))));
  return [...pool].sort((a, b) => key(a) - key(b) || byCodePoint(names[a], names[b]));
}

/** The index among `pool` drawn by lot over their names, mapped back within `pool` (so
 * a name two candidates share cannot pick one outside it). */
export function drawIndex(pool: readonly number[], names: readonly string[], seed = 0): number {
  const drawn = drawName(
    pool.map((i) => names[i]),
    seed
  );
  return pool.find((i) => names[i] === drawn)!;
}

/** Equal up to float noise, as tie_lot.py's `tied` (Python's math.isclose with 1e-9
 * relative, 1e-12 absolute): the engines' logs and sums can differ in the last bits. */
export function isTied(a: number, b: number): boolean {
  // An infinity is close only to itself, as in Python (Infinity - x is not finite).
  const gap = a - b;
  return (
    a === b ||
    (Number.isFinite(gap) &&
      Math.abs(gap) <= Math.max(1e-9 * Math.max(Math.abs(a), Math.abs(b)), 1e-12))
  );
}

/** The index with the highest value; a tie for it (see `isTied`) is drawn by lot over `names`. */
export function bestIndex(values: readonly number[], names: readonly string[], seed = 0): number {
  let top = -Infinity;
  for (const v of values) if (v > top) top = v;
  const tied: number[] = [];
  for (let i = 0; i < values.length; i++) if (isTied(values[i], top)) tied.push(i);
  // Every value NaN: none ranks, so the first index, as argmax always answered.
  if (tied.length === 0) return 0;
  return tied.length === 1 ? tied[0] : drawIndex(tied, names, seed);
}

/** `bestIndex` with the indices in `out` set aside: a second place, as the runoff rules take it. */
export function bestOther(
  values: readonly number[],
  names: readonly string[],
  out: readonly number[],
  seed = 0
): number {
  return bestIndex(
    values.map((v, i) => (out.includes(i) ? -Infinity : v)),
    names,
    seed
  );
}
