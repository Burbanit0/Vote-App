import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';

import NoShowParadox, { noShowWinner } from '../NoShowParadox';

describe('NoShowParadox', () => {
  it('elects B when everyone votes, A once C-supporters abstain (no-show paradox)', () => {
    // Full turnout → B wins the runoff; C-supporters (C>A>B) get their last choice.
    expect(noShowWinner(0)).toBe(1); // B
    // With 3 C-supporters abstaining, A enters the runoff and wins — A is their 2nd choice.
    expect(noShowWinner(3)).toBe(0); // A
    // The flip is robust beyond the tie point.
    expect(noShowWinner(2)).toBe(0);
  });

  it('renders the verdict and flips it via the abstention slider', () => {
    render(<NoShowParadox />);
    expect(screen.getByTestId('noshow-demo')).toBeInTheDocument();
    expect(screen.getByTestId('noshow-verdict')).not.toHaveTextContent(/Paradox/);
    // Move the slider to make C-supporters abstain → the paradox appears.
    fireEvent.change(screen.getByTestId('noshow-abstain'), { target: { value: '3' } });
    expect(screen.getByTestId('noshow-verdict')).toHaveTextContent(/Paradox/);
  });

  it('says when the demo’s winner or runoff place was drawn by lot', () => {
    render(<NoShowParadox />);
    const at = (n: number) => {
      fireEvent.change(screen.getByTestId('noshow-abstain'), { target: { value: String(n) } });
      return screen.queryByTestId('lot-draw')?.textContent ?? null;
    };
    expect(at(1)).toBe('A and C tied for a place in the runoff; A was drawn by lot.');
    expect(at(4)).toBe('A and B tied; A was drawn by lot.');
    expect(at(0)).toBeNull();
  });
});
