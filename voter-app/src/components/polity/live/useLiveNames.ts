import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import { useChartTheme } from '@/hooks/useChartTheme';
import type { PolityRunOverview } from '../../../hooks/usePolityData';
import { mapColors, partyStyles, type MapColor } from '../../../lib/polity/mapScene';
import type { Presidency } from '../../../lib/polity/live';

export interface LiveNames {
  president: (presidency: Presidency) => string;
  /** A party's name is its colour on the map, or its number when another party has worn it. */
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
    const parties = [...new Set(overview.citizen_parties.flatMap((census) => census.parties))];
    const wearers = (color: MapColor) =>
      parties.filter((party) => party !== null && style(party).color === color).length;
    return {
      president: ({ name, holder }) => name ?? t('live.citizen', { id: holder }),
      party: (party) => {
        if (party === null) return t('live.parties.none');
        const { color } = style(party);
        return wearers(color) === 1
          ? t(`live.parties.${color}`)
          : t('live.parties.number', { id: party });
      },
      color: (party) => (party === null ? colors.muted : colors[style(party).color]),
    };
  }, [overview, isDark, t]);
}
