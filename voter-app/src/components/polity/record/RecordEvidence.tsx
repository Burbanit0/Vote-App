import React, { useMemo, useState } from 'react';
import type { PolityRecordEntry } from '../../../hooks/usePolityData';
import { useChartTheme } from '../../../hooks/useChartTheme';
import { mapColors, partyStyles } from '../../../lib/polity/mapScene';
import { firmest, sides } from '../../../lib/polity/record';
import { cn } from '@/lib/utils';
import { Swatch } from '../MapLegend';
import { usePolityCtx } from '../PolityController';
import { useRecordText } from './useRecordText';

// What an entry rests on, drawn: the issues a bill moves, a vote party by party, the
// chamber's members and what each said, the talks behind a coalition.

type Voice = PolityRecordEntry['voices'][number];
type Tally = NonNullable<PolityRecordEntry['tally']>;

export const Heading: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <h4 className="text-[17px] font-bold">{children}</h4>
);

/** One issue from its low pole to its high one, and where it stood and stands. */
const IssueScale: React.FC<{
  issue: number;
  label: string;
  value: string;
  before?: number | null;
  after: number;
  pledge?: number | null;
}> = ({ issue, label, value, before, after, pledge }) => {
  const { issue: issueName, pole } = useRecordText();
  const at = (position: number) => `${Math.min(Math.max(position, 0), 1) * 100}%`;
  return (
    <div className="grid gap-x-5 gap-y-1 sm:grid-cols-[9rem_minmax(0,1fr)] sm:items-center">
      <span className="font-bold first-letter:uppercase">{issueName(issue)}</span>
      <div className="px-2.5">
        <svg role="img" aria-label={label} className="block h-9 w-full overflow-visible">
          <line x1="0" x2="100%" y1="18" y2="18" className="stroke-border" strokeWidth={6} />
          {before != null && (
            <line
              x1={at(before)}
              x2={at(after)}
              y1="18"
              y2="18"
              className="stroke-primary"
              strokeWidth={6}
            />
          )}
          {pledge != null && (
            <line
              x1={at(pledge)}
              x2={at(pledge)}
              y1="2"
              y2="34"
              className="stroke-foreground"
              strokeWidth={3}
            />
          )}
          {before != null && (
            <circle
              cx={at(before)}
              cy="18"
              r="8"
              className="fill-card stroke-foreground"
              strokeWidth={2.5}
            />
          )}
          <circle cx={at(after)} cy="18" r="9" className="fill-primary" />
        </svg>
      </div>
      <span className="flex justify-between gap-3 text-sm text-muted-foreground sm:col-start-2">
        <span>{pole(issue, 'low')}</span>
        <span className="shrink-0 font-semibold text-foreground tabular-nums">{value}</span>
        <span className="text-right">{pole(issue, 'high')}</span>
      </span>
    </div>
  );
};

/** The issues a bill moves, or the way a speaker says they moved. */
export const Moves: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const { t, issue, pole, number } = useRecordText();
  if (entry.moves.length === 0) return null;
  const pledged = entry.moves.some((move) => move.pledge != null);
  return (
    <section data-testid="record-moves" className="flex flex-col gap-3">
      <Heading>{t(entry.kind === 'law' ? 'record.movesTitle' : 'record.statedTitle')}</Heading>
      {entry.moves.map((move) => {
        if (move.before == null || move.after == null) {
          const toward = { pole: pole(move.issue, move.delta > 0 ? 'high' : 'low') };
          return (
            <p key={move.issue}>
              <span className="font-bold first-letter:uppercase">{issue(move.issue)}</span>{' '}
              {/* A forum post moves its author in logits, a unit nobody reads: the direction only. */}
              {entry.kind === 'post'
                ? t('record.towardOnly', toward)
                : t('record.toward', { ...toward, delta: number(Math.abs(move.delta)) })}
            </p>
          );
        }
        const range = { before: number(move.before), after: number(move.after) };
        const label =
          move.pledge == null
            ? t('record.move', { issue: issue(move.issue), ...range })
            : t('record.movePledge', {
                issue: issue(move.issue),
                ...range,
                pledge: number(move.pledge),
              });
        return (
          <IssueScale
            key={move.issue}
            issue={move.issue}
            label={label}
            value={t('record.range', range)}
            before={move.before}
            after={move.after}
            pledge={move.pledge}
          />
        );
      })}
      {entry.kind === 'law' && (
        <p className="text-sm text-muted-foreground">
          {t(pledged ? 'record.movesKey' : 'record.movesKeyNoPledge')}
        </p>
      )}
    </section>
  );
};

/** What a new president promised, its firmest stands first. */
export const Pledge: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const { t, issue, number } = useRecordText();
  if (entry.positions.length === 0) return null;
  return (
    <section data-testid="record-pledge" className="flex flex-col gap-3">
      <Heading>{t('record.pledgeTitle')}</Heading>
      {firmest(entry.positions, 6).map(({ issue: index, position }) => (
        <IssueScale
          key={index}
          issue={index}
          label={t('record.pledgePosition', { issue: issue(index), value: number(position) })}
          value={number(position)}
          after={position}
        />
      ))}
    </section>
  );
};

/** A party's colour and shape on the map, for its seats and its name here. */
function usePartyStyle() {
  const { overview } = usePolityCtx();
  const colors = mapColors(useChartTheme().isDark);
  const style = useMemo(() => partyStyles(overview!.citizen_parties), [overview]);
  return { style, colorOf: (party: number) => colors[style(party).color] };
}

const Side: React.FC<{ label: string; count: number; seats: PolityRecordEntry['seats'] }> = ({
  label,
  count,
  seats,
}) => {
  const { party } = useRecordText();
  const { style, colorOf } = usePartyStyle();
  return (
    <div style={{ flexGrow: Math.max(count, 1) }} className="min-w-[7.5rem] basis-0">
      <div aria-hidden="true" className="flex h-6 gap-0.5 overflow-hidden rounded bg-muted">
        {seats.map((held) => (
          <span
            key={held.party_id}
            style={{ flexGrow: held.seats, background: colorOf(held.party_id) }}
          />
        ))}
      </div>
      <p className="mt-1 font-bold">{label}</p>
      <ul className="flex flex-wrap gap-x-4 text-sm">
        {seats.map((held) => (
          <li key={held.party_id} className="flex items-center gap-1.5">
            <Swatch {...style(held.party_id)} />
            {party(held.party_id)}
            <span className="text-muted-foreground tabular-nums">{held.seats}</span>
          </li>
        ))}
      </ul>
    </div>
  );
};

/** The assembly just elected, party by party. */
export const Assembly: React.FC<{ seats: PolityRecordEntry['seats'] }> = ({ seats }) => {
  const { t } = useRecordText();
  const held = seats.filter((party) => party.seats > 0).sort((a, b) => b.seats - a.seats);
  const total = held.reduce((sum, party) => sum + party.seats, 0);
  return (
    <section data-testid="record-assembly" className="flex">
      <Side label={t('record.seats', { count: total })} count={total} seats={held} />
    </section>
  );
};

/** What the nominees campaigned on: the vote intentions, the winner's in full colour. */
export const Poll: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const { t, citizen, share } = useRecordText();
  if (entry.poll.length === 0) return null;
  const top = Math.max(...entry.poll.map((nominee) => nominee.share), 0.01);
  return (
    <section data-testid="record-poll" className="flex flex-col gap-2">
      <Heading>{t('record.pollTitle')}</Heading>
      <ul className="flex flex-col gap-1.5">
        {entry.poll.map((nominee) => {
          const won = nominee.citizen_id === entry.citizen_id;
          return (
            <li
              key={nominee.citizen_id}
              className="grid grid-cols-[6.5rem_minmax(0,1fr)_3.5rem] items-center gap-3"
            >
              <span className={won ? 'font-bold' : undefined}>{citizen(nominee.citizen_id)}</span>
              <span aria-hidden="true" className="h-5 overflow-hidden rounded bg-muted">
                <span
                  className={cn('block h-full', won ? 'bg-primary' : 'bg-muted-foreground/50')}
                  style={{ width: `${(nominee.share / top) * 100}%` }}
                />
              </span>
              <span className="text-right tabular-nums">{share(nominee.share)}</span>
            </li>
          );
        })}
      </ul>
      <p className="text-sm text-muted-foreground">{t('record.pollNote')}</p>
    </section>
  );
};

/** Yes against no, as two lengths of one bar. */
export const TallyBar: React.FC<{ title: string; tally: Tally }> = ({ title, tally }) => {
  const { t } = useRecordText();
  const share = (tally.yes / Math.max(tally.yes + tally.no, 1)) * 100;
  return (
    <section data-testid="record-tally" className="flex flex-col gap-1.5">
      <Heading>{title}</Heading>
      <div aria-hidden="true" className="flex h-6 overflow-hidden rounded bg-muted">
        <span className="bg-primary" style={{ width: `${share}%` }} />
      </div>
      <p className="flex justify-between gap-4">
        <span className="font-bold">{t('record.yes', { count: tally.yes })}</span>
        <span>{t('record.no', { count: tally.no })}</span>
      </p>
    </section>
  );
};

/** Each reading of a bill in the assembly, then the chamber's review of it. */
export const Votes: React.FC<{ entry: PolityRecordEntry }> = ({ entry }) => {
  const { t, list, party } = useRecordText();
  return (
    <>
      {entry.readings.length > 0 && (
        <section data-testid="record-votes" className="flex flex-col gap-3">
          <Heading>{t('record.voteTitle')}</Heading>
          {entry.readings.map((reading) => {
            const { yes, no } = sides(reading.seats, reading.yes_parties);
            return (
              <div key={reading.reading} className="flex flex-col gap-1">
                {entry.readings.length > 1 && (
                  <p className="text-sm text-muted-foreground">
                    {t('record.reading', { n: reading.reading })}
                  </p>
                )}
                <div className="flex flex-wrap gap-3">
                  <Side
                    label={t('record.yes', { count: reading.yes_seats })}
                    count={reading.yes_seats}
                    seats={yes}
                  />
                  <Side
                    label={t('record.no', { count: reading.no_seats })}
                    count={reading.no_seats}
                    seats={no}
                  />
                </div>
                {reading.conceded.length > 0 && (
                  <p>{t('record.conceded', { parties: list(reading.conceded.map(party)) })}</p>
                )}
              </div>
            );
          })}
          {entry.overridden && (
            <p data-testid="record-overridden" className="font-bold">
              {t('record.overridden')}
            </p>
          )}
        </section>
      )}
      {entry.review && <TallyBar title={t('record.review')} tally={entry.review} />}
    </>
  );
};

/** What one person said, and under it what they kept to themselves. */
const Said: React.FC<{ voice: Voice }> = ({ voice }) => {
  const { t } = useRecordText();
  return (
    <>
      {voice.words && <p className="max-w-[62ch] text-lg">{voice.words}</p>}
      {voice.rationale && (
        <p className="max-w-[70ch] text-muted-foreground">
          <span className="font-bold">{t('record.rationale')}</span> {voice.rationale}
        </p>
      )}
      {voice.note_to_self && (
        <p className="max-w-[70ch] text-muted-foreground">
          <span className="font-bold">{t('record.note')}</span> {voice.note_to_self}
        </p>
      )}
    </>
  );
};

const CHIP: Record<string, string> = {
  yes: 'border-primary bg-primary text-primary-foreground',
  no: 'border-foreground bg-card text-foreground',
  none: 'border-dashed border-border bg-card text-muted-foreground',
};

/** The chamber's members, one chip each: filled for yes, outlined for no, dashed for silence. */
export const Chamber: React.FC<{ voices: Voice[] }> = ({ voices }) => {
  const { t, citizen } = useRecordText();
  const [open, setOpen] = useState(0);
  if (voices.length === 0) return null;
  const answer = (voice: Voice) =>
    t(`record.answers.${voice.answer}`, { defaultValue: voice.answer });
  const member = voices[open];
  return (
    <section data-testid="record-chamber" className="flex flex-col gap-3">
      <Heading>{t('record.members')}</Heading>
      <p className="text-sm text-muted-foreground">{t('record.chamberHint')}</p>
      <div className="flex flex-wrap gap-1.5">
        {voices.map((voice, i) => (
          <button
            key={i}
            type="button"
            data-testid="record-member"
            aria-pressed={i === open}
            aria-label={`${citizen(voice.citizen_id ?? 0)}, ${answer(voice)}`}
            onClick={() => setOpen(i)}
            className={cn(
              'h-11 min-w-11 rounded-lg border-2 px-1.5 font-semibold tabular-nums',
              CHIP[voice.answer] ?? CHIP.none,
              i === open && 'ring-2 ring-ring ring-offset-2 ring-offset-card'
            )}
          >
            {voice.citizen_id}
          </button>
        ))}
      </div>
      <div data-testid="record-member-words" className="flex min-h-16 flex-col gap-1">
        <p className="font-bold">
          {t('record.memberVote', { id: member.citizen_id, answer: answer(member) })}
        </p>
        <Said voice={member} />
      </div>
    </section>
  );
};

/** The parties' answers, round by round. */
export const Talks: React.FC<{ voices: Voice[] }> = ({ voices }) => {
  const { t, party } = useRecordText();
  const { style } = usePartyStyle();
  if (voices.length === 0) return null;
  const rounds = [...new Set(voices.map((voice) => voice.round))];
  return (
    <section data-testid="record-talks" className="flex flex-col gap-3">
      <Heading>{t('record.talksTitle')}</Heading>
      {rounds.map((round) => (
        <div key={round} className="flex flex-col gap-3">
          {rounds.length > 1 && (
            <p className="text-sm text-muted-foreground">{t('record.round', { n: round })}</p>
          )}
          {voices
            .filter((voice) => voice.round === round)
            .map((voice, i) => (
              <div key={i} className="flex flex-col gap-1">
                <p className="flex items-center gap-2 font-bold">
                  {voice.party_id != null && <Swatch {...style(voice.party_id)} />}
                  {voice.party_id != null && party(voice.party_id)}{' '}
                  {t(`record.answers.${voice.answer}`, { defaultValue: voice.answer })}
                </p>
                <Said voice={voice} />
              </div>
            ))}
        </div>
      ))}
    </section>
  );
};
