/**
 * lib/polity/live.ts — what the public Polity page tells of a run, pure.
 *
 * The page follows one presidency at a time. Everything it says about a quarter (its
 * headline, its figures, what happened) is read here from the run's overview, so the
 * components only lay it out.
 */
import type { PolityRunOverview } from '../../hooks/usePolityData';
import { censusAt } from './mapScene';
import { simulatedDate, type SimulatedDate } from './ticks';

/**
 * The run the page opens on when the server lists it, else the first one: the reference run
 * of seed 2 (polity-export/), thirty years and eight elections.
 */
export const LIVE_RUN = '2a2e774fa8b82e8a';

/** Invented, given to presidents in order of arrival: a citizen is only a number in a run. */
const FIRST_NAMES = [
  'Camille',
  'Sacha',
  'Dominique',
  'Maxime',
  'Alix',
  'Noa',
  'Lou',
  'Charlie',
  'Andrea',
  'Morgan',
  'Robin',
  'Eden',
] as const;

export interface Presidency {
  holder: number;
  /** Null once the names run out: the page then says the citizen's number. */
  name: string | null;
  start: number;
  /** The holder's party at the census in force on election day. */
  party: number | null;
  /** The holder follows themself. */
  again: boolean;
  from: SimulatedDate;
  to: SimulatedDate;
  /** Quarters in office. */
  length: number;
  /** The holder's legitimacy, out of 100, in their first and last quarters; null without any. */
  legitimacy: readonly [first: number, last: number] | null;
  /** The same quarter by quarter, as an SVG path in a 100 × 42 box whose bottom is zero. */
  path: string;
}

/**
 * How many years the page says a run lasts, the one it stopped in included: every quarter
 * shown needs its date. A whole run ends on one more tick, which opens a year it never plays.
 */
export const liveYears = (overview: PolityRunOverview): number =>
  Math.max(Math.ceil(overview.last_tick / overview.ticks_per_year), 1);

/** A tick's date; a whole run's closing tick belongs to its last year. */
export function liveDate(overview: PolityRunOverview, tick: number): SimulatedDate {
  const { ticks_per_year: perYear } = overview;
  return simulatedDate(Math.min(tick, liveYears(overview) * perYear - 1), perYear);
}

const percent = (share: number | null | undefined) => Math.round((share ?? 0) * 100);

function legitimacyPath(values: readonly number[]): string {
  const y = (value: number) => (42 - 0.4 * value).toFixed(1);
  // Recalled in the very quarter they won: no standing names them.
  if (values.length === 0) return '';
  // A term the run stops at once is a level line, not an invisible point.
  if (values.length === 1) return `M0,${y(values[0])} H100`;
  const step = 100 / (values.length - 1);
  const points = values.map((value, i) => `${(i * step).toFixed(1)},${y(value)}`);
  return `M${points.join(' L')}`;
}

export function presidencies(overview: PolityRunOverview): Presidency[] {
  const { terms, standings, citizen_parties: censuses, ticks_per_year: perYear } = overview;
  const holders = [...new Set(terms.map((term) => term.holder))];
  return terms.map((term, i) => {
    const until = terms[i + 1]?.start_tick ?? Infinity;
    const held = standings.filter(
      (s) => s.president === term.holder && s.tick >= term.start_tick && s.tick < until
    );
    const values = held.map((s) => percent(s.legitimacy));
    const census = censusAt(censuses, Math.floor(term.start_tick / perYear));
    return {
      holder: term.holder,
      name: FIRST_NAMES[holders.indexOf(term.holder)] ?? null,
      start: term.start_tick,
      party: census?.parties[term.holder] ?? null,
      again: terms[i - 1]?.holder === term.holder,
      from: liveDate(overview, term.start_tick),
      to: liveDate(overview, term.start_tick + Math.max(held.length - 1, 0)),
      length: held.length,
      legitimacy: values.length > 0 ? [values[0], values[values.length - 1]] : null,
      path: legitimacyPath(values),
    };
  });
}

/** What the page says happened in a quarter, in this order. */
const LIVE_EVENTS = [
  'scandal_occurred',
  'legislative_result',
  'coalition_ruptured',
  'bill_enacted',
  'bill_overridden',
  'bill_blocked',
] as const;
type LiveEvent = (typeof LIVE_EVENTS)[number];

type Headline =
  'elected' | 'reelected' | 'holding' | 'losing' | 'strong' | 'firm' | 'removed' | 'vacant';

export interface Moment {
  /** The presidency under way, or the last one while the office is empty; -1 before the first. */
  term: number;
  headline: Headline;
  /** Out of 100, now and on election day. */
  legitimacy: number;
  atElection: number;
  /** Petitions and protests against the president, out of 100. */
  pressure: number;
  /** Citizens in the streets. */
  crowd: number;
  /** Share of citizens who voted, out of 100; null when no election was held or it is not recorded. */
  turnout: number | null;
  events: LiveEvent[];
}

/** The ends of a term that are a removal; the others are an election or the run's own end. */
const REMOVALS: readonly string[] = ['legitimacy_floor', 'confidence_vote'];

/** Under this, out of 100, a president is only holding on. */
const FRAGILE = 55;
/** Under this, and below their election day, they are losing ground. */
const ERODED = 75;

export function momentAt(overview: PolityRunOverview, tick: number): Moment {
  const { standings, terms, elections, timeline, ticks_per_year: perYear } = overview;
  const standing = standings.find((s) => s.tick === tick);
  const term = terms.findLastIndex((t) => t.start_tick <= tick);
  const start = terms[term]?.start_tick;
  const legitimacy = percent(standing?.legitimacy);
  const atElection = percent(standings.find((s) => s.tick === start)?.legitimacy);
  const turnout = elections.find((e) => e.tick === tick)?.turnout;
  const happened = new Set(
    timeline
      .filter((e) => e.tick === tick)
      .map((e) =>
        e.event_type === 'bill_enacted' && e.details.overridden ? 'bill_overridden' : e.event_type
      )
  );

  const headline = (): Headline => {
    if (standing?.president == null) {
      const ended = terms[term];
      return ended?.end_tick === tick && REMOVALS.includes(ended.ended_by) ? 'removed' : 'vacant';
    }
    if (tick === start)
      return terms[term - 1]?.holder === terms[term].holder ? 'reelected' : 'elected';
    if (legitimacy < FRAGILE) return 'holding';
    if (legitimacy < ERODED && legitimacy < atElection) return 'losing';
    return tick - start <= perYear ? 'strong' : 'firm';
  };
  return {
    term,
    headline: headline(),
    legitimacy,
    atElection,
    pressure: percent(standing?.ecart),
    crowd: standing?.acts[MOBILIZED] ?? 0,
    turnout: turnout == null ? null : percent(turnout),
    events: LIVE_EVENTS.filter((event) => happened.has(event)),
  };
}

/** The pressure act of a citizen in the streets (PolityFrame.act). */
export const MOBILIZED = 3;

/** The map's box, in SVG units. */
export const LIVE_WIDTH = 1000;
export const LIVE_HEIGHT = 690;
const PADDING = 16;
/** The few citizens past this share of the spread sit on the map's edge, so the rest fill it. */
const SPREAD = 0.995;

export type Point = readonly [x: number, y: number];

/**
 * Where a position of the run falls on the page's map. One frame for the whole run: citizens
 * move from year to year, the map under them does not.
 */
export function liveProjection(overview: PolityRunOverview): (xy: readonly number[]) => Point {
  const all = overview.projection.citizens.flatMap((census) => census.xy);
  const reach = (axis: 0 | 1) => {
    const sorted = all.map((xy) => Math.abs(xy[axis])).sort((a, b) => a - b);
    return sorted[Math.floor((sorted.length - 1) * SPREAD)] || 1;
  };
  const [halfWidth, halfHeight] = [LIVE_WIDTH / 2 - PADDING, LIVE_HEIGHT / 2 - PADDING];
  // One scale for both axes: a distance means the same in every direction.
  const scale = Math.min(halfWidth / reach(0), halfHeight / reach(1));
  const place = (value: number, half: number) =>
    Math.round(10 * Math.min(Math.max(value * scale, -half), half)) / 10;
  return ([x, y]) => [LIVE_WIDTH / 2 + place(x, halfWidth), LIVE_HEIGHT / 2 - place(y, halfHeight)];
}

export interface LiveCitizen {
  at: Point;
  party: number | null;
}

/** Every citizen's place and party in the year of `tick`. */
export function citizensAt(
  overview: PolityRunOverview,
  project: (xy: readonly number[]) => Point,
  year: number
): LiveCitizen[] {
  const parties = censusAt(overview.citizen_parties, year)?.parties ?? [];
  const places = censusAt(overview.projection.citizens, year)?.xy ?? [];
  return places.map((xy, id) => ({ at: project(xy), party: parties[id] ?? null }));
}

/** The longest an election's colours take to cross the map, in ms. */
const WAVE_MS = 420;

/** When an election's colours reach `at`, spreading from the winner. */
export function waveDelay(at: Point, winner: Point): number {
  const distance = Math.hypot(at[0] - winner[0], at[1] - winner[1]);
  return Math.round(Math.min(WAVE_MS, (distance / (LIVE_WIDTH * 0.62)) * WAVE_MS));
}

/** How long playback stays on a quarter, in ms: an election holds the stage. */
export const beat = (moment: Moment): number =>
  moment.headline === 'elected' || moment.headline === 'reelected' ? 2000 : 700;
