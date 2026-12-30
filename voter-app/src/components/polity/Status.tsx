import React from 'react';
import { TallyLoader } from '@/components/ui/tally';

/** What a Polity page says in place of a run: it is loading, or why there is nothing to show. */
export const Status: React.FC<{ testId: string; children: React.ReactNode; busy?: boolean }> = ({
  testId,
  children,
  busy = false,
}) =>
  busy ? (
    <TallyLoader data-testid={testId} className="justify-start py-6" label={children} />
  ) : (
    <p
      data-testid={testId}
      role="alert"
      className="flex items-center gap-2 py-6 text-sm text-muted-foreground"
    >
      {children}
    </p>
  );
