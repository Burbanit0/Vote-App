import React from 'react';
import { applied, type PolityBudget } from '../../../lib/polity/budget';
import { DebtChart, DeficitChart, LineCharts } from './BudgetCharts';
import BudgetYears from './BudgetYears';
import { useBudgetText } from './useBudgetText';

/** A run's money (ADR-053): where it ended, its curves, and each year's vote. */

const Tile: React.FC<{ testId: string; label: string; value: string }> = ({
  testId,
  label,
  value,
}) => (
  <div className="flex flex-col gap-1.5">
    <dt className="text-sm font-semibold text-muted-foreground">{label}</dt>
    <dd data-testid={testId} className="font-display text-[28px] leading-none font-extrabold">
      {value}
    </dd>
  </div>
);

const BudgetView: React.FC<{ budget: PolityBudget }> = ({ budget }) => {
  const { t, percent, debt } = useBudgetText();
  const last = budget.books[budget.books.length - 1];
  return (
    <div data-testid="polity-budget" className="flex flex-col gap-6">
      <p className="max-w-3xl text-sm text-muted-foreground">{t('budget.intro')}</p>
      <dl className="flex flex-wrap gap-x-12 gap-y-5">
        <Tile
          testId="polity-budget-final-debt"
          label={t('budget.debtAtEnd', { year: last.year })}
          value={debt(last.debt)}
        />
        <Tile
          testId="polity-budget-final-interest"
          label={t('budget.interestAtEnd', { year: last.year })}
          value={percent(last.interest)}
        />
        <Tile
          testId="polity-budget-passed"
          label={t('budget.passedLabel')}
          value={t('budget.passedValue', {
            passed: budget.votes.filter(applied).length,
            total: budget.votes.length,
          })}
        />
      </dl>
      <div className="grid gap-6 lg:grid-cols-2">
        <DebtChart budget={budget} />
        <DeficitChart budget={budget} />
      </div>
      <LineCharts budget={budget} />
      <BudgetYears budget={budget} />
    </div>
  );
};

export default BudgetView;
