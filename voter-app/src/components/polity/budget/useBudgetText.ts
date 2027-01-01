import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';

/** The budget's figures in the reader's words and number format. */
export function useBudgetText() {
  const { t, i18n } = useTranslation('polity');
  const { language } = i18n;
  return useMemo(() => {
    const number = (value: number, digits = 2) =>
      value.toLocaleString(language, { maximumFractionDigits: digits });
    const percent = (value: number) =>
      value.toLocaleString(language, { style: 'percent', maximumFractionDigits: 1 });
    /** Money owed or saved, in years of budget. */
    const debt = (value: number) => {
      if (Math.abs(value) < 0.005) return t('budget.noDebt');
      const count = Math.round(Math.abs(value) * 100) / 100;
      return t(value < 0 ? 'budget.savings' : 'budget.years', { count, value: number(count) });
    };
    // Every line's issue has a name, whether or not the run had agents.
    const line = (issue: number) => t(`record.issues.i${issue}.name`);
    /** A line's level, shown from 0 to 100. */
    const level = (value: number) => number(value * 100, 1);
    return { t, number, percent, debt, line, level };
  }, [t, language]);
}
