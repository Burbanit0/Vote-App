import React from 'react';
import type { RecordKind } from '../../../lib/polity/record';

/** One shape per kind, so a mark reads without its colour. Drawn around 0,0. */
const SHAPES: Record<RecordKind, { d: string; className: string }> = {
  // The president's words are speech bubbles; a pledge is a signed sheet.
  pledge: { d: 'M-6,-8 H3 L7,-4 V8 H-6 Z M-3,4 H4', className: 'fill-card stroke-primary' },
  campaign: { d: 'M-8,-7 H8 V4 H0 L-5,9 V4 H-8 Z', className: 'fill-card stroke-primary' },
  speech: { d: 'M-8,-7 H8 V4 H0 L-5,9 V4 H-8 Z', className: 'fill-primary stroke-primary' },
  extra_legal: { d: 'M-7,-7 L7,7 M7,-7 L-7,7', className: 'fill-none stroke-destructive' },
  law: { d: 'M-7,-7 H7 V7 H-7 Z', className: 'fill-foreground stroke-foreground' },
  coalition: {
    d: 'M-9,0 A5,5 0 1,0 1,0 A5,5 0 1,0 -9,0 M-1,0 A5,5 0 1,0 9,0 A5,5 0 1,0 -1,0',
    className: 'fill-none stroke-foreground',
  },
  amendment: {
    d: 'M0,-9 L9,0 L0,9 L-9,0 Z',
    className: 'fill-ballot-stamp stroke-ballot-stamp',
  },
  petition: { d: 'M0,-8 L8,7 H-8 Z', className: 'fill-card stroke-foreground' },
  confidence_vote: {
    d: 'M-8,-7 H8 V7 H-8 Z M-4,0 L-1,3 L4,-3',
    className: 'fill-card stroke-ballot-stamp',
  },
  // Who holds office: a ring for the election, a half circle of benches for the assembly.
  election: {
    d: 'M-8,0 A8,8 0 1,0 8,0 A8,8 0 1,0 -8,0 M-4,0 L-1,3 L4,-3',
    className: 'fill-card stroke-ballot-stamp',
  },
  assembly: {
    d: 'M-9,6 A9,9 0 0,1 9,6 H4 A4,4 0 0,0 -4,6 Z',
    className: 'fill-ballot-stamp stroke-ballot-stamp',
  },
  scandal: { d: 'M0,-8 V2 M0,7 V7.1', className: 'fill-none stroke-destructive' },
  shock: { d: 'M2,-9 L-5,1 H4 L-2,9', className: 'fill-none stroke-destructive' },
  recall: { d: 'M-7,-7 L7,7 M7,-7 L-7,7', className: 'fill-none stroke-ballot-stamp' },
  post: { d: 'M-7,-6 H7 V3 H0 L-4,7 V3 H-7 Z', className: 'fill-card stroke-foreground' },
  turn: { d: 'M-5,0 A5,5 0 1,0 5,0 A5,5 0 1,0 -5,0', className: 'fill-card stroke-foreground' },
  message: { d: 'M-8,-6 H8 V6 H-8 Z M-8,-6 L0,1 L8,-6', className: 'fill-card stroke-foreground' },
  // A newspaper page: its headline and two lines.
  story: {
    d: 'M-8,-8 H8 V8 H-8 Z M-4,-3 H4 M-4,1 H4 M-4,5 H1',
    className: 'fill-card stroke-foreground',
  },
};

export const KindMark: React.FC<{ kind: RecordKind }> = ({ kind }) => (
  <svg width={24} height={24} viewBox="-12 -12 24 24" aria-hidden="true" className="shrink-0">
    <path
      d={SHAPES[kind].d}
      className={SHAPES[kind].className}
      strokeWidth={2}
      strokeLinejoin="round"
      strokeLinecap="round"
    />
  </svg>
);
