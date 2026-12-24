import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import { useChartTheme } from '@/hooks/useChartTheme';
import type { PolityRunOverview } from '../../../hooks/usePolityData';
import { mapColors, partyStyles } from '../../../lib/polity/mapScene';
import type { Presidency } from '../../../lib/polity/live';

export interface LiveNames {
  president: (presidency: Presidency) => string;
  /** A party's name is its colour on the map. */
  party: (party: number | null) => string;
  color: (party: number | null) => string;
}

/** The names and colours the public page lends to citizens and parties, who have none. */
export function useLiveNames(overview: PolityRunOverview): LiveNames {
  const { t } = useTranslation('polity');
  const { isDark } = useChartTheme();
  return useMemo(() => {
    const style = partyStyles(overview.citizen_parties);
    const colors = mapColors(isDark);
    return {
      president: ({ name, holder }) => name ?? t('live.citizen', { id: holder }),
      party: (party) => {
        if (party === null) return t('live.parties.none');
        const { color, shape } = style(party);
        // Past six parties a colour serves twice, and names nobody.
        return shape === 'circle'
          ? t(`live.parties.${color}`)
          : t('live.parties.number', { id: party });
      },
      color: (party) => (party === null ? colors.muted : colors[style(party).color]),
    };
  }, [overview, isDark, t]);
}
