import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import Challenges, { SETTLE_MS, useChallenges } from './Challenges';
import { sampleVoters, type NamedPt } from '../../lib/playgroundVoting';
import { DEFAULT_CONFIG } from '../../stores/useElectionStore';

const voters = sampleVoters(300, 42, 'random', 2);
const [alice, bob, carol] = DEFAULT_CONFIG.candidates;
const spoilerAt = { name: 'Candidate 4', x: -0.1, y: -0.7 };
const cornered = { ...carol, x: -0.9, y: -0.9 }; // the majority goal
const squeezer = { name: 'Candidate 4', x: 0.05, y: 0.1 };

let view: { field: NamedPt[]; mode: string; prefSource: string; storyOpen: boolean };
let narrow = false;

vi.mock('./PlaygroundController', () => {
  // One array per field: the card's effect follows identity, as with the real controller.
  return {
    useStoreCtx: () => ({
      config: { candidates: view.field },
      mode: view.mode,
      prefSource: view.prefSource,
    }),
    useJourneyCtx: () => ({ storyOpen: view.storyOpen }),
    useInstrumentCtx: () => ({ leaderCandidates: view.field, expressedVoters: voters }),
  };
});
vi.mock('@/hooks/useMediaQuery', () => ({
  NOT_A_COMPUTER: '',
  useMediaQuery: () => narrow,
}));

const done = (id: string) => screen.getByTestId(`challenge-${id}`).getAttribute('data-done');
const settle = () => act(() => void vi.advanceTimersByTime(SETTLE_MS));

function setup(field: NamedPt[] = DEFAULT_CONFIG.candidates) {
  view = { field, mode: 'leader', prefSource: 'spatial', storyOpen: false };
  const page = render(<Challenges />);
  return {
    change(patch: Partial<typeof view>) {
      view = { ...view, ...patch };
      page.rerender(<Challenges />);
    },
  };
}

beforeEach(() => {
  vi.useFakeTimers();
  narrow = false;
  useChallenges.setState({ done: {}, added: [] });
});
afterEach(() => vi.useRealTimers());

describe('Challenges', () => {
  it('ticks a goal once the move that makes it true has settled, and keeps it', () => {
    const page = setup();
    page.change({ field: [alice, bob, cornered] });
    expect(done('majority')).toBe('false'); // not before the field is still
    settle();
    expect(done('majority')).toBe('true');
    expect(screen.getByText(/ranked first by 51 % of voters, yet Borda elects Alice/)).toBeTruthy();

    page.change({ field: [alice, bob, carol] });
    settle();
    expect(done('majority')).toBe('true');
  });

  it('does not tick for a zone only crossed', () => {
    const page = setup();
    page.change({ field: [alice, bob, cornered] });
    page.change({ field: [alice, bob, { ...carol, y: 0.31 }] });
    settle();
    expect(done('majority')).toBe('false');
  });

  it('ticks the spoiler for a candidate added then dragged, even renamed in between', () => {
    const page = setup();
    page.change({ field: [alice, bob, carol, { name: 'Candidate 4', x: 0.9, y: -0.9 }] });
    settle();
    expect(done('spoiler')).toBe('false');
    page.change({ field: [alice, bob, carol, { name: 'Dana', x: 0.9, y: -0.9 }] });
    settle();
    page.change({ field: [alice, bob, carol, { ...spoilerAt, name: 'Dana' }] });
    settle();
    expect(done('spoiler')).toBe('true');
    expect(screen.getByText(/takes the win from Alice/)).toBeTruthy();
  });

  it('says "already true" rather than tick what arrived with a whole field', () => {
    const page = setup();
    // Two candidates differ from before: a preset or a link, not the visitor's move.
    page.change({ field: [{ ...alice, x: -0.51 }, bob, cornered] });
    settle();
    expect(done('majority')).toBe('false');
    expect(screen.getByText(/Already true of these candidates/)).toBeTruthy();
  });

  it('a field already met at load is said, and a move that keeps it met ticks nothing', () => {
    const page = setup([alice, bob, carol, squeezer]);
    expect(screen.getByText(/Already true of these candidates/)).toBeTruthy();
    page.change({ field: [{ ...alice, x: -0.51 }, bob, carol, squeezer] });
    settle();
    expect(done('squeeze')).toBe('false');
  });

  it('says there is no room for a spoiler on a full field', () => {
    setup(Array.from({ length: 8 }, (_, i) => ({ name: `C${i}`, x: -0.9 + i / 5, y: 0 })));
    expect(screen.getByText(/maximum: remove one first/)).toBeTruthy();
  });

  it('is not there during a story, in the assembly, without a map or off a computer', () => {
    const page = setup();
    for (const patch of [{ storyOpen: true }, { mode: 'parliament' }, { prefSource: 'mallows' }]) {
      page.change({ storyOpen: false, mode: 'leader', prefSource: 'spatial', ...patch });
      expect(screen.queryByTestId('challenges')).toBeNull();
    }
    narrow = true;
    page.change({ storyOpen: false, mode: 'leader', prefSource: 'spatial' });
    expect(screen.queryByTestId('challenges')).toBeNull();
  });

  it('starts over from the field it comes back to, so a story earns nothing', () => {
    const page = setup();
    page.change({ storyOpen: true });
    page.change({ storyOpen: false, field: [alice, bob, cornered] });
    settle();
    expect(done('majority')).toBe('false');
  });
});
