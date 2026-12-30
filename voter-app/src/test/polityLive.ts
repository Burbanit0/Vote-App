/**
 * test/polityLive.ts — a small run for the public Polity page's tests.
 *
 * Six citizens, two years of quarters. Citizen 0 wins at tick 0 and is removed at tick 3,
 * nobody governs at tick 4, citizen 1 wins at tick 5 and again at tick 7, where the run stops.
 */
import type { PolityRunOverview } from '../hooks/usePolityData';
import { runOverview } from './polityApi';

const standing = (tick: number, president: number | null, legitimacy: number, crowd = 0) => ({
  tick,
  president,
  legitimacy: president === null ? null : legitimacy,
  ecart: 0.1 * tick,
  acts: [6 - crowd, 0, 0, crowd],
});
const term = (holder: number, start_tick: number, end_tick: number) => ({
  holder,
  start_tick,
  end_tick,
  ended_by: 'legitimacy_floor',
});
const event = (tick: number, event_type: string) => ({ tick, event_type });

export const liveOverview = (overrides: Record<string, unknown> = {}): PolityRunOverview =>
  runOverview('aaaa', {
    population: 6,
    last_tick: 8,
    terms: [term(0, 0, 3), term(1, 5, 7), term(1, 7, 8)],
    standings: [
      standing(0, 0, 0.8),
      standing(1, 0, 0.78),
      standing(2, 0, 0.5, 2),
      standing(3, null, 0),
      standing(4, null, 0, 1),
      standing(5, 1, 0.7),
      standing(6, 1, 0.6, 1),
      standing(7, 1, 0.9),
      standing(8, 1, 0.9),
    ],
    elections: [
      { tick: 0, turnout: 0.834 },
      { tick: 5, turnout: null },
    ],
    timeline: [event(2, 'bill_blocked'), event(2, 'scandal_occurred'), event(2, 'recalled')],
    citizen_parties: [
      { year: 0, parties: [0, 1, 0, 1, null, 2] },
      { year: 1, parties: [0, 1, 1, 1, null, 2] },
    ],
    projection: {
      method: 'latent',
      positions: 'yearly',
      axes: [[], []],
      citizens: [
        {
          year: 0,
          xy: [
            [0, 0],
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
            [0.5, 0.5],
          ],
        },
        {
          year: 1,
          xy: [
            [0.2, 0],
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
            [0.5, 0.5],
          ],
        },
      ],
    },
    ...overrides,
  }) as unknown as PolityRunOverview;
