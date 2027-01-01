import React from 'react';
import type { PolityRecordEntry } from '../../../hooks/usePolityData';
import type { RecordKind } from '../../../lib/polity/record';
import { Button } from '@/components/ui/button';
import { usePolityCtx } from '../PolityController';
import { KindMark } from './KindMark';
import {
  Assembly,
  Poll,
  Chamber,
  Heading,
  Moves,
  Pledge,
  Talks,
  TallyBar,
  Votes,
} from './RecordEvidence';
import { useRecordText } from './useRecordText';

/** Kinds made of words: when the journal holds none, the reader says so. */
const SPOKEN: ReadonlySet<RecordKind> = new Set(['campaign', 'speech', 'post', 'message']);
/** Not decided yet, so not stamped. */
const OPEN = new Set(['pending', 'suspended']);

const Fact: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <div className="flex flex-col">
    <dt className="text-sm text-muted-foreground">{label}</dt>
    <dd className="text-lg font-bold">{children}</dd>
  </div>
);

/** An amendment's article, what it said and what it would say. */
const Change: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const { t, article, articleValue, share } = useRecordText();
  if (!entry.article) return null;
  return (
    <div className="flex flex-col gap-2">
      <p
        data-testid="record-change"
        className="flex flex-wrap items-baseline gap-x-5 gap-y-1 rounded-lg bg-muted px-4 py-3 text-lg"
      >
        <span className="font-bold first-letter:uppercase">{article(entry.article)}</span>
        <del className="text-muted-foreground">{articleValue(entry.article, entry.old)}</del>
        <ins className="font-bold text-primary no-underline">
          {articleValue(entry.article, entry.new)}
        </ins>
      </p>
      {entry.threshold != null && (
        <p className="text-sm text-muted-foreground">
          {t('record.threshold', { value: share(entry.threshold) })}
        </p>
      )}
    </div>
  );
};

/** What a newspaper story is about, who read it and whom it moved. */
const Story: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const { t, when, issue, list } = useRecordText();
  const { story } = entry;
  if (!story) return null;
  return (
    <section data-testid="record-story" className="flex flex-col gap-3">
      {story.note && <p data-testid="record-story-note">{t(`record.storyNotes.${story.note}`)}</p>}
      <dl className="flex flex-wrap gap-x-11 gap-y-3">
        {story.issues.length > 0 && (
          <Fact label={t('record.storyIssues')}>{list(story.issues.map(issue))}</Fact>
        )}
        {story.story_tick !== entry.tick && (
          // A bill's story is dated at its proposal, even when the headline tells its outcome.
          <Fact label={t(story.topic === 'bill' ? 'record.storyProposed' : 'record.storyHappened')}>
            {when(story.story_tick)}
          </Fact>
        )}
        {story.readers != null && <Fact label={t('record.storyReaders')}>{story.readers}</Fact>}
        {story.moved != null && <Fact label={t('record.storyMoved')}>{story.moved}</Fact>}
      </dl>
      {entry.words && (
        <p className="text-sm text-muted-foreground">{t('record.storyHeadlineNote')}</p>
      )}
    </section>
  );
};

/** One entry, whole: the words first, then what they rest on, then what was kept private. */
const RecordReader: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const text = useRecordText();
  const { t, title, when, citizen, party, list, share } = text;
  const { showCitizen } = usePolityCtx();
  const proposer = entry.party_id != null ? party(entry.party_id) : null;
  const who = entry.citizen_id != null ? citizen(entry.citizen_id) : proposer;
  const secrets = [
    ['rationale', entry.rationale],
    ['note', entry.note_to_self],
    ['initiative', entry.other_initiative],
  ] as const;
  const { outcome } = entry;
  const outcomeText = outcome && t(`record.outcomes.${outcome}`);

  return (
    <article
      data-testid="record-reader"
      data-entry={entry.id}
      data-kind={entry.kind}
      className="flex min-w-0 flex-col gap-6 rounded-2xl border border-border bg-card px-4 py-5 sm:px-7 sm:py-6"
    >
      <header className="flex flex-wrap items-start justify-between gap-x-5 gap-y-3">
        <div className="flex min-w-0 flex-col gap-1.5" aria-live="polite">
          <p className="flex items-center gap-2 text-muted-foreground">
            <KindMark kind={entry.kind} />
            {[when(entry.tick), ...(who ? [who] : [])].join(', ')}
          </p>
          <h3 className="font-display text-[32px] leading-[1.05] font-extrabold text-balance sm:text-[40px]">
            {title(entry)}
          </h3>
        </div>
        {outcomeText &&
          (OPEN.has(outcome) ? (
            <span
              data-testid="record-outcome"
              className="rounded-md border border-border px-2.5 py-1 font-bold text-muted-foreground"
            >
              {outcomeText}
            </span>
          ) : (
            <span
              data-testid="record-outcome"
              className="home-stamp mt-1 mr-2 rounded border-[2.5px] border-ballot-stamp px-2.5 py-0.5 font-display text-2xl leading-tight font-extrabold text-ballot-stamp"
            >
              {outcomeText}
            </span>
          ))}
      </header>

      {entry.words && (
        <p
          data-testid="record-words"
          className="max-w-[62ch] text-xl leading-normal text-pretty whitespace-pre-line"
        >
          {entry.words}
        </p>
      )}
      {entry.failed && <p data-testid="record-silent">{t('record.silent')}</p>}
      {!entry.words && !entry.failed && SPOKEN.has(entry.kind) && (
        <p className="text-muted-foreground">{t('record.noText')}</p>
      )}

      {entry.magnitude != null && (
        <p className="text-lg">{t('record.magnitude', { value: text.number(entry.magnitude) })}</p>
      )}
      <Story entry={entry} />
      {entry.kind === 'assembly' && <Assembly seats={entry.seats} />}
      <Poll entry={entry} />
      <Change entry={entry} />
      <Pledge entry={entry} />
      <Moves entry={entry} />
      <Votes entry={entry} />
      {entry.kind === 'coalition' && entry.coalition.length > 0 && (
        <p className="text-lg font-bold">
          {t(entry.outcome === 'ruptured' ? 'record.leavers' : 'record.partners', {
            parties: list(entry.coalition.map(party)),
          })}
        </p>
      )}
      {entry.kind === 'coalition' && <Talks voices={entry.voices} />}
      {entry.tally && (
        <TallyBar
          title={t(entry.kind === 'confidence_vote' ? 'record.keepTitle' : 'record.chamberTitle')}
          tally={entry.tally}
        />
      )}
      {entry.kind === 'amendment' && <Chamber voices={entry.voices} />}
      {entry.referendum && <TallyBar title={t('record.referendum')} tally={entry.referendum} />}

      {(entry.signatures != null || entry.goal || entry.acts.length > 0) && (
        <dl className="flex flex-wrap gap-x-11 gap-y-3">
          {entry.signatures != null && (
            <Fact label={t('record.signatures')}>
              {entry.signed_ratio == null
                ? entry.signatures
                : t('record.signaturesValue', {
                    count: entry.signatures,
                    share: share(entry.signed_ratio),
                  })}
            </Fact>
          )}
          {entry.kind === 'petition' && entry.threshold != null && (
            <Fact label={t('record.signaturesNeeded')}>{share(entry.threshold)}</Fact>
          )}
          {entry.goal && <Fact label={t('record.goal')}>{text.goal(entry.goal)}</Fact>}
          {entry.acts.length > 0 && (
            <Fact label={t('record.acts')}>
              {entry.acts.map((act) => (
                <span key={act} className="block font-mono text-base font-medium">
                  {act}
                </span>
              ))}
            </Fact>
          )}
        </dl>
      )}

      {secrets.some(([, value]) => value) && (
        <section
          data-testid="record-private"
          className="flex flex-col gap-2.5 rounded-lg bg-muted px-4 py-4 sm:px-5"
        >
          <Heading>{t('record.private')}</Heading>
          {secrets.map(
            ([key, value]) =>
              value && (
                <div key={key}>
                  <p className="text-sm font-bold">{t(`record.${key}`)}</p>
                  <p className="max-w-[70ch] whitespace-pre-line">{value}</p>
                </div>
              )
          )}
        </section>
      )}

      {(entry.citizen_id != null || (entry.resolved_tick ?? entry.tick) !== entry.tick) && (
        <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-sm text-muted-foreground">
          <span>
            {entry.resolved_tick != null &&
              entry.resolved_tick !== entry.tick &&
              t('record.settled', { ...text.date(entry.resolved_tick) })}
          </span>
          {entry.citizen_id != null && (
            <Button
              variant="outline"
              size="sm"
              data-testid="record-show-citizen"
              onClick={() => showCitizen(entry.citizen_id as number)}
            >
              {t('record.showCitizen', { id: entry.citizen_id })}
            </Button>
          )}
        </footer>
      )}
    </article>
  );
};

export default RecordReader;
