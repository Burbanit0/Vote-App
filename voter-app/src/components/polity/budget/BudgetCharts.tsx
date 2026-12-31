import React from 'react';
import {
  Area,
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { useChartTheme } from '../../../hooks/useChartTheme';
import { deficitOf, type PolityBudget } from '../../../lib/polity/budget';
import { mapColors } from '../../../lib/polity/mapScene';
import { useBudgetText } from './useBudgetText';

// The budget's curves, one question each: how much is owed, what each year added, and where
// taxes and each spending line stood. One y axis per chart.

function useBudgetChart() {
  const theme = useChartTheme();
  const text = useBudgetText();
  return {
    text,
    theme,
    colors: mapColors(theme.isDark),
    axis: { stroke: theme.tickFill, fontSize: 11, tickLine: false },
    tooltip: {
      contentStyle: theme.tooltipStyle,
      labelFormatter: (year: React.ReactNode) => text.t('budget.year', { year }),
    },
  };
}

const Figure: React.FC<{
  testId: string;
  title: string;
  help: string;
  children: React.ReactNode;
}> = ({ testId, title, help, children }) => (
  <figure data-testid={testId} className="min-w-0 rounded-2xl border border-border bg-card p-4">
    <figcaption className="mb-3">
      <span className="block font-display text-[22px] leading-none font-extrabold">{title}</span>
      <span className="mt-1.5 block text-sm text-muted-foreground">{help}</span>
    </figcaption>
    {children}
  </figure>
);

/** The debt at each year's close, with the line above which the state is bankrupt. */
export const DebtChart: React.FC<{ budget: PolityBudget }> = ({ budget }) => {
  const { text, theme, colors, axis, tooltip } = useBudgetChart();
  const { t } = text;
  const data = budget.books.map(({ year, debt }) => ({ year, debt }));
  const debts = data.map((d) => d.debt);
  const ceiling = budget.ceiling ?? null;
  return (
    <Figure testId="polity-budget-debt" title={t('budget.debtTitle')} help={t('budget.debtHelp')}>
      <ResponsiveContainer width="100%" height={240}>
        <ComposedChart data={data} margin={{ top: 8, right: 8, left: -16 }}>
          <CartesianGrid stroke={theme.gridStroke} vertical={false} />
          <XAxis dataKey="year" {...axis} />
          <YAxis
            domain={[
              Math.floor(Math.min(0, ...debts)),
              Math.ceil(Math.max(ceiling ?? 1, ...debts)),
            ]}
            allowDecimals={false}
            tickFormatter={(v: number) => text.number(v)}
            {...axis}
          />
          <Tooltip {...tooltip} formatter={(v) => [text.debt(Number(v)), t('budget.debt')]} />
          <ReferenceLine y={0} stroke={theme.tickFill} />
          {ceiling !== null && (
            <ReferenceLine
              y={ceiling}
              stroke={theme.tickFill}
              strokeDasharray="6 4"
              strokeWidth={1.5}
              label={{
                value: t('budget.ceiling', { debt: text.debt(ceiling) }),
                position: 'insideTopLeft',
                fill: theme.tickFill,
                fontSize: 11,
              }}
            />
          )}
          <Area
            dataKey="debt"
            stroke={colors.blue}
            strokeWidth={2}
            fill={colors.blue}
            fillOpacity={0.1}
            dot={false}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </Figure>
  );
};

/** Each year's deficit or surplus as a bar, and the interest inside it as a line. */
export const DeficitChart: React.FC<{ budget: PolityBudget }> = ({ budget }) => {
  const { text, theme, colors, axis, tooltip } = useBudgetChart();
  const { t } = text;
  const data = budget.books
    .filter((b) => b.year > 0)
    .map((b) => ({ year: b.year, deficit: deficitOf(b), interest: b.interest }));
  const key = [
    ['deficit', colors.vermillion, 'h-3 w-3'],
    ['surplus', colors.blue, 'h-3 w-3'],
    ['interest', colors.black, 'h-0.5 w-4'],
  ] as const;
  return (
    <Figure
      testId="polity-budget-money"
      title={t('budget.moneyTitle')}
      help={t('budget.moneyHelp')}
    >
      <ResponsiveContainer width="100%" height={220}>
        <ComposedChart data={data} margin={{ top: 8, right: 8, left: -8 }}>
          <CartesianGrid stroke={theme.gridStroke} vertical={false} />
          <XAxis dataKey="year" {...axis} />
          <YAxis tickFormatter={(v: number) => text.percent(v)} {...axis} />
          <Tooltip
            {...tooltip}
            formatter={(v, name) => [
              text.percent(Number(v)),
              name === 'interest'
                ? t('budget.interest')
                : t(Number(v) < 0 ? 'budget.surplus' : 'budget.deficit'),
            ]}
          />
          <ReferenceLine y={0} stroke={theme.tickFill} />
          <Bar dataKey="deficit" maxBarSize={24} isAnimationActive={false}>
            {data.map((d) => (
              <Cell key={d.year} fill={d.deficit < 0 ? colors.blue : colors.vermillion} />
            ))}
          </Bar>
          <Line
            dataKey="interest"
            stroke={colors.black}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
          />
        </ComposedChart>
      </ResponsiveContainer>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {key.map(([name, color, shape]) => (
          <li key={name} className="flex items-center gap-1.5">
            <span aria-hidden="true" className={shape} style={{ backgroundColor: color }} />
            {t(`budget.${name}`)}
          </li>
        ))}
      </ul>
    </Figure>
  );
};

/** Taxation and the five spending lines, one small chart each, on the same 0-100 scale. */
export const LineCharts: React.FC<{ budget: PolityBudget }> = ({ budget }) => {
  const { text, theme, colors, axis, tooltip } = useBudgetChart();
  const { t } = text;
  return (
    <Figure
      testId="polity-budget-lines"
      title={t('budget.linesTitle')}
      help={t('budget.linesHelp')}
    >
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
        {budget.lines.map((issue, i) => {
          const data = budget.books.map((b) => ({ year: b.year, level: b.levels[i] }));
          return (
            <div key={issue} data-testid={`polity-budget-line-${issue}`} className="min-w-0">
              <h3 className="text-sm font-bold first-letter:uppercase">{text.line(issue)}</h3>
              <p className="text-xs text-muted-foreground tabular-nums">
                {t('budget.lineMoved', {
                  start: text.level(data[0].level),
                  now: text.level(data[data.length - 1].level),
                })}
              </p>
              <ResponsiveContainer width="100%" height={100}>
                <LineChart data={data} margin={{ top: 6, right: 8, left: -32 }}>
                  <CartesianGrid stroke={theme.gridStroke} vertical={false} />
                  <XAxis dataKey="year" {...axis} />
                  <YAxis
                    domain={[0, 1]}
                    ticks={[0, 0.5, 1]}
                    tickFormatter={(v: number) => text.level(v)}
                    {...axis}
                  />
                  <Tooltip
                    {...tooltip}
                    formatter={(v) => [text.level(Number(v)), text.line(issue)]}
                  />
                  <Line
                    dataKey="level"
                    stroke={colors.blue}
                    strokeWidth={2}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
              <p className="text-xs text-muted-foreground">
                {t('budget.poles', {
                  low: t(`record.issues.i${issue}.low`),
                  high: t(`record.issues.i${issue}.high`),
                  interpolation: { escapeValue: false },
                })}
              </p>
            </div>
          );
        })}
      </div>
    </Figure>
  );
};
