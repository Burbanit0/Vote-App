/**
 * lib/polity/record.ts — the run's record laid out in time, pure.
 *
 * Everything said and done sits on three lanes: the presidency, won and lost and spoken from, the
 * assembly and the rules being made, and what the citizens did and went through. Entries of one lane and one tick share a mark, since
 * ten citizens can act in the same quarter. A run with a newspaper has a fourth lane, its story of
 * each quarter, and under it the pledge gap as a curve.
 */
import type { PolityRecord, PolityRecordEntry } from '../../hooks/usePolityData';

export type RecordKind = PolityRecordEntry['kind'];
export type RecordLink = PolityRecord['links'][number];

export const RECORD_LANES = ['president', 'institutions', 'citizens', 'stories'] as const;
type RecordLane = (typeof RECORD_LANES)[number];

const LANE_OF: Record<RecordKind, RecordLane> = {
  pledge: 'president',
  campaign: 'president',
  speech: 'president',
  extra_legal: 'president',
  election: 'president',
  scandal: 'president',
  law: 'institutions',
  coalition: 'institutions',
  amendment: 'institutions',
  assembly: 'institutions',
  petition: 'citizens',
  confidence_vote: 'citizens',
  recall: 'citizens',
  post: 'citizens',
  turn: 'citizens',
  message: 'citizens',
  shock: 'citizens',
  story: 'stories',
};

export const RECORD_FILTERS = [
  'all',
  'words',
  'mandates',
  'laws',
  'constitution',
  'citizens',
  'press',
] as const;
export type RecordFilter = (typeof RECORD_FILTERS)[number];

/** The kinds a filter shows. A kind can answer to two of them, or to 'all' only. */
const SHOWN_BY: Record<Exclude<RecordFilter, 'all'>, readonly RecordKind[]> = {
  words: ['pledge', 'campaign', 'speech'],
  mandates: ['election', 'assembly', 'scandal', 'confidence_vote', 'recall', 'extra_legal'],
  laws: ['law', 'coalition'],
  constitution: ['amendment'],
  citizens: ['petition', 'confidence_vote', 'recall', 'post', 'turn', 'message'],
  press: ['story'],
};

const laneOf = (kind: RecordKind): RecordLane => LANE_OF[kind];

export const passes = (filter: RecordFilter, kind: RecordKind): boolean =>
  filter === 'all' || SHOWN_BY[filter].includes(kind);

export const LANE_HEIGHT = 54;
export const PRESS_HEIGHT = 54;
/** Wide enough for a mark to be clicked without touching the next quarter's. */
export const MIN_TICK_WIDTH = 28;

/** The lanes a run draws: a run without a newspaper has no empty row for its stories. */
export const lanesOf = (entries: readonly PolityRecordEntry[]): readonly RecordLane[] =>
  entries.some((e) => e.kind === 'story')
    ? RECORD_LANES
    : RECORD_LANES.filter((lane) => lane !== 'stories');

export interface RecordMark {
  key: string;
  lane: RecordLane;
  tick: number;
  /** The entries it stands for, in journal order. */
  ids: number[];
  /** The kind drawn: the most consequential one of the group. */
  kind: RecordKind;
  x: number;
  y: number;
}

/** What a shared mark shows, first match wins: a decision before the words around it. */
const WEIGHT: readonly RecordKind[] = [
  'recall',
  'election',
  'assembly',
  'extra_legal',
  'confidence_vote',
  'amendment',
  'law',
  'coalition',
  'scandal',
  'shock',
  'speech',
  'pledge',
  'petition',
  'message',
  'campaign',
  'turn',
  'post',
  'story',
];
const weight = (kind: RecordKind) => WEIGHT.indexOf(kind);

export const tickCenter = (tick: number, lastTick: number, width: number) =>
  ((tick + 0.5) * width) / (lastTick + 1);

export function layoutRecord(
  entries: readonly PolityRecordEntry[],
  filter: RecordFilter,
  lastTick: number,
  width: number
): RecordMark[] {
  const marks = new Map<string, RecordMark>();
  for (const entry of entries) {
    if (!passes(filter, entry.kind)) continue;
    const lane = laneOf(entry.kind);
    const key = `${lane}-${entry.tick}`;
    const mark = marks.get(key);
    if (mark) {
      mark.ids.push(entry.id);
      if (weight(entry.kind) < weight(mark.kind)) mark.kind = entry.kind;
    } else {
      marks.set(key, {
        key,
        lane,
        tick: entry.tick,
        ids: [entry.id],
        kind: entry.kind,
        x: tickCenter(entry.tick, lastTick, width),
        y: RECORD_LANES.indexOf(lane) * LANE_HEIGHT + LANE_HEIGHT / 2,
      });
    }
  }
  return [...marks.values()];
}

/** The first entry of a mark that its drawn kind stands for: what a click opens. */
export function openedBy(mark: RecordMark, entries: readonly PolityRecordEntry[]): number {
  // Always found: a mark takes its kind from one of its own entries.
  return mark.ids.find((id) => entries[id].kind === mark.kind) as number;
}

/** The curve from one entry to another; within a lane it arches over what lies between. */
export function linkPath(a: { x: number; y: number }, b: { x: number; y: number }): string {
  const middle = (a.x + b.x) / 2;
  const lift = a.y === b.y ? 24 : 0;
  return `M${a.x},${a.y} C${middle},${a.y - lift} ${middle},${b.y - lift} ${b.x},${b.y}`;
}

export interface Related {
  before: { entry: PolityRecordEntry; reason: RecordLink['reason'] }[];
  after: { entry: PolityRecordEntry; reason: RecordLink['reason'] }[];
}

export function relatedTo(id: number, record: PolityRecord): Related {
  const { entries, links } = record;
  return {
    before: links
      .filter((l) => l.target === id)
      .map((l) => ({ entry: entries[l.source], reason: l.reason })),
    after: links
      .filter((l) => l.source === id)
      .map((l) => ({ entry: entries[l.target], reason: l.reason })),
  };
}

/** The entry to open when the URL names none: the first of the last quarter that has any, up to the tick. */
export function entryAt(entries: readonly PolityRecordEntry[], tick: number): number | null {
  const last = entries.filter((e) => e.tick <= tick).at(-1)?.tick;
  return (entries.find((e) => e.tick === last) ?? entries[0])?.id ?? null;
}

/** The next or previous entry under a filter; null past either end. */
export function stepFrom(
  entries: readonly PolityRecordEntry[],
  filter: RecordFilter,
  id: number,
  direction: 1 | -1
): number | null {
  const shown = entries.filter((e) => passes(filter, e.kind));
  const next =
    direction === 1 ? shown.find((e) => e.id > id) : [...shown].reverse().find((e) => e.id < id);
  return next?.id ?? null;
}

/** The press's gap over time, broken where a tick has no story (nobody governed). */
export function pressPath(
  press: PolityRecord['press'],
  lastTick: number,
  width: number,
  top: number
): string {
  const highest = Math.max(...press.map((p) => p.gap), 0.05);
  let previous: number | null = null;
  return press
    .map(({ tick, gap }) => {
      const command = previous !== null && tick === previous + 1 ? 'L' : 'M';
      previous = tick;
      const y = top + PRESS_HEIGHT - 8 - (gap / highest) * (PRESS_HEIGHT - 16);
      return `${command}${tickCenter(tick, lastTick, width).toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
}

/** The seats on each side of a bill's reading, party by party. */
export function sides(
  seats: PolityRecordEntry['seats'],
  yesParties: readonly number[]
): { yes: PolityRecordEntry['seats']; no: PolityRecordEntry['seats'] } {
  const held = seats.filter((s) => s.seats > 0);
  return {
    yes: held.filter((s) => yesParties.includes(s.party_id)),
    no: held.filter((s) => !yesParties.includes(s.party_id)),
  };
}

/** The issues a pledge takes the firmest stand on, firmest first. */
export function firmest(positions: readonly number[], count: number) {
  return positions
    .map((position, issue) => ({ issue, position }))
    .sort((a, b) => Math.abs(b.position - 0.5) - Math.abs(a.position - 0.5) || a.issue - b.issue)
    .slice(0, count);
}
