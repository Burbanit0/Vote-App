import {
  LANE_HEIGHT,
  RECORD_LANES,
  entryAt,
  firmest,
  lanesOf,
  layoutRecord,
  linkPath,
  openedBy,
  passes,
  pressPath,
  relatedTo,
  sides,
  stepFrom,
} from './record';
import { recordEntry } from '../../test/polityApi';

const ENTRIES = [
  recordEntry(0, { tick: 0, kind: 'pledge' }),
  recordEntry(1, { tick: 2, kind: 'message' }),
  recordEntry(2, { tick: 2, kind: 'recall' }),
  recordEntry(3, { tick: 2, kind: 'law' }),
  recordEntry(4, { tick: 5, kind: 'amendment' }),
];

describe('layoutRecord', () => {
  it('gathers a lane’s entries of one tick under the weightiest kind', () => {
    const marks = layoutRecord(ENTRIES, 'all', 9, 1000);
    expect(marks.map((m) => [m.key, m.kind, m.ids])).toEqual([
      ['president-0', 'pledge', [0]],
      ['citizens-2', 'recall', [1, 2]],
      ['institutions-2', 'law', [3]],
      ['institutions-5', 'amendment', [4]],
    ]);
    expect(openedBy(marks[1], ENTRIES)).toBe(2);
    // Each tick owns a tenth of the width, and a mark sits in the middle of its own.
    expect([marks[0].x, marks[3].x]).toEqual([50, 550]);
    expect(marks[0].y).toBe(LANE_HEIGHT / 2);
    // Each lane is one band lower than the one before it.
    expect(marks.map((m) => m.y / LANE_HEIGHT - 0.5)).toEqual(
      marks.map((m) => RECORD_LANES.indexOf(m.lane))
    );
  });

  it('keeps the weightiest kind whichever comes first', () => {
    const entries = [
      recordEntry(0, { tick: 2, kind: 'recall' }),
      recordEntry(1, { tick: 2, kind: 'message' }),
    ];
    const [mark] = layoutRecord(entries, 'all', 9, 1000);
    expect([mark.kind, mark.ids, openedBy(mark, entries)]).toEqual(['recall', [0, 1], 0]);
  });

  it('keeps only what the filter lets through', () => {
    const ids = (filter: Parameters<typeof passes>[0]) =>
      layoutRecord(ENTRIES, filter, 9, 1000).flatMap((m) => m.ids);
    expect(ids('words')).toEqual([0]);
    expect(ids('laws')).toEqual([3]);
    expect(ids('constitution')).toEqual([4]);
    expect(ids('citizens')).toEqual([1, 2]);
  });
});

describe('the newspaper’s lane', () => {
  const story = recordEntry(5, { tick: 5, kind: 'story' });

  it('is drawn under the others, for a run that has stories', () => {
    expect(lanesOf([...ENTRIES, story])).toEqual(RECORD_LANES);
    const [mark] = layoutRecord([story], 'press', 9, 1000);
    expect(mark.y).toBe(3.5 * LANE_HEIGHT);
  });

  it('is left out of a run without any', () => {
    expect(lanesOf(ENTRIES)).toEqual(['president', 'institutions', 'citizens']);
    expect(layoutRecord(ENTRIES, 'press', 9, 1000)).toEqual([]);
  });
});

describe('moving through the record', () => {
  it('opens on the first entry of the last quarter up to the tick, or on the first of all', () => {
    expect(entryAt(ENTRIES, 4)).toBe(1);
    expect(entryAt(ENTRIES, 2)).toBe(1);
    expect(entryAt(ENTRIES, 9)).toBe(4);
    expect(entryAt(ENTRIES.slice(4), 1)).toBe(4);
    expect(entryAt([], 1)).toBeNull();
  });

  it('steps over what the filter hides and stops at both ends', () => {
    expect(stepFrom(ENTRIES, 'all', 1, 1)).toBe(2);
    expect(stepFrom(ENTRIES, 'citizens', 4, -1)).toBe(2);
    expect(stepFrom(ENTRIES, 'all', 4, 1)).toBeNull();
    expect(stepFrom(ENTRIES, 'all', 0, -1)).toBeNull();
  });

  it('reads a link from both of its ends', () => {
    const record = {
      key: 'k',
      issues_named: true,
      entries: ENTRIES,
      links: [
        { source: 0, target: 3, reason: 'pledged_issue' as const },
        { source: 1, target: 2, reason: 'same_turn' as const },
      ],
      press: [],
    };
    expect(relatedTo(3, record)).toEqual({
      before: [{ entry: ENTRIES[0], reason: 'pledged_issue' }],
      after: [],
    });
    expect(relatedTo(0, record)).toEqual({
      before: [],
      after: [{ entry: ENTRIES[3], reason: 'pledged_issue' }],
    });
  });
});

describe('drawing', () => {
  it('arches a link within a lane and runs straight across lanes', () => {
    expect(linkPath({ x: 0, y: 50 }, { x: 10, y: 50 })).toBe('M0,50 C5,26 5,26 10,50');
    expect(linkPath({ x: 0, y: 0 }, { x: 10, y: 50 })).toBe('M0,0 C5,0 5,50 10,50');
  });

  it('breaks the press’s curve where a tick has no story', () => {
    const point = (tick: number, gap: number) => ({ tick, gap, readers: 5 });
    const path = pressPath([point(0, 0), point(1, 0.2), point(4, 0.1)], 9, 100, 0);
    expect(path.replace(/[^ML]/g, '')).toBe('MLM');
    expect(path).toBe('M5.0,46.0 L15.0,8.0 M45.0,27.0');
  });
});

it('splits the seats by side, leaving out parties with none', () => {
  const seat = (party_id: number, seats: number) => ({ party_id, seats });
  expect(sides([seat(0, 30), seat(1, 20), seat(2, 0)], [1, 2])).toEqual({
    yes: [seat(1, 20)],
    no: [seat(0, 30)],
  });
});

it('ranks a pledge’s positions by how far they are from the middle', () => {
  expect(firmest([0.5, 0.9, 0.05, 0.6], 2)).toEqual([
    { issue: 2, position: 0.05 },
    { issue: 1, position: 0.9 },
  ]);
  // Equally far: the lower issue number comes first.
  expect(firmest([0.25, 0.75], 2).map(({ issue }) => issue)).toEqual([0, 1]);
});
