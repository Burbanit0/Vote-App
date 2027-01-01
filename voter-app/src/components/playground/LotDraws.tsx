import React from 'react';
import { useTranslation } from 'react-i18next';
import { drawsByRule, lotParams, type LotDraw } from '../../lib/lotDraws';
import { listNames } from '../../lib/listNames';
import type { Rule } from '../../lib/playgroundVoting';

/** One sentence per draw by lot behind what is shown; nothing when there was none. */
const LotDraws: React.FC<{ draws?: LotDraw[]; className?: string; suffix?: string }> = ({
  draws = [],
  className = 'm-0',
  suffix,
}) => {
  const { t } = useTranslation('playground');
  return (
    <>
      {draws.map((d) => (
        <p
          key={`${d.place}-${d.tied.join('-')}-${d.picked}`}
          data-testid="lot-draw"
          data-place={d.place}
          className={className}
        >
          {/* Names are text, not HTML: React escapes them, so i18next must not. */}
          {t(`lot.${d.place}`, { ...lotParams(d), interpolation: { escapeValue: false } })}
          {suffix && ` (${suffix})`}
        </p>
      ))}
    </>
  );
};

/** The draws behind other methods' winners, each followed by the methods it decided. `R` is a
 * client rule, or an API response's method id. */
export const OtherLotDraws = <R extends string = Rule>({
  rules,
  lots,
  told,
  labels,
  className,
  shown,
}: {
  rules: readonly R[];
  lots: Partial<Record<R, LotDraw[] | null>>;
  told?: readonly LotDraw[];
  labels: Record<R, string>;
  className: string;
  /** How many method names a sentence lists before "+N" (`listNames`' 3 by default). */
  shown?: number;
}): React.ReactElement => (
  <>
    {drawsByRule(rules, lots, told).map(({ key, draw, rules: decided }) => (
      <LotDraws
        key={key}
        draws={[draw]}
        suffix={listNames(
          decided.map((r) => labels[r]),
          shown
        )}
        className={className}
      />
    ))}
  </>
);

/** `OtherLotDraws` for an API answer's methods, listed by their ids. These tables mark no row
 * as drawn, so a sentence names every method its draw decided. */
export const MethodLotDraws: React.FC<{
  lots: Partial<Record<string, LotDraw[] | null>>;
  className?: string;
}> = ({ lots, className = 'm-0' }) => {
  const ids = Object.keys(lots);
  return (
    <OtherLotDraws
      rules={ids}
      lots={lots}
      labels={Object.fromEntries(ids.map((id) => [id, id]))}
      className={className}
      shown={ids.length}
    />
  );
};

export default LotDraws;
