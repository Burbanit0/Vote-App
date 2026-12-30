import React, { useCallback, useEffect, useMemo, useRef } from 'react';
import type { PolityRecord } from '../../../hooks/usePolityData';
import { useWidth } from '../../../hooks/useWidth';
import {
  LANE_HEIGHT,
  MIN_TICK_WIDTH,
  PRESS_HEIGHT,
  RECORD_LANES,
  lanesOf,
  layoutRecord,
  linkPath,
  openedBy,
  pressPath,
  tickCenter,
  type RecordFilter,
  type RecordMark,
} from '../../../lib/polity/record';
import { cn } from '@/lib/utils';
import { KindMark } from './KindMark';
import { useRecordText } from './useRecordText';

const UNMEASURED_WIDTH = 800;
const AXIS_HEIGHT = 24;

/** The mark an arrow key goes to: along the lane, or to the nearest quarter of another lane. */
function neighbour(marks: readonly RecordMark[], from: RecordMark, key: string) {
  const lane = RECORD_LANES.indexOf(from.lane);
  if (key === 'ArrowRight' || key === 'ArrowLeft') {
    const sign = key === 'ArrowRight' ? 1 : -1;
    return marks
      .filter((m) => m.lane === from.lane && (m.tick - from.tick) * sign > 0)
      .sort((a, b) => (a.tick - b.tick) * sign)[0];
  }
  const lanes = key === 'ArrowDown' ? RECORD_LANES.slice(lane + 1) : RECORD_LANES.slice(0, lane);
  const ordered = key === 'ArrowDown' ? lanes : [...lanes].reverse();
  const reached = ordered.find((name) => marks.some((m) => m.lane === name));
  return marks
    .filter((m) => m.lane === reached)
    .sort((a, b) => Math.abs(a.tick - from.tick) - Math.abs(b.tick - from.tick))[0];
}

/** Everything said and done on one axis of time, with the links the journal holds. */
const RecordTimeline: React.FC<{
  record: PolityRecord;
  filter: RecordFilter;
  lastTick: number;
  ticksPerYear: number;
  selected: number;
  onOpen: (id: number) => void;
}> = ({ record, filter, lastTick, ticksPerYear, selected, onOpen }) => {
  const { t, title, date, number } = useRecordText();
  const [measure, measured] = useWidth(UNMEASURED_WIDTH);
  const scroller = useRef<HTMLDivElement | null>(null);
  const holder = useCallback(
    (element: HTMLDivElement | null) => {
      measure(element);
      scroller.current = element;
    },
    [measure]
  );
  const width = Math.max(measured, (lastTick + 1) * MIN_TICK_WIDTH);
  const { entries, links, press } = record;
  const marks = useMemo(
    () => layoutRecord(entries, filter, lastTick, width),
    [entries, filter, lastTick, width]
  );
  const markOf = useMemo(
    () => new Map(marks.flatMap((mark) => mark.ids.map((id) => [id, mark] as const))),
    [marks]
  );
  const drawn = useMemo(
    () =>
      links.flatMap((link) => {
        const a = markOf.get(link.source);
        const b = markOf.get(link.target);
        return a && b && a !== b ? [{ ...link, d: linkPath(a, b) }] : [];
      }),
    [links, markOf]
  );
  const current = markOf.get(selected);
  const lanes = lanesOf(entries);
  const lanesHeight = lanes.length * LANE_HEIGHT;
  const height = lanesHeight + (press.length > 0 ? PRESS_HEIGHT : 0);
  const years = Array.from({ length: Math.floor(lastTick / ticksPerYear) + 1 }, (_, i) => i);

  // Playing the story and following links bring the entry back into view.
  const currentX = current?.x;
  useEffect(() => {
    const element = scroller.current;
    if (!element || currentX === undefined) return;
    const { scrollLeft, clientWidth } = element;
    if (currentX < scrollLeft + MIN_TICK_WIDTH || currentX > scrollLeft + clientWidth - 28) {
      element.scrollLeft = currentX - clientWidth / 2;
    }
  }, [currentX]);

  const label = (mark: RecordMark) => {
    const shown = title(entries[openedBy(mark, entries)]);
    const text = t('record.mark', { ...date(mark.tick), title: shown });
    // The badge's own number, so that the name holds every text the mark shows.
    const total = mark.ids.length;
    return total > 1 ? t('record.markTotal', { label: text, total }) : text;
  };
  const onKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, mark: RecordMark) => {
    if (!event.key.startsWith('Arrow')) return;
    event.preventDefault();
    const next = neighbour(marks, mark, event.key);
    if (!next) return;
    onOpen(openedBy(next, entries));
    scroller.current?.querySelector<HTMLElement>(`[data-mark="${next.key}"]`)?.focus();
  };

  return (
    <div className="flex gap-3">
      <div
        aria-hidden="true"
        className="w-[4.75rem] shrink-0 text-[13px] leading-tight font-bold sm:w-32 sm:text-sm"
      >
        {lanes.map((lane) => (
          <div key={lane} className="flex items-center" style={{ height: LANE_HEIGHT }}>
            {t(`record.lanes.${lane}`)}
          </div>
        ))}
        {press.length > 0 && (
          <div className="flex items-center" style={{ height: PRESS_HEIGHT }}>
            {t('record.lanePress')}
          </div>
        )}
      </div>
      <div ref={holder} className="min-w-0 flex-1 overflow-x-auto rounded-md bg-card">
        <div
          role="group"
          aria-label={t('record.timeline')}
          data-testid="record-timeline"
          className="relative"
          style={{ width, height: height + AXIS_HEIGHT }}
        >
          <svg
            width={width}
            height={height + AXIS_HEIGHT}
            aria-hidden="true"
            className="absolute inset-0"
          >
            {years.map((year) => {
              const x = (year * ticksPerYear * width) / (lastTick + 1);
              return (
                <g key={year}>
                  <line x1={x} x2={x} y2={height} className="stroke-border/60" />
                  <text
                    x={x + 4}
                    y={height + 16}
                    className="fill-muted-foreground text-xs tabular-nums"
                  >
                    {year + 1}
                  </text>
                </g>
              );
            })}
            {Array.from({ length: height / LANE_HEIGHT }, (_, i) => (
              <line
                key={i}
                x2={width}
                y1={(i + 1) * LANE_HEIGHT}
                y2={(i + 1) * LANE_HEIGHT}
                className="stroke-border"
              />
            ))}
            <path d={drawn.map((l) => l.d).join(' ')} className="fill-none stroke-border" />
            {drawn
              .filter((l) => l.source === selected || l.target === selected)
              .map((l) => (
                <path
                  key={`${l.source}-${l.target}-${l.reason}`}
                  data-testid="record-link-line"
                  d={l.d}
                  className="fill-none stroke-primary"
                  strokeWidth={2.5}
                />
              ))}
          </svg>
          {press.length > 0 && (
            <svg
              role="img"
              data-testid="record-press"
              aria-label={t('record.pressSummary', {
                value: number(Math.max(...press.map((p) => p.gap))),
              })}
              width={width}
              height={PRESS_HEIGHT}
              className="absolute left-0"
              style={{ top: lanesHeight }}
            >
              <path
                d={pressPath(press, lastTick, width, 0)}
                className="fill-none stroke-muted-foreground"
                strokeWidth={2}
                strokeLinecap="round"
              />
            </svg>
          )}
          {marks.map((mark) => {
            const on = mark === current;
            const text = label(mark);
            return (
              <button
                key={mark.key}
                type="button"
                data-testid="record-mark"
                data-mark={mark.key}
                data-kind={mark.kind}
                aria-label={text}
                title={text}
                aria-pressed={on}
                // One tab stop, moved by the arrow keys: a long run has hundreds of marks.
                tabIndex={on || (!current && mark === marks[0]) ? 0 : -1}
                onClick={() => onOpen(openedBy(mark, entries))}
                onKeyDown={(event) => onKeyDown(event, mark)}
                className={cn(
                  'absolute flex h-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-lg transition-colors',
                  on ? 'bg-primary/15 ring-2 ring-primary' : 'hover:bg-muted'
                )}
                style={{ left: mark.x, top: mark.y, width: MIN_TICK_WIDTH - 2 }}
              >
                <KindMark kind={mark.kind} />
                {mark.ids.length > 1 && (
                  <span className="absolute -top-0.5 right-0 rounded-full bg-foreground px-1 text-[10px] leading-[14px] font-bold text-background tabular-nums">
                    {mark.ids.length}
                  </span>
                )}
              </button>
            );
          })}
          {/* The tick in hand, under the marks' lanes. */}
          {current && (
            <span
              aria-hidden="true"
              className="absolute h-1 w-6 -translate-x-1/2 rounded bg-primary"
              style={{ left: tickCenter(current.tick, lastTick, width), top: height - 2 }}
            />
          )}
        </div>
      </div>
    </div>
  );
};

export default RecordTimeline;
