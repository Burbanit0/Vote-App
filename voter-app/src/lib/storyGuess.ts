// storyGuess.ts — which scenes of a guided story ask the visitor to guess the winner
// first (PREDICT_THEN_REVEAL.md, P7-2a).
import type { Story, StoryStep } from './stories';
import type { Rule } from './playgroundVoting';

export interface StoryQuestion {
  /** The rule of the scene being looked at, which the screen must still show. */
  current: Rule;
  /** The rule and the names of the next scene. */
  rule: Rule;
  names: string[];
  /** The next scene has other candidates, not only another rule. */
  newCandidates: boolean;
}

/** What a scene shows: each step patches only what changes from the one before. */
function sceneAt(steps: StoryStep[], idx: number) {
  const upTo = steps.slice(0, idx + 1);
  return {
    rule: upTo.reduce<Rule | undefined>((v, s) => s.rule ?? v, undefined),
    candidates: upTo.reduce((v, s) => s.config?.candidates ?? v, steps[0].config?.candidates),
  };
}

/** The question asked on scene `idx` about the next one: only when the next scene changes
 * the counting rule or the candidates. Asked whether or not the winner changes, which would
 * otherwise give the answer away. Assembly stories have seats, not a winner. */
export function questionAt(story: Story, idx: number): StoryQuestion | null {
  if (story.mode !== 'leader' || idx + 1 >= story.steps.length) return null;
  const now = sceneAt(story.steps, idx);
  const next = sceneAt(story.steps, idx + 1);
  if (!now.rule || !next.rule || !next.candidates) return null;
  const newCandidates = JSON.stringify(now.candidates) !== JSON.stringify(next.candidates);
  if (next.rule === now.rule && !newCandidates) return null;
  return {
    current: now.rule,
    rule: next.rule,
    names: next.candidates.map((c) => c.name),
    newCandidates,
  };
}
