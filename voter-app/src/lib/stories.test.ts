import { describe, it, expect } from 'vitest';
import { drawName } from './tieLot';
import { STORIES, storiesForMode, storyById, type StoryStep } from './stories';
import {
  sampleVoters,
  fieldWinnerName,
  applyBlankVote,
  computeRanks,
  computeScores,
  ruleWinnerFromRanks,
  condorcetWinnerIdx,
  pluralityCounts,
  type NamedPt,
  type Dims,
} from './playgroundVoting';
import { composeElectorate } from './playgroundElectorate';
import { blankVerdict, type BlankVerdict } from './blankVote';
import type { PlaygroundState } from '../stores/useElectionStore';
import pgEn from '../i18n/locales/playground.en';
import pgFr from '../i18n/locales/playground.fr';
import { STORY_CLAIMS, type StoryClaim } from './storyClaims';

// Resolve the electorate + candidates as they stand *at* a given step, by folding
// the story's step patches up to and including it (steps patch only what changes).
// Mirrors PlaygroundController: simple ideology → sampleVoters; composed mixture →
// composeElectorate. This is the harness AND the guarantee that every beat's
// claimed winner survives a coordinate/seed drift.
function stateAt(storyId: string, stepId: string) {
  const story = storyById(storyId)!;
  let candidates: NamedPt[] = [];
  let num_voters = 300;
  let seed = 42;
  let ideology = 'random';
  let dims: Dims = 2;
  let valence = false;
  let rule = 'plurality';
  let electorate: PlaygroundState['electorate'] | null = null;
  let blank: PlaygroundState['blank'] | null = null;
  for (const s of story.steps) {
    if (s.config?.candidates) candidates = s.config.candidates as NamedPt[];
    if (s.config?.num_voters != null) num_voters = s.config.num_voters;
    if (s.config?.seed != null) seed = s.config.seed;
    if (s.config?.ideology != null) ideology = s.config.ideology;
    if (s.playground?.space) {
      dims = s.playground.space.dims;
      valence = s.playground.space.valenceEnabled;
    }
    if (s.playground?.electorate) electorate = s.playground.electorate;
    if (s.playground?.blank) blank = s.playground.blank;
    if (s.rule) rule = s.rule;
    if (s.id === stepId) break;
  }
  const voters =
    electorate?.mode === 'composed'
      ? composeElectorate(
          electorate.communities,
          electorate.correlation,
          num_voters,
          seed,
          dims,
          electorate.noise
        ).voters
      : sampleVoters(num_voters, seed, ideology, dims);
  const cands: NamedPt[] = candidates.map((c) => ({
    ...c,
    y: dims >= 2 ? c.y : 0,
    z: dims >= 3 ? (c.z ?? 0) : 0,
    valence: valence ? (c.valence ?? 0) : 0,
  }));
  return { voters, cands, rule, blank };
}

// Mirrors PlaygroundController's blank-vote derivation: split the electorate,
// re-run the rule on the expressed ballots only, then judge the RULE's winner
// (not the plurality leader) against the chosen constitutional regime.
const blankVerdictAt = (storyId: string, stepId: string): BlankVerdict | null => {
  const { voters, cands, rule, blank } = stateAt(storyId, stepId);
  if (!blank?.enabled) return null;
  const { expressed, blankCount } = applyBlankVote(voters, cands, true, blank.intensity);
  const m = cands.length;
  const ranks = computeRanks(expressed, cands);
  const scores = computeScores(expressed, cands);
  const w = ruleWinnerFromRanks(ranks, m, rule as never, scores);
  const firstPrefCounts = new Array(m).fill(0);
  for (const r of ranks) firstPrefCounts[r[0]] += 1;
  const total = expressed.length + blankCount;
  const shares = firstPrefCounts.map((c) => c / total);
  return blankVerdict(shares, blankCount / total, blank.lens, w);
};

const winnerAt = (storyId: string, stepId: string): string | null => {
  const { voters, cands, rule } = stateAt(storyId, stepId);
  return fieldWinnerName(voters, cands, rule as never);
};

// The strict Condorcet winner at a step (beats every rival head-to-head), or null on a
// cycle. The `condorcet` rule is Copeland, which always names someone, so a beat that
// says "the Condorcet winner" (or "there is none") is checked against this, not the rule.
const strictCondorcetAt = (storyId: string, stepId: string): string | null => {
  const { voters, cands } = stateAt(storyId, stepId);
  const i = condorcetWinnerIdx(computeRanks(voters, cands), cands.length);
  return i < 0 ? null : cands[i].name;
};

// Winner under an arbitrary rule at a step (candidates fixed at that step).
const winnerWithRule = (storyId: string, stepId: string, rule: string): string | null => {
  const { voters, cands } = stateAt(storyId, stepId);
  return fieldWinnerName(voters, cands, rule as never);
};

describe('stories — registry integrity', () => {
  it('every step beatKey and every title/tagline exists in FR and EN', () => {
    const keys: string[] = [];
    for (const st of STORIES) {
      keys.push(st.titleKey, st.taglineKey);
      for (const step of st.steps) keys.push(step.beatKey);
    }
    const resolve = (bundle: Record<string, unknown>, dotted: string): unknown =>
      dotted.split('.').reduce<unknown>((o, k) => (o as Record<string, unknown>)?.[k], bundle);
    for (const k of keys) {
      expect(resolve(pgFr, k), `FR missing ${k}`).toBeTypeOf('string');
      expect(resolve(pgEn, k), `EN missing ${k}`).toBeTypeOf('string');
    }
  });

  it('story ids are unique and steps are non-empty', () => {
    const ids = STORIES.map((s) => s.id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const s of STORIES) expect(s.steps.length).toBeGreaterThan(0);
  });

  it('the first step of every story sets its mode, a moment and a space (+ a rule in leader mode)', () => {
    for (const s of STORIES) {
      const first: StoryStep = s.steps[0];
      expect(first.mode, s.id).toBe(s.mode);
      expect(first.moment, s.id).toBeTruthy();
      expect(first.playground?.space, s.id).toBeTruthy();
      if (s.mode === 'leader') expect(first.rule, s.id).toBeTruthy();
    }
  });

  it('storiesForMode partitions the registry and both instruments have stories', () => {
    const leader = storiesForMode('leader');
    const parliament = storiesForMode('parliament');
    expect(leader.length).toBeGreaterThan(0);
    expect(parliament.length).toBeGreaterThan(0);
    expect(leader.length + parliament.length).toBe(STORIES.length);
  });

  it('parliament stories patch a COMPLETE assembly object (setPlayground merges shallowly)', () => {
    const keys = ['structure', 'seats', 'threshold', 'apportionment', 'strategic_desertion'];
    for (const s of storiesForMode('parliament')) {
      for (const step of s.steps) {
        const asm = step.playground?.assembly;
        if (!asm) continue;
        for (const k of keys) expect(asm, `${s.id}/${step.id}`).toHaveProperty(k);
      }
    }
    // …and at least one step per parliament story must actually move an assembly knob.
    for (const s of storiesForMode('parliament')) {
      expect(
        s.steps.some((st) => st.playground?.assembly),
        s.id
      ).toBe(true);
    }
  });
});

describe('stories — load-bearing outcomes hold on the seeded electorate', () => {
  it('spoiler: 2-way plurality elects Gore; the entrant flips it to Bush; IRV & Condorcet restore Gore', () => {
    expect(winnerAt('spoiler', 'duel')).toBe('Gore');
    expect(winnerAt('spoiler', 'enter')).toBe('Bush'); // Nader spoils
    expect(winnerAt('spoiler', 'irv')).toBe('Gore'); // spoiler neutralised
    expect(winnerAt('spoiler', 'condorcet')).toBe('Gore');
    expect(strictCondorcetAt('spoiler', 'condorcet')).toBe('Gore'); // "the majority prefers head-to-head"
  });

  it('squeeze: the centrist is the Condorcet winner but IRV eliminates them first', () => {
    expect(winnerAt('squeeze', 'condorcet')).toBe('Centre');
    expect(strictCondorcetAt('squeeze', 'condorcet')).toBe('Centre');
    expect(winnerAt('squeeze', 'irv')).not.toBe('Centre');
  });

  it('paradox: same electorate, three different winners under plurality / IRV / approval', () => {
    expect(winnerAt('paradox', 'plurality')).toBe('Alice');
    expect(winnerAt('paradox', 'irv')).toBe('Carol');
    expect(winnerAt('paradox', 'approval')).toBe('Bob');
    // three distinct crowns from one electorate — the paradox made concrete
    const winners = new Set([
      winnerAt('paradox', 'plurality'),
      winnerAt('paradox', 'irv'),
      winnerAt('paradox', 'approval'),
    ]);
    expect(winners.size).toBe(3);
  });

  it('paradox: the blocs form a cycle, so there is no Condorcet winner (Copeland names Carol by the lot)', () => {
    expect(strictCondorcetAt('paradox', 'condorcet')).toBeNull();
    // Each wins one duel and loses one, so nothing in Copeland separates them: the seeded lot
    // draws over the three names (the story's copy says so, in both languages).
    expect(winnerAt('paradox', 'condorcet')).toBe(drawName(['Alice', 'Bob', 'Carol']));
    expect(winnerAt('paradox', 'condorcet')).toBe('Carol');
  });

  // The lesser-evil copy names a favourite to drop: it has to be the weaker left candidate, or
  // the advice is backwards. Every other sentence of the story follows from that one.
  it('utile: drop the weaker left candidate for the stronger, and the later beats hold', () => {
    const { voters, cands } = stateAt('utile', 'sincere');
    const ranks = computeRanks(voters, cands);
    const first = pluralityCounts(
      ranks,
      cands.map(() => true),
      cands.length
    );
    const [weak, strong] = ['Gauche', 'Écolo'].map((n) => cands.findIndex((c) => c.name === n));
    // Plurality elects the Right, and would not if the weaker side's voters moved over.
    expect(first[weak]).toBeLessThan(first[strong]);
    expect(winnerAt('utile', 'tempt')).toBe('Droite');
    expect(first[weak] + first[strong]).toBeGreaterThan(voters.length / 2);
    // "You approve both": every voter with that favourite does (a score of at least 0.5).
    const mine = computeScores(voters, cands).filter((_, i) => ranks[i][0] === weak);
    expect(mine.every((s) => s[weak] >= 0.5 && s[strong] >= 0.5)).toBe(true);
    // "If she is eliminated, your vote slides to" the other: she goes first, all go to it.
    expect(Math.min(...first)).toBe(first[weak]);
    expect(ranks.filter((r) => r[0] === weak).every((r) => r[1] === strong)).toBe(true);
    expect(winnerAt('utile', 'irv')).toBe('Écolo');
    expect(winnerAt('utile', 'approval')).toBe('Écolo');
    // The opening names the weaker one as the favourite, and only that one.
    for (const bundle of [pgEn, pgFr]) {
      expect(bundle.stories.utile.steps.sincere).toContain('Gauche');
      expect(bundle.stories.utile.steps.sincere).not.toContain('Écolo');
    }
    expect(pgEn.stories.utile.steps.tempt).toContain('drop Gauche for the sturdier Écolo');
    expect(pgFr.stories.utile.steps.tempt).toContain('abandonner Gauche pour Écolo');
    for (const bundle of [pgEn, pgFr]) {
      const steps = bundle.stories.utile.steps;
      // The favourite is named first in the approval and instant-runoff beats.
      for (const beat of [steps.approval, steps.irv]) {
        expect(beat.indexOf('Gauche')).toBeGreaterThan(-1);
        expect(beat.indexOf('Gauche')).toBeLessThan(beat.indexOf('Écolo'));
      }
    }
  });

  // The seats are the backend's (test_story_parliament_figures.py): here, the copy states them.
  it('structures: the copy says who gets no seat under PR, and how many districts the Greens win', () => {
    const { pr, fptp } = pgEn.stories.structures.steps;
    expect(pr).toContain('the Sovereignists, on 4.1 %, get no seat');
    expect(fptp).toContain('winning only 8 of the 100 districts');
    const fr = pgFr.stories.structures.steps;
    expect(fr.pr).toContain('les Souverainistes, à 4,1 %, n’ont aucun siège');
    expect(fr.fptp).toContain('ne remportant que 8 des 100 circonscriptions');
  });

  it('valence: position elects the incumbent; quality (valence on) elects the reformer', () => {
    expect(winnerAt('valence', 'position')).toBe('Sortant');
    expect(winnerAt('valence', 'quality')).toBe('Réformateur');
  });

  it('five: one electorate, five methods, three winners (the tagline says so)', () => {
    const rules = ['plurality', 'irv', 'borda', 'condorcet', 'approval'];
    const winners = new Set(rules.map((r) => winnerWithRule('five', 'plurality', r)));
    expect(winners.size).toBe(3);
  });

  it('clones: B wins the duel; a clone of A flips Borda to A; Condorcet and IRV resist the trick', () => {
    expect(winnerAt('clones', 'duel')).toBe('B');
    expect(winnerAt('clones', 'clone')).toBe('A');
    expect(winnerAt('clones', 'condorcet')).toBe('B');
    expect(strictCondorcetAt('clones', 'condorcet')).toBe('B'); // "B still beats both A AND A2"
    expect(winnerAt('clones', 'irv')).toBe('B');
  });

  it('blank: Camille wins cleanly among those who picked someone', () => {
    expect(winnerAt('blank', 'clean')).toBe('Camille');
  });

  it("blank: today's law elects Camille anyway — blank excluded from the count", () => {
    const v = blankVerdictAt('blank', 'todayLaw');
    expect(v?.outcome).toBe('elected');
    expect(v?.redo).toBe(false);
    // Most of the electorate went blank, yet the law elects Camille regardless.
    expect(v?.winnerShareOfExprimes).toBeGreaterThan(0.9);
  });

  it('blank: counting it in the exprimés strips the majority — no clear mandate', () => {
    const v = blankVerdictAt('blank', 'ifCounted');
    expect(v?.outcome).toBe('no_majority');
    expect(v?.redo).toBe(true);
    expect(v?.winnerShareOfExprimes).toBeLessThan(0.5);
  });

  it('blank: under the competitive (Uruguay) regime, the blank outpolls everyone and the field reopens', () => {
    const v = blankVerdictAt('blank', 'competitive');
    expect(v?.outcome).toBe('blank_wins');
    expect(v?.winner).toBeNull();
    expect(v?.redo).toBe(true);
  });

  it('monotonie: Nora wins IRV; once the swing bloc promotes her to 1st choice, Yanis wins instead', () => {
    expect(winnerAt('monotonie', 'avant')).toBe('Nora');
    expect(winnerAt('monotonie', 'apres')).toBe('Yanis');
  });

  it('monotonie: Nora truly gains first-preference support between the two beats', () => {
    const firstPrefShare = (stepId: string, name: string) => {
      const { voters, cands } = stateAt('monotonie', stepId);
      const ranks = computeRanks(voters, cands);
      const idx = cands.findIndex((c) => c.name === name);
      return ranks.filter((r) => r[0] === idx).length / ranks.length;
    };
    expect(firstPrefShare('apres', 'Nora')).toBeGreaterThan(firstPrefShare('avant', 'Nora'));
  });

  it('renversement: Malik wins plurality both as cast and with every ballot reversed', () => {
    expect(winnerAt('renversement', 'avant')).toBe('Malik');
    expect(winnerAt('renversement', 'inverse')).toBe('Malik');
  });

  it('soutien: Léa wins approval; once the swing bloc sincerely also approves Hugo, he overtakes her', () => {
    expect(winnerAt('soutien', 'avant')).toBe('Léa');
    expect(winnerAt('soutien', 'apres')).toBe('Hugo');
  });

  it('soutien: the swing bloc’s favourite (first preference) never changes across the two beats', () => {
    const firstPrefShare = (stepId: string, name: string) => {
      const { voters, cands } = stateAt('soutien', stepId);
      const ranks = computeRanks(voters, cands);
      const idx = cands.findIndex((c) => c.name === name);
      return ranks.filter((r) => r[0] === idx).length / ranks.length;
    };
    expect(firstPrefShare('apres', 'Léa')).toBeCloseTo(firstPrefShare('avant', 'Léa'), 1);
  });
});

// ── STORY_CLAIMS: every name and number the copy states (PLAN_BEYOND_CI W1.3) ───────

// What the claim measures at its step, in percent (or the winner's name).
function measured(claim: StoryClaim): string | number | null {
  switch (claim.kind) {
    case 'winner':
      return winnerAt(claim.story, claim.step);
    case 'winnerShareOfExprimes':
      return 100 * (blankVerdictAt(claim.story, claim.step)?.winnerShareOfExprimes ?? Number.NaN);
    case 'blankShare': {
      const { voters, cands, blank } = stateAt(claim.story, claim.step);
      const { blankCount } = applyBlankVote(voters, cands, true, blank?.intensity ?? 0);
      return (100 * blankCount) / voters.length;
    }
    case 'firstPref':
    case 'approval': {
      const { voters, cands } = stateAt(claim.story, claim.step);
      const idx = cands.findIndex((c) => c.name === claim.candidate);
      expect(
        idx,
        `no candidate ${claim.candidate} at ${claim.story}/${claim.step}`
      ).toBeGreaterThanOrEqual(0);
      if (claim.kind === 'approval') {
        // The client engine's approval rule (winApproval): a score of at least 0.5.
        return (
          (100 * computeScores(voters, cands).filter((s) => s[idx] >= 0.5).length) / voters.length
        );
      }
      const counts = pluralityCounts(
        computeRanks(voters, cands),
        cands.map(() => true),
        cands.length
      );
      return (100 * counts[idx]) / voters.length;
    }
    default: {
      const unhandled: never = claim;
      throw new Error(`unhandled claim ${JSON.stringify(unhandled)}`);
    }
  }
}

const beatText = (bundle: Record<string, unknown>, claim: StoryClaim): string => {
  const step = storyById(claim.story)?.steps.find((st) => st.id === claim.step);
  const text = step?.beatKey
    .split('.')
    .reduce<unknown>((o, k) => (o as Record<string, unknown>)?.[k], bundle);
  return typeof text === 'string' ? text : '';
};

describe('stories — every name and number the copy states holds on the engine (STORY_CLAIMS)', () => {
  it.each(
    STORY_CLAIMS.map(
      (claim) => [`${claim.story}/${claim.step}: ${JSON.stringify(claim)}`, claim] as const
    )
  )('%s', (_, claim) => {
    const value = measured(claim);
    if (claim.kind === 'winner') {
      expect(value).toBe(claim.expected);
      for (const bundle of [pgEn, pgFr]) expect(beatText(bundle, claim)).toContain(claim.expected);
    } else {
      // The copy rounds (38.5% is printed 38%): half a point either way.
      expect(Math.abs((value as number) - claim.pct)).toBeLessThanOrEqual(0.5);
      // ...and the beat prints that number ("56%" in EN, "56 %" in FR).
      for (const bundle of [pgEn, pgFr]) {
        expect(beatText(bundle, claim)).toMatch(new RegExp(`\\b${claim.pct}\\s?%`));
      }
    }
  });

  it('every claim names a real story step', () => {
    for (const claim of STORY_CLAIMS) {
      expect(
        storyById(claim.story)?.steps.some((st) => st.id === claim.step),
        `${claim.story}/${claim.step}`
      ).toBe(true);
    }
  });
});
