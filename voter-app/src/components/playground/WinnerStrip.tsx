import React from 'react';
import { useTranslation } from 'react-i18next';
import type { TFunction } from 'i18next';
import { useVotingLabels } from '../../hooks/useVotingLabels';
import { LEADER_RULES, hasFixedWinner, winnersByRule, groupByWinner } from '../../lib/scorecard';
import { candidateColor, textTone } from '../../lib/palette';
import { computeRanks, computeScores } from '../../lib/playgroundVoting';
import { buildTraceFromBallots } from '../../lib/voteTrace';
import { explainWinner } from '../../lib/explainWinner';
import { nextFlip, type Flip, type WinnerMark } from '../../lib/winnerFlip';
import { isSpatialSource } from '../../stores/useElectionStore';
import {
  useStoreCtx,
  useJourneyCtx,
  useInstrumentCtx,
  useScorecardCtx,
  useMethodSelection,
} from './PlaygroundController';
import NoFixedWinner from './NoFixedWinner';
import LiveAnnouncement from '../shared/ui/LiveAnnouncement';
import LotDraws, { OtherLotDraws } from './LotDraws';
import type { NamedPt, Rule } from '../../lib/playgroundVoting';
import { lotParams, type LotDraw } from '../../lib/lotDraws';

/** How long "the winner changed" stays up. */
const FLIP_VISIBLE_MS = 8000;
/** How long the ballots must hold still before the strip gains a line for a draw by lot. */
const DRAW_SETTLE_MS = 300;

/** The draws the strip may write now, and the methods whose draws it may add. The strip stands
 * above the map, and an exact tie can come and go between two frames of a drag: a line added
 * then would move the map under the pointer. So a draw that adds a line waits for the ballots
 * to hold still. The winner's draw that stands where the reason did adds none. */
function useSettledDraws(
  ballots: unknown,
  draws: LotDraw[],
  standsForReason: boolean,
  otherRules: readonly Rule[]
): [LotDraw[], readonly Rule[]] {
  const [counted, setCounted] = React.useState(ballots);
  React.useEffect(() => {
    const id = setTimeout(() => setCounted(ballots), DRAW_SETTLE_MS);
    return () => clearTimeout(id);
  }, [ballots]);
  if (counted === ballots) return [draws, otherRules];
  return [standsForReason ? draws.filter((d) => d.place === 'winner') : [], []];
}

/** The winner is spoken once it settles; so are a draw and the change, which the sighted read
 * below. */
function spokenText(
  t: TFunction<'playground'>,
  announced: string,
  draws: LotDraw[],
  flip: Flip | null
): string {
  // Names are text, not HTML, as in the strip below.
  const raw = { interpolation: { escapeValue: false } };
  const more = [
    ...draws.map((d) => t(`lot.${d.place}`, { ...lotParams(d), ...raw })),
    ...(flip ? [t('strip.flip', { ...flip, ...raw })] : []),
  ];
  return more.length ? `${announced}. ${more.join(' ')}` : announced;
}

/** Why the sincere winner won, and the count's trace; nothing under strategic votes. */
function useReason(
  ballots: { ranks: number[][]; scores: number[][] } | undefined,
  behavior: string,
  sincere: number | undefined,
  rule: Rule,
  cands: NamedPt[]
) {
  const trace = React.useMemo(
    () =>
      !ballots || behavior !== 'sincere' || sincere == null || !hasFixedWinner(rule)
        ? null
        : buildTraceFromBallots(cands, ballots.ranks, ballots.scores, rule),
    [ballots, behavior, sincere, rule, cands]
  );
  const why = React.useMemo(() => (trace ? explainWinner(trace, cands) : null), [trace, cands]);
  return [why, trace] as const;
}

/** Winner strip, above every moment: the map's rule and the winner the map shows
 * (strategic, when voters are), then what the other ticked methods elect on the same
 * expressed ballots, sincerely. Leader mode on a spatial electorate only: the
 * assembly's result is its seat chart, and a non-spatial profile's map lists the
 * backend's winners itself. */
const WinnerStrip: React.FC = () => {
  const { t } = useTranslation('playground');
  const { ruleLabels } = useVotingLabels();
  const { mode, behavior, prefSource } = useStoreCtx();
  const { leaderRule, guessOpen } = useJourneyCtx();
  const { expressedVoters, leaderCandidates } = useInstrumentCtx();
  const { strategicOutcome } = useScorecardCtx();
  const { enabledRules } = useMethodSelection();
  const shown = mode === 'leader' && isSpatialSource(prefSource);

  // None while a story's question is open: what other methods elect would answer it.
  const otherRules = React.useMemo(
    () =>
      LEADER_RULES.filter(
        (r) => !guessOpen && r !== leaderRule && hasFixedWinner(r) && enabledRules.has(r)
      ),
    [leaderRule, enabledRules, guessOpen]
  );
  // The expressed ballots, ranked and scored once: the winners and the reason below read the same.
  const ballots = React.useMemo(
    () =>
      shown
        ? {
            ranks: computeRanks(expressedVoters, leaderCandidates),
            scores: computeScores(expressedVoters, leaderCandidates),
          }
        : undefined,
    [shown, expressedVoters, leaderCandidates]
  );
  const [winners, lots] = React.useMemo(() => {
    const drawn: Partial<Record<Rule, LotDraw[]>> = {};
    const rules = shown ? [leaderRule, ...otherRules] : [];
    return [winnersByRule(expressedVoters, leaderCandidates, rules, ballots, drawn), drawn];
  }, [shown, expressedVoters, leaderCandidates, leaderRule, otherRules, ballots]);

  const sincere = winners[leaderRule];
  // The map's readout shows the strategic winner when voters are strategic; mirror it.
  // Not under a method with no fixed winner: the strategic result trails a change of method, and
  // its draws would contradict "no fixed winner".
  const strategic =
    behavior !== 'sincere' && strategicOutcome != null && hasFixedWinner(leaderRule);
  const current = strategic ? strategicOutcome.strategicWinner : sincere;
  const sincereName = sincere == null ? undefined : leaderCandidates[sincere]?.name;

  // Why the winner wins, in the words of the map's method. Sincere votes only: a strategic
  // winner is not the one these ballots elect, and a sentence about the sincere tally would
  // name the wrong reasons. (Keyed on the behaviour, not on the strategic result, which arrives
  // ~200 ms late: the sentence would show, then vanish.)
  const [why, trace] = useReason(ballots, behavior, sincere, leaderRule, leaderCandidates);
  // The draws by lot behind the winner shown: the sincere count's, or the strategic one's.
  const draws = strategic ? strategicOutcome.draws : (trace?.draws ?? []);
  const [shownDraws, shownRules] = useSettledDraws(
    ballots,
    draws,
    why?.key === 'lot.winner',
    otherRules
  );

  // "The winner changed": read off the sincere winner, under the same method and the same field
  // of candidates (see winnerFlip). Sincere votes only: the strategic result trails its inputs by
  // ~200 ms and, for that long, belongs to the previous method or candidates, so it would
  // announce changes nobody made. An effect, because it compares with the previous render.
  const namesKey = leaderCandidates.map((c) => c.name).join('\u0000');
  const mark: WinnerMark | null = React.useMemo(
    () =>
      sincereName === undefined || behavior !== 'sincere' || !hasFixedWinner(leaderRule)
        ? null
        : { rule: leaderRule, names: namesKey.split('\u0000'), winner: sincereName },
    [leaderRule, namesKey, sincereName, behavior]
  );
  const previous = React.useRef<WinnerMark | null>(null);
  const [flip, setFlip] = React.useState<Flip | null>(null);
  React.useEffect(() => {
    const before = previous.current;
    previous.current = mark;
    setFlip((f) => nextFlip(before, mark, f));
  }, [mark]);
  // A sentence about a drag made a minute ago is not news: it fades after a few seconds.
  React.useEffect(() => {
    if (flip === null) return;
    const id = setTimeout(() => setFlip(null), FLIP_VISIBLE_MS);
    return () => clearTimeout(id);
  }, [flip]);

  if (!shown || (sincere == null && hasFixedWinner(leaderRule))) return null;
  const groups = groupByWinner(winners, otherRules);
  // Names are text, not HTML: React escapes them, so i18next must not (PLAN_BEYOND_CI W3.3).
  const raw = { interpolation: { escapeValue: false } };
  const announceKey = strategic ? 'strip.announceStrategic' : 'strip.announce';
  const announced =
    hasFixedWinner(leaderRule) && current != null
      ? t(announceKey, {
          rule: ruleLabels[leaderRule],
          // The strategic outcome is async and can trail a removed candidate by a frame.
          name: leaderCandidates[current]?.name ?? '—',
          ...raw,
        })
      : t('strip.announceNone', { rule: ruleLabels[leaderRule], ...raw });
  const spoken = spokenText(t, announced, draws, flip);
  const name = (i: number) => (
    <strong style={{ color: textTone(candidateColor(i)) }}>{leaderCandidates[i]?.name}</strong>
  );

  return (
    <div
      data-testid="winner-strip"
      // In the envelope tray, as the homepage's result is: the winner rises in and is
      // stamped each time it changes (keyed on it, so a drag that keeps it moves nothing).
      className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded-2xl bg-envelope px-5 py-3 text-sm"
    >
      <LiveAnnouncement testId="winner-announce" text={spoken} />
      <span data-testid="winner-strip-current" className="font-display text-[22px] leading-none">
        {t('strip.under', { rule: ruleLabels[leaderRule] })}{' '}
        {hasFixedWinner(leaderRule) && current != null ? (
          <span key={`${leaderRule}-${current}`} className="home-up inline-block">
            {name(current)}
          </span>
        ) : (
          <NoFixedWinner />
        )}
      </span>
      {hasFixedWinner(leaderRule) && current != null && (
        <span key={`${leaderRule}-${current}`} aria-hidden="true" className="relative">
          <span className="home-bleed absolute inset-0 rounded border-2 border-ballot-stamp" />
          <span className="home-stamp block rounded border-2 border-ballot-stamp px-2 pt-px pb-0.5 font-display text-[15px] leading-[1.2] font-extrabold tracking-[0.08em] text-ballot-stamp uppercase">
            {t('strip.stamp')}
          </span>
        </span>
      )}
      {otherRules.length > 0 && (
        <span
          data-testid="winner-strip-others"
          data-rules={otherRules.join(',')}
          className="text-muted-foreground"
        >
          {groups.length === 1 && groups[0][0] === current ? (
            t('strip.othersAgree', { count: otherRules.length })
          ) : (
            <>
              {t('strip.othersElect')}{' '}
              {groups.map(([w, rules], k) => (
                <span key={w} data-testid={`winner-strip-group-${w}`} data-rules={rules.join(',')}>
                  {k > 0 && ' · '}
                  {name(w)} ({rules.map((r) => ruleLabels[r]).join(', ')})
                </span>
              ))}
            </>
          )}
          {behavior !== 'sincere' && ` ${t('strip.sincere')}`}
        </span>
      )}
      {why && why.key !== 'lot.winner' && (
        <p data-testid="winner-why" className="m-0 basis-full text-[0.8rem] text-muted-foreground">
          {t(why.key, { ...why.params, ...raw })}
        </p>
      )}
      <LotDraws draws={shownDraws} className="m-0 basis-full text-[0.8rem] font-bold" />
      {/* The draws behind the other methods' winners named above. */}
      <OtherLotDraws
        rules={shownRules}
        lots={lots}
        // Those winners are sincere counts: a strategic draw above does not tell theirs.
        told={strategic ? [] : draws}
        labels={ruleLabels}
        className="m-0 basis-full text-[0.8rem] text-muted-foreground"
      />
      {flip && (
        <p data-testid="winner-flip" className="m-0 basis-full text-[0.8rem] font-bold">
          {t('strip.flip', { ...flip, ...raw })}
        </p>
      )}
    </div>
  );
};

export default WinnerStrip;
