import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Play } from 'lucide-react';
import { CANDIDATE_PALETTE, ENTRY_COLOR, textTone } from '../../lib/palette';
import {
  fieldWinnerName,
  winRegionGrid,
  randomBallotProbGrid,
  randomBallotShares,
  computeRanks,
  condorcetWinnerIdx,
  type Dims,
  type NamedPt,
  type Pt,
  type ProbRegion,
  type Rule,
  type WinRegion,
} from '../../lib/playgroundVoting';
import { useVotingLabels } from '../../hooks/useVotingLabels';
import type { Lens } from '../../lib/journeyTypes';
import { makeSvgToDomain, arrowKeyNudge } from '../../hooks/useDragTouch';
import LeaderScene3D, { type SceneCamera } from './LeaderScene3D';
import WinnerRobustness from './WinnerRobustness';
import MethodReplayModal from './MethodReplayModal';
import {
  manipulationField,
  type ManipKind,
  type Behavior,
  type StrategicOutcome,
} from '../../lib/playgroundSincerity';
import { hasFixedWinner, LEADER_RULES } from '../../lib/scorecard';
import { summarizeMap } from '../../lib/mapSummary';
import NoFixedWinner from './NoFixedWinner';
import { criteriaMatrix, CRITERIA, type CriteriaRow } from '../../lib/playgroundCriteria';
import NoShowParadox from './NoShowParadox';

// Lenses are overlays rendered IN PLACE on the central map, driven by the same
// knobs (rule, drag, scrubber). 'winner' is the default win-region; 'manipulation'
// tints voters by their incentive to vote strategically; 'probability' reads the
// map as the random-ballot lottery. 'criteria' arrives in a later batch — only
// implemented lenses appear in the switch.

const LENS_IDS: Lens[] = ['winner', 'manipulation', 'probability', 'criteria'];

/** Index of the candidate called `name`, or null when there is none or the name is shared. */
function indexOfUniqueName(candidates: NamedPt[], name: string | null | undefined): number | null {
  if (name == null) return null;
  const at = candidates.findIndex((c) => c.name === name);
  return at >= 0 && !candidates.some((c, i) => i !== at && c.name === name) ? at : null;
}

/** `index` when the scene may mark it (a real index and `show`), else null. */
function markedIndex(show: boolean, index: number | null): number | null {
  return show && index != null && index >= 0 ? index : null;
}

/**
 * Index of the candidate the scene rings: the strategic winner when voters aren't sincere
 * (same as the readout), else the rule's winner; none for a lottery rule. Nothing is ringed
 * before a method is chosen (showRuleUi false hides the readout), and a name shared by two
 * candidates can't say which one won — better no ring than a wrong one.
 */
function sceneWinnerIndex(o: {
  showRuleUi: boolean;
  rule: Rule;
  behavior: Behavior;
  strategicOutcome: StrategicOutcome | null | undefined;
  candidates: NamedPt[];
  winner: string | null;
}): number | null {
  if (!o.showRuleUi || !hasFixedWinner(o.rule)) return null;
  if (o.behavior !== 'sincere' && o.strategicOutcome) {
    return markedIndex(true, o.strategicOutcome.strategicWinner);
  }
  return indexOfUniqueName(o.candidates, o.winner);
}

/** The win-region and probability grids only paint the x–y map, so the 3-D scene skips them. */
function mapIsHidden(show3d: boolean, lens: Lens): boolean {
  return show3d && (lens === 'winner' || lens === 'probability');
}

const PROB_HUE = '#4f46e5';

// Manipulation lens — each voter as a conviction bloc; colour by temptation.
const MANIP_BLOC_SHARE = 0.2;
const MANIP_COLORS: Record<'compromise' | 'burying', string> = {
  compromise: '#f59e0b', // amber — "vote utile"
  burying: '#dc2626', // red — bury the sincere winner
};
const MANIP_SAFE = '#94a3b8'; // slate — the untempted electorate (sincere voting is best)

// LeaderCanvas (Lab reshape P2 · dims FA-2bis) — the live single-office viz over
// a 1/2/3-D ideological space. Candidates are draggable; the plane is shaded by
// the win/entry-region overlay. 1-D collapses to a number line (the median-voter
// theorem made literal); 3-D keeps the x–y map for direct manipulation, edits the
// 3rd axis with per-candidate z sliders, and reads the overlay as a z=0 slice.
// All winner math is genuinely N-D (distances include z).

const SVG = 480;
const MARGIN = 28;
const PLOT = SVG - 2 * MARGIN;
const CENTER = SVG / 2;
const GRID_N = 16;
const VOTER_CAP = 160;

// The candidate identity palette now lives in lib/palette.ts so every surface
// (map, campaign trajectory, bilan) colours the same candidate the same way.
const PALETTE = CANDIDATE_PALETTE;

const toSvg = (v: number, axis: 'x' | 'y'): number =>
  axis === 'x' ? MARGIN + ((v + 1) / 2) * PLOT : MARGIN + ((1 - v) / 2) * PLOT;

const svgToDomain = makeSvgToDomain({ width: SVG, height: SVG, pad: MARGIN });

/** The testids of what sits on the map and is not ground: candidates, their hit areas, the "you"
 *  marker, the median and Condorcet markers. */
const MAP_OBJECT = /^(candidate-\d+(-hit)?|you-marker(-hit)?|median-marker|condorcet-marker)$/;

const median = (xs: number[]): number => {
  if (!xs.length) return 0;
  const s = [...xs].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
};

export interface LeaderCanvasProps {
  candidates: NamedPt[];
  voters: Pt[];
  rule: Rule;
  dims: Dims;
  /** Optional per-voter colour (e.g. by community); falls back to neutral grey. */
  voterColors?: string[];
  /** Optional "you" marker (the sincere-vote module): a draggable diamond. */
  youMarker?: Pt | null;
  /** Active overlay on the central map (defaults to the win-region). */
  lens?: Lens;
  onLensChange?: (lens: Lens) => void;
  /** `z` is given only by the 3-D scene; the x–y map leaves the depth as it is. */
  onMoveYou?: (x: number, y: number, z?: number) => void;
  onRuleChange: (rule: Rule) => void;
  onMoveCandidate: (index: number, x: number, y: number, z?: number) => void;
  /** Double-click on an empty spot of the map adds an entrant there (x, y in the domain; y is 0 in
   *  1-D). Absent: the map does not add. The editor's button is the keyboard and touch way. */
  onAddCandidate?: (x: number, y: number) => void;
  /** Re-draw the electorate on a seed (post-turnout) — drives the robustness strip. */
  sampleAtSeed?: (seed: number) => Pt[];
  baseSeed?: number;
  /** False during the Électorat moment: no method has been chosen yet, so hide
   * the rule picker, winner readout, lens switch, and win-region overlay —
   * just the points. Defaults true for every other moment/page. */
  showRuleUi?: boolean;
  /** Voter behaviour; when not 'sincere', the winner readout shows the strategic
   * outcome (sincere → strategic). Defaults to sincere. */
  behavior?: Behavior;
  strategicOutcome?: StrategicOutcome | null;
  /** Which tactic the manipulation lens probes, and the bloc size — kept in sync
   * with the Strategy moment's selector. Default: auto (any beneficial lie), 0.2. */
  manipTactic?: 'auto' | 'compromise' | 'burying';
  manipShare?: number;
  /** A story's guess is open: drop what tells another method's winner (the Condorcet ring and
   * the criteria table of the criteria lens). */
  hideOtherResults?: boolean;
}

const LeaderCanvas: React.FC<LeaderCanvasProps> = ({
  candidates,
  voters,
  rule,
  dims,
  voterColors,
  youMarker,
  lens = 'winner',
  onLensChange,
  onMoveYou,
  onRuleChange,
  onMoveCandidate,
  onAddCandidate,
  sampleAtSeed,
  baseSeed,
  showRuleUi = true,
  behavior = 'sincere',
  strategicOutcome,
  manipTactic = 'auto',
  manipShare = MANIP_BLOC_SHARE,
  hideOtherResults = false,
}) => {
  const { t, i18n } = useTranslation('playground');
  const { ruleLabels } = useVotingLabels();
  const critLang = i18n.language.startsWith('fr') ? 'fr' : 'en';
  const svgRef = useRef<SVGSVGElement>(null);
  const draggingIdx = useRef<number | null>(null);
  const draggingYou = useRef<boolean>(false);
  const [region, setRegion] = useState<WinRegion | null>(null);
  const [probRegion, setProbRegion] = useState<ProbRegion | null>(null);
  const [manipField, setManipField] = useState<ManipKind[] | null>(null);
  const [criteriaRows, setCriteriaRows] = useState<CriteriaRow[] | null>(null);
  // In 3-D, default to the orbital scene (what the dimension is *for*); the
  // x–y plane stays available for editing + the win-region overlay.
  const [scene3d, setScene3d] = useState(true);
  const [replayOpen, setReplayOpen] = useState(false);
  const show3d = dims === 3 && scene3d;
  // The orbit camera outlives the scene: toggling to the plane to edit (which unmounts
  // the scene) must not throw away the viewpoint. A ref, not state — the camera moves
  // every animation frame and must not re-render this heavy component.
  const sceneCamera = useRef<SceneCamera | null>(null);

  // y maps to the plane in 2/3-D, to the centre line in 1-D.
  const cyOf = (p: Pt): number => (dims === 1 ? CENTER : toSvg(p.y, 'y'));

  const gridVoters = useMemo(
    () =>
      voters.length > VOTER_CAP
        ? voters.filter((_, i) => i % Math.ceil(voters.length / VOTER_CAP) === 0)
        : voters,
    [voters]
  );

  // Only the active lens computes (default 'winner' = identical to before — no
  // extra work at first paint). The probability lens reads the random-ballot
  // lottery; the win-region lens reads the current rule.
  useEffect(() => {
    // The scene draws the electorate only: the win-region and probability grids paint the
    // hidden x–y map, so skip them while it is hidden (they recompute when the plane
    // returns). Manipulation and criteria also feed panels shown under the scene.
    if (mapIsHidden(show3d, lens)) return;
    let alive = true;
    const timer = setTimeout(() => {
      if (!alive) return;
      if (lens === 'probability') {
        setProbRegion(randomBallotProbGrid(gridVoters, candidates, GRID_N, dims));
      } else if (lens === 'manipulation') {
        setManipField(manipulationField(gridVoters, candidates, rule, manipShare, manipTactic));
      } else if (lens === 'criteria') {
        setCriteriaRows(criteriaMatrix(gridVoters, candidates));
      } else {
        setRegion(winRegionGrid(gridVoters, candidates, rule, GRID_N, dims));
      }
    }, 120);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [gridVoters, candidates, rule, dims, lens, show3d, manipShare, manipTactic]);

  // Manipulation summary (the Gibbard-Satterthwaite boundary, inline): how many
  // voters this rule tempts vs random ballot's guaranteed zero.
  const manipSummary = useMemo(() => {
    if (lens !== 'manipulation' || !manipField || manipField.length === 0) return null;
    const compromise = manipField.filter((k) => k === 'compromise').length;
    const burying = manipField.filter((k) => k === 'burying').length;
    const tempted = compromise + burying;
    return { compromise, burying, rate: tempted / manipField.length };
  }, [lens, manipField]);

  // Condorcet winner of the current electorate (criteria lens marks it on the map).
  // Counted on every voter, not the thinned grid sample: the rule's winner is, so the
  // two must not disagree through sampling noise alone. Ranking is O(n·m log m) —
  // cheap; the cap exists for the O(n²)/grid work.
  const cwIndex = useMemo(() => {
    if (lens !== 'criteria' || hideOtherResults || candidates.length === 0) return -1;
    return condorcetWinnerIdx(computeRanks(voters, candidates), candidates.length);
  }, [lens, hideOtherResults, voters, candidates]);

  // Current field's lottery (existing candidates' first-preference shares).
  const lotteryShares = useMemo(
    () => (lens === 'probability' ? randomBallotShares(voters, candidates) : null),
    [lens, voters, candidates]
  );

  useEffect(() => {
    const move = (clientX: number, clientY: number) => {
      if (!svgRef.current) return;
      const { x, y } = svgToDomain(clientX, clientY, svgRef.current.getBoundingClientRect());
      if (draggingYou.current) {
        onMoveYou?.(x, dims === 1 ? 0 : y);
        return;
      }
      if (draggingIdx.current === null) return;
      onMoveCandidate(draggingIdx.current, x, dims === 1 ? 0 : y);
    };
    const onMM = (e: MouseEvent) => move(e.clientX, e.clientY);
    const onUp = () => {
      draggingIdx.current = null;
      draggingYou.current = false;
    };
    const onTM = (e: TouchEvent) => {
      if ((draggingIdx.current === null && !draggingYou.current) || !e.touches[0]) return;
      e.preventDefault();
      move(e.touches[0].clientX, e.touches[0].clientY);
    };
    // Double-click on empty ground: a new entrant there. Not on something a double-click may
    // grab or mean otherwise: a candidate, the "you" marker, the median or Condorcet marker.
    const onDbl = (e: MouseEvent) => {
      const svg = svgRef.current;
      if (!onAddCandidate || !svg) return;
      for (let el = e.target as Element | null; el && el !== svg; el = el.parentElement) {
        if (MAP_OBJECT.test(el.getAttribute('data-testid') ?? '')) return;
      }
      const { x, y } = svgToDomain(e.clientX, e.clientY, svg.getBoundingClientRect());
      onAddCandidate(x, dims === 1 ? 0 : y);
    };
    const svg = svgRef.current;
    svg?.addEventListener('dblclick', onDbl);
    window.addEventListener('mousemove', onMM);
    window.addEventListener('mouseup', onUp);
    svg?.addEventListener('touchmove', onTM, { passive: false });
    svg?.addEventListener('touchend', onUp);
    return () => {
      window.removeEventListener('mousemove', onMM);
      window.removeEventListener('mouseup', onUp);
      svg?.removeEventListener('touchmove', onTM);
      svg?.removeEventListener('touchend', onUp);
      svg?.removeEventListener('dblclick', onDbl);
    };
  }, [onMoveCandidate, onMoveYou, onAddCandidate, dims]);

  const winner = fieldWinnerName(voters, candidates, rule);
  // When voters act strategically, surface the (possibly flipped) winner.
  const strat =
    behavior !== 'sincere' && strategicOutcome
      ? {
          sincereName: candidates[strategicOutcome.sincereWinner]?.name ?? '—',
          stratName: candidates[strategicOutcome.strategicWinner]?.name ?? '—',
          flipped: strategicOutcome.strategicWinner !== strategicOutcome.sincereWinner,
        }
      : null;
  const winnerIdx = sceneWinnerIndex({
    showRuleUi,
    rule,
    behavior,
    strategicOutcome,
    candidates,
    winner,
  });
  // The map in words, for a screen reader (PLAN_BEYOND_CI W3.6): each candidate's place and
  // first-choice share, then the winner the readout shows.
  const summaryId = React.useId();
  // Ranked once the candidates hold still (300 ms), not on every drag frame.
  const [settled, setSettled] = useState(candidates);
  useEffect(() => {
    const id = setTimeout(() => setSettled(candidates), 300);
    return () => clearTimeout(id);
  }, [candidates]);
  const summary = useMemo(() => {
    const raw = { interpolation: { escapeValue: false } };
    const shown = strat?.stratName ?? winner;
    return [
      t('canvas.summaryVoters', { count: voters.length }),
      ...summarizeMap(voters, settled, dims).map((c) =>
        t('canvas.summaryCandidate', { ...c, pct: c.firstChoicePct, ...raw })
      ),
      hasFixedWinner(rule)
        ? t('canvas.summaryWinner', { rule: ruleLabels[rule], name: shown ?? '—', ...raw })
        : t('canvas.summaryNoWinner', { rule: ruleLabels[rule], ...raw }),
    ].join(' ');
  }, [voters, settled, dims, rule, ruleLabels, winner, strat?.stratName, t]);
  const mx = median(voters.map((v) => v.x));
  const my = median(voters.map((v) => v.y));
  const cellW = PLOT / GRID_N;

  const colorFor = (idx: number): string =>
    idx === candidates.length ? ENTRY_COLOR : PALETTE[idx % PALETTE.length];

  return (
    <div data-testid="leader-canvas" data-dims={dims} className="flex flex-col gap-2">
      <MethodReplayModal
        show={replayOpen}
        onHide={() => setReplayOpen(false)}
        voters={voters}
        candidates={candidates}
        initialRule={rule}
      />
      {showRuleUi && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="flex items-center gap-2 text-sm">
              <span className="text-muted-foreground">{t('canvas.ruleLabel')}</span>
              <select
                data-testid="rule-select"
                className="rounded-md border border-input bg-background px-2 py-1 text-sm"
                value={rule}
                onChange={(e) => onRuleChange(e.target.value as Rule)}
              >
                {LEADER_RULES.map((r) => (
                  <option key={r} value={r}>
                    {ruleLabels[r]}
                  </option>
                ))}
              </select>
            </label>
            <div className="flex items-center gap-2">
              {!hasFixedWinner(rule) && (
                <span data-testid="field-winner" className="text-sm">
                  {t('canvas.winnerLabel')} <NoFixedWinner />
                </span>
              )}
              {hasFixedWinner(rule) && strat && (
                <span data-testid="field-winner" className="flex items-center gap-1 text-sm">
                  {t('canvas.winnerLabel')}
                  {strat.flipped ? (
                    <>
                      <s className="text-muted-foreground">{strat.sincereName}</s>
                      <span aria-hidden>→</span>
                      <strong className="text-amber-600 dark:text-amber-400">
                        {strat.stratName}
                      </strong>
                    </>
                  ) : (
                    <strong>{strat.stratName ?? winner ?? '—'}</strong>
                  )}
                </span>
              )}
              {hasFixedWinner(rule) && !strat && (
                <span data-testid="field-winner" className="text-sm">
                  {t('canvas.winnerLabel')} <strong>{winner ?? '—'}</strong>
                </span>
              )}
              {/* The replay counts by any method: not while a story's question is open. */}
              {!hideOtherResults && (
                <button
                  type="button"
                  data-testid="replay-open"
                  onClick={() => setReplayOpen(true)}
                  className="flex items-center gap-1 rounded-md border border-primary px-2 py-0.5 text-xs text-primary hover:bg-primary/10"
                >
                  <Play className="h-3 w-3" /> {t('canvas.replayCta')}
                </button>
              )}
            </div>
          </div>
          {sampleAtSeed && baseSeed != null && hasFixedWinner(rule) && (
            <WinnerRobustness
              sampleAtSeed={sampleAtSeed}
              candidates={candidates}
              rule={rule}
              baseSeed={baseSeed}
              colors={candidates.map((_, i) => PALETTE[i % PALETTE.length])}
              winner={winner}
            />
          )}

          {/* Lens switch — overlays rendered in place on the same map. */}
          <div
            data-testid="lens-switch"
            role="radiogroup"
            aria-label={t('canvas.viewLabel')}
            className="flex flex-wrap items-center gap-1.5 text-sm"
          >
            <span className="mr-1 font-semibold text-muted-foreground">
              {t('canvas.viewLabel')}
            </span>
            {LENS_IDS.map((id) => (
              <button
                key={id}
                type="button"
                role="radio"
                aria-checked={lens === id}
                data-testid={`lens-${id}`}
                className={`rounded-full border px-3 py-1 transition-colors motion-reduce:transition-none ${
                  lens === id
                    ? 'border-primary bg-primary font-semibold text-primary-foreground'
                    : 'border-border bg-card text-foreground hover:border-primary/50'
                }`}
                onClick={() => onLensChange?.(id)}
              >
                {t(`canvas.lens${id.charAt(0).toUpperCase()}${id.slice(1)}`)}
              </button>
            ))}
          </div>
        </>
      )}

      {/* 3-D view toggle: orbital scene vs the editable x–y plane. */}
      {dims === 3 && (
        <div className="flex gap-1 text-xs">
          <button
            type="button"
            data-testid="view-3d"
            className={`rounded border px-2 py-0.5 ${scene3d ? 'border-primary text-primary' : 'border-border'}`}
            onClick={() => setScene3d(true)}
          >
            {t('canvas.view3d')}
          </button>
          <button
            type="button"
            data-testid="view-plane"
            className={`rounded border px-2 py-0.5 ${!scene3d ? 'border-primary text-primary' : 'border-border'}`}
            onClick={() => setScene3d(false)}
          >
            {t('canvas.viewPlane')}
          </button>
        </div>
      )}

      {show3d && (
        <LeaderScene3D
          voters={voters}
          candidates={candidates}
          palette={PALETTE}
          you={youMarker}
          onMoveYou={onMoveYou}
          cameraRef={sceneCamera}
          winner={winnerIdx}
          condorcet={markedIndex(showRuleUi, cwIndex)}
          describedBy={summaryId}
        />
      )}

      {/* hidden: read once, as the map's description, not again in reading order. */}
      <p id={summaryId} data-testid="leader-map-summary" hidden>
        {summary}
      </p>
      <svg
        ref={svgRef}
        data-testid="leader-map"
        viewBox={`0 0 ${SVG} ${SVG}`}
        role="group"
        aria-label={t('canvas.svgAria')}
        aria-describedby={summaryId}
        className="mx-auto block w-full touch-none select-none rounded-lg bg-card"
        style={{ maxWidth: 460, maxHeight: '52vh', display: show3d ? 'none' : undefined }}
      >
        {/* Win/entry-region overlay (full-height columns in 1-D) */}
        {showRuleUi && !show3d && lens === 'winner' && (
          <g data-testid="winregion" opacity={0.28}>
            {region &&
              region.cells.map((widx, k) => {
                const cellH = PLOT / region.rows;
                const r = Math.floor(k / region.n);
                const c = k % region.n;
                return (
                  <rect
                    key={k}
                    x={MARGIN + c * cellW}
                    y={MARGIN + r * cellH}
                    width={cellW + 0.5}
                    height={cellH + 0.5}
                    fill={colorFor(widx)}
                  />
                );
              })}
          </g>
        )}

        {/* Probability lens — random-ballot win-probability heatmap of a new
            entrant: opacity ∝ its lottery chance (first-preference basin). */}
        {lens === 'probability' && !show3d && probRegion && (
          <g data-testid="problens">
            {(() => {
              const maxV = Math.max(...probRegion.cells, 1e-6);
              return probRegion.cells.map((val, k) => {
                const cellH = PLOT / probRegion.rows;
                const r = Math.floor(k / probRegion.n);
                const c = k % probRegion.n;
                return (
                  <rect
                    key={k}
                    x={MARGIN + c * cellW}
                    y={MARGIN + r * cellH}
                    width={cellW + 0.5}
                    height={cellH + 0.5}
                    fill={PROB_HUE}
                    opacity={(val / maxV) * 0.8}
                  />
                );
              });
            })()}
          </g>
        )}

        {/* Plot border + axes */}
        <rect
          x={MARGIN}
          y={MARGIN}
          width={PLOT}
          height={PLOT}
          fill="none"
          stroke="var(--bs-border-color, #ccc)"
        />
        <line
          x1={MARGIN}
          y1={dims === 1 ? CENTER : toSvg(0, 'y')}
          x2={MARGIN + PLOT}
          y2={dims === 1 ? CENTER : toSvg(0, 'y')}
          stroke="var(--bs-border-color, #ddd)"
          strokeDasharray="3 3"
        />
        {dims !== 1 && (
          <line
            x1={toSvg(0, 'x')}
            y1={MARGIN}
            x2={toSvg(0, 'x')}
            y2={MARGIN + PLOT}
            stroke="var(--bs-border-color, #ddd)"
            strokeDasharray="3 3"
          />
        )}

        {/* Voters. In the manipulation lens the sampled cloud is tinted by each
            voter's strategic temptation; otherwise by community (or neutral). */}
        {lens === 'manipulation' && manipField ? (
          <g data-testid="manip-voters">
            {/* The whole electorate, faint — so the point density matches every
                other lens; the tempted subset is then highlighted on top. */}
            {voters.map((v, i) => (
              <circle
                key={`all-${i}`}
                cx={toSvg(v.x, 'x')}
                cy={cyOf(v)}
                r={1.6}
                fill={MANIP_SAFE}
                opacity={0.4}
              />
            ))}
            {gridVoters.map((v, i) =>
              manipField[i] ? (
                <circle
                  key={`t-${i}`}
                  cx={toSvg(v.x, 'x')}
                  cy={cyOf(v)}
                  r={3}
                  fill={MANIP_COLORS[manipField[i]!]}
                  opacity={0.95}
                />
              ) : null
            )}
          </g>
        ) : (
          <g>
            {voters.map((v, i) => (
              <circle
                key={i}
                cx={toSvg(v.x, 'x')}
                cy={cyOf(v)}
                r={1.6}
                fill={voterColors?.[i] ?? '#64748b'}
                opacity={voterColors ? 0.6 : 0.5}
              />
            ))}
          </g>
        )}

        {/* Median-voter marker */}
        <g data-testid="median-marker">
          <circle
            cx={toSvg(mx, 'x')}
            cy={dims === 1 ? CENTER : toSvg(my, 'y')}
            r={5}
            fill="none"
            stroke="#111827"
            strokeWidth={1.5}
          />
          <line
            x1={toSvg(mx, 'x') - 8}
            y1={dims === 1 ? CENTER : toSvg(my, 'y')}
            x2={toSvg(mx, 'x') + 8}
            y2={dims === 1 ? CENTER : toSvg(my, 'y')}
            stroke="#111827"
            strokeWidth={1}
          />
          {dims !== 1 && (
            <line
              x1={toSvg(mx, 'x')}
              y1={toSvg(my, 'y') - 8}
              x2={toSvg(mx, 'x')}
              y2={toSvg(my, 'y') + 8}
              stroke="#111827"
              strokeWidth={1}
            />
          )}
        </g>

        {/* Finger-sized hit areas on a phone (W3.6): 40 of 480 units, 44 px or more down to a
            290-px-wide map. One layer under every dot, so a dot drawn later never covers
            another's hit area: touching a dot grabs that dot. */}
        <g>
          {candidates.map((cand, i) => (
            <circle
              key={`${cand.name}-${i}`}
              data-testid={`candidate-${i}-hit`}
              className="touch-hit"
              cx={toSvg(cand.x, 'x')}
              cy={cyOf(cand)}
              r={40}
              fill="transparent"
              onTouchStart={() => {
                draggingIdx.current = i;
              }}
            />
          ))}
          {youMarker && (
            <circle
              data-testid="you-marker-hit"
              className="touch-hit"
              cx={toSvg(youMarker.x, 'x')}
              cy={cyOf(youMarker)}
              r={40}
              fill="transparent"
              onTouchStart={() => {
                draggingYou.current = true;
              }}
            />
          )}
        </g>

        {/* Draggable candidates (z shown as an outer ring in 3-D) */}
        <g>
          {candidates.map((cand, i) => {
            const cx = toSvg(cand.x, 'x');
            const cy = cyOf(cand);
            const zr = dims === 3 ? 9 + Math.abs(cand.z ?? 0) * 12 : 0;
            return (
              <g
                key={`${cand.name}-${i}`}
                data-testid={`candidate-${i}`}
                tabIndex={0}
                role="button"
                aria-label={t('canvas.candidateAria', { name: cand.name })}
                style={{ cursor: 'grab' }}
                onMouseDown={(e) => {
                  e.preventDefault();
                  draggingIdx.current = i;
                }}
                onTouchStart={() => {
                  draggingIdx.current = i;
                }}
                onKeyDown={(e) => {
                  arrowKeyNudge(e, cand, (nx, ny) => {
                    onMoveCandidate(i, nx, dims === 1 ? 0 : ny);
                  });
                }}
              >
                {dims === 3 && (cand.z ?? 0) !== 0 && (
                  <circle
                    cx={cx}
                    cy={cy}
                    r={zr}
                    fill="none"
                    stroke={PALETTE[i % PALETTE.length]}
                    strokeWidth={1}
                    strokeDasharray="2 2"
                    opacity={0.7}
                  />
                )}
                <circle
                  cx={cx}
                  cy={cy}
                  r={9}
                  fill={PALETTE[i % PALETTE.length]}
                  stroke="#fff"
                  strokeWidth={2}
                />
                <text
                  x={cx}
                  y={cy - 13}
                  textAnchor="middle"
                  fontSize={11}
                  fontWeight={600}
                  fill="currentColor"
                >
                  {cand.name}
                  {dims === 3 && (cand.z ?? 0) !== 0 ? ` (z ${(cand.z ?? 0).toFixed(1)})` : ''}
                </text>
              </g>
            );
          })}
        </g>

        {/* Criteria lens — ring the Condorcet winner of the current electorate so
            it can be read against the selected rule's winner (a live Condorcet test). */}
        {lens === 'criteria' && cwIndex >= 0 && (
          <g data-testid="condorcet-marker">
            <circle
              cx={toSvg(candidates[cwIndex].x, 'x')}
              cy={cyOf(candidates[cwIndex])}
              r={15}
              fill="none"
              stroke="#0f766e"
              strokeWidth={2}
              strokeDasharray="3 2"
            />
            <text
              x={toSvg(candidates[cwIndex].x, 'x')}
              y={cyOf(candidates[cwIndex]) + 28}
              textAnchor="middle"
              fontSize={10}
              fontWeight={700}
              fill="#0f766e"
            >
              {t('canvas.condorcetMarker')}
            </text>
          </g>
        )}

        {/* "You" marker (sincere-vote module) — a draggable diamond. */}
        {youMarker && (
          <g
            data-testid="you-marker"
            style={{ cursor: 'grab' }}
            onMouseDown={(e) => {
              e.preventDefault();
              draggingYou.current = true;
            }}
            onTouchStart={() => {
              draggingYou.current = true;
            }}
          >
            {(() => {
              const cx = toSvg(youMarker.x, 'x');
              const cy = cyOf(youMarker);
              return (
                <>
                  <rect
                    x={cx - 7}
                    y={cy - 7}
                    width={14}
                    height={14}
                    transform={`rotate(45 ${cx} ${cy})`}
                    fill="#0f172a"
                    stroke="#fff"
                    strokeWidth={2}
                  />
                  <text
                    x={cx}
                    y={cy + 20}
                    textAnchor="middle"
                    fontSize={11}
                    fontWeight={700}
                    fill="currentColor"
                  >
                    {t('canvas.youMarker')}
                  </text>
                </>
              );
            })()}
          </g>
        )}
      </svg>

      {/* Manipulation lens — strategy legend + the Gibbard-Satterthwaite boundary
          made concrete: this rule's tempted share vs random ballot's zero. */}
      {lens === 'manipulation' && manipSummary && (
        <div
          data-testid="manip-summary"
          className="flex flex-col gap-1 rounded-md border border-border p-2 text-xs"
        >
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="flex items-center gap-1">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ background: MANIP_COLORS.compromise }}
              />
              {t('canvas.manipCompromise')}
            </span>
            <span className="flex items-center gap-1">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ background: MANIP_COLORS.burying }}
              />
              {t('canvas.manipBurying')}
            </span>
            <span className="flex items-center gap-1">
              <span
                className="inline-block h-2.5 w-2.5 rounded-full"
                style={{ background: MANIP_SAFE }}
              />
              {t('canvas.manipSafe')}
            </span>
          </div>
          <p className="text-muted-foreground">
            {t('canvas.manipUnder')} <strong>{ruleLabels[rule]}</strong>
            {t('canvas.manipMid', {
              pct: Math.round(manipSummary.rate * 100),
              compromise: manipSummary.compromise,
              burying: manipSummary.burying,
            })}{' '}
            <strong>0 %</strong>
            {t('canvas.manipEnd')}
          </p>
        </div>
      )}

      {/* Criteria lens — the empirical methods × criteria matrix on this electorate. */}
      {lens === 'criteria' && criteriaRows && !hideOtherResults && (
        <div
          data-testid="criteria-matrix"
          className="overflow-x-auto rounded-md border border-border p-2 text-[0.7rem]"
        >
          <table className="w-full border-collapse">
            <thead>
              <tr className="text-muted-foreground">
                <th className="pr-2 text-left font-medium">{t('canvas.methodHeader')}</th>
                {CRITERIA.map((c) => (
                  <th
                    key={c.id}
                    className="px-1 font-medium"
                    title={`${c[critLang].label} — ${c[critLang].desc}`}
                  >
                    {c.short}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {criteriaRows.map((row) => (
                <tr key={row.rule} className={row.rule === rule ? 'bg-primary/10 font-medium' : ''}>
                  <td className="whitespace-nowrap pr-2">{ruleLabels[row.rule]}</td>
                  {CRITERIA.map((c) => {
                    const v = row.results[c.id];
                    return (
                      <td key={c.id} className="px-1 text-center">
                        {v === true && <span style={{ color: '#16a34a' }}>✓</span>}
                        {v === false && <span style={{ color: '#dc2626' }}>✗</span>}
                        {v === null && <span className="text-muted-foreground">–</span>}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-1 text-muted-foreground">{t('canvas.criteriaLegend')}</p>
          {/* The participation (no-show) paradox is too rare to surface live on a
              spatial cloud — a constructed example makes it reliably visible. */}
          <NoShowParadox />
        </div>
      )}

      {/* Probability lens — the current field's lottery as animated bars. */}
      {lens === 'probability' && lotteryShares && (
        <div
          data-testid="lottery-bars"
          className="flex flex-col gap-1 rounded-md border border-border p-2"
        >
          <span className="text-[0.7rem] font-medium text-muted-foreground">
            {t('canvas.lotteryTitle')}
          </span>
          {candidates.map((c, i) => (
            <div key={i} className="flex items-center gap-2 text-xs">
              <span
                className="w-20 shrink-0 truncate"
                style={{ color: textTone(PALETTE[i % PALETTE.length]) }}
              >
                {c.name}
              </span>
              <div className="h-2 flex-1 overflow-hidden rounded bg-muted">
                <div
                  className="h-full animate-pulse rounded"
                  style={{
                    width: `${(lotteryShares[i] ?? 0) * 100}%`,
                    background: PALETTE[i % PALETTE.length],
                    transition: 'width 400ms ease',
                  }}
                />
              </div>
              <span className="w-10 text-right tabular-nums text-muted-foreground">
                {Math.round((lotteryShares[i] ?? 0) * 100)}%
              </span>
            </div>
          ))}
        </div>
      )}

      {/* 3-D depth controls — the z axis can't be dragged on a 2-D plane. */}
      {dims === 3 && (
        <div
          data-testid="z-controls"
          className="flex flex-col gap-1 rounded-md border border-border p-2"
        >
          <span className="text-[0.7rem] font-medium text-muted-foreground">
            {t('canvas.zAxis')}
          </span>
          {candidates.map((cand, i) => (
            <label key={i} className="flex items-center gap-2 text-xs">
              <span
                className="w-20 shrink-0 truncate"
                style={{ color: textTone(PALETTE[i % PALETTE.length]) }}
              >
                {cand.name}
              </span>
              <input
                data-testid={`z-slider-${i}`}
                type="range"
                className="flex-1"
                min={-1}
                max={1}
                step={0.05}
                value={cand.z ?? 0}
                onChange={(e) => onMoveCandidate(i, cand.x, cand.y, Number(e.target.value))}
              />
              <span className="w-8 text-right tabular-nums text-muted-foreground">
                {(cand.z ?? 0).toFixed(1)}
              </span>
            </label>
          ))}
        </div>
      )}

      {/* Legend */}
      <div
        data-testid="map-legend"
        className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground"
      >
        {candidates.map((c, i) => (
          <span key={i} className="flex items-center gap-1">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ background: PALETTE[i % PALETTE.length] }}
            />
            {c.name}
          </span>
        ))}
        {!show3d && (
          <span className="flex items-center gap-1">
            <span
              className="inline-block h-2.5 w-2.5 rounded-sm"
              style={{ background: ENTRY_COLOR }}
            />
            {t('canvas.entrantZone')}
          </span>
        )}
      </div>
      <p className="text-xs text-muted-foreground">
        {lens === 'manipulation' && t('canvas.capManip')}
        {lens === 'criteria' && t('canvas.capCriteria')}
        {lens === 'probability' && t('canvas.capProbability')}
        {dims === 1 && t('canvas.capDims1')}
        {dims === 2 && t('canvas.capDims2')}
        {dims === 3 && show3d && t('canvas.capDims3Scene')}
        {dims === 3 && !show3d && t('canvas.capDims3Plane')}
      </p>
    </div>
  );
};

// Memoized: LeaderCanvas renders up to VOTER_CAP+num_voters SVG <circle>s and
// re-computes several grids; it sits behind InstrumentPanel's deliberately
// broad usePlaygroundCtx() (PlaygroundController.render.test.tsx), so without
// this, ANY unrelated context slice changing (e.g. toggling something in
// scorecardCtx) forces a full re-render + reconcile of every node here. Every
// prop is either a primitive or already stabilized upstream in
// PlaygroundController (moveCandidate/moveYou/sampleAtSeed as useCallback,
// leaderCandidates/voters/voterColors as useMemo) — see the props audit in
// the perf PR that added this memo — so the default shallow comparison is
// sufficient; no custom comparator needed.
export default React.memo(LeaderCanvas);
