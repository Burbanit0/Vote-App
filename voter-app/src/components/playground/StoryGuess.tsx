import React from 'react';
import { useTranslation } from 'react-i18next';
import { useVotingLabels } from '../../hooks/useVotingLabels';
import { fieldWinnerName } from '../../lib/playgroundVoting';
import { track } from '../../lib/analytics';
import type { StoryQuestion } from '../../lib/storyGuess';
import { CandidateChoices } from '../play/GuessPrompt';
import { useInstrumentCtx, useJourneyCtx } from './PlaygroundController';

// The guess in a guided story (PREDICT_THEN_REVEAL.md, P7-2a): asked on a scene about the
// next one, answered by a tap that opens it, then told right or wrong. Nothing is kept.

export const StoryQuestionBlock: React.FC<{
  question: StoryQuestion;
  onGuess: (name: string) => void;
}> = ({ question, onGuess }) => {
  const { t } = useTranslation('playground');
  const { ruleLabels } = useVotingLabels();
  const id = React.useId();
  return (
    <div data-testid="story-question" role="group" aria-labelledby={id} className="mt-2">
      <p id={id} className="text-sm font-bold text-primary">
        {t(question.newCandidates ? 'stories.guess.askField' : 'stories.guess.askRule', {
          rule: ruleLabels[question.rule],
        })}
      </p>
      <CandidateChoices
        names={question.names}
        testId="story-guess"
        onChoose={(i) => onGuess(question.names[i])}
      />
    </div>
  );
};

/** Right or wrong, against the winner the screen shows when the scene opens. Mounted once per
 * answered scene (keyed by it), so a later drag does not rewrite what was said. */
export const StoryVerdict: React.FC<{ guess: string; story: string }> = ({ guess, story }) => {
  const { t } = useTranslation('playground');
  const { expressedVoters, leaderCandidates } = useInstrumentCtx();
  const { leaderRule } = useJourneyCtx();
  const [winner] = React.useState(() =>
    fieldWinnerName(expressedVoters, leaderCandidates, leaderRule)
  );
  const ref = React.useRef<HTMLParagraphElement>(null);
  React.useEffect(() => {
    // The button that was pressed is gone: focus lands on the answer, which a screen reader
    // reads, and Tab goes on to the next question and "Next".
    ref.current?.focus({ preventScroll: true });
    track('guess_made', { correct: guess === winner, story });
  }, []);
  return (
    <p ref={ref} data-testid="story-verdict" tabIndex={-1} className="mt-2 text-sm font-bold">
      {t(guess === winner ? 'stories.guess.hit' : 'stories.guess.miss', {
        guess,
        winner,
        // Names are text, not HTML: React escapes them, i18next must not as well.
        interpolation: { escapeValue: false },
      })}
    </p>
  );
};
