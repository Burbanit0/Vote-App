import React from 'react';
import { useTranslation } from 'react-i18next';
import { cn } from '@/lib/utils';
import type { Presidency } from '../../../lib/polity/live';
import type { LiveNames } from './useLiveNames';

const FOLD = 'polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 0 100%)';
/** The shortest term still gets the room its name needs. */
const MIN_LENGTH = 11;

/** A term's legitimacy: where it started and ended, and the way between, in the gauge's colour. */
const Legitimacy: React.FC<{
  term: Presidency;
  range: readonly [number, number];
  tick: number | null;
}> = ({ term, range: [first, last], tick }) => {
  const { t } = useTranslation('polity');
  return (
    <span data-testid="live-term-legitimacy" className="mt-1.5 flex flex-col">
      <span className="text-[13px] text-muted-foreground">{t('live.legitimacy')}</span>
      <span className="font-mono text-lg leading-tight font-semibold whitespace-nowrap">
        <span aria-hidden>
          {first} <span className="text-muted-foreground">→</span> {last}
        </span>
        <span className="sr-only">{t('live.termLegitimacy', { first, last })}</span>
      </span>
      <span aria-hidden className="relative mt-1.5 block border-b-2 border-foreground/40">
        <svg viewBox="0 0 100 42" preserveAspectRatio="none" className="block h-12 w-full">
          <path d={`${term.path} L100,42 L0,42 Z`} className="fill-primary/25" />
          <path
            d={term.path}
            vectorEffect="non-scaling-stroke"
            className="fill-none stroke-primary"
            strokeWidth={3}
          />
        </svg>
        {/* Not while the office is empty, after the term. */}
        {tick !== null && tick < term.start + term.length && (
          <span
            data-testid="live-term-now"
            className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-foreground"
            style={{ left: `${(100 * (tick - term.start)) / Math.max(term.length - 1, 1)}%` }}
          />
        )}
      </span>
    </span>
  );
};

/** Every presidency as a ballot slip, as wide as it lasted, with its legitimacy drawn on it. */
const Presidencies: React.FC<{
  terms: readonly Presidency[];
  current: number;
  /** The quarter shown, marked on the current presidency. */
  tick: number;
  names: LiveNames;
  onPick: (tick: number) => void;
}> = ({ terms, current, tick, names, onPick }) => {
  const { t } = useTranslation('polity');
  return (
    <section aria-labelledby="live-terms" className="flex flex-col gap-3.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 id="live-terms" className="font-display text-[38px] leading-none font-extrabold">
          {t('live.terms', { count: terms.length })}
        </h2>
        <p className="text-muted-foreground">{t('live.termsHint')}</p>
      </div>
      {/* Positioned, so that it also clips the slips' screen-reader text, which is absolute. */}
      <div className="relative overflow-x-auto p-1">
        <div className="flex gap-2.5">
          {terms.map((term, i) => (
            <button
              key={term.start}
              type="button"
              data-testid="live-term"
              aria-pressed={i === current}
              onClick={() => onPick(term.start)}
              className="group min-w-[8.25rem] text-left"
              style={{ flex: `${Math.max(term.length, MIN_LENGTH)} 1 0` }}
            >
              <span
                className={cn(
                  'flex flex-col gap-1 border-b-[5px] px-3 pt-3 pb-2.5 transition-[background-color,border-color,transform] duration-[240ms] motion-safe:group-hover:-translate-y-1',
                  i === current ? 'border-primary bg-card' : 'border-border bg-muted'
                )}
                style={{ clipPath: FOLD }}
              >
                <span className="font-display text-[25px] leading-none font-extrabold">
                  {names.president(term)}
                </span>
                <span className="text-sm whitespace-nowrap text-muted-foreground">
                  {t(term.from.year === term.to.year ? 'live.termYear' : 'live.termYears', {
                    from: term.from.year,
                    to: term.to.year,
                  })}
                </span>
                <span className="inline-flex items-center gap-1.5 text-sm">
                  <span
                    aria-hidden
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ background: names.color(term.party) }}
                  />
                  {names.party(term.party)}
                </span>
                {term.legitimacy && (
                  <Legitimacy
                    term={term}
                    range={term.legitimacy}
                    tick={i === current ? tick : null}
                  />
                )}
              </span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Presidencies;
