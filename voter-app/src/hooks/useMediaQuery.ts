import { useEffect, useState } from 'react';

/** Whether a CSS media query matches, kept live as it changes. */
export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const onChange = () => setMatches(mq.matches);
    onChange();
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, [query]);
  return matches;
}

export const useReducedMotion = () => useMediaQuery('(prefers-reduced-motion: reduce)');

/** Phones, and short windows under lg: what the Playground keeps for computer screens (a story's
 * question, which would push "Next" out of the capped story bar, and the challenges). */
export const NOT_A_COMPUTER =
  '(max-width: 639.98px), (max-width: 1023.98px) and (max-height: 799.98px)';
