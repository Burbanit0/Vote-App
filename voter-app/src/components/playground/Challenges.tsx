import React from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCircle2, Circle } from 'lucide-react';
import { create } from 'zustand';
import { useInstrumentCtx, useJourneyCtx, useStoreCtx } from './PlaygroundController';
import { NOT_A_COMPUTER, useMediaQuery } from '@/hooks/useMediaQuery';
import { isSpatialSource } from '../../stores/useElectionStore';
import { MAX_CANDIDATES } from '../../lib/candidateEditing';
import {
  CHALLENGES,
  checkChallenges,
  fieldEdit,
  type ChallengeId,
  type Facts,
} from '../../lib/challenges';

// Three challenges under the map (PREDICT_THEN_REVEAL.md, P7-2b): ticked when the visitor's own
// move or added candidate makes one true. In memory only: a reload starts over.
export const useChallenges = create<{
  done: Partial<Record<ChallengeId, Facts>>;
  added: string[];
}>(() => ({ done: {}, added: [] }));

/** The field must have been still this long: dragging through a zone is not meeting a goal. */
export const SETTLE_MS = 500;

type Seen = {
  field: Parameters<typeof fieldEdit>[0];
  met: Record<ChallengeId, Facts | null>;
};

const Challenges: React.FC = () => {
  const { config, mode, prefSource } = useStoreCtx();
  const { storyOpen } = useJourneyCtx();
  const { leaderCandidates, expressedVoters } = useInstrumentCtx();
  const notAComputer = useMediaQuery(NOT_A_COMPUTER);
  const { t, i18n } = useTranslation('playground');
  const done = useChallenges((s) => s.done);
  // Met without the visitor having made it so (a preset, say): said, not ticked.
  const [already, setAlready] = React.useState<ChallengeId[]>([]);
  const last = React.useRef<Seen | null>(null);
  const shown = mode === 'leader' && !storyOpen && !notAComputer && isSpatialSource(prefSource);

  React.useEffect(() => {
    // Hidden (a story, the assembly): what happens meanwhile is not a move of this field.
    if (!shown) {
      last.current = null;
      return;
    }
    const settle = () => {
      const before = last.current;
      const edit = before && fieldEdit(before.field, config.candidates);
      let { added, done: ticked } = useChallenges.getState();
      if (edit?.kind === 'add') added = [...added, edit.name];
      if (edit?.kind === 'rename' && added.includes(edit.from)) added = [...added, edit.name];
      const met = checkChallenges(expressedVoters, leaderCandidates, added);
      if (before && (edit?.kind === 'move' || edit?.kind === 'add')) {
        for (const id of CHALLENGES) {
          if (!ticked[id] && !before.met[id] && met[id]) ticked = { ...ticked, [id]: met[id] };
        }
      }
      useChallenges.setState({ added, done: ticked });
      last.current = { field: config.candidates, met };
      setAlready(CHALLENGES.filter((id) => met[id] && !ticked[id]));
    };
    // The first look is the starting point; later ones wait for the field to settle.
    if (!last.current) {
      settle();
      return;
    }
    const timer = window.setTimeout(settle, SETTLE_MS);
    return () => window.clearTimeout(timer);
  }, [shown, config.candidates, leaderCandidates, expressedVoters]);

  if (!shown) return null;

  const sentence = (id: ChallengeId, facts: Facts) =>
    t(`challenges.met.${id}`, {
      ...facts,
      pct: Number(facts.pct).toLocaleString(i18n.language, { maximumFractionDigits: 1 }),
      // Names are text, not HTML: React escapes them, i18next must not as well.
      interpolation: { escapeValue: false },
    });

  return (
    <section
      data-testid="challenges"
      aria-labelledby="challenges-title"
      className="border border-border bg-card p-4"
    >
      <h2 id="challenges-title" className="font-display text-xl leading-none font-extrabold">
        {t('challenges.title')}
      </h2>
      <p className="mt-1 text-xs text-muted-foreground">{t('challenges.hint')}</p>
      <ul className="mt-3 flex flex-col gap-3">
        {CHALLENGES.map((id) => {
          const facts = done[id];
          const full = id === 'spoiler' && !facts && config.candidates.length >= MAX_CANDIDATES;
          const Icon = facts ? CheckCircle2 : Circle;
          return (
            <li
              key={id}
              data-testid={`challenge-${id}`}
              data-done={facts ? 'true' : 'false'}
              className="flex gap-2 text-sm"
            >
              <Icon
                aria-hidden
                className={`mt-0.5 h-4 w-4 shrink-0 ${facts ? 'text-primary' : 'text-muted-foreground'}`}
              />
              <div className="min-w-0">
                <p className={facts ? 'font-bold' : undefined}>
                  <span className="sr-only">
                    {t(facts ? 'challenges.done' : 'challenges.notDone')}{' '}
                  </span>
                  {t(`challenges.goals.${id}`)}
                </p>
                {/* Always there, so that a screen reader reads what arrives in it. */}
                <p role="status" className="text-muted-foreground">
                  {facts && sentence(id, facts)}
                </p>
                {!facts && already.includes(id) && (
                  <p className="text-xs text-muted-foreground">{t('challenges.already')}</p>
                )}
                {full && <p className="text-xs text-muted-foreground">{t('challenges.full')}</p>}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
};

export default Challenges;
