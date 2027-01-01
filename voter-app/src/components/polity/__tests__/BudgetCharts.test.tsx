import React from 'react';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import BudgetView from '../budget/BudgetView';
import type { PolityBudget } from '../../../lib/polity/budget';

// Recharts draws nothing in jsdom, which has no layout: give each chart a size, so its axes and
// tooltips are the real ones.
vi.mock('recharts', async (importOriginal) => ({
  ...(await importOriginal<typeof import('recharts')>()),
  ResponsiveContainer: ({
    children,
    height,
  }: {
    children: React.ReactElement<{ width: number; height: number }>;
    height: number;
  }) => React.cloneElement(children, { width: 600, height }),
}));

const books = (year: number, debt: number, spending: number, interest = 0) => ({
  tick: year * 4,
  year,
  spending,
  revenue: 1,
  interest,
  debt,
  levels: [0.25, 0.6, 0.5, 0.5, 0.5, 0.5],
});
const vote = (year: number, overridden = false) => ({
  tick: (year - 1) * 4,
  year,
  agenda_setter: 'president' as const,
  yes_seats: 7,
  no_seats: 3,
  passed: true,
  blocked: false,
  overridden,
  moves: [],
});
// A year of surplus, then one of deficit with interest.
const budget: PolityBudget = {
  lines: [0, 1, 2, 3, 4, 10],
  ceiling: 5,
  books: [books(0, 0, 1), books(1, -0.1, 0.9), books(2, 0.12, 1.2, 0.02)],
  votes: [vote(2, true), vote(3)],
};

/** Moves the pointer across a chart and returns what its tooltip says there, once it shows `year`. */
async function hover(testId: string, x: number, year: number): Promise<string> {
  const chart = screen.getByTestId(testId);
  const wrapper = chart.querySelector('.recharts-wrapper')!;
  fireEvent.mouseMove(wrapper, { clientX: x, clientY: 40 });
  let said = '';
  await waitFor(() => {
    said = chart.querySelector('.recharts-tooltip-wrapper')?.textContent ?? '';
    expect(said).toContain(`Year ${year}`);
  });
  return said;
}

const ticks = (testId: string) =>
  [...screen.getByTestId(testId).querySelectorAll('.recharts-cartesian-axis-tick-value')].map(
    (tick) => tick.textContent
  );

describe('the budget’s charts', () => {
  it('put the debt, the money and each line on their own scales', () => {
    render(<BudgetView budget={budget} />);
    // whole years of budget, from below the savings to the bankruptcy line
    expect(ticks('polity-budget-debt')).toEqual(expect.arrayContaining(['-1', '5']));
    expect(ticks('polity-budget-money').some((tick) => tick?.endsWith('%'))).toBe(true);
    expect(ticks('polity-budget-line-0')).toEqual(expect.arrayContaining(['0', '50', '100']));
    expect(screen.getByTestId('polity-budget-debt')).toHaveTextContent(
      'bankrupt above 5 years of budget'
    );
  });

  it('say the year, and whether it is savings, a surplus or a deficit, under the pointer', async () => {
    render(<BudgetView budget={budget} />);
    const debtEnd = await hover('polity-budget-debt', 590, 2);
    expect(debtEnd).toContain('0.12 years of budget');

    const surplus = await hover('polity-budget-money', 60, 1);
    expect(surplus).toContain('Surplus');
    const deficit = await hover('polity-budget-money', 590, 2);
    expect(deficit).toContain('Deficit');
    expect(deficit).toContain('Interest on the debt');
    expect(deficit).toContain('2%');

    const line = await hover('polity-budget-line-0', 590, 2);
    expect(line).toContain('taxation');
    expect(line).toContain('25');
  });

  it('draw no bankruptcy line for a run whose settings do not say where it is', () => {
    render(<BudgetView budget={{ ...budget, ceiling: null }} />);
    expect(screen.getByTestId('polity-budget-debt')).not.toHaveTextContent('bankrupt above');
  });

  it('say when the president’s block was overridden, and when a year never closed', () => {
    render(<BudgetView budget={budget} />);
    const second = screen.getByTestId('polity-budget-year-2');
    expect(second).toHaveTextContent('Passed over the president’s block, 7 seats to 3.');
    const third = within(screen.getByTestId('polity-budget-year-3'));
    expect(third.getByTestId('polity-budget-outcome')).toHaveTextContent('Passed, 7 seats to 3.');
    expect(screen.getByTestId('polity-budget-year-3')).toHaveTextContent(
      'The run stopped before this year closed.'
    );
  });

  it('say there is no debt rather than zero years of it', () => {
    render(<BudgetView budget={{ ...budget, books: budget.books.slice(0, 1) }} />);
    expect(screen.getByTestId('polity-budget-final-debt')).toHaveTextContent('no debt');
  });
});
