import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import CombinedEffectsMatrix from '../CombinedEffectsMatrix';
import { ElectionProvider } from '../../../../stores/useElectionStore';

vi.mock('../../../../services/electionApi', () => ({
  fetchCombinedEffects: vi.fn(),
}));

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: any) => <div>{children}</div>,
  BarChart: ({ children }: any) => <div data-testid="bar-chart">{children}</div>,
  Bar: ({ children }: any) => <div>{children}</div>,
  CartesianGrid: () => null,
  Cell: () => null,
  LabelList: () => null,
  // Real recharts computes its own tick values from the data range; the mock
  // instead calls the formatter directly, with both a negative and a positive
  // value, so its signed-percentage formatting (never covered otherwise,
  // since XAxis itself is stubbed away) is exercised on both branches of the
  // `v > 0 ? '+' : ''` sign prefix.
  XAxis: ({ tickFormatter }: { tickFormatter?: (value: number) => string }) => (
    <div data-testid="factor-bars-x-axis">
      <span data-testid="tick-negative">{tickFormatter ? tickFormatter(-14) : null}</span>
      <span data-testid="tick-positive">{tickFormatter ? tickFormatter(14) : null}</span>
    </div>
  ),
  YAxis: () => null,
  Tooltip: () => null,
}));

const { fetchCombinedEffects } = (await import('../../../../services/electionApi')) as unknown as {
  fetchCombinedEffects: jest.Mock;
};

// 8 combinations: blank × campaign × info
function makeCombination(
  blank: boolean,
  campaign: boolean,
  info: boolean,
  winner: string,
  agree: number
) {
  return {
    id: `blank=${blank ? 'on' : 'off'},campaign=${campaign ? 'on' : 'off'},info=${info ? 'on' : 'off'}`,
    blank,
    campaign,
    information_model: info,
    plurality_winner: winner,
    condorcet_winner: winner,
    inter_method_agreement: agree,
    winner_differs_from_base: winner !== 'Alice',
  };
}

const MOCK_RESULT = {
  base_winner: 'Alice',
  combinations: [
    makeCombination(false, false, false, 'Alice', 0.9),
    makeCombination(false, false, true, 'Alice', 0.85),
    makeCombination(false, true, false, 'Alice', 0.8),
    makeCombination(false, true, true, 'Bob', 0.7),
    makeCombination(true, false, false, 'Alice', 0.75),
    makeCombination(true, false, true, 'Bob', 0.65),
    makeCombination(true, true, false, 'Bob', 0.55),
    makeCombination(true, true, true, 'Bob', 0.42),
  ],
  factor_deltas: { blank: -14.0, campaign: -8.0, information_model: -5.0 },
  most_disruptive_factor: 'blank',
  least_disruptive_factor: 'information_model',
  max_disruption_combination: 'blank=on,campaign=on,info=on',
};

function renderPanel() {
  return render(
    <MemoryRouter>
      <ElectionProvider>
        <CombinedEffectsMatrix />
      </ElectionProvider>
    </MemoryRouter>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  fetchCombinedEffects.mockResolvedValue(MOCK_RESULT);
});

describe('CombinedEffectsMatrix', () => {
  it('renders the compute button', () => {
    renderPanel();
    expect(screen.getByRole('button', { name: /Analyser|Analyse/i })).toBeInTheDocument();
  });

  it('shows prompt before analysis', () => {
    renderPanel();
    expect(screen.getByText(/Cliquez|Click/i)).toBeInTheDocument();
  });

  it('calls fetchCombinedEffects when button clicked', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => expect(fetchCombinedEffects).toHaveBeenCalledTimes(1));
  });

  it('renders the matrix table after analysis', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      expect(screen.getByRole('table')).toBeInTheDocument();
    });
  });

  it('each winner name appears in the matrix', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      // Alice and Bob both appear (multiple times as matrix cells)
      const aliceCells = screen.getAllByText(/Alice/);
      const bobCells = screen.getAllByText(/Bob/);
      expect(aliceCells.length).toBeGreaterThan(0);
      expect(bobCells.length).toBeGreaterThan(0);
    });
  });

  it('renders the factor contribution bar chart', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      expect(screen.getByTestId('bar-chart')).toBeInTheDocument();
    });
  });

  it('shows synthesis text with most disruptive factor', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      // The synthesis card should contain text about blank being disruptive
      const badges = screen.getAllByText(/blank|Vote blanc/i);
      expect(badges.length).toBeGreaterThan(0);
    });
  });

  it('shows most and least disruptive badges', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      // Badges contain the factor key names
      const disruptiveBadges = screen.getAllByText(/disruptif|disruptive/i);
      expect(disruptiveBadges.length).toBeGreaterThan(0);
    });
  });

  it('formats the factor bar x-axis ticks as signed percentages', async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await waitFor(() => {
      // -14 must render without a leading "+"; +14 must have one — this is
      // the sign-branch (`v > 0 ? '+' : ''`) the formatter exists for.
      expect(screen.getByTestId('tick-negative')).toHaveTextContent('-14.0%');
      expect(screen.getByTestId('tick-positive')).toHaveTextContent('+14.0%');
    });
  });
});

// ── Winners drawn by lot ──

const LOT = [{ tied: ['Alice', 'Bob'], picked: 'Alice', place: 'winner' as const }];
const SENTENCE = 'Alice and Bob tied; Alice was drawn by lot.';

it('says a draw inside the cell of the combination it decided', async () => {
  const [first, ...rest] = MOCK_RESULT.combinations;
  fetchCombinedEffects.mockResolvedValue({
    ...MOCK_RESULT,
    combinations: [{ ...first, lot_draws: LOT }, ...rest],
  });
  renderPanel();
  fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
  const said = await screen.findByTestId('lot-draw');
  expect(said).toHaveTextContent(SENTENCE);
  expect(said.closest('td')).not.toBeNull();
  expect(screen.getAllByTestId('lot-draw')).toHaveLength(1);
});

it('says no draw when no combination had one', async () => {
  renderPanel();
  fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
  await screen.findByRole('table');
  expect(screen.queryByTestId('lot-draw')).not.toBeInTheDocument();
});

describe('CombinedEffectsMatrix and a cancelled winner', () => {
  const analyse = async () => {
    renderPanel();
    fireEvent.click(screen.getByRole('button', { name: /Analyser|Analyse/i }));
    await screen.findByTestId('bar-chart');
  };

  it('says the election was invalidated where the blank rule left no winner', async () => {
    fetchCombinedEffects.mockResolvedValue({
      ...MOCK_RESULT,
      combinations: MOCK_RESULT.combinations.map((c) =>
        c.blank && c.campaign
          ? {
              ...c,
              plurality_winner: null,
              condorcet_winner: null,
              winner_differs_from_base: true,
            }
          : c
      ),
    });
    await analyse();
    expect(screen.getAllByText('Election invalidated')).toHaveLength(2);
  });

  it('says nothing was invalidated when every combination has a winner', async () => {
    await analyse();
    expect(screen.queryByText('Election invalidated')).not.toBeInTheDocument();
  });
});
