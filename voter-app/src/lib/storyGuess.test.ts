import { describe, it, expect } from 'vitest';
import { questionAt } from './storyGuess';
import { storyById } from './stories';

describe('questionAt', () => {
  it('asks nothing when the scenes do not say what is counted, or who stands', () => {
    const spoiler = storyById('spoiler')!;
    const withSteps = (...steps: object[]) => ({
      ...spoiler,
      steps: steps.map((s, i) => ({ id: `${i}`, beatKey: '', ...s })),
    });
    // A rule that only appears on the next scene, then no candidates at all.
    expect(questionAt(withSteps({}, { rule: 'borda' }), 0)).toBeNull();
    expect(questionAt(withSteps({ rule: 'plurality' }, { rule: 'borda' }), 0)).toBeNull();
  });
});
