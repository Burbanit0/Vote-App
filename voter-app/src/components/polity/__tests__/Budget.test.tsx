import React from 'react';
import type { Mock } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { QueryClientProvider } from '@tanstack/react-query';
import PolityPage from '../../../pages/PolityPage';
import { makeTestQueryClient } from '../../../test/queryWrapper';
import { runOverview, runSummary, servePolity } from '../../../test/polityApi';

vi.mock('../../../api/client', () => ({
  apiClient: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn(), PATCH: vi.fn() },
}));
const { apiClient } = (await import('../../../api/client')) as unknown as {
  apiClient: { GET: Mock };
};

const books = (year: number, debt: number, spending = 1.1) => ({
  tick: year * 4,
  year,
  spending,
  revenue: 1,
  interest: 0.02,
  debt,
  levels: [0.5, 0.6, 0.5, 0.5, 0.5, 0.5],
});
const vote = (year: number, fields: Record<string, unknown>) => ({
  tick: (year - 1) * 4,
  year,
  agenda_setter: 'president',
  yes_seats: 6,
  no_seats: 4,
  passed: true,
  blocked: false,
  overridden: false,
  moves: [
    { issue: 0, before: 0.5, after: 0.6 },
    { issue: 2, before: 0.5, after: 0.4 },
  ],
  ...fields,
});
const budget = {
  lines: [0, 1, 2, 3, 4, 10],
  ceiling: 5,
  books: [books(0, 0), books(1, 0.12), books(2, -0.3, 0.9), books(3, 0.1), books(4, 5.2)],
  votes: [
    vote(2, {}),
    vote(3, { passed: false, yes_seats: 4, no_seats: 6, agenda_setter: 'government' }),
    // a move too small to show is no change
    vote(4, { blocked: true, unmet: 0.01, moves: [{ issue: 1, before: 0.6, after: 0.60001 }] }),
  ],
  ended: { tick: 16, year: 4, cause: 'bankruptcy', debt: 5.001, ceiling: 5 },
};

function open(url: string, overview: unknown, ended: string | null = null) {
  servePolity(apiClient.GET, {
    runs: [{ ...runSummary('aaaa', 'first'), ticks_reached: ended ? 8 : 12, ended }],
    overview,
  });
  return render(
    <QueryClientProvider client={makeTestQueryClient()}>
      <MemoryRouter initialEntries={[url]}>
        <PolityPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('the budget screen', () => {
  beforeEach(() => {
    apiClient.GET.mockReset();
  });

  it('adds nothing to a run without a budget, even from a link to it', async () => {
    open('/polity?view=budget', runOverview('aaaa'));
    expect(await screen.findByTestId('polity-run-facts')).toBeInTheDocument();
    expect(screen.queryByTestId('polity-view-budget')).not.toBeInTheDocument();
    expect(screen.queryByTestId('polity-budget')).not.toBeInTheDocument();
    expect(screen.queryByTestId('polity-bankruptcy')).not.toBeInTheDocument();
    expect(screen.getByTestId('polity-timeline')).toBeInTheDocument();
  });

  it('says a bankrupt run ended, instead of calling it unfinished', async () => {
    const timeline = [{ tick: 12, event_type: 'society_ended', details: {} }];
    open('/polity', runOverview('aaaa', { budget, timeline }), 'bankruptcy');
    expect(await screen.findByTestId('polity-bankruptcy')).toHaveTextContent(
      'The state went bankrupt at the end of year 4: it owed 5.01 years of budget, more than the 5 years of budget it can carry.'
    );
    expect(screen.getByTestId('polity-fact-status')).toHaveTextContent('State bankrupt');
    expect(screen.getByTestId('polity-run-picker')).toHaveTextContent('State bankrupt');
    expect(screen.getByTestId('polity-run-picker')).not.toHaveTextContent('unfinished');
    expect(screen.getByTestId('polity-view-budget')).toBeInTheDocument();
    expect(screen.getByTestId('timeline-legend-bankrupt')).toBeInTheDocument();
    expect(screen.getByTestId('timeline-events-society')).toHaveTextContent(
      'the state goes bankrupt'
    );
  });

  it('tells each year’s vote, what it cut or raised and where the books closed', async () => {
    open('/polity?view=budget', runOverview('aaaa', { budget }), 'bankruptcy');
    const year = async (n: number) => screen.findByTestId(`polity-budget-year-${n}`);
    expect(await year(1)).toHaveTextContent('No budget was voted');
    expect(await year(2)).toHaveTextContent('Passed, 6 seats to 4. Drafted by the president.');
    expect(await year(2)).toHaveTextContent('Cut: welfare 50 → 40');
    expect(await year(2)).toHaveTextContent('Raised: taxation 50 → 60');
    expect(await year(2)).toHaveTextContent(
      'Surplus that year: 8%. Debt: savings of 0.3 years of budget.'
    );
    expect(await year(3)).toHaveTextContent('Not passed, 4 seats to 6: last year’s budget carries');
    expect(await year(3)).toHaveTextContent('Would have cut: welfare');
    expect(await year(3)).toHaveTextContent('Drafted by the government');
    expect(await year(4)).toHaveTextContent('Blocked by the president');
    expect(await year(4)).toHaveTextContent('It changed nothing.');
    expect(await year(4)).toHaveTextContent('1% of a budget');
    expect(screen.getByTestId('polity-budget-passed')).toHaveTextContent('1 of 3');
    expect(screen.getByTestId('polity-budget-final-interest')).toHaveTextContent('2%');
    expect(screen.getByTestId('polity-budget-final-debt')).toHaveTextContent('5.2 years of budget');
    expect(screen.getByTestId('polity-budget-debt')).toBeInTheDocument();
    expect(screen.getByTestId('polity-budget-money')).toBeInTheDocument();
    expect(screen.getByTestId('polity-budget-line-10')).toBeInTheDocument();
  });
});
