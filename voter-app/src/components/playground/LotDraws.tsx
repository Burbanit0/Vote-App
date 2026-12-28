import React from 'react';
import { useTranslation } from 'react-i18next';
import { lotParams, type LotDraw } from '../../lib/lotDraws';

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

export default LotDraws;
