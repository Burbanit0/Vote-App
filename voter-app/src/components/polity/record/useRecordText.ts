import { createContext, useContext, useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import type { PolityRecordEntry } from '../../../hooks/usePolityData';
import { simulatedDate } from '../../../lib/polity/ticks';
import { usePolityCtx } from '../PolityController';

/** Articles whose value is a share of something, shown as a percentage. */
const SHARES = new Set([
  'institutions.electoral_threshold',
  'petition.signature_threshold',
  'legitimacy.recall_floor',
  'parties.founding_ratio',
  'constitution.amendment_threshold',
]);

/** Whether the run's prompts named the issues; to a run without agents they are only numbers. */
export const IssuesNamed = createContext(false);

/** The record's things in the reader's words: entries, issues, articles, dates and numbers. */
export function useRecordText() {
  const { t, i18n } = useTranslation('polity');
  const { overview } = usePolityCtx();
  const named = useContext(IssuesNamed);
  // The page draws the record only once the run's overview is loaded.
  const ticksPerYear = overview!.ticks_per_year;
  const { language } = i18n;

  return useMemo(() => {
    const issueNumber = (issue: number) => t('record.issueNumber', { n: issue + 1 });
    const issue = (index: number) =>
      named
        ? t(`record.issues.i${index}.name`, { defaultValue: issueNumber(index) })
        : issueNumber(index);
    /** An end of an issue's scale: its name, or the number itself when the issue has none. */
    const pole = (index: number, end: 'low' | 'high') => {
      const bound = end === 'low' ? '0' : '1';
      return named ? t(`record.issues.i${index}.${end}`, { defaultValue: bound }) : bound;
    };
    const number = (value: number) =>
      value.toLocaleString(language, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const share = (value: number) =>
      value.toLocaleString(language, { style: 'percent', maximumFractionDigits: 1 });
    const list = (items: string[]) =>
      new Intl.ListFormat(language, { type: 'conjunction' }).format(items);
    const party = (id: number) => t('record.party', { id });
    const citizen = (id: number) => t('record.citizen', { id });
    const article = (path: string) =>
      t(`record.articles.${path.replace('.', '_')}`, { defaultValue: path });
    const articleValue = (path: string, value: PolityRecordEntry['new']) => {
      if (value === null || value === undefined) return t('record.noLimit');
      if (typeof value === 'number') return SHARES.has(path) ? share(value) : String(value);
      return String(value).replaceAll('_', ' ');
    };
    const title = (entry: PolityRecordEntry) =>
      t(`record.kinds.${entry.kind}`, {
        issues: list(entry.moves.map((move) => issue(move.issue))),
        article: article(entry.article ?? ''),
        topic: entry.story ? t(`record.topics.${entry.story.topic}`) : '',
        to: entry.to,
      });
    const goal = (raw: string) => {
      const [aim, index] = raw.split(':');
      return t(`record.goals.${aim}`, { issue: issue(Number(index)), defaultValue: raw });
    };
    const date = (tick: number) => simulatedDate(tick, ticksPerYear);
    const when = (tick: number) => t('runFacts.tickValue', { ...date(tick) });
    return {
      t,
      issue,
      pole,
      number,
      share,
      list,
      party,
      citizen,
      article,
      articleValue,
      title,
      goal,
      date,
      when,
    };
  }, [t, language, named, ticksPerYear]);
}
