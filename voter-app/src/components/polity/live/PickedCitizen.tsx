import React from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router';
import type { PolityFrame } from '../../../hooks/usePolityData';

/** What a citizen does about the president, by act code (PolityFrame.act); -1 is no act. */
const ACTS = ['none', 'sign', 'launch', 'streets', 'wait'] as const;

interface PickedCitizenProps {
  id: number | null;
  party: string | null;
  /** The quarter shown; undefined while it loads. */
  frame: PolityFrame | undefined;
  /** While the story plays, the citizen's quarters go by unannounced. */
  playing: boolean;
  /** The explorer at this quarter. */
  explorer: string;
}

/** Under the map: the citizen the visitor follows, or how to pick one. */
const PickedCitizen: React.FC<PickedCitizenProps> = ({ id, party, frame, playing, explorer }) => {
  const { t } = useTranslation('polity');
  return (
    // Two lines tall either way: picking someone moves nothing below.
    <p
      data-testid="live-citizen"
      aria-live={playing ? 'off' : 'polite'}
      className="min-h-[3rem] text-[15px]"
    >
      {id === null ? (
        t('live.pickHint')
      ) : (
        <>
          <strong>{t('live.citizen', { id })}</strong> · {t('live.pickedParty', { party })}{' '}
          {frame && t(`live.acts.${ACTS[Math.max(frame.act[id] ?? 0, 0)]}`)}{' '}
          {frame?.chamber[id] === 1 && t('live.chamber')}{' '}
          <Link
            to={`${explorer}&citizen=${id}`}
            data-testid="live-citizen-story"
            className="font-bold text-primary underline"
          >
            {t('live.pickedStory')}
          </Link>
        </>
      )}
    </p>
  );
};

export default PickedCitizen;
