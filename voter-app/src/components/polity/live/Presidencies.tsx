import React from 'react';
import { useTranslation } from 'react-i18next';
import { cn } from '@/lib/utils';
import type { Presidency } from '../../../lib/polity/live';
import type { LiveNames } from './useLiveNames';

const FOLD = 'polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 0 100%)';
/** The shortest term still gets the room its name needs. */
const MIN_LENGTH = 11;

/** Every presidency as a ballot slip, as wide as it lasted, with its legitimacy drawn on it. */
const Presidencies: React.FC<{
  terms: readonly Presidency[];
  current: number;
  names: LiveNames;
  onPick: (tick: number) => void;
}> = ({ terms, current, names, onPick }) => {
  const { t } = useTranslation('polity');
  return (
    <section aria-labelledby="live-terms" className="flex flex-col gap-3.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 id="live-terms" className="font-display text-[38px] leading-none font-extrabold">
          {t('live.terms', { count: terms.length })}
        </h2>
        <p className="text-muted-foreground">{t('live.termsHint')}</p>
      </div>
      <div className="overflow-x-auto p-1">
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
                <svg
                  viewBox="0 0 100 44"
                  preserveAspectRatio="none"
                  aria-hidden="true"
                  className="block h-[52px] w-full"
                >
                  <path
                    d={term.path}
                    vectorEffect="non-scaling-stroke"
                    className="fill-none stroke-foreground"
                    strokeWidth={2.5}
                  />
                </svg>
                <span className="inline-flex items-center gap-1.5 text-sm">
                  <span
                    aria-hidden
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ background: names.color(term.party) }}
                  />
                  {names.party(term.party)}
                </span>
              </span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Presidencies;
