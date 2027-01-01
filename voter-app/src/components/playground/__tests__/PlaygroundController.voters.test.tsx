import React from 'react';
import { render, act } from '@testing-library/react';

vi.mock('../../../services/profileApi', () => ({
  runProfileSimulate: vi.fn().mockResolvedValue(null),
}));

import { PlaygroundProvider, useInstrumentCtx } from '../PlaygroundController';
import {
  DEFAULT_CONFIG,
  DEFAULT_PLAYGROUND,
  useElection,
  usePlayground,
} from '../../../stores/useElectionStore';
import { toProfilePayload } from '../../../services/profilePayload';

let seen: {
  shown: { x: number; y: number; z?: number }[];
  body: ReturnType<typeof toProfilePayload>;
};
let set: ReturnType<typeof usePlayground>['setPlaygroundDeep'];
let setCandidates: ReturnType<typeof useElection>['setConfig'];

function Capture() {
  const { votingVoters } = useInstrumentCtx();
  const { config, setConfig } = useElection();
  const { playground, setPlaygroundDeep } = usePlayground();
  seen = { shown: votingVoters, body: toProfilePayload(config, playground) };
  set = setPlaygroundDeep;
  setCandidates = setConfig;
  return null;
}

const points = (vs: { x: number; y: number; z?: number }[]) =>
  vs.map(({ x, y, z = 0 }) => ({ x, y, z }));

// The backend reads the request's voters as the electorate, so they must be the ones on screen.
describe('the profile request carries the voters the playground shows', () => {
  it('under the default electorate, then composed, thinned by turnout and on one axis', () => {
    render(
      <PlaygroundProvider>
        <Capture />
      </PlaygroundProvider>
    );
    expect(seen.body.voters).toEqual(points(seen.shown));
    const all = seen.shown.length;

    act(() => set('turnout', { model: 'alienation', intensity: 0.8 }));
    expect(seen.shown.length).toBeLessThan(all);
    expect(seen.body.voters).toEqual(points(seen.shown));

    act(() => set('electorate.mode', 'composed'));
    act(() => set('space.dims', 1));
    expect(seen.body.voters).toEqual(points(seen.shown));
    expect(seen.body.voters!.every((v) => v.y === 0 && v.z === 0)).toBe(true);
  });

  // The scores follow from the voters and the candidates, valence included.
  it('sends the valence of each candidate', () => {
    render(
      <PlaygroundProvider>
        <Capture />
      </PlaygroundProvider>
    );
    act(() =>
      setCandidates({
        candidates: [
          { name: 'A', x: -0.5, y: 0, valence: 0.3 },
          { name: 'B', x: 0.5, y: 0 },
        ],
      })
    );
    expect(seen.body.candidates.map((c) => c.valence)).toEqual([0.3, 0]);
  });

  it('sends none for a statistical culture, which has no positions', () => {
    render(
      <PlaygroundProvider>
        <Capture />
      </PlaygroundProvider>
    );
    act(() => set('prefSource', 'impartial'));
    expect(seen.body.voters).toBeNull();
  });
});

describe('the bounds of what the request carries', () => {
  const sent = (num_voters: number) =>
    toProfilePayload({ ...DEFAULT_CONFIG, num_voters }, DEFAULT_PLAYGROUND).voters;

  // The backend takes 2 to 1000 voters: outside that, the points are not sent.
  it('sends from 2 to 1000 voters, and none beyond', () => {
    expect(sent(1)).toBeNull();
    expect(sent(2)).toHaveLength(2);
    expect(sent(1000)).toHaveLength(1000);
    expect(sent(1001)).toBeNull();
  });

  it('sends the depth of a candidate', () => {
    const candidates = [{ name: 'A', x: 0, y: 0, z: 0.4 }];
    const body = toProfilePayload({ ...DEFAULT_CONFIG, candidates }, DEFAULT_PLAYGROUND);
    expect(body.candidates[0].z).toBeCloseTo(0.4);
  });
});
