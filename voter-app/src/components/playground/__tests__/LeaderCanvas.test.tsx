import React from 'react';
import { act, cleanup, render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';

import LeaderCanvas from '../LeaderCanvas';
import * as playgroundVoting from '../../../lib/playgroundVoting';
import { sampleVoters, type NamedPt } from '../../../lib/playgroundVoting';

const CANDS: NamedPt[] = [
  { name: 'A', x: -0.5, y: 0 },
  { name: 'B', x: 0.5, y: 0 },
  { name: 'C', x: 0.0, y: 0.4 },
];

function setup(overrides: Partial<React.ComponentProps<typeof LeaderCanvas>> = {}) {
  const onRuleChange = vi.fn();
  const onMoveCandidate = vi.fn();
  render(
    <LeaderCanvas
      candidates={CANDS}
      voters={sampleVoters(120, 42, 'random')}
      rule="plurality"
      dims={2}
      onRuleChange={onRuleChange}
      onMoveCandidate={onMoveCandidate}
      {...overrides}
    />
  );
  return { onRuleChange, onMoveCandidate };
}

describe('LeaderCanvas', () => {
  it('describes the map in words for a screen reader (W3.6)', () => {
    setup();
    const summary = screen.getByTestId('leader-map-summary');
    expect(screen.getByTestId('leader-map')).toHaveAttribute('aria-describedby', summary.id);
    expect(summary).toHaveTextContent('120 voters.');
    expect(summary).toHaveTextContent(/A at \(-0\.5, 0\.0\): first choice of \d+%\./);
    const winner = screen.getByTestId('field-winner').querySelector('strong')?.textContent;
    expect(summary).toHaveTextContent(`Plurality (1 round), ${winner} wins.`);
  });

  it('the description follows a moved candidate once it holds still', () => {
    vi.useFakeTimers();
    try {
      const props = {
        voters: sampleVoters(120, 42, 'random'),
        rule: 'plurality' as const,
        dims: 2 as const,
        onRuleChange: vi.fn(),
        onMoveCandidate: vi.fn(),
      };
      const { rerender } = render(<LeaderCanvas candidates={CANDS} {...props} />);
      const moved = CANDS.map((c) => (c.name === 'A' ? { ...c, x: 0.2 } : c));
      rerender(<LeaderCanvas candidates={moved} {...props} />);
      const summary = screen.getByTestId('leader-map-summary');
      expect(summary).toHaveTextContent('A at (-0.5, 0.0)');
      act(() => vi.advanceTimersByTime(300));
      expect(summary).toHaveTextContent('A at (0.2, 0.0)');
    } finally {
      vi.useRealTimers();
    }
  });

  it('renders the plane, candidates, and the field winner', () => {
    setup();
    expect(screen.getByTestId('leader-canvas')).toBeInTheDocument();
    expect(screen.getByTestId('candidate-0')).toBeInTheDocument();
    expect(screen.getByTestId('candidate-2')).toBeInTheDocument();
    expect(screen.getByTestId('median-marker')).toBeInTheDocument();
    expect(screen.getByTestId('field-winner')).toHaveTextContent('Winner');
  });

  it('computes the win/entry-region overlay (debounced) with one cell per grid square', async () => {
    setup();
    await waitFor(() => {
      const region = screen.getByTestId('winregion');
      expect(region.querySelectorAll('rect').length).toBe(16 * 16);
    });
  });

  it('changing the rule selector calls back', () => {
    const { onRuleChange } = setup();
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'irv' } });
    expect(onRuleChange).toHaveBeenCalledWith('irv');
  });

  it('offers the new methods in the rule selector', () => {
    setup();
    const select = screen.getByTestId('rule-select') as HTMLSelectElement;
    const values = Array.from(select.options).map((o) => o.value);
    expect(values).toContain('ranked_pairs');
    expect(values).toContain('random_ballot');
  });

  it('defaults to the winner lens: win-region shown, probability overlay absent', () => {
    setup();
    expect(screen.getByTestId('lens-switch')).toBeInTheDocument();
    expect(screen.getByTestId('lens-winner')).toHaveAttribute('aria-checked', 'true');
    expect(screen.queryByTestId('problens')).not.toBeInTheDocument();
    expect(screen.queryByTestId('lottery-bars')).not.toBeInTheDocument();
  });

  it('clicking a lens button calls back', () => {
    const onLensChange = vi.fn();
    setup({ onLensChange });
    fireEvent.click(screen.getByTestId('lens-probability'));
    expect(onLensChange).toHaveBeenCalledWith('probability');
  });

  it('probability lens renders the lottery heatmap + bars and hides the win-region', async () => {
    setup({ lens: 'probability' });
    expect(screen.getByTestId('lens-probability')).toHaveAttribute('aria-checked', 'true');
    expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
    expect(screen.getByTestId('lottery-bars')).toBeInTheDocument();
    await waitFor(() => {
      const lens = screen.getByTestId('problens');
      expect(lens.querySelectorAll('rect').length).toBe(16 * 16);
    });
  });

  it('manipulation lens tints voters and shows the G-S boundary summary', async () => {
    setup({ lens: 'manipulation' });
    expect(screen.getByTestId('lens-manipulation')).toHaveAttribute('aria-checked', 'true');
    expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('manip-voters')).toBeInTheDocument());
    const summary = screen.getByTestId('manip-summary');
    expect(summary).toBeInTheDocument();
    // The Gibbard-Satterthwaite contrast (random ballot at 0%) is stated inline.
    expect(summary).toHaveTextContent('0 %');
    expect(summary).toHaveTextContent(/Gibbard/);
  });

  it('criteria lens renders the matrix and rings the Condorcet winner on the map', async () => {
    // A centrist Condorcet winner exists with this layout.
    setup({
      lens: 'criteria',
      candidates: [
        { name: 'L', x: -0.8, y: 0 },
        { name: 'M', x: 0, y: 0 },
        { name: 'R', x: 0.8, y: 0 },
      ],
      voters: [
        ...Array.from({ length: 40 }, () => ({ x: -0.7, y: 0 })),
        ...Array.from({ length: 25 }, () => ({ x: 0, y: 0 })),
        ...Array.from({ length: 40 }, () => ({ x: 0.7, y: 0 })),
      ],
    });
    expect(screen.getByTestId('lens-criteria')).toHaveAttribute('aria-checked', 'true');
    expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('criteria-matrix')).toBeInTheDocument());
    // One row per rule (29 leader rules) and a Condorcet ring on the map.
    expect(screen.getByTestId('criteria-matrix').querySelectorAll('tbody tr').length).toBe(29);
    expect(screen.getByTestId('condorcet-marker')).toBeInTheDocument();
    // The constructed no-show paradox demo accompanies the criteria matrix.
    expect(screen.getByTestId('noshow-demo')).toBeInTheDocument();
  });

  it('grabbing a candidate then dragging moves it', () => {
    const { onMoveCandidate } = setup();
    // Grab candidate 0, then a window mousemove should report its new domain position.
    fireEvent.mouseDown(screen.getByTestId('candidate-0'));
    fireEvent.mouseMove(window, { clientX: 100, clientY: 100 });
    expect(onMoveCandidate).toHaveBeenCalled();
    expect(onMoveCandidate.mock.calls[0][0]).toBe(0);
  });

  it('a touch on a hit circle grabs its candidate, or the "you" marker (W3.6)', () => {
    const onMoveYou = vi.fn();
    const { onMoveCandidate } = setup({ youMarker: { x: 0, y: -0.5 }, onMoveYou });
    const map = screen.getByTestId('leader-map');
    fireEvent.touchStart(screen.getByTestId('candidate-1-hit'));
    fireEvent.touchMove(map, { touches: [{ clientX: 100, clientY: 100 }] });
    expect(onMoveCandidate.mock.calls[0][0]).toBe(1);
    fireEvent.touchEnd(map);
    fireEvent.touchStart(screen.getByTestId('you-marker-hit'));
    fireEvent.touchMove(map, { touches: [{ clientX: 100, clientY: 100 }] });
    expect(onMoveYou).toHaveBeenCalledTimes(1);
    expect(onMoveCandidate).toHaveBeenCalledTimes(1);
  });

  it('1-D collapses to a line: dragging forces y=0 and no z controls', () => {
    const { onMoveCandidate } = setup({ dims: 1, voters: sampleVoters(80, 1, 'random', 1) });
    expect(screen.getByTestId('leader-canvas')).toHaveAttribute('data-dims', '1');
    expect(screen.queryByTestId('z-controls')).not.toBeInTheDocument();
    fireEvent.mouseDown(screen.getByTestId('candidate-0'));
    fireEvent.mouseMove(window, { clientX: 200, clientY: 300 });
    // y is pinned to 0 regardless of the pointer's vertical position.
    expect(onMoveCandidate.mock.calls[0][1]).toBeTypeOf('number');
    expect(onMoveCandidate.mock.calls[0][2]).toBe(0);
  });

  it('3-D exposes per-candidate z sliders that report the new z', () => {
    const cands: NamedPt[] = CANDS.map((c) => ({ ...c, z: 0 }));
    const { onMoveCandidate } = setup({
      dims: 3,
      candidates: cands,
      voters: sampleVoters(80, 1, 'random', 3),
    });
    expect(screen.getByTestId('z-controls')).toBeInTheDocument();
    fireEvent.change(screen.getByTestId('z-slider-2'), { target: { value: '0.6' } });
    expect(onMoveCandidate).toHaveBeenCalledWith(2, cands[2].x, cands[2].y, 0.6);
  });

  describe('3-D scene', () => {
    const cands3: NamedPt[] = CANDS.map((c, i) => ({ ...c, z: i * 0.3 - 0.3 }));
    const props3 = {
      dims: 3 as const,
      candidates: cands3,
      voters: sampleVoters(80, 1, 'random', 3),
    };

    it('paints no hidden-map grid while the scene shows, and recomputes it on the plane', () => {
      vi.useFakeTimers();
      const spy = vi.spyOn(playgroundVoting, 'winRegionGrid');
      try {
        setup({ ...props3, lens: 'winner' });
        act(() => vi.advanceTimersByTime(500));
        expect(spy).not.toHaveBeenCalled();
        expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
        fireEvent.click(screen.getByTestId('view-plane'));
        act(() => vi.advanceTimersByTime(500));
        expect(spy).toHaveBeenCalled();
        expect(screen.getByTestId('winregion')).toBeInTheDocument();
      } finally {
        spy.mockRestore();
        vi.useRealTimers();
      }
    });

    it('still shows the plane-independent lens panels under the scene', async () => {
      setup({ ...props3, lens: 'criteria' });
      expect(screen.getByTestId('lens-switch')).toBeInTheDocument();
      expect(screen.getByTestId('scene-3d')).toBeInTheDocument();
      expect(await screen.findByTestId('criteria-matrix')).toBeInTheDocument();
    });

    it('rings the same winner as the readout, and none for a lottery rule', () => {
      setup({ ...props3, rule: 'plurality' });
      const name = screen.getByTestId('field-winner').querySelector('strong')!.textContent!;
      const ringed = screen.getByTestId('scene-winner').parentElement!;
      expect(ringed).toHaveTextContent(name);
      cleanup();
      setup({ ...props3, rule: 'random_ballot' });
      expect(screen.queryByTestId('scene-winner')).not.toBeInTheDocument();
    });

    it('rings the Condorcet winner under the criteria lens only', async () => {
      setup({ ...props3, lens: 'criteria' });
      expect(await screen.findByTestId('scene-condorcet')).toBeInTheDocument();
      cleanup();
      setup({ ...props3, lens: 'winner' });
      expect(screen.queryByTestId('scene-condorcet')).not.toBeInTheDocument();
    });

    it('puts the Condorcet ring on the candidate every voter prefers', async () => {
      // Every voter sits on C: C beats each rival head to head, whatever the rule says.
      const onC = Array.from({ length: 40 }, (_, k) => ({
        x: cands3[2].x + (k % 5) * 0.01,
        y: cands3[2].y,
        z: cands3[2].z,
      }));
      setup({ ...props3, voters: onC, lens: 'criteria' });
      const ring = await screen.findByTestId('scene-condorcet');
      expect(ring.parentElement).toBe(screen.getByTestId('scene-candidate-2'));
    });

    it('counts the Condorcet winner on every voter, not on the thinned grid sample', async () => {
      // 330 voters > the 160-voter cap, so the grid keeps every 3rd one. Those are all
      // on A, but two thirds of the electorate sit on B: B is the true Condorcet winner.
      const at = (c: NamedPt) => ({ x: c.x, y: c.y, z: c.z });
      const crowd = Array.from({ length: 330 }, (_, i) => at(cands3[i % 3 === 0 ? 0 : 1]));
      setup({ ...props3, voters: crowd, lens: 'criteria' });
      const ring = await screen.findByTestId('scene-condorcet');
      expect(ring.parentElement).toBe(screen.getByTestId('scene-candidate-1'));
    });

    it('rings the strategic winner, as the readout does, when voters are not sincere', () => {
      setup({
        ...props3,
        behavior: 'strategic',
        strategicOutcome: {
          sincereWinner: 0,
          strategicWinner: 2,
          draws: [],
          defectors: [],
          defectRate: 0,
          sampled: 0,
        },
      });
      expect(screen.getByTestId('scene-winner').parentElement).toBe(
        screen.getByTestId('scene-candidate-2')
      );
    });

    it('rings nobody when the rule elects no one or two candidates share the winner name', () => {
      setup({ ...props3, voters: [] });
      expect(screen.getByTestId('scene-3d')).toBeInTheDocument();
      expect(screen.queryByTestId('scene-winner')).not.toBeInTheDocument();
      cleanup();
      setup({ ...props3, candidates: cands3.map((c) => ({ ...c, name: 'A' })) });
      expect(screen.getByTestId('scene-3d')).toBeInTheDocument();
      expect(screen.queryByTestId('scene-winner')).not.toBeInTheDocument();
    });

    it('rings nobody before a method is chosen (showRuleUi off)', () => {
      setup({ ...props3, showRuleUi: false, lens: 'criteria' });
      expect(screen.getByTestId('scene-3d')).toBeInTheDocument();
      expect(screen.queryByTestId('scene-winner')).not.toBeInTheDocument();
      expect(screen.queryByTestId('scene-condorcet')).not.toBeInTheDocument();
    });

    it('describes the scene with the canvas summary, which names the winner', () => {
      setup(props3);
      const summary = screen.getByTestId('leader-map-summary');
      expect(screen.getByTestId('scene-3d')).toHaveAttribute('aria-describedby', summary.id);
    });

    it('keeps the orbit viewpoint across a trip to the x–y plane', () => {
      setup(props3);
      fireEvent.click(screen.getByTestId('scene-spin')); // pause auto-spin
      fireEvent.mouseDown(screen.getByTestId('scene-3d'), { clientX: 100, clientY: 100 });
      fireEvent.mouseMove(window, { clientX: 260, clientY: 160 });
      fireEvent.mouseUp(window);
      const cx = () =>
        screen.getByTestId('scene-candidate-1').querySelector('circle')!.getAttribute('cx');
      const orbited = cx();
      fireEvent.click(screen.getByTestId('view-plane'));
      expect(screen.queryByTestId('scene-3d')).not.toBeInTheDocument();
      fireEvent.click(screen.getByTestId('view-3d'));
      expect(cx()).toBe(orbited);
      // …and it stays paused: the user's pause is part of the viewpoint.
      expect(screen.getByTestId('scene-spin')).toHaveTextContent('▶');
    });
  });

  // ── React.memo isolation (perf/leader-canvas-drag-and-memo) ────────────────
  //
  // LeaderCanvas can render up to VOTER_CAP+num_voters SVG <circle>s; it sits
  // behind InstrumentPanel's deliberately broad usePlaygroundCtx(), so without
  // a memo boundary any unrelated context slice changing forces a full
  // re-render + reconcile of every node here. `fieldWinnerName` (imported from
  // lib/playgroundVoting) is called unconditionally at the top of LeaderCanvas's
  // render body, NOT behind any useMemo/useEffect -- so it fires exactly once
  // per actual invocation of the component function, making it a precise proxy
  // for "did React actually re-render this component" (as opposed to "did an
  // ancestor merely re-render", which a snapshot or DOM assertion can't tell
  // apart). Mirrors the render-count-via-spy methodology in
  // PlaygroundController.render.test.tsx.
  describe('React.memo', () => {
    it('does not re-render when the parent re-renders with referentially-identical props', () => {
      const spy = vi.spyOn(playgroundVoting, 'fieldWinnerName');
      const onRuleChange = vi.fn();
      const onMoveCandidate = vi.fn();
      // Computed ONCE and reused as the same array reference across every
      // Harness render below -- exactly like PlaygroundController's real
      // `voters`/`leaderCandidates` useMemo. Calling this inline inside
      // Harness would return a fresh array every render and defeat the memo
      // for the wrong reason (an unstable test prop, not a real bug).
      const voters = sampleVoters(60, 42, 'random');

      function Harness() {
        const [, bump] = React.useReducer((c: number) => c + 1, 0);
        return (
          <div>
            <button onClick={() => bump()}>bump</button>
            <LeaderCanvas
              candidates={CANDS}
              voters={voters}
              rule="plurality"
              dims={2}
              onRuleChange={onRuleChange}
              onMoveCandidate={onMoveCandidate}
            />
          </div>
        );
      }

      render(<Harness />);
      const rendersAfterMount = spy.mock.calls.length;
      expect(rendersAfterMount).toBeGreaterThan(0);

      // The parent re-renders (its own local state changed) but every single
      // LeaderCanvas prop is the exact same reference as before.
      fireEvent.click(screen.getByText('bump'));

      expect(spy.mock.calls).toHaveLength(rendersAfterMount);
    });

    it('still re-renders when a real prop changes (e.g. the rule)', () => {
      const spy = vi.spyOn(playgroundVoting, 'fieldWinnerName');
      const voters = sampleVoters(60, 42, 'random');
      const onRuleChange = vi.fn();
      const onMoveCandidate = vi.fn();

      function Harness({ rule }: { rule: 'plurality' | 'irv' }) {
        return (
          <LeaderCanvas
            candidates={CANDS}
            voters={voters}
            rule={rule}
            dims={2}
            onRuleChange={onRuleChange}
            onMoveCandidate={onMoveCandidate}
          />
        );
      }

      const { rerender } = render(<Harness rule="plurality" />);
      const rendersAfterMount = spy.mock.calls.length;

      rerender(<Harness rule="irv" />);

      expect(spy.mock.calls.length).toBeGreaterThan(rendersAfterMount);
    });
  });
});

describe('LeaderCanvas — double-click to add an entrant', () => {
  const rectOf = (svg: Element) =>
    vi.spyOn(svg, 'getBoundingClientRect').mockReturnValue({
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

  it('reports the domain point under an empty spot', () => {
    const onAddCandidate = vi.fn();
    setup({ onAddCandidate });
    const map = screen.getByTestId('leader-map');
    rectOf(map);
    // The centre of the square is the origin; a quarter in from the top-left is (-0.5, 0.5)-ish.
    fireEvent.doubleClick(map, { clientX: 230, clientY: 230 });
    expect(onAddCandidate).toHaveBeenCalledTimes(1);
    expect(onAddCandidate.mock.calls[0][0]).toBeCloseTo(0, 5);
    expect(onAddCandidate.mock.calls[0][1]).toBeCloseTo(0, 5);
    fireEvent.doubleClick(map, { clientX: 0, clientY: 460 });
    expect(onAddCandidate).toHaveBeenLastCalledWith(-1, -1); // clamped to the plane's corner
  });

  it('puts the entrant on the line in 1-D', () => {
    const onAddCandidate = vi.fn();
    setup({ onAddCandidate, dims: 1 });
    const map = screen.getByTestId('leader-map');
    rectOf(map);
    fireEvent.doubleClick(map, { clientX: 345, clientY: 100 });
    expect(onAddCandidate).toHaveBeenCalledTimes(1);
    expect(onAddCandidate.mock.calls[0][0]).toBeGreaterThan(0);
    expect(onAddCandidate.mock.calls[0][1]).toBe(0);
  });

  it('does nothing on a candidate, its hit area, or the "you" or median marker', () => {
    const onAddCandidate = vi.fn();
    setup({ onAddCandidate, youMarker: { x: 0, y: -0.5 } });
    rectOf(screen.getByTestId('leader-map'));
    for (const id of [
      'candidate-0',
      'candidate-1-hit',
      'you-marker',
      'you-marker-hit',
      'median-marker',
    ])
      fireEvent.doubleClick(screen.getByTestId(id));
    // Nor on something drawn inside one of them.
    fireEvent.doubleClick(screen.getByTestId('candidate-2').querySelector('circle')!);
    expect(onAddCandidate).not.toHaveBeenCalled();
  });

  it("looks only inside the map: an ancestor that shares a marker's testid changes nothing", () => {
    const onAddCandidate = vi.fn();
    render(
      <div data-testid="median-marker">
        <LeaderCanvas
          candidates={CANDS}
          voters={sampleVoters(60, 42, 'random')}
          rule="plurality"
          dims={2}
          onRuleChange={vi.fn()}
          onMoveCandidate={vi.fn()}
          onAddCandidate={onAddCandidate}
        />
      </div>
    );
    const map = screen.getByTestId('leader-map');
    rectOf(map);
    fireEvent.doubleClick(map, { clientX: 230, clientY: 230 });
    expect(onAddCandidate).toHaveBeenCalledTimes(1);
  });

  it('adds on the win-region overlay, which covers the plot: that is still empty ground', async () => {
    const onAddCandidate = vi.fn();
    setup({ onAddCandidate });
    rectOf(screen.getByTestId('leader-map'));
    await waitFor(() => expect(screen.getByTestId('winregion').querySelector('rect')).toBeTruthy());
    fireEvent.doubleClick(screen.getByTestId('winregion').querySelector('rect')!, {
      clientX: 230,
      clientY: 230,
    });
    expect(onAddCandidate).toHaveBeenCalledTimes(1);
  });

  it('does not add when the page gives it no way to', () => {
    setup();
    const map = screen.getByTestId('leader-map');
    rectOf(map);
    expect(() => fireEvent.doubleClick(map, { clientX: 230, clientY: 230 })).not.toThrow();
  });
});
