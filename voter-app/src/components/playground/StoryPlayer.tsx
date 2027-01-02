import React from 'react';
import { useTranslation } from 'react-i18next';
import ReportContentError from '../shared/ui/ReportContentError';
import {
  Ghost,
  Minimize2,
  RefreshCw,
  Swords,
  Sparkles,
  Shuffle,
  Scissors,
  Landmark,
  Divide,
  Copy,
  Ban,
  TrendingUp,
  Repeat,
  ThumbsUp,
  BookOpen,
  X,
  type LucideIcon,
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { useStoreCtx, useJourneyCtx } from './PlaygroundController';
import { NOT_A_COMPUTER, useMediaQuery } from '@/hooks/useMediaQuery';
import { StoryQuestionBlock, StoryVerdict } from './StoryGuess';
import { questionAt } from '../../lib/storyGuess';
import { storiesForMode, storyById, type Story, type StoryStep } from '../../lib/stories';
import { track } from '../../lib/analytics';
import {
  DEFAULT_CONFIG,
  DEFAULT_PLAYGROUND,
  holdSettings,
  isSpatialSource,
  releaseSettings,
  type PlaygroundMode,
} from '../../stores/useElectionStore';

// StoryPlayer — the "histoires" surface. A story is scripted data (lib/stories.ts);
// this component is the thin player that applies each beat's patch through the SAME
// context setters the user drives by hand, so a story is just a guided tour of the
// live instrument (never a parallel mock). While it plays, the visitor's own settings
// are held aside and unsaved; quitting or leaving the page puts them back, so a story
// never eats their setup.

const ICONS: Record<string, LucideIcon> = {
  Ghost,
  Minimize2,
  RefreshCw,
  Swords,
  Sparkles,
  Shuffle,
  Scissors,
  Landmark,
  Divide,
  Copy,
  Ban,
  TrendingUp,
  Repeat,
  ThumbsUp,
};

const StoryPlayer: React.FC = () => {
  // Only the store + journey slices: a story patches settings, the rule and
  // the moment, never live spatial data -- so it isn't re-rendered by every
  // candidate drag or scorecard recompute. `ctx` is only ever read property
  // by property below (never as a whole object/dependency), so a fresh
  // spread per render is harmless.
  const ctx = { ...useStoreCtx(), ...useJourneyCtx() };
  const { t } = useTranslation('playground');
  const [pickerOpen, setPickerOpen] = React.useState(false);
  const [active, setActive] = React.useState<Story | null>(null);
  const [stepIdx, setStepIdx] = React.useState(0);
  // The visitor's guess about the scene it opened; forgotten on leaving it. Never stored.
  const [guess, setGuess] = React.useState<{ scene: number; name: string } | null>(null);
  const noRoom = useMediaQuery(NOT_A_COMPUTER);
  // One completion event per playthrough, however often the user scrubs the end.
  const completed = React.useRef(false);

  // Apply one beat: patch only what the step declares, via the live setters. The first one
  // starts from the default settings, not the visitor's: a story's winners are checked from
  // those (stories.test.ts), and composed blocs or a strategic share left on would change them.
  const applyStep = (story: Story, idx: number) => {
    const step: StoryStep = story.steps[idx];
    if (idx === 0) {
      ctx.setConfig({ description: undefined, phenomenon: undefined, ...DEFAULT_CONFIG });
      ctx.setPlayground({ ...DEFAULT_PLAYGROUND, mode: story.mode });
    }
    if (step.mode) ctx.setMode(step.mode);
    if (step.config) ctx.setConfig(step.config);
    if (step.playground) ctx.setPlayground(step.playground);
    if (step.rule) ctx.setLeaderRule(step.rule);
    if (step.moment) ctx.setActiveMoment(step.moment);
  };

  const start = (story: Story) => {
    holdSettings({ rule: ctx.leaderRule, moment: ctx.activeMoment, lens: ctx.lens });
    setActive(story);
    setStepIdx(0);
    setGuess(null);
    setPickerOpen(false);
    completed.current = false;
    track('story_started', { story: story.id });
    // In the same render as the first beat: the challenges must not take the story's field for
    // one the visitor loaded.
    ctx.setStoryOpen(true);
    applyStep(story, 0);
  };

  const goto = (idx: number) => {
    if (!active) return;
    const clamped = Math.max(0, Math.min(active.steps.length - 1, idx));
    if (clamped === active.steps.length - 1 && !completed.current) {
      completed.current = true;
      track('story_completed', { story: active.id });
    }
    setStepIdx(clamped);
    setGuess(null);
    applyStep(active, clamped);
  };

  // `mode` lives inside PlaygroundState, so releasing the settings restores the
  // instrument too. `keepMode` overrides that for the one case where it would be
  // wrong: the user flipped the Dirigeant/Assemblée toggle themselves.
  const quit = (keepMode?: PlaygroundMode) => {
    const view = releaseSettings();
    if (keepMode) ctx.setMode(keepMode);
    // Nothing held: a scenario link has taken the instrument, and its rule and moment stay.
    if (view) {
      ctx.setLeaderRule(view.rule);
      ctx.setActiveMoment(view.moment);
    }
    setActive(null);
  };

  // Leaving the page ends the story without Quit. (A reload needs nothing: see holdSettings.)
  React.useEffect(
    () => () => {
      releaseSettings();
    },
    []
  );

  // Switching instrument abandons the story it was narrating — its beats describe
  // the other mode. The sandbox comes back, but on the mode the user just picked.
  React.useEffect(() => {
    if (active && active.mode !== ctx.mode) quit(ctx.mode);
  }, [ctx.mode]);

  // A scenario link opened mid-story (or the way back from one) replaces the sandbox the story
  // narrates: the story ends and that scenario stays (nothing is restored over it). The render
  // in which a story itself began does not count, whatever else changed in it, hence "was active before this render".
  const wasActive = React.useRef(false);
  React.useEffect(() => {
    if (!wasActive.current) return;
    setActive(null);
  }, [ctx.linkOpens]);
  React.useEffect(() => {
    wasActive.current = active !== null;
  });

  // The next scene's question, while this one is on screen as the story set it: under another
  // rule the screen no longer shows it, and a tactical result trails its count.
  const next = active ? questionAt(active, stepIdx) : null;
  const question =
    next &&
    !noRoom &&
    ctx.mode === 'leader' &&
    ctx.behavior === 'sincere' &&
    isSpatialSource(ctx.prefSource) &&
    ctx.leaderRule === next.current
      ? next
      : null;
  // Before paint: the other methods' winners must not show for a frame.
  const open = question !== null;
  React.useLayoutEffect(() => ctx.setGuessOpen(open), [open]);
  React.useEffect(() => () => ctx.setGuessOpen(false), []);
  // A story narrates its own electorate: the challenges step aside.
  const playing = active !== null;
  React.useLayoutEffect(() => ctx.setStoryOpen(playing), [playing]);
  React.useEffect(() => () => ctx.setStoryOpen(false), []);

  // Tactical voting makes the verdict moot: forget the guess, so it is not judged again.
  React.useEffect(() => {
    if (ctx.behavior !== 'sincere') setGuess(null);
  }, [ctx.behavior]);

  const answer = (name: string) => {
    goto(stepIdx + 1);
    setGuess({ scene: stepIdx + 1, name });
  };

  // Homepage hand-off: "/playground?story=<id>" auto-starts that story on mount.
  // Mount-only — `start` captures the pre-story sandbox as the restore point.
  React.useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('story');
    if (id) {
      const s = storyById(id);
      if (s) start(s);
    }
  }, []);

  // ── Active: the "now playing" banner ──────────────────────────────────────
  if (active) {
    const step = active.steps[stepIdx];
    const isLast = stepIdx === active.steps.length - 1;
    return (
      <div
        data-testid="story-bar"
        // Below lg the map sits far under the narration, so the bar sticks under the navbar
        // (48 px) and the reader scrolls to the map with the beat still in view (W3.4).
        // Opaque so the map does not show through; at most 40% of the screen, scrolling
        // inside, so a long beat on a short or landscape screen leaves room for the map.
        // tailwind.css pads page scrolling by the same amount (`[data-story-bar]`).
        data-story-bar
        data-scene={stepIdx + 1}
        className="mb-3 rounded-xl border border-primary/40 bg-primary/5 p-3 shadow-sm max-lg:sticky max-lg:top-12 max-lg:z-20 max-lg:max-h-[40svh] max-lg:overflow-y-auto max-lg:bg-card"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-primary/15 text-primary">
              <BookOpen aria-hidden className="h-3.5 w-3.5" />
            </span>
            <p className="truncate font-display text-sm font-semibold">{t(active.titleKey)}</p>
          </div>
          <Button
            data-testid="story-quit"
            variant="ghost"
            size="sm"
            className="h-7 shrink-0 gap-1 px-2 text-muted-foreground max-sm:-my-2"
            onClick={() => quit()}
          >
            <X aria-hidden className="h-3.5 w-3.5" />
            {t('stories.quit')}
          </Button>
        </div>

        {guess?.scene === stepIdx && ctx.behavior === 'sincere' && (
          <StoryVerdict key={`${active.id}-${stepIdx}`} guess={guess.name} story={active.id} />
        )}
        <p data-testid="story-beat" className="mt-2 text-sm leading-relaxed text-foreground">
          {t(step.beatKey)}
        </p>
        <p className="mt-1">
          <ReportContentError where={`story:${active.id}/${step.id}`} />
        </p>
        {question && <StoryQuestionBlock question={question} onGuess={answer} />}

        {/* On a phone the buttons are 44 px tall (W3.6); their negative margin keeps this row,
            and so the sticky bar, as high as before, so the map still fits under it (W3.4). */}
        <div className="mt-3 flex items-center justify-between gap-3 max-sm:[&>button]:-my-1.5">
          <Button
            data-testid="story-prev"
            variant="outline"
            size="sm"
            disabled={stepIdx === 0}
            onClick={() => goto(stepIdx - 1)}
          >
            {t('stories.prev')}
          </Button>

          <div className="flex items-center gap-2">
            <span className="flex items-center gap-1" aria-hidden>
              {active.steps.map((s, i) => (
                <span
                  key={s.id}
                  className={cn(
                    'h-1.5 w-1.5 rounded-full',
                    i === stepIdx ? 'bg-primary' : i < stepIdx ? 'bg-primary/40' : 'bg-border'
                  )}
                />
              ))}
            </span>
            <span className="text-sm font-bold text-muted-foreground">
              {t('stories.step', { n: stepIdx + 1, total: active.steps.length })}
            </span>
          </div>

          {isLast ? (
            <Button data-testid="story-restart" variant="outline" size="sm" onClick={() => goto(0)}>
              {t('stories.restart')}
            </Button>
          ) : (
            <Button
              data-testid="story-next"
              variant="primary"
              size="sm"
              onClick={() => goto(stepIdx + 1)}
            >
              {t('stories.next')}
            </Button>
          )}
        </div>
      </div>
    );
  }

  // ── Idle: the launcher + picker ───────────────────────────────────────────
  return (
    <div className="mb-3">
      <Button
        data-testid="story-launch"
        variant="outline"
        size="sm"
        className="gap-2"
        onClick={() => setPickerOpen((o) => !o)}
        aria-expanded={pickerOpen}
      >
        <BookOpen aria-hidden className="h-4 w-4" />
        {t('stories.launch')}
      </Button>

      {pickerOpen && (
        <div
          data-testid="story-picker"
          className="mt-2 grid grid-cols-1 gap-2 rounded-xl border border-border bg-card p-3 sm:grid-cols-2 lg:grid-cols-3"
        >
          {storiesForMode(ctx.mode).map((story) => {
            const Icon = ICONS[story.icon] ?? BookOpen;
            return (
              <button
                key={story.id}
                type="button"
                data-testid={`story-pick-${story.id}`}
                onClick={() => start(story)}
                className="group flex flex-col gap-1 rounded-lg border border-border bg-muted/20 p-3 text-left transition-colors hover:border-primary/40 hover:bg-accent/40"
              >
                <span className="flex items-center gap-2">
                  <Icon
                    aria-hidden
                    className="h-4 w-4 text-primary transition-colors group-hover:text-primary"
                  />
                  <span className="font-display text-sm font-semibold leading-tight">
                    {t(story.titleKey)}
                  </span>
                </span>
                <span className="text-[0.72rem] leading-snug text-muted-foreground">
                  {t(story.taglineKey)}
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default StoryPlayer;
