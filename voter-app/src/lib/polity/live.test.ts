import { liveOverview } from '../../test/polityLive';
import {
  LIVE_HEIGHT,
  LIVE_WIDTH,
  beat,
  citizensAt,
  liveDate,
  liveProjection,
  liveYears,
  momentAt,
  presidencies,
  waveDelay,
} from './live';

const overview = liveOverview();

describe('presidencies', () => {
  it('reads each term: who, their party that year, how long, and whether they follow themself', () => {
    const [first, second, third] = presidencies(overview);
    expect(first).toMatchObject({ holder: 0, name: 'Camille', party: 0, again: false, length: 3 });
    expect(first.from).toEqual({ year: 1, quarter: 1 });
    expect(first.to).toEqual({ year: 1, quarter: 3 });
    expect(second).toMatchObject({ holder: 1, name: 'Sacha', party: 1, again: false, length: 2 });
    expect(third).toMatchObject({ holder: 1, name: 'Sacha', again: true, length: 2 });
  });

  it('draws the legitimacy of the term, level when it lasts one quarter', () => {
    expect(presidencies(overview)[0].legitimacy).toEqual([80, 50]);
    expect(presidencies(overview)[0].path).toBe('M0.0,10.0 L50.0,10.8 L100.0,22.0');
    const single = liveOverview({ last_tick: 7, standings: overview.standings.slice(0, 8) });
    expect(presidencies(single)[2].path).toBe('M0,6.0 H100');
  });

  it('keeps a slip for a president removed in the quarter they won', () => {
    const [brief] = presidencies(
      liveOverview({ terms: [{ ...overview.terms[0], holder: 3, start_tick: 4, end_tick: 4 }] })
    );
    expect(brief).toMatchObject({ length: 0, legitimacy: null, path: '' });
    expect(brief.to).toEqual(brief.from);
  });

  it('takes the party of the year of the election, not a later one', () => {
    const moved = liveOverview({
      citizen_parties: [
        { year: 0, parties: [0, 0, 0, 0, 0, 0] },
        { year: 1, parties: [4, 4, 4, 4, 4, 4] },
        { year: 2, parties: [5, 5, 5, 5, 5, 5] },
      ],
    });
    expect(presidencies(moved).map((term) => term.party)).toEqual([0, 4, 4]);
  });

  it('runs out of names, not of presidents, and does without a census', () => {
    const many = liveOverview({
      terms: Array.from({ length: 13 }, (_, i) => ({ holder: i, start_tick: 0, end_tick: 0 })),
      citizen_parties: [],
    });
    expect(presidencies(many)[12]).toMatchObject({ holder: 12, name: null, party: null });
  });
});

describe('momentAt', () => {
  const headline = (tick: number, run = overview) => momentAt(run, tick).headline;

  it('gives each quarter its headline', () => {
    expect([0, 1, 2, 3, 4, 5, 6, 7].map((tick) => headline(tick))).toEqual([
      'elected',
      'strong',
      'holding',
      'removed',
      'vacant',
      'elected',
      'losing',
      'reelected',
    ]);
  });

  it('draws the line between holding on, losing ground and starting strong', () => {
    const at = (now: number, elected: number) =>
      headline(
        1,
        liveOverview({
          standings: [
            { ...overview.standings[0], legitimacy: elected },
            { ...overview.standings[1], legitimacy: now },
          ],
        })
      );
    expect(at(0.54, 0.8)).toBe('holding');
    expect(at(0.55, 0.8)).toBe('losing');
    expect(at(0.74, 0.8)).toBe('losing');
    expect(at(0.75, 0.8)).toBe('strong');
    // As trusted as on election day, or more: no ground is lost, however low.
    expect(at(0.6, 0.6)).toBe('strong');
    expect(at(0.6, 0.58)).toBe('strong');
  });

  it('stops calling a president new after a year', () => {
    const quiet = liveOverview({
      terms: [{ holder: 0, start_tick: 0, end_tick: 8 }],
      standings: overview.standings.map((s) => ({ ...s, president: 0, legitimacy: 0.8 })),
    });
    expect(headline(4, quiet)).toBe('strong');
    expect(headline(5, quiet)).toBe('firm');
  });

  it('reports the figures and the events of the quarter, in a fixed order', () => {
    expect(momentAt(overview, 2)).toMatchObject({
      term: 0,
      legitimacy: 50,
      atElection: 80,
      pressure: 20,
      crowd: 2,
      turnout: null,
      events: ['scandal_occurred', 'bill_blocked'],
    });
    expect(momentAt(overview, 0).turnout).toBe(83);
    // The events and the turnout of another quarter are not this one's.
    expect(momentAt(overview, 1)).toMatchObject({ events: [], turnout: null });
    expect(momentAt(overview, 5).turnout).toBeNull();
  });

  it('tells a law passed over the president’s block from an ordinary one', () => {
    const law = (details: Record<string, number>) =>
      momentAt(liveOverview({ timeline: [{ tick: 2, event_type: 'bill_enacted', details }] }), 2)
        .events;
    expect(law({ enacted: 1, overridden: 1 })).toEqual(['bill_overridden']);
    expect(law({ enacted: 1 })).toEqual(['bill_enacted']);
  });

  it('does not call a term that ended at an election nobody won a removal', () => {
    const [term] = overview.terms;
    expect(headline(3, liveOverview({ terms: [{ ...term, ended_by: 'election' }] }))).toBe(
      'vacant'
    );
    expect(headline(3, liveOverview({ terms: [{ ...term, ended_by: 'confidence_vote' }] }))).toBe(
      'removed'
    );
  });

  it('says nobody governs before the first election, or where the run recorded nothing', () => {
    const late = liveOverview({ terms: overview.terms.slice(1), standings: [] });
    expect(momentAt(late, 0)).toMatchObject({
      term: -1,
      headline: 'vacant',
      legitimacy: 0,
      crowd: 0,
    });
  });

  it('holds an election longer than an ordinary quarter', () => {
    expect(beat(momentAt(overview, 0))).toBe(2000);
    expect(beat(momentAt(overview, 7))).toBe(2000);
    expect(beat(momentAt(overview, 1))).toBe(700);
  });
});

describe('the dates', () => {
  it('ends the last year with the run’s closing tick', () => {
    expect(liveYears(overview)).toBe(2);
    expect(liveDate(overview, 7)).toEqual({ year: 2, quarter: 4 });
    expect(liveDate(overview, 8)).toEqual({ year: 2, quarter: 4 });
  });

  it('dates every quarter of a year the run stopped in', () => {
    const stopped = liveOverview({ last_tick: 18 });
    expect(liveYears(stopped)).toBe(5);
    expect(liveDate(stopped, 16)).toEqual({ year: 5, quarter: 1 });
    expect(liveDate(stopped, 18)).toEqual({ year: 5, quarter: 3 });
  });

  it('counts a run stopped in its first year as one', () => {
    const short = liveOverview({ last_tick: 2 });
    expect(liveYears(short)).toBe(1);
    expect(liveDate(short, 2)).toEqual({ year: 1, quarter: 3 });
  });
});

describe('the map', () => {
  const project = liveProjection(overview);

  it('centres the run, keeps one scale for both axes, and stays inside its box', () => {
    expect(project([0, 0])).toEqual([LIVE_WIDTH / 2, LIVE_HEIGHT / 2]);
    const [x] = project([0.5, 0]);
    const [, y] = project([0, 0.5]);
    expect(x - LIVE_WIDTH / 2).toBeCloseTo(LIVE_HEIGHT / 2 - y);
    expect(project([99, -99])).toEqual([LIVE_WIDTH - 16, LIVE_HEIGHT - 16]);
  });

  it('fits the spread of the citizens, whatever their order, not the one far off', () => {
    const line = Array.from({ length: 400 }, (_, i) => [0, ((i * 7) % 400) / 400]);
    const spread = liveProjection(
      liveOverview({
        projection: { ...overview.projection, citizens: [{ year: 0, xy: [...line, [0, 50]] }] },
      })
    );
    expect(spread([0, 0.5])[1]).toBeLessThan(200);
    expect(spread([0, 0.5])[1]).toBeGreaterThan(150);
    expect(spread([0, 50])[1]).toBe(16);
  });

  it('survives a run whose citizens all stand in one place', () => {
    const still = liveOverview({
      projection: { ...overview.projection, citizens: [{ year: 0, xy: [[0, 0]] }] },
    });
    expect(liveProjection(still)([0, 0])).toEqual([LIVE_WIDTH / 2, LIVE_HEIGHT / 2]);
  });

  it('places every citizen with the party of the year', () => {
    expect(citizensAt(overview, project, 0)[2].party).toBe(0);
    expect(citizensAt(overview, project, 1)[2].party).toBe(1);
    expect(citizensAt(overview, project, 1)[0].at[0]).toBeGreaterThan(LIVE_WIDTH / 2);
    expect(citizensAt(overview, project, 0)[4].party).toBeNull();
    const bare = liveOverview({ citizen_parties: [] });
    expect(citizensAt(bare, project, 0)[0].party).toBeNull();
    const empty = liveOverview({ projection: { ...overview.projection, citizens: [] } });
    expect(citizensAt(empty, project, 0)).toEqual([]);
  });

  it('spreads an election’s colours from the winner, in under half a second', () => {
    expect(waveDelay([10, 10], [10, 10])).toBe(0);
    expect(waveDelay([310, 10], [10, 10])).toBeLessThan(waveDelay([410, 10], [10, 10]));
    expect(waveDelay([1000, 690], [0, 0])).toBe(420);
  });
});
