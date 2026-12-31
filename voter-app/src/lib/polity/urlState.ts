/**
 * lib/polity/urlState.ts — the run explorer's URL, read and checked, pure.
 *
 * The page keeps what it shows in the URL (`?run=&view=&tick=&lens=&citizen=&entry=`), so a
 * view can be linked and the browser's back button walks through it. Anything
 * unreadable falls back to the page's default instead of breaking it.
 */
/** How the population map colours citizens (population map, F3). */
export const POLITY_LENSES = ['activity', 'act', 'vote', 'candidacy', 'party'] as const;
export type PolityLens = (typeof POLITY_LENSES)[number];
export const DEFAULT_LENS: PolityLens = 'activity';

export function parseLens(raw: string | null): PolityLens {
  return (POLITY_LENSES as readonly string[]).includes(raw ?? '')
    ? (raw as PolityLens)
    : DEFAULT_LENS;
}

/** The page's readings of a run: played on the map, read as what was said and done, or, for a run
 * that had one, its budget. */
export type PolityView = 'replay' | 'record' | 'budget';

export function parseView(raw: string | null): PolityView {
  return raw === 'record' || raw === 'budget' ? raw : 'replay';
}

/**
 * A URL search value as a whole number, or null when absent or not one.
 *
 * Both numbers this page keeps in the URL -- the tick and the citizen id -- are whole
 * and non-negative, and each is bounded by its own caller afterwards (`clampTick`, the
 * population below).
 */
export function parseWholeNumberParam(raw: string | null): number | null {
  if (raw === null || !/^\d+$/.test(raw)) return null;
  return Number(raw);
}

/** A citizen id inside the population, or null. */
export function parseCitizen(raw: string | null, population: number): number | null {
  const id = parseWholeNumberParam(raw);
  return id !== null && id < population ? id : null;
}

/** What a link to the explorer carries: its page was at /polity before the public one. */
export const isExplorerLink = (params: URLSearchParams): boolean =>
  ['run', 'view', 'tick', 'lens', 'citizen', 'entry'].some((name) => params.has(name));

/** The run to show: the one the URL names when the server lists it, else the first listed. */
export function pickRun(requested: string | null, keys: readonly string[]): string | null {
  if (requested !== null && keys.includes(requested)) return requested;
  return keys[0] ?? null;
}
