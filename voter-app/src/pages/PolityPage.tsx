import React, { Suspense, lazy } from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import { Segmented } from '@/components/ui/segmented';
import { RiseWords } from '@/components/ui/slip';
import { PolityProvider, usePolityCtx } from '../components/polity/PolityController';
import { Status } from '../components/polity/Status';
import RunPicker from '../components/polity/RunPicker';
import RunFacts from '../components/polity/RunFacts';
import BankruptcyNotice from '../components/polity/budget/BankruptcyNotice';
import { messageOf } from '../lib/polity/errors';
import TickPlayer from '../components/polity/TickPlayer';
import InstitutionalTimeline from '../components/polity/InstitutionalTimeline';
import PopulationMap from '../components/polity/PopulationMap';
import MacroCurves from '../components/polity/MacroCurves';
import CitizenBiographyPanel from '../components/polity/CitizenBiographyPanel';

const RecordView = lazy(() => import('../components/polity/record/RecordView'));
const BudgetView = lazy(() => import('../components/polity/budget/BudgetView'));

// The run explorer (/polity/explorer): a finished polity simulation replayed tick by tick. The page
// is a layout shell over PolityController; each view (player, map, curves,
// biography) is a thin consumer of its context.

/** A block of the run view, coming in after the one above it, as the homepage's sections do. */
const Rise: React.FC<{ at: number; className?: string; children: React.ReactNode }> = ({
  at,
  className,
  children,
}) => (
  <div className={`home-up ${className ?? ''}`} style={{ animationDelay: `${at * 80}ms` }}>
    {children}
  </div>
);

/** The run played on the map: its player, timeline, population, curves and one citizen's story. */
const Replay: React.FC<{ runKey: string; citizen: number | null }> = ({ runKey, citizen }) => {
  const { t } = useTranslation('polity');
  return (
    <>
      <Rise at={2}>
        <TickPlayer />
      </Rise>
      <Rise at={3}>
        <InstitutionalTimeline />
      </Rise>
      {/* On a wide screen the selected citizen's story sits beside the map, in a column of its
          own that stays in view and scrolls by itself; it is always there, so selecting
          someone never resizes the map. */}
      <Rise at={4} className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <PopulationMap />
        <div className="lg:sticky lg:top-14 lg:max-h-[calc(100vh-4.5rem)] lg:overflow-y-auto">
          {citizen !== null ? (
            <CitizenBiographyPanel runKey={runKey} citizen={citizen} />
          ) : (
            <p
              data-testid="polity-biography-hint"
              className="rounded-2xl border border-dashed border-border px-4 py-4 text-sm text-muted-foreground"
            >
              {t('biography.hint')}
            </p>
          )}
        </div>
      </Rise>
      <Rise at={5}>
        <MacroCurves />
      </Rise>
    </>
  );
};

const PolityBody: React.FC = () => {
  const { t } = useTranslation('polity');
  const {
    runs,
    runsLoading,
    runsError,
    runKey,
    overview,
    overviewLoading,
    overviewError,
    citizen,
    view,
    setView,
  } = usePolityCtx();

  if (runsLoading)
    return (
      <Status testId="polity-runs-loading" busy>
        {t('runStates.loadingRuns')}
      </Status>
    );
  if (runsError) {
    return (
      <Status testId="polity-runs-error">
        {t('runStates.runsError', { message: messageOf(runsError) })}
      </Status>
    );
  }
  if (!runs || runs.length === 0)
    return <Status testId="polity-no-runs">{t('runStates.noRuns')}</Status>;
  if (overviewError) {
    return (
      <Status testId="polity-run-error">
        {t('runStates.runError', { message: messageOf(overviewError) })}
      </Status>
    );
  }
  if (overviewLoading || !overview) {
    return (
      <Status testId="polity-run-loading" busy>
        {t('runStates.loadingRun')}
      </Status>
    );
  }
  const { budget } = overview;
  // A link to the budget of a run without one shows the replay.
  const shown = view === 'budget' && !budget ? 'replay' : view;
  const loading = (testId: string, label: string) => (
    <Status testId={testId} busy>
      {label}
    </Status>
  );
  return (
    <div className="flex flex-col gap-6">
      {budget?.ended && <BankruptcyNotice ending={budget.ended} />}
      <Rise at={0}>
        <RunFacts />
      </Rise>
      <Rise at={1} className="w-full max-w-md">
        <Segmented
          label={t('views.label')}
          value={shown}
          onChange={setView}
          options={[
            { value: 'replay', label: t('views.replay'), testid: 'polity-view-replay' },
            { value: 'record', label: t('views.record'), testid: 'polity-view-record' },
            ...(budget
              ? [
                  {
                    value: 'budget' as const,
                    label: t('views.budget'),
                    testid: 'polity-view-budget',
                  },
                ]
              : []),
          ]}
        />
      </Rise>
      {shown === 'record' && (
        <Suspense fallback={loading('polity-record-loading', t('record.loading'))}>
          {/* The run key is set: the overview above is that run's. Keyed, so a new run starts afresh. */}
          <RecordView key={runKey} runKey={runKey as string} />
        </Suspense>
      )}
      {shown === 'budget' && budget && (
        <Suspense fallback={loading('polity-budget-loading', t('budget.loading'))}>
          <BudgetView budget={budget} />
        </Suspense>
      )}
      {shown === 'replay' && <Replay runKey={runKey as string} citizen={citizen} />}
    </div>
  );
};

const PolityShell: React.FC = () => {
  const { t } = useTranslation('polity');
  return (
    <div
      data-testid="polity-page"
      className="mx-auto w-full max-w-[1600px] px-4 pt-12 pb-16 sm:px-6"
    >
      <header className="mb-8 flex flex-wrap items-end justify-between gap-x-10 gap-y-5">
        <div className="flex max-w-3xl flex-col gap-4">
          <p className="home-up text-[15px] font-bold text-primary">
            {/* Back to the public page. */}
            <Link to="/polity" data-testid="polity-to-live" className="hover:underline">
              {t('masthead.kicker')}
            </Link>
          </p>
          <h1 className="font-display text-[clamp(48px,5.6vw,88px)] leading-[0.9] font-extrabold">
            <RiseWords text={t('masthead.title')} delay={80} />
          </h1>
          <p className="home-up text-lg text-muted-foreground" style={{ animationDelay: '200ms' }}>
            {t('masthead.subtitle')}
          </p>
        </div>
        <RunPicker />
      </header>
      <PolityBody />
    </div>
  );
};

const PolityPage: React.FC = () => (
  <PolityProvider>
    <PolityShell />
  </PolityProvider>
);

export default PolityPage;
