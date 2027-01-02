import React from 'react';
import { render, screen, fireEvent, act } from '@testing-library/react';
import '@testing-library/jest-dom';

vi.mock('../../../services/profileApi', () => ({
  runProfileSimulate: vi.fn().mockRejectedValue(new Error('not under test')),
}));
vi.mock('../../../services/assemblyApi', () => ({
  runAssembly: vi.fn().mockRejectedValue(new Error('not under test')),
  runAssemblyScorecard: vi.fn().mockRejectedValue(new Error('not under test')),
}));

import { PlaygroundProvider, useJourneyCtx } from '../PlaygroundController';
import InstrumentPanel from '../InstrumentPanel';
import {
  useElectionStore,
  DEFAULT_CONFIG,
  DEFAULT_PLAYGROUND,
} from '../../../stores/useElectionStore';
import { MAX_CANDIDATES } from '../../../lib/candidateEditing';
import { isByHand } from '../../../lib/challenges';

// A double-click on an empty spot of the leader map adds an entrant there, under the editor's
// rules: a name no one has, and no more than MAX_CANDIDATES.

const candidates = () => useElectionStore.getState().config.candidates;

// Lets a test move the playground to another moment, as the rail does.
type Moment = 'electorate' | 'method' | 'strategy';
const rail = { go: undefined as unknown as (m: Moment) => void };
const Rail: React.FC = () => {
  rail.go = useJourneyCtx().setActiveMoment;
  return null;
};

function mount() {
  render(
    <PlaygroundProvider>
      <Rail />
      <InstrumentPanel />
    </PlaygroundProvider>
  );
  const map = screen.getByTestId('leader-map');
  vi.spyOn(map, 'getBoundingClientRect').mockReturnValue({
    left: 0,
    top: 0,
    width: 460,
    height: 460,
    right: 460,
    bottom: 460,
    x: 0,
    y: 0,
    toJSON: () => ({}),
  });
  return map;
}

beforeEach(() => {
  localStorage.clear();
  useElectionStore.setState({
    config: { ...DEFAULT_CONFIG },
    playground: { ...DEFAULT_PLAYGROUND, mode: 'leader' },
    scenarioMeta: null,
  });
});

describe('InstrumentPanel — double-click on the map adds an entrant', () => {
  it('appends a named candidate at the clicked point, in the shared config', () => {
    const map = mount();
    // The centre of the square is the origin.
    fireEvent.doubleClick(map, { clientX: 230, clientY: 230 });
    expect(candidates()).toHaveLength(4);
    const added = candidates()[3];
    expect(added.name).toBe('Candidate 4');
    expect(added.x).toBeCloseTo(0, 5);
    expect(added.y).toBeCloseTo(0, 5);
    expect(added.z).toBe(0); // as the editor's newcomer: every candidate has a depth
    // The visitor's own edit: what lets the challenges tick (lib/challenges.ts).
    expect(isByHand(useElectionStore.getState().config.candidates)).toBe(true);
    // Up and to the right of the centre is positive on both axes.
    fireEvent.doubleClick(map, { clientX: 345, clientY: 115 });
    expect(candidates()[4].x).toBeGreaterThan(0.3);
    expect(candidates()[4].y).toBeGreaterThan(0.3);
  });

  it('adds only in the Électorat moment, where the editor is', () => {
    const map = mount();
    act(() => rail.go('method'));
    fireEvent.doubleClick(map, { clientX: 230, clientY: 230 });
    act(() => rail.go('strategy'));
    fireEvent.doubleClick(map, { clientX: 230, clientY: 230 });
    expect(candidates()).toHaveLength(3);
    act(() => rail.go('electorate'));
    fireEvent.doubleClick(map, { clientX: 230, clientY: 230 });
    expect(candidates()).toHaveLength(4);
  });

  it('gives each entrant a name no one has', () => {
    const map = mount();
    fireEvent.doubleClick(map, { clientX: 100, clientY: 100 });
    fireEvent.doubleClick(map, { clientX: 200, clientY: 300 });
    const names = candidates().map((c) => c.name);
    expect(new Set(names).size).toBe(names.length);
    expect(names.slice(3)).toEqual(['Candidate 4', 'Candidate 5']);
  });

  it(`adds nobody past ${MAX_CANDIDATES} candidates`, () => {
    const map = mount();
    for (let i = 0; i < MAX_CANDIDATES + 3; i++) {
      fireEvent.doubleClick(map, { clientX: 20 + i * 30, clientY: 40 + i * 20 });
    }
    expect(candidates()).toHaveLength(MAX_CANDIDATES);
  });
});

describe('InstrumentPanel — the assembly map on one axis', () => {
  it.each([
    [1, 0],
    [2, 0.32], // one arrow step of 0.02
  ])('in %i-D a nudged party is left at y = %d', (dims, y) => {
    useElectionStore.setState({
      config: { ...DEFAULT_CONFIG, candidates: [{ name: 'A', x: 0, y: 0.3 }] },
      playground: {
        ...DEFAULT_PLAYGROUND,
        mode: 'parliament',
        space: { ...DEFAULT_PLAYGROUND.space, dims: dims as 1 | 2 },
      },
    });
    render(
      <PlaygroundProvider>
        <InstrumentPanel />
      </PlaygroundProvider>
    );
    fireEvent.keyDown(screen.getByTestId('party-0'), { key: 'ArrowUp' });
    expect(candidates()[0].y).toBeCloseTo(y);
  });
});
