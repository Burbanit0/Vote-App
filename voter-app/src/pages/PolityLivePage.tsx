import React from 'react';
import { useTranslation } from 'react-i18next';
import { Link, Navigate, useSearchParams } from 'react-router';
import { Status } from '../components/polity/Status';
import LiveRun from '../components/polity/live/LiveRun';
import { useMetaTags } from '../hooks/useMetaTags';
import { usePolityRun, usePolityRuns } from '../hooks/usePolityData';
import { messageOf } from '../lib/polity/errors';
import { LIVE_RUN } from '../lib/polity/live';
import { isExplorerLink, pickRun } from '../lib/polity/urlState';

// Polity's public page: one simulated society, followed a presidency at a time. The research
// explorer, which shows everything a run holds, is at /polity/explorer.

/** Nothing to tell here: the explorer may still have something to show. */
const Unavailable: React.FC<{ testId: string; children: React.ReactNode }> = ({
  testId,
  children,
}) => {
  const { t } = useTranslation('polity');
  return (
    <>
      <Status testId={testId}>{children}</Status>
      <Link to="/polity/explorer" className="font-bold text-primary underline">
        {t('live.anyRun')}
      </Link>
    </>
  );
};

const LiveBody: React.FC = () => {
  const { t } = useTranslation('polity');
  const runs = usePolityRuns();
  const runKey = pickRun(
    LIVE_RUN,
    (runs.data?.runs ?? []).map((run) => run.key)
  );
  const { data: overview, error } = usePolityRun(runKey);

  const failure = runs.error ?? error;
  if (failure) {
    return (
      <Unavailable testId="live-error">
        {t('live.error', { message: messageOf(failure) })}
      </Unavailable>
    );
  }
  if (runs.data && runKey === null) {
    return <Unavailable testId="live-empty">{t('live.empty')}</Unavailable>;
  }
  if (!overview) {
    return (
      <Status testId="live-loading" busy>
        {t('live.loading')}
      </Status>
    );
  }
  if (overview.terms.length === 0)
    return <Unavailable testId="live-empty">{t('live.empty')}</Unavailable>;
  return <LiveRun runKey={overview.key} overview={overview} />;
};

const PolityLivePage: React.FC = () => {
  const { t } = useTranslation('polity');
  const [params] = useSearchParams();
  useMetaTags({
    title: `Vote Lab — ${t('live.metaTitle')}`,
    description: t('live.metaDescription'),
  });
  // The explorer was at this address: its links still open what they were made for.
  if (isExplorerLink(params)) return <Navigate to={`/polity/explorer?${params}`} replace />;
  return (
    <div data-testid="polity-live" className="mx-auto w-full max-w-[1360px] px-6 pt-7 pb-14">
      <LiveBody />
    </div>
  );
};

export default PolityLivePage;
