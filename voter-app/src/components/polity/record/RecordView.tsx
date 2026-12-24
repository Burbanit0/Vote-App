import React, { useCallback, useEffect, useState } from 'react';
import { TallyLoader } from '@/components/ui/tally';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';
import { usePolityRecord, type PolityRecord } from '../../../hooks/usePolityData';
import { messageOf } from '../../../lib/polity/errors';
import {
  RECORD_FILTERS,
  entryAt,
  passes,
  stepFrom,
  type RecordFilter,
} from '../../../lib/polity/record';
import { usePolityCtx } from '../PolityController';
import RecordLinks from './RecordLinks';
import RecordReader from './RecordReader';
import RecordTimeline from './RecordTimeline';
import { IssuesNamed, useRecordText } from './useRecordText';

/** Long enough to read a title and look at the drawing; the words wait for a pause. */
const STORY_MS = 3200;

const Loaded: React.FC<{ record: PolityRecord }> = ({ record }) => {
  const { t } = useRecordText();
  const { overview, tick, entry: named, openEntry } = usePolityCtx();
  const [filter, setFilter] = useState<RecordFilter>('all');
  const [playing, setPlaying] = useState(false);
  const { entries } = record;
  const selected = named !== null && entries[named] ? named : entryAt(entries, tick);

  const open = useCallback((id: number) => openEntry(id, entries[id].tick), [openEntry, entries]);
  const next = selected === null ? null : stepFrom(entries, filter, selected, 1);
  const previous = selected === null ? null : stepFrom(entries, filter, selected, -1);

  useEffect(() => {
    if (!playing || next === null) return undefined;
    const id = window.setTimeout(() => {
      open(next);
      if (stepFrom(entries, filter, next, 1) === null) setPlaying(false);
    }, STORY_MS);
    return () => window.clearTimeout(id);
  }, [playing, next, open, entries, filter]);

  if (selected === null || !overview) {
    return <p data-testid="polity-record-empty">{t('record.empty')}</p>;
  }

  const entry = entries[selected];
  /** A choice of the reader's own stops the story. */
  const pick = (id: number) => {
    setPlaying(false);
    // A link can lead out of the filter: show everything rather than lose the entry.
    if (!passes(filter, entries[id].kind)) setFilter('all');
    open(id);
  };
  const choose = (value: RecordFilter) => {
    setPlaying(false);
    setFilter(value);
    if (passes(value, entry.kind)) return;
    // Never null: a filter that would show nothing is not offered.
    const nearest = entryAt(
      entries.filter((e) => passes(value, e.kind)),
      entry.tick
    );
    open(nearest as number);
  };
  const toggle = () => {
    // From the end, the story starts over.
    const first = entries.find((e) => passes(filter, e.kind));
    if (!playing && next === null && first) open(first.id);
    setPlaying(!playing);
  };
  const filters = RECORD_FILTERS.map((value) => ({
    value,
    count: entries.filter((e) => passes(value, e.kind)).length,
  })).filter(({ count }) => count > 0);

  return (
    <section data-testid="polity-record" className="flex flex-col gap-4">
      <div className="flex flex-col gap-3 rounded-2xl bg-envelope px-3 py-4 sm:px-5">
        <h2 className="font-display text-[26px] leading-none font-extrabold">
          {t('record.title')}
        </h2>
        {!entries.some((e) => e.words || e.voices.some((voice) => voice.words)) && (
          <p data-testid="record-no-words">{t('record.noWords')}</p>
        )}
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          <div className="flex flex-wrap gap-2">
            <Button data-testid="record-play" aria-pressed={playing} onClick={toggle}>
              {t(playing ? 'record.pause' : 'record.play')}
            </Button>
            <Button
              variant="outline"
              data-testid="record-previous"
              disabled={previous === null}
              onClick={() => previous !== null && pick(previous)}
            >
              {t('record.previous')}
            </Button>
            <Button
              variant="outline"
              data-testid="record-next"
              disabled={next === null}
              onClick={() => next !== null && pick(next)}
            >
              {t('record.next')}
            </Button>
          </div>
          <div role="group" aria-label={t('record.filterLabel')} className="flex flex-wrap gap-1">
            {filters.map(({ value, count }) => (
              <button
                key={value}
                type="button"
                data-testid={`record-filter-${value}`}
                aria-pressed={value === filter}
                onClick={() => choose(value)}
                className={cn(
                  'min-h-9 rounded-md px-3 text-sm font-semibold',
                  value === filter ? 'bg-foreground text-background' : 'bg-card hover:bg-muted'
                )}
              >
                {t(`record.filters.${value}`)}{' '}
                <span className="font-normal tabular-nums">{count}</span>
              </button>
            ))}
          </div>
        </div>
        <RecordTimeline
          record={record}
          filter={filter}
          lastTick={overview.last_tick}
          ticksPerYear={overview.ticks_per_year}
          selected={selected}
          onOpen={pick}
        />
        <p className="hidden text-xs text-muted-foreground sm:block">{t('record.keys')}</p>
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <RecordReader key={`entry-${entry.id}`} entry={entry} />
        <RecordLinks
          key={`links-${entry.id}`}
          record={record}
          entry={entry}
          quarter={entries.filter((e) => e.tick === entry.tick && e.id !== entry.id)}
          onOpen={pick}
        />
      </div>
    </section>
  );
};

/** What was said and done in the run: a timeline, the entry in hand, and what is tied to it. */
const RecordView: React.FC<{ runKey: string }> = ({ runKey }) => {
  const { t } = useRecordText();
  const { data, error, isLoading } = usePolityRecord(runKey);
  if (isLoading) {
    return (
      <TallyLoader
        data-testid="polity-record-loading"
        className="justify-start py-6"
        label={t('record.loading')}
      />
    );
  }
  if (!data) {
    // The run itself is shown above, so a 404 here is a copy exported before the record existed.
    const missing = messageOf(error) === 'Not Found';
    return (
      <p
        role={missing ? undefined : 'alert'}
        data-testid={missing ? 'polity-record-missing' : 'polity-record-error'}
        className="rounded-2xl border border-dashed border-border px-4 py-4"
      >
        {missing
          ? t('record.missing')
          : t('record.error', {
              message: messageOf(error),
              // React escapes it already.
              interpolation: { escapeValue: false },
            })}
      </p>
    );
  }
  return (
    <IssuesNamed value={data.issues_named}>
      <Loaded record={data} />
    </IssuesNamed>
  );
};

export default RecordView;
