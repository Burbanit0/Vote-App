// lotDraws — which draws by lot decided what a count shows: its winner, or a place in the
// runoff (two-round, STAR). Reads the engine; changes nothing in it.
//
// Ranked pairs and River order two equal duels with `edgeKey`, not a draw of a name, so such
// a tie reports nothing here.

import { pluralityCounts, ruleWinnerFromRanks, type Rule } from './playgroundVoting';
import { bestIndex, bestOther, withDraws, type Draw } from './tieLot';
import { listNames } from './listNames';

export interface LotDraw extends Draw {
  /** What the draw gave: the election, or a place in the runoff. */
  place: 'winner' | 'runoff';
}

/** The values the two finalists are taken from, under a rule that has finalists. */
function finalistValues(
  ranks: number[][],
  m: number,
  rule: Rule,
  scores?: number[][]
): number[] | null {
  if (rule === 'two_round') return pluralityCounts(ranks, new Array(m).fill(true), m);
  if (rule === 'star' && scores)
    return scores.reduce(
      (totals, s) => totals.map((t, i) => t + s[i]),
      new Array<number>(m).fill(0)
    );
  return null;
}

/** The engine's winner and the draws that decided what it shows. */
export function countWithLot(
  ranks: number[][],
  m: number,
  rule: Rule,
  scores: number[][] | undefined,
  names: readonly string[]
): { winner: number; draws: LotDraw[] } {
  const [winner, made] = withDraws(() => ruleWinnerFromRanks(ranks, m, rule, scores, names));
  // The lottery draws by design: its stand-in's tie decides nothing.
  if (made.length === 0 || rule === 'random_ballot') return { winner, draws: [] };
  const final = (d: Draw): LotDraw => ({ ...d, place: 'winner' });
  const values = finalistValues(ranks, m, rule, scores);
  if (!values) return { winner, draws: made.map(final) };
  // The engine takes the two finalists first, one draw each at most; what follows decides.
  const [a, first] = withDraws(() => bestIndex(values, names));
  const [, second] = withDraws(() => bestOther(values, names, [a]));
  // Two tied for first place both go through: that draw shuts nobody out.
  const places = [...first.filter((d) => d.tied.length > 2), ...second];
  return {
    winner,
    draws: [
      ...places.map((d): LotDraw => ({ ...d, place: 'runoff' })),
      ...made.slice(first.length + second.length).map(final),
    ],
  };
}

/** The message's i18n params (`lot.winner`, `lot.runoff`). */
export const lotParams = (d: LotDraw): { names: string; winner: string; picked: string } => ({
  names: listNames(d.tied),
  winner: d.picked,
  picked: d.picked,
});
