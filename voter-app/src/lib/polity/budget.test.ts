import { applied, budgetYears, deficitOf, type BudgetVote, type PolityBudget } from './budget';

const books = (year: number) => ({
  tick: year * 4,
  year,
  spending: 1.1,
  revenue: 1,
  interest: 0.02,
  debt: 0.1,
  levels: [],
});
const vote = (year: number, passed: boolean, blocked = false): BudgetVote => ({
  tick: (year - 1) * 4,
  year,
  agenda_setter: 'president',
  yes_seats: 1,
  no_seats: 0,
  passed,
  blocked,
  overridden: false,
  moves: [],
});

describe('budgetYears', () => {
  const budget: PolityBudget = {
    lines: [0],
    books: [books(0), books(1), books(2)],
    votes: [vote(2, true), vote(3, false)],
  };

  it('puts each year with its vote and its books, and leaves the opening out', () => {
    const years = budgetYears(budget);
    expect(years.map((y) => y.year)).toEqual([1, 2, 3]);
    expect(years[0].vote).toBeUndefined();
    expect(years[1].vote?.passed).toBe(true);
    // the run stopped before year 3 closed
    expect(years[2].books).toBeUndefined();
  });

  it('counts the deficit with its interest, and a blocked budget as not applied', () => {
    expect(deficitOf(books(1))).toBeCloseTo(0.12);
    expect(applied(vote(1, true))).toBe(true);
    expect(applied(vote(1, true, true))).toBe(false);
    expect(applied(vote(1, false))).toBe(false);
  });
});
