import React from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCircle2, Circle } from 'lucide-react';
import { create } from 'zustand';
import { useInstrumentCtx, useJourneyCtx, useStoreCtx } from './PlaygroundController';
import { NOT_A_COMPUTER, useMediaQuery } from '@/hooks/useMediaQuery';
import { isSpatialSource } from '../../stores/useElectionStore';
import { MAX_CANDIDATES } from '../../lib/candidateEditing';
import { applyBlankVote, applyTurnout, type NamedPt } from '../../lib/playgroundVoting';
import {
  CHALLENGES,
  checkChallenges,
  fieldEdit,
  isByHand,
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

type Met = Record<ChallengeId, Facts | null>;

const Challenges: React.FC = () => {
  const { config, mode, prefSource, behavior, turnout, blank } = useStoreCtx();
  const { storyOpen } = useJourneyCtx();
  const { voters, leaderCandidates } = useInstrumentCtx();
  const notAComputer = useMediaQuery(NOT_A_COMPUTER);
  const { t, i18n } = useTranslation('playground');
  const done = useChallenges((s) => s.done);
  const added = useChallenges((s) => s.added);
  // Met without the visitor having made it so (a preset, say): said, not ticked.
  const [already, setAlready] = React.useState<ChallengeId[]>([]);
  const field = React.useRef<typeof config.candidates | null>(null); // the last one seen
  const held = React.useRef<Met | null>(null); // what held at the last settled look
  const moved = React.useRef(false); // the visitor has moved or added since that look
  // Hidden during a story, in the assembly, where nothing is on a map, and under tactical voting
  // (these goals count sincere ballots, and the winners above would differ).
  const shown =
    mode === 'leader' &&
    !storyOpen &&
    !notAComputer &&
    behavior === 'sincere' &&
    isSpatialSource(prefSource);

  // Every change, as it happens: what it was, and who was added. Two quick edits are two.
  React.useEffect(() => {
    const next = config.candidates;
    const prev = field.current;
    field.current = shown ? next : null;
    if (!shown) return;
    if (!isByHand(next)) {
      // A field loaded whole: a new starting point, with nobody added by the visitor in it.
      held.current = null;
      moved.current = false;
      useChallenges.setState({ added: [] });
      return;
    }
    const edit = prev && prev !== next ? fieldEdit(prev, next) : null;
    if (!edit) {
      // A removal is not a move: nothing it makes true is earned.
      if (prev && next.length < prev.length) moved.current = false;
      return;
    }
    const names = useChallenges.getState().added;
    if (edit.kind === 'rename') {
      if (names.includes(edit.from)) useChallenges.setState({ added: [...names, edit.name] });
      return;
    }
    if (edit.kind === 'add') useChallenges.setState({ added: [...names, edit.name] });
    moved.current = true;
  }, [shown, config.candidates]);

  // The goals, once the field has been still.
  React.useEffect(() => {
    if (!shown) {
      held.current = null;
      moved.current = false;
      return;
    }
    const counting = (cands: NamedPt[]) => {
      const came = applyTurnout(voters, cands, turnout.model, turnout.intensity).voters;
      return blank.enabled ? applyBlankVote(came, cands, true, blank.intensity).expressed : came;
    };
    const settle = () => {
      const { added: names, done: before } = useChallenges.getState();
      const met = checkChallenges(counting, leaderCandidates, names);
      let ticked = before;
      if (held.current && moved.current) {
        for (const id of CHALLENGES) {
          if (!ticked[id] && !held.current[id] && met[id]) ticked = { ...ticked, [id]: met[id] };
        }
      }
      useChallenges.setState({ done: ticked });
      held.current = met;
      moved.current = false;
      setAlready(CHALLENGES.filter((id) => met[id] && !ticked[id]));
    };
    // The first look is the starting point; later ones wait for the field to settle.
    if (!held.current) {
      settle();
      return;
    }
    const timer = window.setTimeout(settle, SETTLE_MS);
    return () => window.clearTimeout(timer);
  }, [shown, config.candidates, leaderCandidates, voters, turnout, blank]);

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
          // No room to add one, and none of those on the map is the visitor's to drag.
          const full =
            id === 'spoiler' &&
            !facts &&
            config.candidates.length >= MAX_CANDIDATES &&
            !config.candidates.some((c) => added.includes(c.name));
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
                <p
                  role="status"
                  data-testid={`challenge-${id}-met`}
                  className="text-muted-foreground"
                >
                  {facts && sentence(id, facts)}
                </p>
                {!facts && already.includes(id) && (
                  <p
                    data-testid={`challenge-${id}-already`}
                    className="text-xs text-muted-foreground"
                  >
                    {t('challenges.already')}
                  </p>
                )}
                {full && (
                  <p data-testid={`challenge-${id}-full`} className="text-xs text-muted-foreground">
                    {t('challenges.full')}
                  </p>
                )}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
};

export default Challenges;
