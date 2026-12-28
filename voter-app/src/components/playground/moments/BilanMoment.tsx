import React, { useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { usePlaygroundCtx, useMethodSelection } from '../PlaygroundController';
import Scorecard from '../Scorecard';
import MethodInfo from '../MethodInfo';
import MethodReplayModal from '../MethodReplayModal';
import Collapsible from '../Collapsible';
import { useVotingLabels } from '../../../hooks/useVotingLabels';
import { computeRanks, computeScores, type Rule } from '../../../lib/playgroundVoting';
import { buildTraceFromBallots } from '../../../lib/voteTrace';
import { explainWinner, condorcetOf, headToHead } from '../../../lib/explainWinner';
import WinnerExplanation from '../WinnerExplanation';
import LotDraws from '../LotDraws';
import { type LotDraw } from '../../../lib/lotDraws';
import { listNames } from '../../../lib/listNames';
import { LEADER_RULES, hasFixedWinner, winnersByRule, groupByWinner } from '../../../lib/scorecard';
import NoFixedWinner from '../NoFixedWinner';
import { METHOD_FAMILY, FAMILY_ORDER, type MethodFamily } from '../../../data/methodFamily';
import { candidateColor as candColor, textTone } from '../../../lib/palette';

const rulesByFamily = (rules: Rule[]): Record<MethodFamily, Rule[]> =>
  FAMILY_ORDER.reduce(
    (acc, fam) => ({ ...acc, [fam]: rules.filter((r) => METHOD_FAMILY[r] === fam) }),
    {} as Record<MethodFamily, Rule[]>
  );

const FAMILY_LABEL_KEY: Record<MethodFamily, string> = {
  majoritarian: 'lab.matrix.familyMajoritarian',
  ordinal: 'lab.matrix.familyOrdinal',
  condorcet: 'lab.matrix.familyCondorcet',
  cardinal: 'lab.matrix.familyCardinal',
};

const FAMILY_HEADER_CLS: Record<MethodFamily, string> = {
  majoritarian: 'text-violet-700 bg-violet-50 dark:text-violet-300 dark:bg-violet-950/60',
  ordinal: 'text-sky-700 bg-sky-50 dark:text-sky-300 dark:bg-sky-950/60',
  condorcet: 'text-teal-700 bg-teal-50 dark:text-teal-300 dark:bg-teal-950/60',
  cardinal: 'text-orange-700 bg-orange-50 dark:text-orange-300 dark:bg-orange-950/60',
};

function MiniBar({ mean, lo, hi }: { mean: number; lo: number; hi: number }) {
  return (
    <div className="relative h-1.5 w-full overflow-hidden rounded-full bg-muted/60">
      <div
        className="absolute inset-y-0 rounded-full bg-primary/30"
        style={{ left: `${lo * 100}%`, width: `${Math.max(2, (hi - lo) * 100)}%` }}
      />
      <div
        className="absolute inset-y-0 w-0.5 rounded bg-primary"
        style={{ left: `calc(${mean * 100}% - 1px)` }}
      />
    </div>
  );
}

// One resistance axis for a method: the range band + mean tick, now with the mean
// score spelled out (0–100) so the column reads at a glance, not just as a bar.
function AxisCell({ axis }: { axis?: { mean: number; lo: number; hi: number } }) {
  if (!axis) return <div className="h-1.5 animate-pulse rounded bg-muted/40" />;
  return (
    <div className="flex items-center gap-1.5">
      <MiniBar {...axis} />
      <span className="w-7 shrink-0 text-right text-[0.68rem] font-medium tabular-nums">
        {Math.round(axis.mean * 100)}
      </span>
    </div>
  );
}

// Moment ⑤ Bilan — cross-method comparison: who wins, and how robust is each
// verdict? Three resistance axes (stability, strategic, Condorcet) come from the
// Monte-Carlo scorecard already computed for the values lens — no extra cost.
const BilanMoment: React.FC = () => {
  const { t } = useTranslation('playground');
  const { ruleLabels, structureLabels } = useVotingLabels();
  const { mode, assembly, parlSc, currentAxes, leaderSc, expressedVoters, leaderCandidates } =
    usePlaygroundCtx();
  const { enabledRules } = useMethodSelection();
  const [replayRule, setReplayRule] = useState<Rule | null>(null);

  // Moment ② is explicit about it ("seules les méthodes cochées apparaissent dans
  // le bilan"): the whole synthesis below is scoped to the compared set.
  const activeRules = useMemo(
    () => LEADER_RULES.filter((r) => enabledRules.has(r)),
    [enabledRules]
  );
  const familyRules = useMemo(() => rulesByFamily(activeRules), [activeRules]);

  // Expressed ballots, as on the map and in the winner strip (blank votes excluded),
  // ranked and scored once for the winners, their reasons and the duel below.
  const ballots = useMemo(
    () => ({
      ranks: computeRanks(expressedVoters, leaderCandidates),
      scores: computeScores(expressedVoters, leaderCandidates),
    }),
    [expressedVoters, leaderCandidates]
  );
  const [liveWinners, lots] = useMemo(() => {
    const drawn: Partial<Record<Rule, LotDraw[]>> = {};
    const winners = winnersByRule(expressedVoters, leaderCandidates, activeRules, ballots, drawn);
    return [winners, drawn] as const;
  }, [expressedVoters, leaderCandidates, activeRules, ballots]);

  // Group methods by the candidate they elect (most-backed first) — the synthesis
  // that makes the thesis literal: does the winner depend on the rule? The lottery
  // has no fixed winner, so it is listed apart rather than counted with anyone.
  const winnerGroups = useMemo(
    () => groupByWinner(liveWinners, activeRules),
    [liveWinners, activeRules]
  );

  // A group's card explains its first method, draw included. The draws behind its other
  // methods are told under it, each once, with the methods it decided.
  const groupLots = useMemo(
    () =>
      winnerGroups.map(([, rules]) => {
        const told = new Map<string, { draw: LotDraw; rules: Rule[] }>();
        for (const rule of rules.slice(1))
          for (const draw of lots[rule] ?? []) {
            const key = `${draw.place} ${draw.picked} ${draw.tied.join()}`;
            const seen = told.get(key);
            if (seen) seen.rules.push(rule);
            else told.set(key, { draw, rules: [rule] });
          }
        return [...told.values()];
      }),
    [winnerGroups, lots]
  );

  // Why each group's winner wins, in the words of the group's first method: a trace
  // over the full expressed electorate (not the replay's animated sample), so its
  // figures are the real ones.
  const groupTraces = useMemo(
    () =>
      winnerGroups.map(([, rules]) =>
        buildTraceFromBallots(leaderCandidates, ballots.ranks, ballots.scores, rules[0])
      ),
    [winnerGroups, leaderCandidates, ballots]
  );

  // The Condorcet winner of the same ballots, so the badge and the reasons agree.
  const condorcet = useMemo(
    () => condorcetOf(ballots.ranks, leaderCandidates),
    [ballots, leaderCandidates]
  );
  const condorcetIdx = condorcet.idx;
  const condorcetName = condorcet.name;

  // Why the two largest groups disagree: their winners head to head on the same ballots,
  // then why the method that elects the duel's loser elects it all the same. A tied
  // duel says nothing either way, so then the cards' reasons stand alone.
  const duel = useMemo(
    () =>
      winnerGroups.length < 2
        ? null
        : headToHead(
            ballots.ranks,
            leaderCandidates.length,
            winnerGroups[0][0],
            winnerGroups[1][0]
          ),
    [winnerGroups, ballots, leaderCandidates]
  );
  // Interpolated names are plain text: React escapes them, i18next must not as well.
  const raw = { interpolation: { escapeValue: false } };
  const duelLines = duel && [
    t('bilan.whyDuel', {
      x: leaderCandidates[duel.x].name,
      y: leaderCandidates[duel.y].name,
      xv: duel.xv,
      yv: duel.yv,
      ...raw,
    }),
    t('bilan.whyAnyway', {
      rule: ruleLabels[winnerGroups[Number(!duel.loserIsA)][1][0]],
      y: leaderCandidates[duel.y].name,
      reason: (() => {
        const { key, params } = explainWinner(
          groupTraces[Number(!duel.loserIsA)],
          leaderCandidates
        );
        return t(key, { ...params, ...raw });
      })(),
      ...raw,
    }),
  ];

  return (
    <div className="flex flex-col gap-4">
      {replayRule && (
        <MethodReplayModal
          show
          onHide={() => setReplayRule(null)}
          voters={expressedVoters}
          candidates={leaderCandidates}
          initialRule={replayRule}
        />
      )}
      {mode === 'leader' ? (
        <>
          {/* ── 1. The verdict: does the winner depend on the method? ── */}
          <div
            data-testid="bilan-verdict"
            className="rounded-lg border border-border bg-muted/20 p-4"
          >
            <p className="text-sm font-bold text-primary">{t('bilan.verdictTitle')}</p>
            {winnerGroups.length === 0 && (
              <p className="mt-1 font-display text-2xl font-bold tracking-tight">
                {t('strip.under', { rule: ruleLabels.random_ballot })} <NoFixedWinner />
              </p>
            )}
            {winnerGroups.length > 1 && (
              <>
                <p className="mt-1 font-display text-2xl font-bold tracking-tight">
                  {t('bilan.verdictSplit', { count: winnerGroups.length })}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">{t('bilan.verdictSplitSub')}</p>
                {duelLines && (
                  <div data-testid="bilan-why" className="mt-3 flex flex-col gap-1 text-sm">
                    <p className="text-sm font-bold text-muted-foreground">{t('bilan.whyTitle')}</p>
                    {duelLines.map((line, k) => (
                      <p key={k} className="leading-relaxed">
                        {line}
                      </p>
                    ))}
                  </div>
                )}
              </>
            )}
            {winnerGroups.length === 1 && (
              <>
                <p
                  className="mt-1 font-display text-2xl font-bold tracking-tight"
                  style={{ color: textTone(candColor(winnerGroups[0]?.[0] ?? 0)) }}
                >
                  {t('bilan.verdictConsensus', {
                    name: leaderCandidates[winnerGroups[0]?.[0] ?? 0]?.name ?? '—',
                  })}
                </p>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  {t('bilan.verdictConsensusSub')}
                </p>
              </>
            )}
            <p className="mt-2 text-xs text-muted-foreground">
              {condorcetName
                ? t('bilan.condorcetIs', { name: condorcetName })
                : t('bilan.condorcetNone')}
            </p>
          </div>

          {/* ── 2. Who wins, and with which methods (grouped by laureate) ── */}
          <div className="flex flex-col gap-2">
            <p className="text-sm font-semibold">{t('bilan.winnersTitle')}</p>
            {winnerGroups.map(([idx, rules], k) => (
              <div
                key={idx}
                data-testid={`winner-group-${idx}`}
                className="flex items-start gap-3 rounded-md border border-border p-3"
              >
                <div className="flex shrink-0 items-center gap-2">
                  <span
                    className="inline-block h-3.5 w-3.5 rounded-full"
                    style={{ background: candColor(idx) }}
                  />
                  <span
                    className="font-display text-lg font-bold"
                    style={{ color: textTone(candColor(idx)) }}
                  >
                    {leaderCandidates[idx]?.name ?? '—'}
                  </span>
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-muted-foreground">
                      {rules.length === 1
                        ? t('bilan.methodCountOne')
                        : t('bilan.methodCountMany', { count: rules.length })}
                    </span>
                    {idx === condorcetIdx && (
                      <span className="rounded-full bg-teal-100 px-2 py-0.5 text-xs font-semibold text-teal-700 dark:bg-teal-950/60 dark:text-teal-300">
                        {t('bilan.condorcetBadge')}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                    {rules.map((r) => ruleLabels[r]).join(' · ')}
                  </p>
                  {groupTraces[k] && (
                    <WinnerExplanation
                      trace={groupTraces[k]}
                      candidates={leaderCandidates}
                      ruleLabel={ruleLabels[rules[0]]}
                      className="mt-2"
                    />
                  )}
                  {groupLots[k]?.map(({ draw, rules: drawn }) => (
                    <LotDraws
                      key={`${draw.place}-${draw.picked}-${draw.tied.join()}`}
                      draws={[draw]}
                      suffix={listNames(drawn.map((r) => ruleLabels[r]))}
                      className="mt-1 text-xs leading-relaxed text-foreground"
                    />
                  ))}
                </div>
              </div>
            ))}
            {winnerGroups.length > 0 && activeRules.some((r) => !hasFixedWinner(r)) && (
              <p data-testid="winner-group-lottery" className="text-xs text-muted-foreground">
                {t('strip.under', { rule: ruleLabels.random_ballot })} <NoFixedWinner />
              </p>
            )}
          </div>

          {/* ── 3. Robustness detail (per-method resistance + replay) ── */}
          <Collapsible
            title={t('bilan.robustnessTitle')}
            subtitle={t('bilan.robustnessSub', { count: 20 })}
            testid="module-robustness"
          >
            <div className="flex flex-col gap-1.5">
              <div
                data-testid="bilan-method-table"
                className="overflow-x-auto rounded-md border border-border"
              >
                <table className="w-full border-collapse text-[0.72rem]">
                  <thead>
                    <tr className="border-b border-border bg-muted/30">
                      <th className="py-1.5 pl-3 pr-2 text-left text-[0.6rem] text-muted-foreground">
                        {t('bilan.colMethod')}
                      </th>
                      <th className="px-2 py-1.5 text-left text-[0.6rem] text-muted-foreground">
                        {t('bilan.colWinner')}
                      </th>
                      <th
                        className="w-28 px-2 py-1.5 text-left text-[0.6rem] text-muted-foreground"
                        title={t('axes.stability.hint')}
                      >
                        {t('bilan.colStability')}
                      </th>
                      <th
                        className="w-28 px-2 py-1.5 text-left text-[0.6rem] text-muted-foreground"
                        title={t('axes.strategic_resistance.hint')}
                      >
                        {t('bilan.colStrategy')}
                      </th>
                      <th
                        className="w-28 px-2 py-1.5 text-left text-[0.6rem] text-muted-foreground"
                        title={t('axes.condorcet_efficiency.hint')}
                      >
                        {t('bilan.colCondorcet')}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {FAMILY_ORDER.filter((fam) => familyRules[fam].length > 0).map((fam) => (
                      <React.Fragment key={fam}>
                        <tr className={FAMILY_HEADER_CLS[fam]}>
                          <td colSpan={5} className="py-0.5 pl-3 text-xs font-semibold">
                            {t(FAMILY_LABEL_KEY[fam])}
                          </td>
                        </tr>
                        {familyRules[fam].map((rule, i) => {
                          const winIdx = liveWinners[rule] ?? -1;
                          const winner = winIdx >= 0 ? leaderCandidates[winIdx] : undefined;
                          const axes = leaderSc?.[rule];
                          return (
                            <tr
                              key={rule}
                              className={`border-b border-border/40 ${i % 2 === 0 ? '' : 'bg-muted/15'}`}
                            >
                              <td className="py-1.5 pl-3 pr-2">
                                <button
                                  type="button"
                                  data-testid={`replay-row-${rule}`}
                                  onClick={() => setReplayRule(rule)}
                                  className="text-left text-muted-foreground hover:text-primary hover:underline"
                                  title={t('canvas.replayCta')}
                                >
                                  {ruleLabels[rule]}
                                </button>
                              </td>
                              <td className="px-2 py-1.5">
                                {!hasFixedWinner(rule) && (
                                  <NoFixedWinner className="text-[0.68rem] font-normal italic text-muted-foreground" />
                                )}
                                {winner && (
                                  <span
                                    className="rounded border px-1.5 py-0.5 font-mono text-[0.68rem] font-semibold"
                                    style={{
                                      color: textTone(candColor(winIdx)),
                                      borderColor: `${candColor(winIdx)}55`,
                                      background: `${candColor(winIdx)}12`,
                                    }}
                                  >
                                    {winner.name}
                                  </span>
                                )}
                              </td>
                              <td className="px-2 py-1.5">
                                <AxisCell axis={axes?.stability} />
                              </td>
                              <td className="px-2 py-1.5">
                                <AxisCell axis={axes?.strategic_resistance} />
                              </td>
                              <td className="px-2 py-1.5">
                                <AxisCell axis={axes?.condorcet_efficiency} />
                              </td>
                            </tr>
                          );
                        })}
                      </React.Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
              {leaderSc && (
                <div className="flex flex-col gap-1 rounded-md bg-muted/20 px-2.5 py-2 text-[0.68rem] text-muted-foreground">
                  <p className="font-medium text-foreground/80">
                    {t('bilan.robustnessLegend', { count: 20 })}
                  </p>
                  {(
                    [
                      ['stability', 'colStability'],
                      ['strategic_resistance', 'colStrategy'],
                      ['condorcet_efficiency', 'colCondorcet'],
                    ] as const
                  ).map(([axis, col]) => (
                    <p key={axis}>
                      <strong className="text-foreground/70">{t(`bilan.${col}`)}</strong> —{' '}
                      {t(`axes.${axis}.hint`)}
                    </p>
                  ))}
                </div>
              )}
            </div>
          </Collapsible>
        </>
      ) : (
        <>
          {/* Parliament mode — single-structure scorecard */}
          <div className="flex items-center gap-1 text-sm font-medium">
            <span className="text-muted-foreground">{t('bilan.evaluatedFor')}</span>
            <span>{structureLabels[assembly.structure]}</span>
            <MethodInfo method={assembly.structure} placement="bottom" />
          </div>
          <Scorecard
            axes={currentAxes}
            bandNote={t('bilan.bandNote', { count: parlSc?.replications ?? 24 })}
          />
        </>
      )}

      <hr className="border-border" />

      <div className="text-center">
        <p className="text-xs text-muted-foreground">{t('bilan.labCtaNote')}</p>
        <Link
          to="/laboratoire"
          data-testid="bilan-lab-link"
          className="mt-1 inline-block text-sm text-primary hover:underline"
        >
          {t('bilan.labCta')}
        </Link>
      </div>
    </div>
  );
};

export default BilanMoment;
