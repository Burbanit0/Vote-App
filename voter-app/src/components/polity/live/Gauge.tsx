import React from 'react';

const DIGITS = '0123456789';

/** A whole number whose digits roll to the next one, as on a counter. */
const RollingNumber: React.FC<{ value: number }> = ({ value }) => (
  <span className="font-mono text-[22px] leading-[1.1] font-semibold">
    <span className="sr-only">{value}</span>
    <span aria-hidden className="inline-flex">
      {/* From the units up, so a digit keeps its column when the number gains or loses one. */}
      {[...String(value)].map((digit, i, all) => (
        <span key={all.length - i} className="block h-[1.1em] overflow-hidden">
          <span
            className="live-roll flex flex-col"
            style={{ transform: `translateY(${-1.1 * Number(digit)}em)` }}
          >
            {[...DIGITS].map((n) => (
              <span key={n} className="block h-[1.1em] shrink-0">
                {n}
              </span>
            ))}
          </span>
        </span>
      ))}
    </span>
  </span>
);

/** One of the page's two figures, out of 100: its name, its value, a bar, and what it means. */
export const Gauge: React.FC<{
  testId: string;
  label: string;
  help: string;
  value: number;
  bar: string;
}> = ({ testId, label, help, value, bar }) => (
  <div data-testid={testId} className="flex flex-col gap-1.5">
    <p className="flex items-baseline justify-between gap-4">
      <span className="font-bold">{label}</span>
      <RollingNumber value={value} />
    </p>
    <div aria-hidden className="h-2.5 overflow-hidden rounded-full bg-envelope">
      <div className={`live-fill h-full ${bar}`} style={{ width: `${value}%` }} />
    </div>
    <p className="text-[15px] text-muted-foreground">{help}</p>
  </div>
);
