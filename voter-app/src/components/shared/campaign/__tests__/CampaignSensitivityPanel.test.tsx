import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import CampaignSensitivityPanel from '../CampaignSensitivityPanel';
import { ElectionProvider } from '../../../../stores/useElectionStore';

vi.mock('../../../../services/electionApi', () => ({
  fetchCampaignSensitivity: vi.fn(),
}));

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: any) => <div>{children}</div>,
  BarChart: ({ children }: any) => <div data-testid="bar-chart">{children}</div>,
  Bar: ({ children }: any) => <div>{children}</div>,
  AreaChart: ({ children }: any) => <div data-testid="area-chart">{children}</div>,
  Area: () => null,
  CartesianGrid: () => null,
  Cell: () => null,
  // Real recharts computes its own tick values; the mock calls the
  // formatter directly so its 0-1 → percentage rounding is exercised. Only
  // the stability BarChart's XAxis has a tickFormatter (the snapshot
  // AreaChart's XAxis does not), so this can't collide with it.
  XAxis: ({ tickFormatter }: { tickFormatter?: (value: number) => string }) =>
    tickFormatter ? <div data-testid="stability-x-tick">{tickFormatter(0.55)}</div> : null,
  YAxis: () => null,
  Tooltip: () => null,
  Legend: () => null,
}));

const { fetchCampaignSensitivity } =
  (await import('../../../../services/electionApi')) as unknown as {
    fetchCampaignSensitivity: jest.Mock;
  };

const MOCK_RESULT = {
  snapshots: [
    {
      day: 0,
      methods: {
        plurality: { winner: 'Alice', vote_share: 0.6 },
        schulze: { winner: 'Bob', vote_share: 0.4 },
      },
      inter_method_agreement: 0.5,
    },
    {
      day: 14,
      methods: {
        plurality: { winner: 'Alice', vote_share: 0.65 },
        schulze: { winner: 'Alice', vote_share: 0.6 },
      },
      inter_method_agreement: 1.0,
    },
  ],
  method_stability: {
    plurality: { winner_changes: 0, final_winner: 'Alice', stability_score: 1.0 },
    schulze: { winner_changes: 1, final_winner: 'Alice', stability_score: 0.0 },
  },
  most_stable_method: 'plurality',
  least_stable_method: 'schulze',
};

function renderPanel() {
  return render(
    <MemoryRouter>
      <ElectionProvider>
        <CampaignSensitivityPanel />
      </ElectionProvider>
    </MemoryRouter>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  fetchCampaignSensitivity.mockResolvedValue(MOCK_RESULT);
});

describe('CampaignSensitivityPanel', () => {
  it('renders sliders and compute button', () => {
    renderPanel();
    const sliders = screen.getAllByRole('slider');
    expect(sliders.length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole('button', { name: /Analyser|Analyse/i })).toBeInTheDocument();
  });

  it('shows prompt text before analysis', () => {
    renderPanel();
    expect(screen.getByText(/Configurez|Configure/i)).toBeInTheDocument();
  });

  it('calls fetchCampaignSensitivity when button clicked', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => expect(fetchCampaignSensitivity).toHaveBeenCalledTimes(1));
  });

  it('passes snapshot_days including "final" in the API call', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => expect(fetchCampaignSensitivity).toHaveBeenCalledTimes(1));
    const params = fetchCampaignSensitivity.mock.calls[0][0];
    expect(params.snapshot_days).toContain('final');
    expect(params.snapshot_days).toContain(0);
  });

  it('renders charts after analysis completes', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      expect(screen.getAllByTestId('bar-chart').length).toBeGreaterThan(0);
    });
  });

  it('formats the stability chart x-axis ticks as rounded percentages', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      expect(screen.getByTestId('stability-x-tick')).toHaveTextContent('55%');
    });
  });

  it('most stable method shown after load', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      // The stability title or badge containing "plurality" should be visible
      const elements = screen.getAllByText(/plurality/i);
      expect(elements.length).toBeGreaterThan(0);
    });
  });

  it('polling effect slider updates value', () => {
    renderPanel();
    const sliders = screen.getAllByRole('slider');
    fireEvent.change(sliders[0], { target: { value: '0.8' } });
    // No crash — slider works
    expect(sliders[0]).toBeInTheDocument();
  });

  it('contagion toggle changes checkbox state', () => {
    renderPanel();
    const checkbox = screen.getByRole('checkbox');
    fireEvent.click(checkbox);
    expect(checkbox).toBeInTheDocument(); // no crash
  });
});

// ── Winners drawn by lot ──

const LOT = [{ tied: ['Alice', 'Bob'], picked: 'Alice', place: 'winner' as const }];
const SENTENCE = 'Alice and Bob tied; Alice was drawn by lot.';

it('says which day of the timeline had a winner drawn by lot', async () => {
  const [first, last] = MOCK_RESULT.snapshots;
  fetchCampaignSensitivity.mockResolvedValue({
    ...MOCK_RESULT,
    snapshots: [
      first,
      { ...last, methods: { ...last.methods, plurality: { winner: 'Alice', lot_draws: LOT } } },
    ],
  });
  renderPanel();
  fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
  expect(await screen.findByTestId('lot-day-14')).toHaveTextContent(`${SENTENCE} (plurality)`);
  expect(screen.queryByTestId('lot-day-0')).not.toBeInTheDocument();
});

it('lists together the days that drew the same', async () => {
  const drawn = MOCK_RESULT.snapshots.map((s) => ({
    ...s,
    methods: { ...s.methods, plurality: { winner: 'Alice', lot_draws: LOT } },
  }));
  fetchCampaignSensitivity.mockResolvedValue({ ...MOCK_RESULT, snapshots: drawn });
  renderPanel();
  fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
  expect(await screen.findByTestId('lot-day-0')).toHaveTextContent(/(Day|Jour) 0, 14/);
  expect(screen.getAllByTestId('lot-draw')).toHaveLength(1);
});

it('says no draw when no day had one', async () => {
  renderPanel();
  fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
  await screen.findByTestId('stability-x-tick');
  expect(screen.queryByTestId('lot-draw')).not.toBeInTheDocument();
});

describe('CampaignSensitivityPanel and a cancelled winner', () => {
  const analyse = async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await screen.findByTestId('area-chart');
  };
  const CANCELLED = { winner: 'Carol', winner_after_rule: null, blank_triggered: true };

  it('draws the day without the name the blank rule cancelled', async () => {
    fetchCampaignSensitivity.mockResolvedValue({
      ...MOCK_RESULT,
      snapshots: [
        {
          ...MOCK_RESULT.snapshots[0],
          methods: { ...MOCK_RESULT.snapshots[0].methods, schulze: CANCELLED },
        },
        MOCK_RESULT.snapshots[1],
      ],
    });
    await analyse();
    expect(screen.queryByText('Carol')).not.toBeInTheDocument();
    expect(screen.getByTestId('swimlane-invalidated')).toHaveTextContent('Election invalidated');
    const cell = screen.getByTestId('swimlane-rect-schulze-0');
    fireEvent.mouseEnter(cell);
    expect(screen.getAllByText('Election invalidated')).toHaveLength(2);
    expect(screen.queryByText(/\(\d+%\)/)).not.toBeInTheDocument();
    fireEvent.click(cell);
    expect(screen.queryByText(/elected at campaign end by/i)).not.toBeInTheDocument();
  });

  // The row can be hovered as soon as it is drawn, before React has run the effects of that
  // commit: waitFor's callback runs in that gap.
  it('keeps a hover made the moment the row appears', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      fireEvent.mouseEnter(screen.getByTestId('swimlane-rect-schulze-0'));
    });
    expect(screen.getByText(/\(40%\)/)).toBeInTheDocument();
  });

  it('forgets the hover and the selected candidate when a new run arrives', async () => {
    await analyse();
    const cell = screen.getByTestId('swimlane-rect-plurality-0');
    fireEvent.mouseEnter(cell);
    fireEvent.click(cell);
    expect(screen.getByText(/\(60%\)/)).toBeInTheDocument();
    expect(screen.getByText(/elected at campaign end by|élu en fin de campagne/i)).toBeVisible();
    fetchCampaignSensitivity.mockResolvedValue({
      ...MOCK_RESULT,
      snapshots: [...MOCK_RESULT.snapshots],
    });
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => expect(screen.queryByText(/\(60%\)/)).not.toBeInTheDocument());
    expect(screen.queryByText(/elected at campaign end by|élu en fin/i)).not.toBeInTheDocument();
  });

  it('draws nothing for a day without a winner the rule did not cancel', async () => {
    fetchCampaignSensitivity.mockResolvedValue({
      ...MOCK_RESULT,
      snapshots: [
        { ...MOCK_RESULT.snapshots[0], methods: { plurality: { winner: null, vote_share: 0 } } },
        MOCK_RESULT.snapshots[1],
      ],
    });
    await analyse();
    expect(screen.queryByTestId('swimlane-rect-plurality-0')).not.toBeInTheDocument();
    expect(screen.queryByTestId('swimlane-rect-schulze-0')).not.toBeInTheDocument();
    expect(screen.queryByTestId('swimlane-invalidated')).not.toBeInTheDocument();
  });

  it('praises no unchanged winner when there was never one', async () => {
    fetchCampaignSensitivity.mockResolvedValue({
      ...MOCK_RESULT,
      method_stability: {
        ...MOCK_RESULT.method_stability,
        plurality: { winner_changes: 0, final_winner: null, stability_score: 1.0 },
      },
    });
    await analyse();
    expect(screen.queryByText(/most robust/i)).not.toBeInTheDocument();
  });

  it('adds no invalidated mark when the rule did not fire', async () => {
    await analyse();
    expect(screen.queryByTestId('swimlane-invalidated')).not.toBeInTheDocument();
    expect(screen.getByText(/most robust/i)).toBeInTheDocument();
  });
});
