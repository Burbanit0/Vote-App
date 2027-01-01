import React from 'react';
import { render, screen, act, within } from '@testing-library/react';
import '@testing-library/jest-dom';
import { MemoryRouter } from 'react-router';

// The winner strip, the Bilan verdict and the replay say when a winner or a runoff place
// came from a draw, and say nothing otherwise.

// Not under test: the live diagnostics' and the assembly's calls.
vi.mock('../../../services/profileApi', () => ({
  runProfileSimulate: vi.fn().mockRejectedValue(new Error('not under test')),
}));
vi.mock('../../../services/assemblyApi', () => ({
  runAssembly: vi.fn().mockRejectedValue(new Error('not under test')),
  runAssemblyScorecard: vi.fn().mockRejectedValue(new Error('not under test')),
}));

import { PlaygroundProvider, useJourneyCtx, useMethodSelection } from '../PlaygroundController';
import WinnerStrip from '../WinnerStrip';
import BilanMoment from '../moments/BilanMoment';
import ReplayStage from '../ReplayStage';
import { buildTraceFromBallots } from '../../../lib/voteTrace';
import { drawName } from '../../../lib/tieLot';
import i18n from '../../../i18n';
import {
  useElectionStore,
  DEFAULT_CONFIG,
  DEFAULT_PLAYGROUND,
} from '../../../stores/useElectionStore';

let journey: ReturnType<typeof useJourneyCtx>;
let methods: ReturnType<typeof useMethodSelection>;
const Probe: React.FC = () => {
  journey = useJourneyCtx();
  methods = useMethodSelection();
  return null;
};

/** Alice and Bob on one spot tie exactly under every score; Carol is far off. */
const TWINS = [
  { name: 'Alice', x: 0, y: 0 },
  { name: 'Bob', x: 0, y: 0 },
  { name: 'Carol', x: 0.9, y: 0.9 },
];
const picked = drawName(['Alice', 'Bob']);
const sentence = `Alice and Bob tied; ${picked} was drawn by lot.`;

function mount(candidates = DEFAULT_CONFIG.candidates) {
  localStorage.clear();
  useElectionStore.setState({
    config: { ...DEFAULT_CONFIG, candidates },
    playground: { ...DEFAULT_PLAYGROUND },
    scenarioMeta: null,
  });
  render(
    <MemoryRouter>
      <PlaygroundProvider>
        <WinnerStrip />
        <BilanMoment />
        <Probe />
      </PlaygroundProvider>
    </MemoryRouter>
  );
  act(() => {
    journey.setLeaderRule('score');
    // Three score rules on the twins' side, so the verdict has draws to group.
    methods.setEnabledRules(new Set(['plurality', 'approval', 'score', 'cumulative']));
  });
}

afterEach(() => vi.useRealTimers());

describe('the tie message', () => {
  it('is in the winner strip, spoken once settled, and in the Bilan verdict', () => {
    vi.useFakeTimers();
    mount(TWINS);
    const strip = screen.getByTestId('winner-strip');
    // The map's rule's draw, not repeated for the other methods it also decided.
    expect(within(strip).getByTestId('lot-draw').textContent).toBe(sentence);
    expect(within(strip).getByTestId('winner-strip-current')).toHaveTextContent(picked);
    expect(within(strip).queryByTestId('winner-why')).not.toBeInTheDocument();
    expect(screen.getByTestId('winner-announce')).not.toHaveTextContent('drawn by lot');
    act(() => vi.advanceTimersByTime(1000));
    // After a full stop: the screen reader must not run the two sentences together.
    expect(screen.getByTestId('winner-announce')).toHaveTextContent(`wins. ${sentence}`);
    // In the verdict: with the methods it decided, under the card that elects the drawn name.
    const verdict = screen.getAllByTestId('lot-draw').filter((p) => !strip.contains(p));
    expect(verdict.length).toBeGreaterThan(0);
    for (const p of verdict) expect(p).toHaveTextContent(sentence);
    const told = verdict.map((p) => p.textContent);
    // The card's first method says it in its own explanation, the others under it.
    expect(told).toContain(sentence);
    expect(told).toContain(`${sentence} (Score, Cumulative voting)`);
  });

  it('leaves with the method when the strategic count still trails it', () => {
    vi.useFakeTimers();
    mount(TWINS);
    act(() => useElectionStore.getState().setPlayground({ behavior: 'strategic' }));
    act(() => vi.advanceTimersByTime(250));
    const strip = screen.getByTestId('winner-strip');
    // The other methods' winners are sincere counts: their draw is told beside the map's
    // strategic one, even when the sentence is the same.
    expect(
      within(strip)
        .getAllByTestId('lot-draw')
        .map((p) => p.textContent)
    ).toEqual([sentence, `${sentence} (Approval, Cumulative voting)`]);
    act(() => journey.setLeaderRule('random_ballot'));
    // The map's method has no winner: what is left names the method it belongs to.
    expect(within(strip).queryByText(sentence)).not.toBeInTheDocument();
  });

  it('is in the strip for another method’s winner, naming the method', () => {
    mount(TWINS);
    // The map's rule draws nothing here; Approval, Score and Cumulative voting do.
    act(() => journey.setLeaderRule('plurality'));
    const strip = screen.getByTestId('winner-strip');
    const told = within(strip)
      .getAllByTestId('lot-draw')
      .map((p) => p.textContent);
    expect(told).toEqual([`${sentence} (Approval, Score, Cumulative voting)`]);
  });

  // The strip stands above the map: a line that came and went with each frame of a drag
  // would move the map under the pointer.
  it('adds no line to the strip until the count holds still', () => {
    vi.useFakeTimers();
    mount();
    const move = (candidates: typeof TWINS) =>
      act(() =>
        useElectionStore.setState({ config: { ...DEFAULT_CONFIG, candidates: [...candidates] } })
      );
    const strip = () => screen.getByTestId('winner-strip');
    // The map's rule's winner drawn: that sentence stands where the reason did, at once.
    move(TWINS);
    expect(within(strip()).getByTestId('lot-draw').textContent).toBe(sentence);
    // Another method's draw is one line more: it waits.
    act(() => journey.setLeaderRule('plurality'));
    move(TWINS);
    expect(within(strip()).queryByTestId('lot-draw')).not.toBeInTheDocument();
    act(() => vi.advanceTimersByTime(300));
    expect(within(strip()).getByTestId('lot-draw')).toHaveTextContent(sentence);
  });

  it('reads in French, the names joined with “et”', () => {
    expect(
      i18n.t('playground:lot.winner', { lng: 'fr', names: ['Alice', 'Bob'], winner: 'Alice' })
    ).toBe('Alice et Bob à égalité ; le tirage au sort désigne Alice.');
  });

  it('is absent when every winner is clear', () => {
    mount();
    expect(screen.getByTestId('winner-strip')).toBeInTheDocument();
    expect(screen.queryByTestId('lot-draw')).not.toBeInTheDocument();
  });

  it('is in the replay at the beat that shows it, and nowhere else', () => {
    const ranks = [
      [0, 1],
      [1, 0],
    ];
    const trace = buildTraceFromBallots(TWINS.slice(0, 2), ranks, ranks, 'plurality');
    const stage = (frame: number) => (
      <ReplayStage trace={trace} frame={frame} candidates={TWINS.slice(0, 2)} />
    );
    const { rerender } = render(stage(0));
    expect(screen.queryByTestId('lot-draw')).not.toBeInTheDocument();
    rerender(stage(trace.frames.length - 1));
    // The count's own verdict would claim a lead nobody has: the draw stands alone.
    expect(screen.getByTestId('replay-caption')).not.toHaveTextContent('most votes');
    expect(screen.getByTestId('lot-draw')).toHaveTextContent(
      `Alice and Bob tied; ${TWINS[trace.winner].name} was drawn by lot.`
    );
  });
});
