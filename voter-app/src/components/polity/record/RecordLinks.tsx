import React, { useState } from 'react';
import type { PolityRecord, PolityRecordEntry } from '../../../hooks/usePolityData';
import { relatedTo, type RecordLink } from '../../../lib/polity/record';
import { Button } from '@/components/ui/button';
import { KindMark } from './KindMark';
import { useRecordText } from './useRecordText';

/** A pledge can have a hundred bills after it: a list opens on its first few. */
const SHOWN = 6;

interface Item {
  entry: PolityRecordEntry;
  reason?: RecordLink['reason'];
}

const LinkList: React.FC<{
  testId: string;
  heading: string;
  empty?: string;
  items: Item[];
  onOpen: (id: number) => void;
}> = ({ testId, heading, empty, items, onOpen }) => {
  const { t, title, when, citizen } = useRecordText();
  const [all, setAll] = useState(false);
  const shown = all ? items : items.slice(0, SHOWN);
  return (
    <section
      data-testid={testId}
      className="flex flex-col gap-2 rounded-2xl border border-border bg-card px-4 py-4 sm:px-5"
    >
      <h3 className="text-lg font-bold">{heading}</h3>
      {items.length === 0 && <p className="text-muted-foreground">{empty}</p>}
      {shown.map(({ entry, reason }) => (
        <button
          key={`${entry.id}-${reason}`}
          type="button"
          data-testid="record-open"
          onClick={() => onOpen(entry.id)}
          className="flex items-start gap-3 rounded-lg bg-muted px-3 py-2.5 text-left hover:bg-primary/10"
        >
          <KindMark kind={entry.kind} />
          <span className="min-w-0">
            <span className="block leading-snug font-bold">{title(entry)}</span>
            <span className="block text-sm text-muted-foreground">
              {reason
                ? [when(entry.tick), t(`record.reasons.${reason}`)].join(', ')
                : entry.citizen_id != null && citizen(entry.citizen_id)}
            </span>
          </span>
        </button>
      ))}
      {items.length > shown.length && (
        <Button variant="ghost" size="sm" onClick={() => setAll(true)}>
          {t('record.showMore', { count: items.length - shown.length })}
        </Button>
      )}
    </section>
  );
};

/** What the journal ties to the entry, before and after it, and what else that quarter held. */
const RecordLinks: React.FC<{
  record: PolityRecord;
  entry: PolityRecordEntry;
  quarter: PolityRecordEntry[];
  onOpen: (id: number) => void;
}> = ({ record, entry, quarter, onOpen }) => {
  const { t } = useRecordText();
  const { before, after } = relatedTo(entry.id, record);
  return (
    <aside className="flex min-w-0 flex-col gap-4">
      <LinkList
        testId="record-before"
        heading={t('record.before')}
        empty={t('record.nothingBefore')}
        items={before}
        onOpen={onOpen}
      />
      <LinkList
        testId="record-after"
        heading={t('record.after')}
        empty={t('record.nothingAfter')}
        items={after}
        onOpen={onOpen}
      />
      <p className="px-1 text-sm text-muted-foreground">{t('record.linkNote')}</p>
      {quarter.length > 0 && (
        <LinkList
          testId="record-quarter"
          heading={t('record.sameQuarter')}
          items={quarter.map((other) => ({ entry: other }))}
          onOpen={onOpen}
        />
      )}
    </aside>
  );
};

export default RecordLinks;
