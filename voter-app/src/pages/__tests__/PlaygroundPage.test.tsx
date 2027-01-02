import React from 'react';
import { render, screen, fireEvent, waitFor, act, within } from '@testing-library/react';
import '@testing-library/jest-dom';

vi.mock('../../hooks/useMetaTags', () => ({ useMetaTags: () => {} }));
vi.mock('../../services/assemblyApi', () => {
  // NB: declared inside the factory — vi.mock is hoisted above file-level consts.
  const sc = (p: number, pl: number, ev: number, mr: number, g: number, gr: number) => ({
    proportionality: { mean: p, lo: p - 0.05, hi: p + 0.05 },
    pluralism: { mean: pl, lo: pl - 0.05, hi: pl + 0.05 },
    effective_votes: { mean: ev, lo: ev - 0.05, hi: ev + 0.05 },
    minority_representation: { mean: mr, lo: mr - 0.05, hi: mr + 0.05 },
    governability: { mean: g, lo: g - 0.05, hi: g + 0.05 },
    gerrymander_resistance: { mean: gr, lo: gr - 0.05, hi: gr + 0.05 },
  });
  return {
    runAssemblyScorecard: vi.fn().mockResolvedValue({
      replications: 24,
      structures: {
        // PR and FPTP trade off (proportionality vs governability); MMP is
        // strictly below PR on every axis → dominated.
        pr: sc(0.9, 0.9, 0.9, 0.9, 0.4, 0.9),
        fptp: sc(0.5, 0.5, 0.5, 0.5, 0.9, 0.6),
        mmp: sc(0.6, 0.6, 0.6, 0.6, 0.3, 0.6),
      },
    }),
    runAssembly: vi.fn().mockResolvedValue({
      structure: 'pr',
      assembly_size: 100,
      majority: 51,
      threshold_waived: false,
      parties: [],
      gallagher_index: 1.0,
      effective_parties_votes: 3.0,
      effective_parties_seats: 2.9,
      wasted_vote_share: 0.02,
      coalitions: [],
      congruence: {
        electorate_median: [0, 0],
        assembly_position: [0.05, 0],
        governing_position: null,
        assembly_gap: 0.05,
        governing_gap: null,
      },
      mirror: [
        { region: 'left_lib', electorate_share: 0.25, assembly_share: 0.25 },
        { region: 'left_cons', electorate_share: 0.25, assembly_share: 0.25 },
        { region: 'right_lib', electorate_share: 0.25, assembly_share: 0.25 },
        { region: 'right_cons', electorate_share: 0.25, assembly_share: 0.25 },
      ],
    }),
  };
});
vi.mock('../../services/profileApi', () => ({
  runProfileSimulate: vi.fn().mockResolvedValue({
    methods: { plurality: { winner: 'A' } },
    condorcet_winner: 'A',
    inter_method_agreement: 1,
    cycle_rate: 0.12,
    candidate_names: ['A', 'B'],
    display_points: [],
    candidate_points: null,
    num_voters: 300,
    ballot_type: 'rank_truncated',
    ballot_expressiveness: 0.4,
    ballot_cognitive_load: 0.3,
    sample_ballot: { A: 1, B: 0.5, C: 0 },
    winner_flips: ['irv', 'borda'],
    incompatible_methods: ['star_voting'],
  }),
}));

import { MemoryRouter, Routes, Route } from 'react-router';
import PlaygroundPage from '../PlaygroundPage';
import { useUIStore } from '../../stores/useUIStore';
import { STORIES } from '../../lib/stories';
import { questionAt } from '../../lib/storyGuess';
import { fakeMedia } from '../../test/frames';
import {
  useElectionStore,
  DEFAULT_PLAYGROUND,
  DEFAULT_CONFIG,
  __flushPersistedStoreForTests,
} from '../../stores/useElectionStore';
import { scenarioHash } from '../../lib/scenarioLink';
import { useChallenges } from '../../components/playground/Challenges';
import { isByHand } from '../../lib/challenges';

const LS_PG = 'votelab_playground';

// Rendered under a router (the page uses router context).
function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/playground']}>
      <Routes>
        <Route path="/playground" element={<PlaygroundPage />} />
      </Routes>
    </MemoryRouter>
  );
}

beforeEach(() => {
  localStorage.clear();
  // Reset the module-singleton store to a known baseline between tests.
  useElectionStore.setState({
    playground: { ...DEFAULT_PLAYGROUND },
    config: { ...DEFAULT_CONFIG },
  });
});

describe('PlaygroundPage (P0 shell)', () => {
  it('renders and shows the leader canvas by default', () => {
    renderPage();
    expect(screen.getByTestId('playground-page')).toBeInTheDocument();
    expect(screen.getByTestId('leader-canvas')).toBeInTheDocument();
    expect(screen.queryByTestId('canvas-parliament')).not.toBeInTheDocument();
  });

  it('the lens switch is present once a moment past Électorat is active, with no heavy overlay mounted', () => {
    renderPage();
    // Électorat hides the rule UI — no method has been chosen yet.
    expect(screen.queryByTestId('lens-switch')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('moment-bilan'));
    // The cheap lens control is there from here on; the default 'winner' lens means
    // the probability overlay (and its compute) stays unmounted until selected.
    expect(screen.getByTestId('lens-switch')).toBeInTheDocument();
    expect(screen.getByTestId('lens-winner')).toHaveAttribute('aria-checked', 'true');
    expect(screen.queryByTestId('problens')).not.toBeInTheDocument();
    expect(screen.queryByTestId('lottery-bars')).not.toBeInTheDocument();
  });

  it('switching to the probability lens renders the lottery on the central map', async () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.click(screen.getByTestId('lens-probability'));
    expect(screen.getByTestId('lottery-bars')).toBeInTheDocument();
    expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('problens')).toBeInTheDocument(), {
      timeout: 5000,
    });
  });

  it('switching to the manipulation lens tints voters and states the G-S boundary', async () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.click(screen.getByTestId('lens-manipulation'));
    expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('manip-voters')).toBeInTheDocument(), {
      timeout: 5000,
    });
    expect(screen.getByTestId('manip-summary')).toHaveTextContent(/Gibbard/);
  });

  it('switching to the criteria lens renders the empirical methods × criteria matrix', async () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.click(screen.getByTestId('lens-criteria'));
    expect(screen.queryByTestId('winregion')).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('criteria-matrix')).toBeInTheDocument(), {
      timeout: 5000,
    });
  });

  it('mode toggle swaps the canvas, reveals assembly knobs, and persists', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));

    expect(screen.getByTestId('canvas-parliament')).toBeInTheDocument();
    expect(screen.queryByTestId('leader-canvas')).not.toBeInTheDocument();
    // Assembly-only knob lives in the Méthode moment.
    fireEvent.click(screen.getByTestId('moment-method'));
    expect(screen.getByLabelText('Structure')).toBeInTheDocument();

    expect(useElectionStore.getState().playground.mode).toBe('parliament');
    // The localStorage write is now debounced (coalesces a drag/slider gesture
    // into one write — see useElectionStore.tsx) — flush it synchronously so
    // this assertion doesn't have to wait out the real debounce window.
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).mode).toBe('parliament');
  });

  it('a preset mutates shared electorate + playground state and persists', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('preset-fragmented'));

    const { playground, config } = useElectionStore.getState();
    expect(playground.mode).toBe('parliament');
    expect(config.candidates).toHaveLength(6);
    expect(config.num_voters).toBe(600);
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).mode).toBe('parliament');
    // The canvas reflects the preset's mode.
    expect(screen.getByTestId('canvas-parliament')).toBeInTheDocument();
  });

  it('a knob change (dimensions) persists to the store', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('electorate-advanced-toggle'));
    fireEvent.change(screen.getByLabelText('Dimensions of the space'), { target: { value: '3' } });

    expect(useElectionStore.getState().playground.space.dims).toBe(3);
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).space.dims).toBe(3);
  });

  it('the dimension knob reshapes the leader canvas (1-D line, 3-D z controls)', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('electorate-advanced-toggle'));
    const dimsSelect = screen.getByLabelText('Dimensions of the space');
    // 2-D by default: no z controls, canvas tagged dims=2.
    expect(screen.getByTestId('leader-canvas')).toHaveAttribute('data-dims', '2');
    expect(screen.queryByTestId('z-controls')).not.toBeInTheDocument();
    // 1-D → the canvas collapses to a line.
    fireEvent.change(dimsSelect, { target: { value: '1' } });
    expect(screen.getByTestId('leader-canvas')).toHaveAttribute('data-dims', '1');
    // 3-D → per-candidate z sliders appear.
    fireEvent.change(dimsSelect, { target: { value: '3' } });
    expect(screen.getByTestId('leader-canvas')).toHaveAttribute('data-dims', '3');
    expect(screen.getByTestId('z-controls')).toBeInTheDocument();
  });

  it('surfaces the cycle-rate read-out from the profile engine', async () => {
    renderPage();
    await waitFor(() => expect(screen.getByTestId('cycle-rate')).toHaveTextContent('12 %'));
  });

  // ── P4: the dynamic layer ────────────────────────────────────────────────

  it('the persistent mode toggle flips leader↔parliament and shows the flip caption', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));
    expect(useElectionStore.getState().playground.mode).toBe('parliament');
    expect(screen.getByTestId('flip-caption')).toHaveTextContent('Same voters');
    // Replayable in the other direction.
    fireEvent.click(screen.getByTestId('mode-toggle-leader'));
    expect(useElectionStore.getState().playground.mode).toBe('leader');
    expect(screen.getByTestId('flip-caption')).toBeInTheDocument();
  });

  it('shake-the-assumptions renders win-rate bands that sum to ~100%', async () => {
    renderPage();
    fireEvent.click(screen.getByTestId('shake-toggle'));
    await waitFor(() => expect(screen.getByTestId('shake-bands')).toHaveTextContent('resamples'), {
      timeout: 5000,
    });
    const text = screen.getByTestId('shake-bands').textContent ?? '';
    // Each candidate row renders its win rate with a Wilson margin as "rate±half%".
    const perCandidate = [...text.matchAll(/(\d+)±\d+%/g)].map((m) => Number(m[1]));
    expect(perCandidate.length).toBeGreaterThanOrEqual(2);
    const sum = perCandidate.reduce((s, p) => s + p, 0);
    expect(sum).toBeGreaterThanOrEqual(97);
    expect(sum).toBeLessThanOrEqual(103);
  });

  it('the Duverger toggle persists strategic desertion in the store', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));
    fireEvent.click(screen.getByTestId('moment-strategy'));
    fireEvent.click(screen.getByTestId('duverger-toggle'));
    expect(useElectionStore.getState().playground.assembly.strategic_desertion).toBe(true);
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).assembly.strategic_desertion).toBe(
      true
    );
  });

  // ── P5: scorecard + values lens ──────────────────────────────────────────

  it('leader mode summarises winners and opens the per-method robustness table', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-bilan'));
    // The verdict synthesis is always visible…
    expect(screen.getByTestId('bilan-verdict')).toBeInTheDocument();
    // …the detailed per-method table lives behind the robustness disclosure.
    expect(screen.queryByTestId('bilan-method-table')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('module-robustness-toggle'));
    expect(screen.getByTestId('bilan-method-table')).toBeInTheDocument();
  });

  it('parliament mode shows the structure scorecard from the backend with bands', async () => {
    renderPage();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));
    fireEvent.click(screen.getByTestId('moment-bilan'));
    await waitFor(
      () => expect(screen.getByTestId('axis-proportionality')).toHaveTextContent('90 %'),
      { timeout: 5000 }
    );
  });

  // ── Method moment: multi-select rule checkboxes ──────────────────────────

  it('the method moment shows rule checkboxes and toggling updates the set', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    const pluralityCheck = screen.getByTestId('rule-check-plurality').querySelector('input')!;
    expect(pluralityCheck.checked).toBe(true);
    fireEvent.click(pluralityCheck);
    expect(pluralityCheck.checked).toBe(false);
    // Select-all restores it
    fireEvent.click(screen.getByTestId('rules-select-all'));
    expect(pluralityCheck.checked).toBe(true);
  });

  // ── FC-1 : manipulation, principe vs pratique ────────────────────────────

  it('the hardness readout shows the complexity flag for the selected rule', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-strategy'));
    expect(screen.getByTestId('manip-hardness')).toHaveTextContent('Gibbard–Satterthwaite');
    expect(screen.getByTestId('manip-hardness')).toHaveTextContent('P (trivial)');
    // Switch to IRV → the NP-hardness flag and its citation appear.
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'irv' } });
    expect(screen.getByTestId('manip-hardness')).toHaveTextContent('NP-hard');
    expect(screen.getByTestId('manip-hardness')).toHaveTextContent('Bartholdi–Orlin');
    // The worked example compares plurality vs IRV on this electorate.
    expect(screen.getByTestId('manip-hardness')).toHaveTextContent('Example');
  });

  // ── FA-2 : la lentille Lijphart ───────────────────────────────────────────

  it('parliament mode renders the democracy map with the three live structures', async () => {
    renderPage();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));
    // Advanced modules ship collapsed (progressive disclosure) — open it first.
    await waitFor(() => expect(screen.getByTestId('module-democracy-toggle')).toBeInTheDocument());
    fireEvent.click(screen.getByTestId('module-democracy-toggle'));
    await waitFor(() => expect(screen.getByTestId('democracy-map')).toBeInTheDocument(), {
      timeout: 5000,
    });
    expect(screen.getByTestId('dm-pr')).toBeInTheDocument();
    expect(screen.getByTestId('dm-fptp')).toBeInTheDocument();
  });

  // ── Réalisme électoral : participation / abstention ──────────────────────

  it('the turnout control persists and the live rate drops under abstention', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-strategy'));
    fireEvent.change(screen.getByTestId('turnout-select'), { target: { value: 'alienation' } });
    expect(useElectionStore.getState().playground.turnout.model).toBe('alienation');
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).turnout.model).toBe('alienation');
    fireEvent.change(screen.getByTestId('turnout-intensity'), { target: { value: '0.9' } });
    const rate = screen.getByTestId('turnout-rate').textContent ?? '';
    const pct = Number((rate.match(/(\d+)\s?%/) ?? [])[1]);
    expect(pct).toBeLessThan(100);
  });

  // ── Vote blanc en direct : un levier vivant, pas seulement la fiche du Lab ──

  it('the blank-vote control persists, reports a live rate, and states a constitutional verdict', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-strategy'));
    fireEvent.click(screen.getByTestId('blank-toggle'));
    expect(useElectionStore.getState().playground.blank.enabled).toBe(true);
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).blank.enabled).toBe(true);

    fireEvent.change(screen.getByTestId('blank-intensity'), { target: { value: '0.9' } });
    const rate = screen.getByTestId('blank-rate').textContent ?? '';
    const pct = Number((rate.match(/(\d+)\s?%/) ?? [])[1]);
    expect(pct).toBeGreaterThan(0);

    // france_today (the default lens) always elects someone — a verdict renders.
    expect(screen.getByTestId('blank-verdict')).toBeInTheDocument();

    // Switching regime is a real state change, not decorative.
    fireEvent.change(screen.getByTestId('blank-lens-select'), { target: { value: 'competitive' } });
    expect(useElectionStore.getState().playground.blank.lens).toBe('competitive');
  });

  it('the advanced modules are collapsed by default and open on demand', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));
    expect(screen.getByTestId('module-structural')).toBeInTheDocument();
    expect(screen.queryByTestId('structural-panel')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('module-structural-toggle'));
    expect(screen.getByTestId('structural-panel')).toBeInTheDocument();
  });

  // The Lijphart dial + values/Pareto lens moved to /laboratoire (see
  // LaboratoirePage.test.tsx) — same PlaygroundController state, different surface.

  // ── Composer l'électorat : moteur d'électorat ─────────────────────────────

  it('the electorate composer ships collapsed and opens on demand', () => {
    renderPage();
    expect(screen.getByTestId('module-electorate')).toBeInTheDocument();
    expect(screen.queryByTestId('electorate-composer')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    expect(screen.getByTestId('electorate-composer')).toBeInTheDocument();
    // Defaults to the simple gaussian; community editing is hidden until composed.
    expect(screen.queryByTestId('community-list')).not.toBeInTheDocument();
  });

  it('switching to a composed electorate persists, reveals blocs and a colour legend', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));

    expect(useElectionStore.getState().playground.electorate.mode).toBe('composed');
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).electorate.mode).toBe('composed');
    expect(screen.getByTestId('community-list')).toBeInTheDocument();
    // The leader cloud is now coloured by community → a legend appears.
    expect(screen.getByTestId('electorate-legend')).toBeInTheDocument();
  });

  it('a composed preset and add/remove community mutate the store', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));
    fireEvent.change(screen.getByTestId('electorate-preset-select'), {
      target: { value: 'fragmented' },
    });

    const e1 = useElectionStore.getState().playground.electorate;
    expect(e1.mode).toBe('composed');
    const n = e1.communities.length;
    fireEvent.click(screen.getByTestId('community-add'));
    expect(useElectionStore.getState().playground.electorate.communities).toHaveLength(n + 1);
  });

  it('the sample controls (voter count, seed, ideology) update the shared config', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    // Voter count + seed apply in both modes (simple by default).
    fireEvent.change(screen.getByTestId('electorate-num-voters'), { target: { value: '750' } });
    expect(useElectionStore.getState().config.num_voters).toBe(750);
    fireEvent.change(screen.getByTestId('electorate-seed'), { target: { value: '1234' } });
    expect(useElectionStore.getState().config.seed).toBe(1234);
    // Re-roll changes the seed to something else (new electorate draw).
    fireEvent.click(screen.getByTestId('electorate-seed-reroll'));
    expect(useElectionStore.getState().config.seed).not.toBe(1234);
    // Ideology is a simple-mode-only knob (composed overrides it).
    fireEvent.change(screen.getByTestId('electorate-ideology'), { target: { value: 'polarized' } });
    expect(useElectionStore.getState().config.ideology).toBe('polarized');
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));
    expect(screen.queryByTestId('electorate-ideology')).not.toBeInTheDocument();
  });

  it('the measurement-noise slider persists to the electorate', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));
    fireEvent.change(screen.getByTestId('electorate-noise'), { target: { value: '0.5' } });
    expect(useElectionStore.getState().playground.electorate.noise).toBe(0.5);
    __flushPersistedStoreForTests();
    expect(JSON.parse(localStorage.getItem(LS_PG) as string).electorate.noise).toBe(0.5);
  });

  it('per-community z sliders appear only when the map is in 3-D', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));
    // 2-D by default: no z sliders.
    expect(screen.queryByTestId('community-z-g')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('electorate-advanced-toggle'));
    fireEvent.change(screen.getByLabelText('Dimensions of the space'), { target: { value: '3' } });
    expect(screen.getByTestId('community-z-g')).toBeInTheDocument();
  });

  it('importing a JSON composition replaces the electorate (données d’entrée)', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));
    const payload = JSON.stringify({
      correlation: 0.5,
      noise: 0.2,
      communities: [
        { id: 'x', label: 'Importé', x: -0.4, y: 0.1, spread: 0.2, weight: 2, turnout: 0.7 },
      ],
    });
    fireEvent.change(screen.getByTestId('electorate-json'), { target: { value: payload } });
    fireEvent.click(screen.getByTestId('electorate-import'));

    const e = useElectionStore.getState().playground.electorate;
    expect(e.mode).toBe('composed');
    expect(e.correlation).toBe(0.5);
    // Number(o.noise) || 0 (see ElectorateComposer.tsx's import handler) is a
    // no-op on an already-numeric JSON value -- no rounding/arithmetic
    // between the literal above and this read-back.
    // eslint-disable-next-line sonarjs/no-floating-point-equality -- see above
    expect(e.noise).toBe(0.2);
    expect(e.communities).toHaveLength(1);
    expect(e.communities[0].label).toBe('Importé');
  });

  it('a malformed import surfaces an error and leaves the electorate intact', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('module-electorate-toggle'));
    fireEvent.click(screen.getByTestId('electorate-mode-composed'));
    const before = useElectionStore.getState().playground.electorate.communities.length;
    fireEvent.change(screen.getByTestId('electorate-json'), { target: { value: '{ not json' } });
    fireEvent.click(screen.getByTestId('electorate-import'));
    expect(screen.getByTestId('electorate-json-error')).toBeInTheDocument();
    expect(useElectionStore.getState().playground.electorate.communities).toHaveLength(before);
  });

  // ── FORM-LOCK: the absorbed Lab phenomena must never deteriorate the core ──
  // The deep Lab families (mechanisms, systems, results, analysis, theory) now
  // live entirely on /laboratoire (see LaboratoirePage.test.tsx) — the playground
  // mounts none of them, at any moment.

  it('form-lock: no Lab module is mounted on first paint', () => {
    renderPage();
    // The two-mode core is intact and visible.
    expect(screen.getByTestId('leader-canvas')).toBeInTheDocument();
    expect(screen.getByTestId('cycle-rate')).toBeInTheDocument();
    // The old terminal catch-all is gone.
    expect(screen.queryByTestId('module-advanced')).not.toBeInTheDocument();
    for (const panel of ['mech-jury', 'ana-montecarlo', 'res-table', 'sys-coalition', 'thy-sen']) {
      expect(screen.queryByTestId(panel)).not.toBeInTheDocument();
    }
  });

  it('campaign is folded in as moment ④, with no loose mechanics on the static moments', () => {
    renderPage();
    // No legacy campaign mechanics leak onto the snapshot moments.
    for (const id of [
      'campaign-scrubber',
      'campaign-slider',
      'launch-campaign',
      'behavior-realism-link',
      'module-temporal',
      'anchor-campaign',
    ]) {
      expect(screen.queryByTestId(id)).not.toBeInTheDocument();
    }
    // The journey rail carries the four moments; the core canvas is on the default one.
    expect(screen.getByTestId('moment-rail')).toBeInTheDocument();
    for (const m of ['electorate', 'method', 'strategy', 'campaign', 'bilan']) {
      expect(screen.getByTestId(`moment-${m}`)).toBeInTheDocument();
    }
    expect(screen.getByTestId('leader-canvas')).toBeInTheDocument();
    // Entering the campaign moment swaps the static instrument for the timeline.
    fireEvent.click(screen.getByTestId('moment-campaign'));
    expect(screen.getByTestId('moment-campaign-panel')).toBeInTheDocument();
    expect(screen.queryByTestId('leader-canvas')).not.toBeInTheDocument();
  });

  it('a story drives the real instrument: starting one rewrites the shared electorate', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    // The story's first beat has really flowed through the live setters into the store.
    const names = useElectionStore.getState().config.candidates.map((c) => c.name);
    expect(names).toEqual(['Gore', 'Bush']);
    expect(screen.getByTestId('story-beat')).toHaveTextContent('Gore beats Bush');
    // Quitting restores the baseline electorate (Alice/Bob/Carol).
    fireEvent.click(screen.getByTestId('story-quit'));
    expect(useElectionStore.getState().config.candidates.map((c) => c.name)).toEqual([
      'Alice',
      'Bob',
      'Carol',
    ]);
  });

  it('on a phone, the narration of a playing story sticks under the navbar (W3.4)', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    const bar = screen.getByTestId('story-bar');
    expect(bar).toHaveClass('max-lg:sticky', 'max-lg:max-h-[40svh]', 'max-lg:overflow-y-auto');
    // The page's scroll padding (tailwind.css) keys on this attribute.
    expect(bar).toHaveAttribute('data-story-bar');
  });
});

describe('PlaygroundPage — winner strip and default methods (W3.2)', () => {
  const INTRO = ['approval', 'condorcet', 'irv', 'plurality', 'two_round'];
  const checked = () =>
    screen
      .getAllByTestId(/^rule-check-/)
      .filter((el) => (el.querySelector('input') as HTMLInputElement).checked)
      .map((el) => el.getAttribute('data-testid')!.replace('rule-check-', ''));
  const stripWinner = () =>
    screen.getByTestId('winner-strip-current').querySelector('strong')?.textContent;
  const fieldWinner = () =>
    [...screen.getByTestId('field-winner').querySelectorAll('strong')].pop()?.textContent;

  it('names on the first moment the winner the map shows from the second', () => {
    renderPage();
    const atElectorate = stripWinner();
    expect(atElectorate).toMatch(/\S/);
    fireEvent.click(screen.getByTestId('moment-method'));
    expect(fieldWinner()).toBe(atElectorate);
  });

  it('announces the winner to a screen reader once it settles (W3.6)', async () => {
    renderPage();
    const name = stripWinner();
    await waitFor(
      () =>
        expect(screen.getByTestId('winner-announce')).toHaveTextContent(
          `Plurality (1 round): ${name} wins`
        ),
      { timeout: 2000 }
    );
  });

  it('ticks the five intro methods by default, and the strip accounts for the other four', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    expect(checked().sort()).toEqual(INTRO);
    const others = screen.getByTestId('winner-strip-others');
    expect(others.getAttribute('data-rules')!.split(',').sort()).toEqual(
      INTRO.filter((r) => r !== 'plurality')
    );
    const groups = screen.queryAllByTestId(/^winner-strip-group-/);
    if (groups.length > 0) {
      const listed = groups.flatMap((g) => g.getAttribute('data-rules')!.split(','));
      expect(listed.sort()).toEqual(INTRO.filter((r) => r !== 'plurality'));
    }
  });

  it('mirrors the map when voters are strategic', async () => {
    // A spoiler line-up: sincere plurality elects Carol; Alice's voters compromise on Bob.
    useElectionStore.setState({
      playground: { ...DEFAULT_PLAYGROUND, behavior: 'strategic' },
      config: {
        ...DEFAULT_CONFIG,
        candidates: [
          { name: 'Alice', x: -0.7, y: 0 },
          { name: 'Bob', x: -0.1, y: 0 },
          { name: 'Carol', x: 0.3, y: 0 },
        ],
      },
    });
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    // The strategic outcome settles ~200 ms after render (debounced off the drag frame).
    // Then the map strikes the sincere winner.
    await waitFor(() =>
      expect(screen.getByTestId('field-winner').querySelector('s')).toBeInTheDocument()
    );
    expect(stripWinner()).toBe(fieldWinner());
    expect(stripWinner()).not.toBe(
      screen.getByTestId('field-winner').querySelector('s')?.textContent
    );
    expect(screen.getByTestId('winner-strip-others')).toHaveTextContent('(sincere votes)');
    // A screen reader hears that this winner is the strategic one.
    await waitFor(
      () =>
        expect(screen.getByTestId('winner-announce')).toHaveTextContent(
          `strategic votes: ${stripWinner()} wins`
        ),
      { timeout: 2000 }
    );
  });

  it('shows the lottery as having no fixed winner, on the map, in the strip and in the Bilan', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.click(screen.getByTestId('rule-check-random_ballot'));
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'random_ballot' } });
    expect(
      screen.getByTestId('winner-strip-current').querySelector('[data-testid="no-fixed-winner"]')
    ).toBeInTheDocument();
    expect(
      screen.getByTestId('field-winner').querySelector('[data-testid="no-fixed-winner"]')
    ).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('moment-bilan'));
    expect(screen.getByTestId('winner-group-lottery')).toBeInTheDocument();
    for (const g of screen.getAllByTestId(/^winner-group-\d+$/)) {
      expect(g).not.toHaveTextContent(/lottery/i);
    }
  });

  it('with only the lottery ticked, the Bilan names no winner', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.click(screen.getByTestId('rule-check-random_ballot'));
    for (const r of INTRO) fireEvent.click(screen.getByTestId(`rule-check-${r}`));
    expect(checked()).toEqual(['random_ballot']);

    fireEvent.click(screen.getByTestId('moment-bilan'));
    const verdict = screen.getByTestId('bilan-verdict');
    expect(verdict.querySelector('[data-testid="no-fixed-winner"]')).toBeInTheDocument();
    expect(screen.queryAllByTestId(/^winner-group-\d+$/)).toHaveLength(0);
  });

  it('is absent in assembly mode', () => {
    renderPage();
    expect(screen.getByTestId('winner-strip')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('mode-toggle-parliament'));
    expect(screen.queryByTestId('winner-strip')).not.toBeInTheDocument();
  });

  it('is absent on a non-spatial electorate', () => {
    useElectionStore.setState({ playground: { ...DEFAULT_PLAYGROUND, prefSource: 'impartial' } });
    renderPage();
    expect(screen.queryByTestId('winner-strip')).not.toBeInTheDocument();
  });
});

describe('PlaygroundPage — the Bilan says why (W3.3)', () => {
  it('gives each winner group the reason its first method elects that winner', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-bilan'));
    const groups = screen.getAllByTestId(/^winner-group-\d+$/);
    expect(groups.length).toBeGreaterThan(0);
    for (const g of groups) {
      expect(g.querySelectorAll('[data-testid="winner-explanation"]')).toHaveLength(1);
    }
  });

  it('when methods disagree, puts their winners head to head, on the full electorate', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-bilan'));
    // The default electorate splits the five intro methods: plurality elects Alice alone.
    expect(screen.getAllByTestId(/^winner-group-\d+$/).length).toBeGreaterThan(1);
    const why = screen.getByTestId('bilan-why');
    const [duel, anyway] = [...why.querySelectorAll('p')].slice(1).map((p) => p.textContent ?? '');
    const m = duel.match(/^Head to head, (\w+) beats (\w+): (\d+) voters to (\d+)\.$/);
    expect(m, duel).not.toBeNull();
    // Every one of the 300 voters ranks the two, so the duel is on the full electorate
    // (the replay's animated sample is at most 60 ballots).
    expect(Number(m![3]) + Number(m![4])).toBe(300);
    expect(Number(m![3])).toBeGreaterThan(Number(m![4]));
    // The method that elects the duel's loser says why it does all the same.
    expect(anyway).toMatch(
      new RegExp(`^Plurality \\(1 round\\) elects ${m![2]} all the same\\. ${m![2]} wins`)
    );
  });
});

describe('PlaygroundPage — the winner strip says why and when it flips', () => {
  const winnerName = () =>
    screen.getByTestId('winner-strip-current').querySelector('strong')?.textContent;
  const setCandidates = (list: { name: string; x: number; y: number }[]) =>
    act(() => {
      useElectionStore.setState({ config: { ...DEFAULT_CONFIG, candidates: list } });
    });
  // Three candidates on a line: where Bob stands decides who plurality elects.
  const line = (bobX: number) => [
    { name: 'Alice', x: -0.7, y: 0 },
    { name: 'Bob', x: bobX, y: 0 },
    { name: 'Carol', x: 0.7, y: 0 },
  ];

  it('gives the reason for the winner it names, in the method’s words', () => {
    renderPage();
    const why = screen.getByTestId('winner-why');
    // Plurality is a count: the sentence names the winner and the figures that decide it.
    expect(why).toHaveTextContent(
      new RegExp(`^${winnerName()} wins on the highest total: \\d+ to`)
    );
    // Another method, another reason, under the same strip.
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'condorcet' } });
    expect(screen.getByTestId('winner-why')).toHaveTextContent(/head|duel|beat/i);
    expect(screen.getByTestId('winner-why')).not.toHaveTextContent('highest total');
  });

  it('says nothing about why for the lottery, which has no fixed winner', () => {
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.click(screen.getByTestId('rule-check-random_ballot'));
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'random_ballot' } });
    expect(screen.queryByTestId('winner-why')).not.toBeInTheDocument();
  });

  it('says nothing about why when voters are strategic: the sincere tally is not the reason', async () => {
    useElectionStore.setState({ playground: { ...DEFAULT_PLAYGROUND, behavior: 'strategic' } });
    // The spoiler line-up of the strategic test above: Alice's voters compromise on Bob.
    setCandidates([
      { name: 'Alice', x: -0.7, y: 0 },
      { name: 'Bob', x: -0.1, y: 0 },
      { name: 'Carol', x: 0.3, y: 0 },
    ]);
    renderPage();
    // The strategic outcome settles ~200 ms after render; the strike-through marks it.
    fireEvent.click(screen.getByTestId('moment-method'));
    await waitFor(() =>
      expect(screen.getByTestId('field-winner').querySelector('s')).toBeInTheDocument()
    );
    expect(screen.queryByTestId('winner-why')).not.toBeInTheDocument();
  });

  it('announces no flip at first, and names the change when the winner moves', () => {
    setCandidates(line(-0.1));
    renderPage();
    expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument();
    const first = winnerName();

    // Bob slides to the right edge, next to Carol: the winner changes, and the strip says so.
    setCandidates(line(0.6));
    const second = winnerName();
    expect(second).not.toBe(first);
    expect(screen.getByTestId('winner-flip')).toHaveTextContent(
      `The winner changed: ${first} → ${second}.`
    );

    // Dragged back: that is a change too, and the latest one is what it says.
    setCandidates(line(-0.1));
    expect(winnerName()).toBe(first);
    expect(screen.getByTestId('winner-flip')).toHaveTextContent(
      `The winner changed: ${second} → ${first}.`
    );
  });

  it('fades the sentence after a few seconds, and speaks the change to a screen reader', async () => {
    setCandidates(line(-0.1));
    renderPage();
    setCandidates(line(0.6));
    const flip = screen.getByTestId('winner-flip').textContent!;
    expect(flip).toMatch(/^The winner changed: \w+ → \w+\.$/);
    // Spoken once it settles, with the winner (a polite live region, not the visible line).
    await waitFor(() => expect(screen.getByTestId('winner-announce')).toHaveTextContent(flip), {
      timeout: 2000,
    });
    // Not news for ever: it fades by itself (8 s).
    await waitFor(() => expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument(), {
      timeout: 9000,
    });
  }, 15000);

  it('leaves strategic voters out: their result settles late, and is no change anybody made', async () => {
    // The spoiler line-up: sincere plurality elects Carol, Alice's voters compromise on Bob.
    useElectionStore.setState({ playground: { ...DEFAULT_PLAYGROUND, behavior: 'strategic' } });
    setCandidates([
      { name: 'Alice', x: -0.7, y: 0 },
      { name: 'Bob', x: -0.1, y: 0 },
      { name: 'Carol', x: 0.3, y: 0 },
    ]);
    renderPage();
    fireEvent.click(screen.getByTestId('moment-method'));
    // The strategic winner arrives ~200 ms in (the strike-through), replacing the sincere one.
    await waitFor(() =>
      expect(screen.getByTestId('field-winner').querySelector('s')).toBeInTheDocument()
    );
    expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument();
    // Nor is a move that changes the sincere winner behind the strategic one on display: the
    // sentence would be about a winner the strip is not showing.
    const sincereBefore = screen.getByTestId('field-winner').querySelector('s')?.textContent;
    setCandidates(line(0.6));
    await waitFor(() =>
      expect(screen.getByTestId('field-winner').querySelector('s')?.textContent).not.toBe(
        sincereBefore
      )
    );
    expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument();
    // Neither is a switch to sincere votes (which shows the sincere winner again).
    act(() => {
      useElectionStore.setState({ playground: { ...DEFAULT_PLAYGROUND, behavior: 'sincere' } });
    });
    expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument();
  });

  it('does not call a change of method, or an edit of the candidates, a flip', () => {
    setCandidates(line(-0.1));
    renderPage();
    setCandidates(line(0.6));
    expect(screen.getByTestId('winner-flip')).toBeInTheDocument();
    // Another method: the question changed, not the answer.
    fireEvent.click(screen.getByTestId('moment-method'));
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'irv' } });
    expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument();
    // A renamed candidate: the same.
    setCandidates(line(-0.1));
    setCandidates(line(0.6).map((c) => (c.name === 'Bob' ? { ...c, name: 'Robert' } : c)));
    expect(screen.queryByTestId('winner-flip')).not.toBeInTheDocument();
  });
});

describe('PlaygroundPage — plain-language names reach every rule name on the instrument', () => {
  afterEach(() => useUIStore.setState({ plainLanguage: false }));

  it('names the rule in the footer and on the Méthode checkboxes, technical by default', () => {
    renderPage();
    // The footer summary names the rule the map is under (exact text: the strip says "Under …:").
    expect(screen.getAllByText('Plurality (1 round)')).toHaveLength(1);
    fireEvent.click(screen.getByTestId('moment-method'));
    expect(screen.getByTestId('rule-check-plurality')).toHaveTextContent('Plurality (1 round)');
    expect(screen.getByTestId('rule-check-kemeny')).toHaveTextContent('Kemeny-Young');
  });

  it('with plain language on, both say it in plain words, for a rule that had no plain name too', () => {
    useUIStore.setState({ plainLanguage: true });
    renderPage();
    expect(screen.getAllByText('Most votes')).toHaveLength(1);
    expect(screen.queryByText('Plurality (1 round)')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('moment-method'));
    expect(screen.getByTestId('rule-check-plurality')).toHaveTextContent('Most votes');
    expect(screen.getByTestId('rule-check-kemeny')).toHaveTextContent('Best overall ranking');
    expect(screen.getByTestId('rule-check-random_ballot')).toHaveTextContent(
      'Draw a ballot at random'
    );
  });
});

describe('PlaygroundPage — a story leaves the visitor’s own settings alone', () => {
  // A visitor's own set-up: composed blocs, a strategic share and their own seed.
  const own = () => {
    act(() => {
      useElectionStore.getState().setConfig({ seed: 999 });
      useElectionStore.getState().applyElectoratePreset('three_poles');
      useElectionStore.getState().setPlayground({ behavior: 'strategic' });
      __flushPersistedStoreForTests();
    });
    return snapshot();
  };
  const snapshot = () => {
    const { config, playground } = useElectionStore.getState();
    return { config, playground };
  };
  const stored = () => {
    __flushPersistedStoreForTests();
    return JSON.parse(localStorage.getItem(LS_PG)!);
  };
  const start = (id: string) => {
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId(`story-pick-${id}`));
  };

  it('never stores the story’s settings, so a reload cannot keep them', () => {
    const mine = own();
    renderPage();
    start('paradox');
    fireEvent.click(screen.getByTestId('story-next'));
    expect(stored()).toMatchObject(mine.playground);
    expect(JSON.parse(localStorage.getItem('votelab_election_config')!)).toMatchObject({
      seed: 999,
    });
  });

  it('puts them back when the page is left without Quit', () => {
    const mine = own();
    const view = renderPage();
    start('paradox');
    expect(snapshot()).not.toEqual(mine);
    view.unmount();
    expect(snapshot()).toEqual(mine);
  });

  it('runs a story from the default settings, whatever the visitor’s are', () => {
    const mine = own();
    renderPage();
    start('five');
    const { playground } = snapshot();
    expect(playground.electorate).toEqual(DEFAULT_PLAYGROUND.electorate);
    expect(playground.behavior).toBe('sincere');
    fireEvent.click(screen.getByTestId('story-quit'));
    expect(snapshot()).toEqual(mine);
  });

  const openLink = (mode: 'leader' | 'parliament' = 'leader') =>
    act(() => {
      window.location.hash = scenarioHash({
        config: DEFAULT_CONFIG,
        playground: { ...DEFAULT_PLAYGROUND, mode },
        rule: 'borda',
        moment: 'strategy',
        lens: 'winner',
      });
      window.dispatchEvent(new HashChangeEvent('hashchange'));
    });
  const onMoment = (id: string) =>
    expect(screen.getByTestId(`moment-${id}`)).toHaveAttribute('aria-checked', 'true');

  it('“Back to my scenario” after a link opened mid-story gives the visitor’s own', () => {
    const mine = own();
    renderPage();
    start('monotonie');
    openLink();
    fireEvent.click(screen.getByTestId('shared-scenario-restore'));
    expect(snapshot()).toEqual(mine);
    onMoment('electorate'); // not the story's moment
  });

  it('“Back to my scenario” during a story ends it, and what it puts back is saved', () => {
    const mine = own();
    renderPage();
    openLink();
    start('paradox');
    fireEvent.click(screen.getByTestId('shared-scenario-restore'));
    expect(screen.queryByTestId('story-bar')).not.toBeInTheDocument();
    expect(snapshot()).toEqual(mine);
    expect(stored()).toMatchObject(mine.playground);
  });

  it('a link to the other mode, opened mid-story, keeps its own moment', () => {
    renderPage();
    start('paradox');
    openLink('parliament');
    expect(screen.queryByTestId('story-bar')).not.toBeInTheDocument();
    onMoment('strategy');
  });
});

describe('PlaygroundPage — guessing the winner inside a story (P7-2a)', () => {
  const realMatchMedia = window.matchMedia;
  afterEach(() => {
    window.matchMedia = realMatchMedia;
    window.history.replaceState({}, '', '/');
  });

  const open = (story: string) => {
    window.history.replaceState({}, '', `/playground?story=${story}`);
    return renderPage();
  };
  const click = (testId: string) => fireEvent.click(screen.getByTestId(testId));
  const scene = () => Number(screen.getByTestId('story-bar').dataset.scene);
  const winnerOnMap = () =>
    [...screen.getByTestId('field-winner').querySelectorAll('strong')].pop()?.textContent;

  /** Where a candidate may be named while a question is open: the story itself, and what shows
   * the scene on screen (its winner, why, its map). None of these says anything about the next. */
  const MAY_NAME = [
    'story-bar',
    'winner-strip-current',
    'winner-why',
    'field-winner',
    'winner-robustness',
    'winner-robustness-pending',
    'lottery-bars',
    'instrument-status',
    'leader-map-summary',
    'map-legend',
  ];
  /** Every text on the page, tooltips and screen-reader labels included. */
  const texts = () => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const all: [Element, string][] = [];
    while (walker.nextNode())
      all.push([walker.currentNode.parentElement!, walker.currentNode.textContent!]);
    for (const el of document.body.querySelectorAll('[title], [aria-label]'))
      all.push([el, `${el.getAttribute('title') ?? ''} ${el.getAttribute('aria-label') ?? ''}`]);
    return all;
  };
  const namedElsewhere = (names: string[]) => {
    // Whole words: the clones story names its candidates "A" and "B".
    const aName = new RegExp(`(?<![\\p{L}])(${names.join('|')})(?![\\p{L}])`, 'u');
    return texts()
      .filter(
        ([el, text]) =>
          // Two sentences open with the article, not with the clone named A.
          aName.test(text.replace('A “strategic”', '').replace('A mixture', '')) &&
          // The map's own marks and words (the candidates of this scene).
          !el.closest('[data-testid="leader-canvas"] svg') &&
          // The list to edit them.
          !el.closest('[data-testid^="candidate-"]') &&
          !MAY_NAME.some((id) => el.closest(`[data-testid="${id}"]`))
      )
      .map(([el, text]) => `${el.closest('[data-testid]')?.getAttribute('data-testid')}: ${text}`);
  };
  /** Nothing that counts the electorate by another method than the scene's. */
  const nothingGivesItAway = (names: string[]) => {
    for (const moment of ['electorate', 'method', 'strategy', 'campaign', 'bilan']) {
      click(`moment-${moment}`);
      for (const testId of [
        'winner-strip-others',
        'other-lot-draws',
        'replay-open',
        'criteria-matrix',
        'condorcet-marker',
        'module-sincerity',
        'bilan-verdict',
      ])
        expect(screen.queryByTestId(testId), `${testId} on ${moment}`).not.toBeInTheDocument();
      expect(namedElsewhere(names), `names on ${moment}`).toEqual([]);
      // Whatever opens: the collapsed panels and the info popovers.
      for (const opener of document.querySelectorAll('[aria-expanded="false"]')) {
        fireEvent.click(opener);
        expect(namedElsewhere(names), `names opened on ${moment}`).toEqual([]);
        fireEvent.click(opener);
      }
    }
    // And every view of the map.
    click('moment-method');
    for (const lens of within(screen.getByTestId('lens-switch')).getAllByRole('radio')) {
      fireEvent.click(lens);
      expect(screen.queryByTestId('criteria-matrix')).not.toBeInTheDocument();
      expect(namedElsewhere(names), `names under ${lens.dataset.testid}`).toEqual([]);
    }
  };

  const asked = STORIES.flatMap((s) =>
    s.steps.flatMap((_, i) => (questionAt(s, i) ? [{ story: s, i, q: questionAt(s, i)! }] : []))
  );

  it('asks 17 questions, in six stories', () => {
    expect(asked).toHaveLength(17);
    expect([...new Set(asked.map((a) => a.story.id))]).toEqual([
      'spoiler',
      'squeeze',
      'paradox',
      'utile',
      'five',
      'clones',
    ]);
  });

  it.each([...new Set(asked.map((a) => a.story.id))])(
    '%s: nothing on screen gives an answer away while its question is open',
    (id) => {
      open(id);
      for (const { story, i, q } of asked.filter((a) => a.story.id === id)) {
        while (scene() < i + 1) click('story-next');
        expect(screen.getByTestId('story-question'), `${story.id} ${i}`).toBeInTheDocument();
        nothingGivesItAway(q.names);
      }
    }
  );

  it('every one of the 17 answers is judged against the winner the next scene shows', () => {
    for (const id of new Set(asked.map((a) => a.story.id))) {
      const view = open(id);
      for (const { i, q } of asked.filter((a) => a.story.id === id)) {
        while (scene() < i + 1) click('story-next');
        click('story-guess-0');
        const winner = winnerOnMap()!;
        expect(screen.getByTestId('story-verdict'), `${id} ${i}`).toHaveTextContent(
          winner === q.names[0] ? `Right: ${winner} wins.` : `${winner} wins.`
        );
        click('story-prev');
      }
      click('story-quit');
      view.unmount();
    }
  });

  it('a guess opens the next scene, is judged against the map, and takes the focus', () => {
    open('five');
    click('story-guess-0'); // Chirac, under instant-runoff: Jospin wins
    expect(scene()).toBe(2);
    expect(winnerOnMap()).toBe('Jospin');
    const verdict = screen.getByTestId('story-verdict');
    expect(verdict).toHaveTextContent('You said Chirac. Jospin wins.');
    expect(verdict).toHaveFocus();
    // The next question is open, under it.
    expect(screen.getByTestId('story-question')).toHaveAccessibleName(/^Next scene/);
    click('story-guess-3'); // Bayrou, under Borda
    expect(screen.getByTestId('story-verdict')).toHaveTextContent('Right: Bayrou wins.');
  });

  it('skipping with Next asks the next question and judges nothing', () => {
    open('five');
    click('story-next');
    expect(screen.queryByTestId('story-verdict')).not.toBeInTheDocument();
    expect(screen.getByTestId('story-question')).toBeInTheDocument();
    click('story-prev');
    expect(scene()).toBe(1);
  });

  it('a verdict put away by tactical voting does not come back', () => {
    open('five');
    click('story-guess-0');
    act(() => useElectionStore.getState().setPlayground({ behavior: 'strategic' }));
    act(() => useElectionStore.getState().setPlayground({ behavior: 'sincere' }));
    expect(screen.queryByTestId('story-verdict')).not.toBeInTheDocument();
  });

  it('the answers come back when the story ends', () => {
    open('spoiler');
    expect(screen.queryByTestId('winner-strip-others')).not.toBeInTheDocument();
    click('story-quit');
    expect(screen.getByTestId('winner-strip-others')).toBeInTheDocument();
    // The replay is back with them, and opens.
    click('moment-method');
    click('replay-open');
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });

  it('asks nothing once the visitor changes the counting rule', () => {
    open('spoiler');
    click('moment-method');
    fireEvent.change(screen.getByTestId('rule-select'), { target: { value: 'borda' } });
    expect(screen.queryByTestId('story-question')).not.toBeInTheDocument();
    expect(screen.getByTestId('winner-strip-others')).toBeInTheDocument();
  });

  it.each([
    ['on a phone', 'max-width: 639'],
    ['in a short window', 'max-height: 799'],
  ])('asks nothing %s, where the stories stay as they were', (_, clause) => {
    fakeMedia({ [clause]: true });
    open('five');
    expect(screen.queryByTestId('story-question')).not.toBeInTheDocument();
    expect(screen.getByTestId('winner-strip-others')).toBeInTheDocument();
    click('story-next');
    expect(screen.queryByTestId('story-question')).not.toBeInTheDocument();
  });
});

// The card on the real page: what stubbed contexts cannot show (P7-2b).
describe('PlaygroundPage — the challenges', () => {
  const field = () => useElectionStore.getState().config.candidates;
  beforeEach(() => useChallenges.setState({ done: {}, added: [] }));

  it('marks a keyboard move as the visitor’s, and still knows who they added after a story', () => {
    renderPage();
    expect(screen.getByTestId('challenges')).toBeInTheDocument();
    fireEvent.keyDown(screen.getByTestId('candidate-0'), { key: 'ArrowRight' });
    expect(isByHand(field())).toBe(true);

    fireEvent.click(screen.getByTestId('module-candidates-toggle'));
    fireEvent.click(screen.getByTestId('candidate-add'));
    expect(useChallenges.getState().added).toEqual(['Candidate 4']);

    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    expect(screen.queryByTestId('challenges')).not.toBeInTheDocument();
    fireEvent.click(screen.getByTestId('story-quit'));
    expect(screen.getByTestId('challenges')).toBeInTheDocument();
    expect(useChallenges.getState().added).toEqual(['Candidate 4']);
  });
});
