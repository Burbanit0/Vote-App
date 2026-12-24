import React, { useMemo } from 'react';
import { pointer } from 'd3';
import { Maximize, ZoomIn, ZoomOut } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { directionOf, makeHitTester, nearestInDirection } from '../../../lib/polity/hitTest';
import {
  LIVE_HEIGHT,
  LIVE_WIDTH,
  waveDelay,
  type LiveCitizen,
  type Point,
} from '../../../lib/polity/live';
import { useMapZoom } from './useMapZoom';

// The public page's map. Every citizen is one circle for the whole visit, so CSS does the
// moving (tailwind.css, `live-*`): they glide to where they stand each year, turn into a
// ring when they take to the streets, and an election colours them in a wave that spreads
// from the winner. Reduced motion shows each quarter at once.
//
// Zooming spreads the citizens faster than it grows them, so a crowd comes apart.

const place = ([x, y]: Point): React.CSSProperties => ({ transform: `translate(${x}px, ${y}px)` });

/** How far from a citizen a click still picks them, in pixels: past the widest dot, at any zoom. */
const PICK_RADIUS = 26;

const ZOOM_BUTTON =
  'flex h-11 w-11 items-center justify-center rounded-lg border border-border bg-card disabled:opacity-40';

interface LiveMapProps {
  citizens: readonly LiveCitizen[];
  /** By citizen: whether they are in the streets. */
  streets: ReadonlySet<number>;
  color: (party: number | null) => string;
  /** The citizen in office, with what the map calls them; null while the office is empty. */
  president: { id: number; name: string } | null;
  /** The presidency an election has just opened, by its place in the run; null otherwise. */
  won: number | null;
  /** The citizen the visitor follows. */
  picked: number | null;
  onPick: (id: number | null) => void;
}

const LiveMap: React.FC<LiveMapProps> = ({
  citizens,
  streets,
  color,
  president,
  won,
  picked,
  onPick,
}) => {
  const { t } = useTranslation('polity');
  const { svg, view, zoomBy, reset, centre, zoomed, atMost } = useMapZoom();
  const holder = president && citizens[president.id];
  const followed = picked === null ? undefined : citizens[picked];
  // Two names for one wave: going from one election to the next one starts it again.
  const wave = won === null ? '' : ` live-wave-${won % 2}`;
  const points = useMemo(() => citizens.map(({ at: [x, y] }, id) => ({ id, x, y })), [citizens]);
  const hitTest = useMemo(() => makeHitTester(points), [points]);
  // Kept from one zoom step to the next: only the group around them changes.
  const dots = useMemo(
    () =>
      citizens.map((citizen, id) => (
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
      )),
    [citizens, streets, color, holder, wave]
  );

  const onClick = (event: React.MouseEvent) => {
    const [x, y] = view.invert(pointer(event, svg.current));
    const unitsPerPixel = LIVE_WIDTH / (svg.current?.clientWidth || LIVE_WIDTH);
    onPick(hitTest(x, y, (PICK_RADIUS * unitsPerPixel) / view.k));
  };
  const onKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'Escape') {
      onPick(null);
      return;
    }
    const direction = directionOf(event.key);
    if (!direction) return;
    event.preventDefault();
    // With nobody picked, any arrow picks the citizen nearest the middle of what is shown.
    const [x, y] = view.invert([LIVE_WIDTH / 2, LIVE_HEIGHT / 2]);
    const next =
      picked === null ? hitTest(x, y, Infinity) : nearestInDirection(points, picked, direction);
    if (next === null) return;
    onPick(next);
    centre(citizens[next].at);
  };

  return (
    <div className="relative">
      {/* As on the explorer's map (PopulationMap): a surface with its own keyboard model. */}
      {/* eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions */}
      <div
        role="application"
        aria-label={t('live.mapKeys')}
        tabIndex={0}
        data-testid="live-surface"
        className="rounded-[10px] focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
        onClick={onClick}
        onKeyDown={onKeyDown}
      >
        <svg
          ref={svg}
          viewBox={`0 0 ${LIVE_WIDTH} ${LIVE_HEIGHT}`}
          role="img"
          aria-label={t('live.map', { count: citizens.length })}
          data-testid="live-map"
          className={`block h-auto w-full rounded-[10px] border border-border bg-card ${
            zoomed ? 'cursor-grab touch-none active:cursor-grabbing' : 'cursor-pointer'
          }`}
          // At rest a finger scrolls the page, and two fingers zoom the map, not the page.
          style={zoomed ? undefined : { touchAction: 'pan-x pan-y' }}
        >
          <g
            data-testid="live-view"
            transform={view.toString()}
            style={
              {
                '--live-dot': 1 / Math.sqrt(view.k),
                '--live-mark': 1 / view.k,
              } as React.CSSProperties
            }
          >
            {dots}
            {followed && (
              <g
                key={picked}
                data-testid="live-picked"
                className="live-mark"
                style={place(followed.at)}
              >
                <circle className="live-ring" />
              </g>
            )}
            {president && holder && (
              // Keyed: a new president appears where they stand, they do not fly in from the last one.
              <g
                key={president.id}
                data-testid="live-president"
                className="live-mark pointer-events-none"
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
          </g>
        </svg>
      </div>
      <div className="absolute right-3 bottom-3 flex gap-1.5">
        <button
          type="button"
          data-testid="live-zoom-reset"
          aria-label={t('live.zoomReset')}
          title={t('live.zoomReset')}
          disabled={!zoomed}
          onClick={reset}
          className={ZOOM_BUTTON}
        >
          <Maximize aria-hidden className="h-5 w-5" />
        </button>
        <button
          type="button"
          data-testid="live-zoom-out"
          aria-label={t('live.zoomOut')}
          title={t('live.zoomOut')}
          disabled={!zoomed}
          onClick={() => zoomBy(1 / 1.6)}
          className={ZOOM_BUTTON}
        >
          <ZoomOut aria-hidden className="h-5 w-5" />
        </button>
        <button
          type="button"
          data-testid="live-zoom-in"
          aria-label={t('live.zoomIn')}
          title={t('live.zoomIn')}
          disabled={atMost}
          onClick={() => zoomBy(1.6)}
          className={ZOOM_BUTTON}
        >
          <ZoomIn aria-hidden className="h-5 w-5" />
        </button>
      </div>
    </div>
  );
};

export default LiveMap;
