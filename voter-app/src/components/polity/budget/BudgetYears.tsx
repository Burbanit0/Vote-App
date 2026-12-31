import React from 'react';
import {
  applied,
  budgetYears,
  deficitOf,
  type BudgetBooks,
  type BudgetVote,
  type BudgetYear,
  type PolityBudget,
} from '../../../lib/polity/budget';
import { useBudgetText } from './useBudgetText';

// Year by year: what the assembly did with the budget, what that changed, and where the books
// closed. It is also the charts' figures in words.

const outcomeKey = (vote: BudgetVote): string => {
  if (vote.blocked) return 'budget.voteBlocked';
  if (!vote.passed) return 'budget.voteFailed';
  return vote.overridden ? 'budget.voteOverridden' : 'budget.votePassed';
};

/** The lines a budget raised or cut; "would have" when it was not applied. */
const Moves: React.FC<{ vote: BudgetVote }> = ({ vote }) => {
  const { t, line, level } = useBudgetText();
  // a move too small to show would read "62.3 → 62.3"
  const shown = vote.moves.filter((m) => level(m.before) !== level(m.after));
  if (shown.length === 0) return <p>{t('budget.noChange')}</p>;
  const sides = [
    [applied(vote) ? 'budget.cut' : 'budget.wouldCut', shown.filter((m) => m.after < m.before)],
    [
      applied(vote) ? 'budget.raised' : 'budget.wouldRaise',
      shown.filter((m) => m.after > m.before),
    ],
  ] as const;
  return (
    <>
      {sides.map(
        ([label, moves]) =>
          moves.length > 0 && (
            <p key={label}>
              <span className="font-bold">{t(label)}</span>{' '}
              {moves
                .map((m) => `${line(m.issue)} ${level(m.before)} → ${level(m.after)}`)
                .join(' · ')}
            </p>
          )
      )}
    </>
  );
};

const Closing: React.FC<{ books?: BudgetBooks }> = ({ books }) => {
  const { t, percent, debt } = useBudgetText();
  if (!books) return <p className="text-muted-foreground">{t('budget.notClosed')}</p>;
  const deficit = deficitOf(books);
  return (
    <p className="text-muted-foreground tabular-nums">
      {t(deficit < 0 ? 'budget.closedSurplus' : 'budget.closedDeficit', {
        value: percent(Math.abs(deficit)),
        debt: debt(books.debt),
        interpolation: { escapeValue: false },
      })}
    </p>
  );
};

const Year: React.FC<BudgetYear> = ({ year, vote, books }) => {
  const { t, percent } = useBudgetText();
  return (
    <li
      data-testid={`polity-budget-year-${year}`}
      className="grid gap-x-4 gap-y-1 border-t border-border py-3 text-sm sm:grid-cols-[5rem_minmax(0,1fr)]"
    >
      <h3 className="font-bold">{t('budget.year', { year })}</h3>
      <div className="flex min-w-0 flex-col gap-1">
        {vote ? (
          <>
            <p data-testid="polity-budget-outcome">
              <span className={applied(vote) ? 'font-bold' : 'font-bold text-destructive'}>
                {t(outcomeKey(vote), { yes: vote.yes_seats, no: vote.no_seats })}
              </span>{' '}
              <span className="text-muted-foreground">
                {t(
                  vote.agenda_setter === 'president' ? 'budget.byPresident' : 'budget.byGovernment'
                )}
              </span>
            </p>
            <Moves vote={vote} />
            {vote.unmet != null && <p>{t('budget.unmet', { value: percent(vote.unmet) })}</p>}
          </>
        ) : (
          <p data-testid="polity-budget-outcome">{t('budget.noVote')}</p>
        )}
        <Closing books={books} />
      </div>
    </li>
  );
};

const BudgetYears: React.FC<{ budget: PolityBudget }> = ({ budget }) => {
  const { t } = useBudgetText();
  return (
    <section
      data-testid="polity-budget-years"
      className="rounded-2xl border border-border bg-card p-4"
    >
      <h2 className="mb-1.5 font-display text-[22px] leading-none font-extrabold">
        {t('budget.yearsTitle')}
      </h2>
      <p className="mb-3 text-sm text-muted-foreground">{t('budget.yearsHelp')}</p>
      <ol>
        {budgetYears(budget).map((row) => (
          <Year key={row.year} {...row} />
        ))}
      </ol>
    </section>
  );
};

export default BudgetYears;
