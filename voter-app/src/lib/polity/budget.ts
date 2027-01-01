/**
 * lib/polity/budget.ts — the budget screen's figures, pure.
 *
 * The journal holds each year's books (in years of the run's starting budget) and each year's
 * vote; this puts them side by side, a year at a time.
 */
import type { components } from '../../api/types.gen';

export type PolityBudget = components['schemas']['PolityBudget'];
export type BudgetBooks = components['schemas']['PolityBudgetBooks'];
export type BudgetVote = components['schemas']['PolityBudgetVote'];

export interface BudgetYear {
  year: number;
  /** Absent when no budget was voted that year. */
  vote?: BudgetVote;
  /** Absent when the run stopped before the year closed. */
  books?: BudgetBooks;
}

/** Every year of the run, from the first; the opening books (year 0) are not a year. */
export function budgetYears({ books, votes }: PolityBudget): BudgetYear[] {
  const last = Math.max(0, ...books.map((b) => b.year), ...votes.map((v) => v.year));
  return Array.from({ length: last }, (_, i) => ({
    year: i + 1,
    vote: votes.find((v) => v.year === i + 1),
    books: books.find((b) => b.year === i + 1),
  }));
}

/** What was spent beyond what came in, interest included; below 0, a surplus. */
export const deficitOf = (books: BudgetBooks): number =>
  books.spending - books.revenue + books.interest;

/** A budget changed the lines only if the assembly passed it and the president did not block it. */
export const applied = (vote: BudgetVote): boolean => vote.passed && !vote.blocked;
