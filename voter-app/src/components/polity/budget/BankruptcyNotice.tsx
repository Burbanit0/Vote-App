import React from 'react';
import type { components } from '../../../api/types.gen';
import { useBudgetText } from './useBudgetText';

/** Said above every view of a run that the budget ended. Its own file: it needs no chart. */
const BankruptcyNotice: React.FC<{ ending: components['schemas']['PolityEnding'] }> = ({
  ending,
}) => {
  const { t, debt } = useBudgetText();
  return (
    <p
      data-testid="polity-bankruptcy"
      className="rounded-2xl border-2 border-destructive px-4 py-3 text-base font-semibold"
    >
      {t('budget.bankruptcy', {
        year: ending.year,
        // rounded up: a debt just over the ceiling must not print as the ceiling
        debt: debt(Math.ceil(ending.debt * 100) / 100),
        ceiling: debt(ending.ceiling),
        interpolation: { escapeValue: false },
      })}
    </p>
  );
};

export default BankruptcyNotice;
