import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import ManipulabilityChart from '../ManipulabilityChart';

vi.mock('../../../api/client', () => ({
  apiClient: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn(), PATCH: vi.fn() },
}));
const { apiClient } = (await import('../../../api/client')) as unknown as {
  apiClient: { GET: jest.Mock };
};

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }: { children?: React.ReactNode }) => <div>{children}</div>,
  BarChart: ({
    children,
    data,
  }: {
    children?: React.ReactNode;
    data?: { label: string; figure: string; whisker: number[] }[];
  }) => (
    <div
      data-testid="bar-chart"
      data-labels={data?.map((d) => d.label).join('|')}
      data-figures={data?.map((d) => d.figure).join('|')}
      data-whiskers={JSON.stringify(data?.map((d) => d.whisker))}
    >
      {children}
    </div>
  ),
  Bar: ({ children }: { children?: React.ReactNode }) => <div>{children}</div>,
  CartesianGrid: () => null,
  Cell: ({ fillOpacity }: { fillOpacity?: number }) => (
    <span data-testid="cell" data-opacity={fillOpacity} />
  ),
  ErrorBar: () => null,
  // Real recharts computes its own tick values; the mock calls the formatter directly.
  XAxis: ({
    tickFormatter,
    domain,
  }: {
    tickFormatter?: (value: number) => string;
    domain?: number[];
  }) => (
    <div data-testid="manip-x-tick" data-domain={domain?.join(',')}>
      {tickFormatter?.(37)}
    </div>
  ),
  YAxis: () => null,
  // Real recharts calls `content` on hover with the active point's payload.
  Tooltip: ({
    content: Content,
  }: {
    content: React.ComponentType<{ active: boolean; payload: { payload: object }[] }>;
  }) => <Content active payload={[{ payload: result('borda', 12.3, 2) }]} />,
}));

function result(method: string, rate: number, group: number, withGain = 24) {
  return {
    method,
    manipulability_rate: rate,
    margin: 1.5,
    group,
    num_elections_with_gain: withGain,
    average_gain: 0.8,
  };
}

const BASE_PARAMS = {
  num_voters: 900,
  ideology_distribution: 'polarized',
  candidate_x: [-0.5, 0.5],
  candidate_y: [0, 0.2],
  seed: 7,
};

async function run(results: object[]) {
  apiClient.GET.mockResolvedValue({
    data: { num_voters: 450, num_elections: 185, num_trials: 10, results },
    error: undefined,
  });
  render(<ManipulabilityChart baseParams={BASE_PARAMS} />);
  fireEvent.click(screen.getByRole('button', { name: /Analyse manipulability/ }));
  await waitFor(() => expect(screen.getByTestId('bar-chart')).toBeInTheDocument());
  return screen.getByTestId('bar-chart');
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe('ManipulabilityChart', () => {
  it('explains what is computed before any run', () => {
    render(<ManipulabilityChart baseParams={BASE_PARAMS} />);
    expect(screen.getByText(/Gibbard-Satterthwaite/)).toBeInTheDocument();
    expect(screen.getByText(/averaged over many drawn elections/)).toBeInTheDocument();
    expect(screen.queryByTestId('bar-chart')).not.toBeInTheDocument();
  });

  it('sends the map and the seed, and says what the figures were computed on', async () => {
    await run([result('plurality', 3, 1)]);
    // 900 in the app, 500 sent at most, and what the reply says is what is shown.
    expect(screen.getByTestId('manip-sample')).toHaveTextContent(
      '1 method · 450 voters · 185 elections averaged, 10 voters tried in each'
    );
    const { query } = apiClient.GET.mock.calls[0][1].params;
    expect(query).toMatchObject({
      num_voters: 500,
      ideology: 'polarized',
      candidate_x: [-0.5, 0.5],
      candidate_y: [0, 0.2],
      seed: 7,
    });
    expect(query).not.toHaveProperty('num_trials');
  });

  it('keeps the server’s order, names each group, and shades the blocks in turn', async () => {
    const chart = await run([
      result('borda', 0, 1, 0),
      result('approval', 0.4, 1),
      result('irv', 2.31, 2),
      result('plurality', 0.9, 2),
    ]);
    expect(chart.getAttribute('data-labels')).toBe(
      'Borda · group 1|Approval · group 1|IRV · group 2|Plurality · group 2'
    );
    // No election showed a lie: no "± 1.5", which would read as a measured interval.
    expect(chart.getAttribute('data-figures')).toBe('0 %|0.4 % ± 1.5|2.3 % ± 1.5|0.9 % ± 1.5');
    // The whisker stops at 0 below, and the axis reaches past the highest one.
    expect(JSON.parse(chart.getAttribute('data-whiskers') ?? '')).toEqual([
      [0, 1.5],
      [0.4, 1.5],
      [1.5, 1.5],
      [0.9, 1.5],
    ]);
    expect(screen.getByTestId('manip-x-tick')).toHaveAttribute('data-domain', '0,5');
    expect(screen.getByTestId('manip-x-tick')).toHaveTextContent('37 %');
    expect(screen.getAllByTestId('cell').map((c) => c.getAttribute('data-opacity'))).toEqual([
      '1',
      '1',
      '0.5',
      '0.5',
    ]);
    expect(screen.queryByTestId('manip-none-apart')).not.toBeInTheDocument();

    const rows = screen.getAllByRole('row');
    expect(rows).toHaveLength(5);
    expect(within(rows[3]).getByText('2.3 % ± 1.5')).toBeInTheDocument();
    expect(within(rows[3]).getByText('24 / 185')).toBeInTheDocument();
    // The old verdicts said whether one election was close, not how a method behaves.
    expect(screen.queryByText(/Resistant|Vulnerable|Moderate/)).not.toBeInTheDocument();
  });

  it('says so when the elections tell no method apart', async () => {
    await run([result('borda', 0, 1), result('irv', 60, 1)]);
    expect(screen.getByTestId('manip-none-apart')).toHaveTextContent(
      'do not split these methods into groups'
    );
    expect(screen.getByTestId('manip-x-tick')).toHaveAttribute('data-domain', '0,62');
  });

  it('gives the figure, the elections and the gain on hover', async () => {
    await run([result('borda', 12.3, 1)]);
    expect(screen.getByText('A lie was found in 24 of 185 elections')).toBeInTheDocument();
    expect(screen.getByText('Average gain: 0.80 rank(s)')).toBeInTheDocument();
  });

  it('leaves out a method with no rate', async () => {
    const chart = await run([
      result('borda', 1, 1),
      { method: 'schulze', manipulability_rate: null, group: null },
      // A method the app has no name for keeps its key.
      result('new_rule', 2, 1),
    ]);
    expect(chart.getAttribute('data-labels')).toBe('Borda · group 1|new_rule · group 1');
    // Past a dozen methods the chart scrolls inside its card.
    expect(screen.getByTestId('manip-chart-scroll')).toHaveStyle({
      maxHeight: '520px',
      overflowY: 'auto',
    });
  });

  it('drops the figures once the map they were drawn on has changed', async () => {
    apiClient.GET.mockResolvedValue({
      data: {
        num_voters: 450,
        num_elections: 185,
        num_trials: 10,
        results: [result('borda', 1, 1)],
      },
      error: undefined,
    });
    const { rerender } = render(<ManipulabilityChart baseParams={BASE_PARAMS} />);
    fireEvent.click(screen.getByRole('button', { name: /Analyse manipulability/ }));
    await waitFor(() => expect(screen.getByTestId('bar-chart')).toBeInTheDocument());
    rerender(<ManipulabilityChart baseParams={{ ...BASE_PARAMS }} />);
    expect(screen.getByTestId('bar-chart')).toBeInTheDocument();
    rerender(<ManipulabilityChart baseParams={{ ...BASE_PARAMS, candidate_x: [0, 0.5] }} />);
    expect(screen.queryByTestId('bar-chart')).not.toBeInTheDocument();
  });

  it('surfaces a failed analysis', async () => {
    apiClient.GET.mockResolvedValue({ data: undefined, error: { detail: 'boom' } });
    render(<ManipulabilityChart baseParams={BASE_PARAMS} />);
    fireEvent.click(screen.getByRole('button', { name: /Analyse manipulability/ }));
    await waitFor(() => expect(screen.getByText('The analysis failed')).toBeInTheDocument());
  });
});
