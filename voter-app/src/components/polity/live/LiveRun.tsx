import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Pause, Play } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { RiseWords } from '@/components/ui/slip';
import { usePolityFrame, type PolityRunOverview } from '../../../hooks/usePolityData';
import {
  MOBILIZED,
  beat,
  citizensAt,
  liveDate,
  liveProjection,
  liveYears,
  momentAt,
  presidencies,
  type Moment,
  type Presidency,
} from '../../../lib/polity/live';
import { Gauge } from './Gauge';
import LiveMap from './LiveMap';
import PickedCitizen from './PickedCitizen';
import Presidencies from './Presidencies';
import { useLiveNames, type LiveNames } from './useLiveNames';

/** Frames come by the chunk: the next one is asked for this many ticks ahead. */
const AHEAD = 12;

/** The quarter shown, moving by itself while playing. It starts still, on the first quarter. */
function usePlayback(overview: PolityRunOverview) {
  const [tick, setTick] = useState(0);
  const [playing, setPlaying] = useState(false);
  const last = overview.last_tick;
  const moment = useMemo(() => momentAt(overview, tick), [overview, tick]);

  useEffect(() => {
    if (!playing) return undefined;
    const id = window.setTimeout(() => {
      setTick(tick + 1);
      if (tick + 1 >= last) setPlaying(false);
    }, beat(moment));
    return () => window.clearTimeout(id);
  }, [playing, tick, last, moment]);

  /** A quarter the visitor picks stops the story there. */
  const go = useCallback((to: number) => {
    setPlaying(false);
    setTick(to);
  }, []);
  const toggle = () => {
    if (!playing && tick >= last) setTick(0);
    setPlaying(!playing);
  };
  return { tick, moment, playing, go, toggle };
}

/** The quarter in a few sentences. */
function useStory(moment: Moment, term: Presidency | undefined, names: LiveNames) {
  const { t } = useTranslation('polity');
  const { headline, legitimacy: now, atElection: before, crowd, turnout, events } = moment;
  const name = term && names.president(term);
  const elected = headline === 'elected' || headline === 'reelected';
  const sentences: string[] = [];
  if (turnout !== null) sentences.push(t('live.turnout', { turnout }));
  if (term && elected) {
    sentences.push(t('live.office', { name, party: names.party(term.party) }));
  } else if (headline === 'removed' || headline === 'vacant') {
    sentences.push(t('live.vacancy'));
  } else {
    sentences.push(t(now < before ? 'live.legitimacyDown' : 'live.legitimacyNow', { now, before }));
  }
  if (crowd > 0 && !elected) sentences.push(t('live.crowd', { count: crowd }));
  sentences.push(...events.map((event) => t(`live.events.${event}`)));
  return { elected, headline: t(`live.headline.${headline}`, { name }), body: sentences.join(' ') };
}

/** One run told a presidency at a time: what happens now, then every presidency. */
const LiveRun: React.FC<{ runKey: string; overview: PolityRunOverview }> = ({
  runKey,
  overview,
}) => {
  const { t } = useTranslation('polity');
  const { tick, moment, playing, go, toggle } = usePlayback(overview);
  const terms = useMemo(() => presidencies(overview), [overview]);
  const names = useLiveNames(overview);
  const term = terms[moment.term];
  const story = useStory(moment, term, names);

  const last = overview.last_tick;
  const { frame } = usePolityFrame(runKey, tick, last);
  usePolityFrame(runKey, Math.min(tick + AHEAD, last), last);
  const streets = useMemo(
    () => new Set(frame?.act.flatMap((act, id) => (act === MOBILIZED ? [id] : []))),
    [frame]
  );
  const project = useMemo(() => liveProjection(overview), [overview]);
  const year = Math.floor(tick / overview.ticks_per_year);
  const citizens = useMemo(() => citizensAt(overview, project, year), [overview, project, year]);
  const parties = useMemo(
    () =>
      [...new Set(citizens.map((citizen) => citizen.party))]
        .filter((party) => party !== null)
        .sort((a, b) => a - b),
    [citizens]
  );

  const [picked, setPicked] = useState<number | null>(null);

  const years = liveYears(overview);
  const date = liveDate(overview, tick);
  const governed = moment.headline !== 'removed' && moment.headline !== 'vacant';

  return (
    <div className="flex flex-col gap-9">
      <section
        aria-label={t('live.now')}
        className="grid gap-x-12 gap-y-5 [grid-template-areas:'say'_'map'_'nums'] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.7fr)] lg:grid-rows-[auto_1fr] lg:[grid-template-areas:'say_map'_'nums_map']"
      >
        {/* Announced when the visitor moves, not at every beat of the playback. As tall as its
            longest quarter, so what is under it stays put while playing. */}
        <div
          aria-live={playing ? 'off' : 'polite'}
          className="flex min-h-[19rem] min-w-0 flex-col gap-4 [grid-area:say] md:min-h-[14rem] lg:min-h-[22rem] xl:min-h-[28rem]"
        >
          <p data-testid="live-date" className="text-[17px] font-bold text-primary">
            {t('live.date', { ...date, years })}
          </p>
          <h1
            data-testid="live-headline"
            data-headline={moment.headline}
            className="font-display text-[clamp(50px,5.8vw,84px)] leading-[0.92] font-extrabold text-balance [&>span]:-mb-[0.2em] [&>span]:pb-[0.2em]"
          >
            {/* Keyed by its words: they rise again only when they change. The masks above are
                deeper than RiseWords' own, for the tails of a tighter line. */}
            <RiseWords key={`${moment.term} ${story.headline}`} text={story.headline} />
          </h1>
          <p data-testid="live-story" className="max-w-[34rem] text-lg lg:text-xl">
            {story.body}
          </p>
        </div>
        <div className="flex min-w-0 flex-col gap-4 self-start border-t-2 border-foreground pt-4 [grid-area:nums]">
          <Gauge
            testId="live-legitimacy"
            label={t('live.legitimacy')}
            help={t('live.legitimacyHelp')}
            value={moment.legitimacy}
            bar="bg-primary"
          />
          <Gauge
            testId="live-pressure"
            label={t('live.pressure')}
            help={t('live.pressureHelp')}
            value={moment.pressure}
            bar="bg-foreground"
          />
        </div>
        <div className="flex min-w-0 flex-col gap-3 self-start rounded-2xl bg-envelope p-4 [grid-area:map] max-lg:-mx-3">
          {/* The stamp lands from a larger size: clipped, it never widens a phone's page. */}
          <div className="relative overflow-clip">
            <LiveMap
              citizens={citizens}
              streets={streets}
              color={names.color}
              president={term && governed ? { id: term.holder, name: names.president(term) } : null}
              won={story.elected ? moment.term : null}
              picked={picked}
              onPick={setPicked}
            />
            {story.elected && (
              <span
                key={moment.term}
                aria-hidden
                data-testid="live-stamp"
                className="pointer-events-none absolute top-6 right-7 font-display text-[clamp(22px,3vw,38px)] leading-[1.1] font-extrabold tracking-[0.08em] text-ballot-stamp uppercase"
              >
                <span className="home-bleed absolute inset-0 rounded-[5px] border-[3px] border-ballot-stamp" />
                <span className="home-stamp block rounded-[5px] border-[3px] border-ballot-stamp bg-card/90 px-4 pt-0.5 pb-1">
                  {t('live.stamp')}
                </span>
              </span>
            )}
          </div>
          <PickedCitizen
            id={picked}
            party={picked === null ? null : names.party(citizens[picked]?.party ?? null)}
            frame={frame}
            playing={playing}
            explorer={`/polity/explorer?run=${runKey}&tick=${tick}`}
          />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2.5">
            <button
              type="button"
              data-testid="live-play"
              aria-pressed={playing}
              onClick={toggle}
              className="flex min-h-11 min-w-[7rem] items-center justify-center gap-1.5 rounded-lg bg-primary px-4 font-bold text-primary-foreground"
            >
              {playing ? (
                <Pause aria-hidden className="h-4 w-4" />
              ) : (
                <Play aria-hidden className="h-4 w-4" />
              )}
              {t(playing ? 'live.pause' : 'live.play')}
            </button>
            <div className="flex min-w-[15rem] flex-1 items-center gap-3 text-[15px]">
              <span aria-hidden>{t('live.yearMark', { year: 1 })}</span>
              <input
                type="range"
                data-testid="live-slider"
                aria-label={t('live.slider')}
                aria-valuetext={t('live.tickText', { ...date })}
                className="h-11 min-w-0 flex-1"
                min={0}
                max={last}
                step={1}
                value={tick}
                onChange={(event) => go(Number(event.target.value))}
              />
              <span aria-hidden>{t('live.yearMark', { year: years })}</span>
            </div>
          </div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[15px]">
            {parties.map((party) => (
              <li key={party} className="inline-flex items-center gap-1.5">
                <span
                  aria-hidden
                  className="h-[11px] w-[11px] rounded-full"
                  style={{ background: names.color(party) }}
                />
                {names.party(party)}
              </li>
            ))}
            <li className="inline-flex items-center gap-1.5">
              <span
                aria-hidden
                className="h-[11px] w-[11px] rounded-full border-[3px] border-foreground bg-card"
              />
              {t('live.streets')}
            </li>
          </ul>
        </div>
      </section>

      <Presidencies terms={terms} current={moment.term} tick={tick} names={names} onPick={go} />

      <section
        aria-labelledby="live-fiction"
        className="flex flex-wrap gap-x-12 gap-y-4 border-t border-border pt-7"
      >
        <h2
          id="live-fiction"
          className="flex-[1_1_17rem] font-display text-[38px] leading-none font-extrabold"
        >
          {t('live.fictionTitle')}
        </h2>
        <p className="max-w-[42rem] flex-[2_1_26rem] text-[17px]">
          {t('live.fiction', { population: overview.population, years })}
        </p>
        <p className="flex-[1_1_15rem] text-[17px]">
          <Link
            to={`/polity/explorer?run=${runKey}&tick=${tick}`}
            data-testid="live-to-explorer"
            className="font-bold text-primary underline"
          >
            {t('live.explorer')}
          </Link>
        </p>
      </section>
    </div>
  );
};

export default LiveRun;
