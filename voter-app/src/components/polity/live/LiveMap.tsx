import React from 'react';
import { useTranslation } from 'react-i18next';
import {
  LIVE_HEIGHT,
  LIVE_WIDTH,
  waveDelay,
  type LiveCitizen,
  type Point,
} from '../../../lib/polity/live';

// The public page's map. Every citizen is one circle for the whole visit, so CSS does the
// moving (tailwind.css, `live-*`): they glide to where they stand each year, turn into a
// ring when they take to the streets, and an election colours them in a wave that spreads
// from the winner. Reduced motion shows each quarter at once.

const place = ([x, y]: Point): React.CSSProperties => ({ transform: `translate(${x}px, ${y}px)` });

interface LiveMapProps {
  citizens: readonly LiveCitizen[];
  /** By citizen: whether they are in the streets. */
  streets: ReadonlySet<number>;
  color: (party: number | null) => string;
  /** The citizen in office, with what the map calls them; null while the office is empty. */
  president: { id: number; name: string } | null;
  /** The presidency an election has just opened, by its place in the run; null otherwise. */
  won: number | null;
}

const LiveMap: React.FC<LiveMapProps> = ({ citizens, streets, color, president, won }) => {
  const { t } = useTranslation('polity');
  const holder = president && citizens[president.id];
  // Two names for one wave: going from one election to the next one starts it again.
  const wave = won === null ? '' : ` live-wave-${won % 2}`;
  return (
    <svg
      viewBox={`0 0 ${LIVE_WIDTH} ${LIVE_HEIGHT}`}
      role="img"
      aria-label={t('live.map', { count: citizens.length })}
      data-testid="live-map"
      className="block h-auto w-full rounded-[10px] border border-border bg-card"
    >
      {citizens.map((citizen, id) => (
        <circle
          key={id}
          data-streets={streets.has(id) || undefined}
          className={`live-dot${wave}`}
          style={{
            ...place(citizen.at),
            color: color(citizen.party),
            animationDelay: holder ? `${waveDelay(citizen.at, holder.at)}ms` : undefined,
          }}
        />
      ))}
      {president && holder && (
        // Keyed: a new president appears where they stand, they do not fly in from the last one.
        <g
          key={president.id}
          data-testid="live-president"
          className="live-mark"
          style={place(holder.at)}
        >
          <g className="live-slip">
            <path
              d="M-15 -20H7L15 -12V20H-15Z"
              className="fill-card stroke-foreground"
              strokeWidth={3}
            />
            <path
              d="M-8 -2H8M-8 7H4"
              style={{ stroke: color(holder.party) }}
              strokeWidth={4}
              strokeLinecap="round"
            />
            <text y={46} className="live-name fill-foreground stroke-card">
              {president.name}
            </text>
          </g>
        </g>
      )}
    </svg>
  );
};

export default LiveMap;
