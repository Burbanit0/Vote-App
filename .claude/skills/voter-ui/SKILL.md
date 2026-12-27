---
name: voter-ui
description: Conventions for the Vote-App React/TypeScript frontend (voter-app/), especially the Playground (5-moment instrument) and Laboratoire pages. Use when building or changing components, charts, or the central visualisations — covers the SVG-native vs Recharts split, the form-lock performance invariant, lazy + hover-prefetch, the "don't denature the playground" rule, the Tailwind v4 + shadcn system, i18n, and the gates. Pair with the general `frontend-design` skill for visual direction.
---

# voter-ui — Vote-App frontend conventions

Stack: **React 19 + TypeScript + Vite + Tailwind v4 + shadcn**. Data layer: **TanStack Query
+ openapi-fetch** (`src/api/client.ts`, typed on `src/api/types.gen.ts`). State: **Zustand**
stores in `src/stores/` for global app state; the Playground's own state is the exception —
it flows through dedicated React Contexts split by concern (`useStoreCtx` / `useJourneyCtx` /
`useInstrumentCtx` / `useScorecardCtx`, see below), not a store.
Services in `src/services/*` wrap endpoints.
For *visual* direction (palette, type, avoiding templated looks) use the **`frontend-design`**
skill; this skill is about *this app's* structure and its non-obvious traps.

## Two visual tiers — pick the right one

- **Central canvases are raw SVG**, hand-written for instant, dependency-free render:
  `LeaderCanvas`, `ParliamentCanvas`, `CampaignTimeline`, the scorecard, win-region maps.
  New in-place visualisation (a sparkline, a band, an overlay) → **native SVG**, like the
  campaign "value of the result" trajectory. Do NOT reach for Recharts here.
- **Recharts only inside `Collapsible`-gated exploration panels**, never in the always-mounted
  central canvases. It is heavy and deliberately has **no manual chunk**
  (under Rolldown one swallowed React and preloaded all of recharts on every page;
  see the comment in `vite.config.ts`, where only d3 is split out) — idle-prefetched once on the playground
  (`PlaygroundController.tsx`), and per-fiche hover/focus-prefetched on the Laboratoire (see
  the form-lock invariant below for the difference).
- **Canvas 2D only for dense point clouds** (ADR-013): the Polity page's population map, one
  point per citizen redrawn every tick. Everything sparse on it (parties, the president and
  their drift, the selection, axes) stays SVG layered over the canvas. The scene is computed
  in `lib/polity/mapScene.ts` and drawn by a pure `drawScene(ctx, scene)`, tested against a
  recording context; hit-testing goes through `d3-delaunay`. Any other view stays SVG or
  Recharts — a new Canvas view needs its own ADR.

## The form-lock invariant (the #1 thing not to break)

Tests enforce it: `PlaygroundPage.test.tsx` checks the DOM **shape** (at first paint, only
the `*-toggle`s are in the DOM — no heavy panel is mounted); `PlaygroundPage.perf.test.tsx`
adds a React Profiler **measurement** on top (commit count at first paint stays bounded;
opening a real-compute lens costs measurably more than a trivial toggle — see
`docs/exploration/EXP-005` for why an absolute-ms threshold was rejected). Rules:

- Heavy panels mount **only when their `Collapsible` opens** (`{open && <div>{children}</div>}`);
  the default lens (`winner`) does **zero extra compute**. Adding a panel must not mount
  anything at first paint or add a network fetch there.
- Playground moment panels themselves are plain, eagerly-bundled components — there is no
  per-panel code-splitting inside the Playground (that pattern was retired along with the old
  `Leaf` component). Recharts still has **no manual chunk** (left to the default
  split, see `vite.config.ts`), warmed once via an idle-callback prefetch
  (`requestIdleCallback` → `import('recharts')`) in `PlaygroundController.tsx` rather than a
  per-panel hover trigger.
- **Lazy + hover-prefetch** is the Laboratoire's pattern, not the Playground's: each fiche in
  `components/lab/labCatalog.tsx` is `lazyWithPreload(() => import(...))`, and its chip wires
  `onMouseEnter`/`onFocus={preload}` so hovering warms the chunk before the click. Use it for
  every new Laboratoire fiche.
- Give every testable element a stable `data-testid`; the form-lock + reveal tests key off them.

## "Don't denature the playground" — add depth in place

The Playground (`src/pages/PlaygroundPage.tsx` + `components/playground/*` + `lib/playground*.ts`)
is one shared electorate with two questions (Dirigeant vs Assemblée), every assumption a knob.
It is a **5-moment instrument** — Électorat → Méthode → Stratégie → Campagne → Bilan
(`components/playground/moments/*Moment.tsx`). **All state and derivations live in
`PlaygroundController.tsx`** and flow through contexts split by concern; moment panels and
the instrument are thin consumers. **Consume the narrowest hook(s) a component needs**:
`useStoreCtx()` (settings, changes on edit), `useJourneyCtx()` (moment/rule/lens, discrete
clicks), `useInstrumentCtx()` (live voters/candidates — recomputed on **every drag frame**),
`useScorecardCtx()` (async diagnostics + scorecard). `usePlaygroundCtx()` is a composed view
over all four that re-renders on any of them — reserve it for a consumer that genuinely reads
nearly everything (`InstrumentPanel`). Put a new field in the context matching how often it
changes: a low-frequency value parked in `instrumentCtx` drags every reader along on each
drag. See CLAUDE.md's "Playground architecture". When adding voting-theory features:

- A **new method** is "free" — add a `Rule` in `lib/playgroundVoting.ts` (type + `RULE_LABELS`
  + a client `winRegion`) and it auto-renders in the win-region map, Scorecard, Pareto, and
  gets its ⓘ `MethodInfo`. Mirror it on the backend (`engine/utils/simulation_*`).
- A **new effect** is a **lens** on the central map (a small `Vue`/lens selector), not a new
  expanding drawer. Effects must be **visible/animated in the central graphs** and combine with
  the existing knobs (rule, drag a candidate, the campaign scrubber).
- **Advanced / heavy content goes to `/laboratoire`** (`src/pages/LaboratoirePage.tsx`), not the
  playground. The 2026 simplification pass split the surface in two: the playground stays the
  clean < 2-min thesis walk (essential controls only), and the Laboratoire gathers the deep
  explorations (paradoxes, theory anchors, behavioural realism, the +12 exotic methods) by theme.
  It reads the **same** electorate via the same contexts — configure in the playground, explore
  in the lab, no double state. Campaign/temporal dynamics are now the **Campagne moment** inside
  the rail (`/campagne` redirects to `/playground`; `CampaignDynamicsPage` is gone).

## Design system & i18n

- Tailwind v4 (preflight on; Bootstrap retired). shadcn primitives are **hand-written** in
  `src/components/ui/` (Card, Badge, Button, …) — reuse them, match their idioms.
- Bilingual **fr/en** via i18next (lazy-loaded, persisted). User-facing copy is primarily
  French. General-namespace keys go in `src/i18n/locales/{fr,en}.ts`; Playground/Laboratoire
  copy uses the `playground` namespace (`useTranslation('playground')`) and belongs in
  `src/i18n/locales/playground.{fr,en}.ts` instead — `playground.fr.ts` is the source of
  truth and `playground.en.ts` must mirror it key-for-key (tsc enforces this).
- Polity pages use the `polity` namespace (`polity.{fr,en}.ts`). The `*pseudo.ts` files are
  generated: after changing strings, run `npm run gen:pseudo-locale`; never edit them by hand.

## Gates (run from `voter-app/`)

```bash
npx tsc --noEmit     # BLOCKING
npm run lint         # eslint — BLOCKING in CI (frontend-ci runs it with 0 errors expected)
npm test             # Vitest — includes the form-lock tests; keep them green
npm run build        # tsc + vite build + size-limit (1 MB brotli budget on build/, Lot 8)
```

- **Both tsc and lint block** (frontend-ci-cd-pipeline.yml runs `npm run lint` with no
  continue-on-error; 0 errors is the gate). Run `npx prettier --write` on files you touch
  (multi-prop JSX gets reformatted; expect it).
- Regenerate API types after a backend contract change: `npm run gen:api`.
- Run the app: `npm start` (Vite, API base `:4434`), or `npm run dev` from the repo root for
  backend + frontend together.

## Keep client/server algorithms in sync

`lib/playgroundVoting.ts` / `scorecard.ts` / `campaignTimeline.ts` mirror backend voting math
so the central views compute instantly. If you change a rule client-side, change it on the
backend (and vice-versa) so both surfaces agree — see the `voter-api` skill.
