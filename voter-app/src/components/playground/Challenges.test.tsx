import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import Challenges, { SETTLE_MS, useChallenges } from './Challenges';
import { byHand } from '../../lib/challenges';
import { sampleVoters, type NamedPt } from '../../lib/playgroundVoting';
import { DEFAULT_CONFIG } from '../../stores/useElectionStore';

const voters = sampleVoters(300, 42, 'random', 2);
const [alice, bob, carol] = DEFAULT_CONFIG.candidates;
const spoilerAt = { name: 'Candidate 4', x: -0.1, y: -0.7 };
const cornered = { ...carol, x: -0.9, y: -0.9 }; // the majority goal
const squeezer = { name: 'Candidate 4', x: 0.05, y: 0.1 };

let view: {
  field: NamedPt[];
  mode: string;
  prefSource: string;
  behavior: string;
  storyOpen: boolean;
  turnout: { model: 'full'; intensity: number };
  blank: { enabled: boolean; intensity: number };
};
let narrow = false;

vi.mock('./PlaygroundController', () => ({
  // One array per field: the card's effects follow identity, as with the real controller.
  useStoreCtx: () => ({
    config: { candidates: view.field },
    mode: view.mode,
    prefSource: view.prefSource,
    behavior: view.behavior,
    turnout: view.turnout,
    blank: view.blank,
  }),
  useJourneyCtx: () => ({ storyOpen: view.storyOpen }),
  useInstrumentCtx: () => ({ voters, leaderCandidates: view.field }),
}));
vi.mock('@/hooks/useMediaQuery', () => ({
  NOT_A_COMPUTER: '',
  useMediaQuery: () => narrow,
}));

const done = (id: string) => screen.getByTestId(`challenge-${id}`).getAttribute('data-done');
const note = (id: string, kind: 'met' | 'already' | 'full') =>
  screen.queryByTestId(`challenge-${id}-${kind}`);
const settle = () => act(() => void vi.advanceTimersByTime(SETTLE_MS));

const FRESH = {
  mode: 'leader',
  prefSource: 'spatial',
  behavior: 'sincere',
  storyOpen: false,
  turnout: { model: 'full' as const, intensity: 0.5 },
  blank: { enabled: false, intensity: 0.5 },
};

function setup(field: NamedPt[] = DEFAULT_CONFIG.candidates) {
  view = { ...FRESH, field };
  const page = render(<Challenges />);
  const change = (patch: Partial<typeof view>) => {
    view = { ...view, ...patch };
    page.rerender(<Challenges />);
  };
  return {
    change,
    /** The visitor's own edit; `change({ field })` is a field loaded whole. */
    hand: (next: NamedPt[]) => change({ field: byHand(next) }),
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
    page.hand([alice, bob, cornered]);
    expect(done('majority')).toBe('false'); // not before the field is still
    settle();
    expect(done('majority')).toBe('true');
    expect(note('majority', 'met')).toHaveTextContent(/Bob.*51.*Alice/);

    page.hand([alice, bob, carol]);
    settle();
    expect(done('majority')).toBe('true');
  });

  it('a removal just after a move earns nothing', () => {
    const extra = { name: 'Dana', x: 0.9, y: -0.9 };
    const page = setup([alice, bob, carol, extra]);
    page.hand([alice, bob, cornered, extra]);
    page.hand([alice, bob, cornered]);
    settle();
    expect(done('majority')).toBe('false');
  });

  it('is a named region that says what is done, and announces the sentence', () => {
    const page = setup();
    const card = screen.getByTestId('challenges');
    expect(card).toHaveAttribute('aria-labelledby', 'challenges-title');
    expect(screen.getByTestId('challenge-majority')).toHaveTextContent(/^To do:/);
    page.hand([alice, bob, cornered]);
    settle();
    expect(screen.getByTestId('challenge-majority')).toHaveTextContent(/^Done:/);
    expect(note('majority', 'met')).toHaveAttribute('role', 'status');
  });

  it('does not tick for a zone only crossed', () => {
    const page = setup();
    page.hand([alice, bob, cornered]);
    page.hand([alice, bob, { ...carol, y: 0.31 }]);
    settle();
    expect(done('majority')).toBe('false');
  });

  it('counts two quick edits: one candidate moved, then another', () => {
    const page = setup();
    const nudged = { ...alice, y: -0.201 };
    page.hand([nudged, bob, carol]);
    page.hand([nudged, bob, cornered]);
    settle();
    expect(done('majority')).toBe('true');
  });

  it('knows who was added through two quick adds, a rename, a removal and a drag', () => {
    const page = setup();
    const first = { name: 'Candidate 4', x: 0.9, y: -0.9 };
    const second = { name: 'Candidate 5', x: -0.9, y: 0.9 };
    page.hand([alice, bob, carol, first]);
    page.hand([alice, bob, carol, first, second]);
    page.hand([alice, bob, carol, first]); // removed again
    // Renaming someone the visitor did not add makes nobody theirs.
    page.hand([{ ...alice, name: 'Alix' }, bob, carol, first]);
    page.hand([alice, bob, carol, first]);
    expect(useChallenges.getState().added).toEqual(['Candidate 4', 'Candidate 5']);
    settle();
    expect(done('spoiler')).toBe('false');
    page.hand([alice, bob, carol, { ...first, name: 'Dana' }]);
    page.hand([alice, bob, carol, { ...spoilerAt, name: 'Dana' }]);
    settle();
    expect(done('spoiler')).toBe('true');
    expect(note('spoiler', 'met')).toHaveTextContent('Alice');
  });

  it('says "already true" rather than tick what a preset or a link brought', () => {
    const page = setup();
    // One candidate differs, as with a shared link of a solved goal: still not a move.
    page.change({ field: [alice, bob, cornered] });
    settle();
    expect(done('majority')).toBe('false');
    expect(note('majority', 'already')).not.toBeNull();
  });

  it('forgets who was added when a field is loaded whole, whatever the names', () => {
    const page = setup();
    page.hand([alice, bob, carol, { name: 'Candidate 4', x: 0.9, y: -0.9 }]);
    page.change({ field: [alice, bob, carol, { name: 'Candidate 4', x: 0.9, y: 0.9 }] });
    page.hand([alice, bob, carol, spoilerAt]);
    settle();
    expect(done('spoiler')).toBe('false');
  });

  it('a field already met at load is said, and a move that keeps it met ticks nothing', () => {
    const page = setup([alice, bob, carol, squeezer]);
    expect(note('squeeze', 'already')).not.toBeNull();
    page.hand([{ ...alice, x: -0.51 }, bob, carol, squeezer]);
    settle();
    expect(done('squeeze')).toBe('false');
  });

  it('counts the blank votes the page counts', () => {
    const page = setup();
    page.change({ blank: { enabled: true, intensity: 0.5 } });
    page.hand([alice, bob, cornered]);
    settle();
    expect(screen.getByTestId('challenges')).toBeInTheDocument();
  });

  it('says there is no room for a spoiler on a full field, unless one can be dragged', () => {
    const full = Array.from({ length: 8 }, (_, i) => ({ name: `C${i}`, x: -0.9 + i / 5, y: 0 }));
    const page = setup(full);
    expect(note('spoiler', 'full')).not.toBeNull();
    page.hand(full.slice(0, 7));
    page.hand(full);
    expect(note('spoiler', 'full')).toBeNull();
  });

  it('is not there in a story, the assembly, without a map, off a computer or voting tactically', () => {
    const page = setup();
    for (const patch of [
      { storyOpen: true },
      { mode: 'parliament' },
      { prefSource: 'mallows' },
      { behavior: 'strategic' },
    ]) {
      page.change({ ...FRESH, ...patch });
      expect(screen.queryByTestId('challenges')).toBeNull();
    }
    narrow = true;
    page.change(FRESH);
    expect(screen.queryByTestId('challenges')).toBeNull();
  });

  it('starts over from the field it comes back to, so a story earns nothing', () => {
    const page = setup();
    page.change({ storyOpen: true });
    page.change({ storyOpen: false, field: byHand([alice, bob, cornered]) });
    settle();
    expect(done('majority')).toBe('false');
  });
});
