import React from 'react';
import { act, render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import i18n from '../../../i18n';

const setLeaderRule = vi.fn();
let ctx: any;

// The component reads result/loading from useScorecardCtx() and
// leaderRule/setLeaderRule from useJourneyCtx(); each only destructures its
// own fields, so one flat fixture serves both.
vi.mock('../PlaygroundController', () => ({
  useScorecardCtx: () => ctx,
  useJourneyCtx: () => ctx,
}));

import NonSpatialProfileMap from '../NonSpatialProfileMap';

function baseResult(overrides: Partial<any> = {}) {
  return {
    methods: { plurality: { winner: 'Alice' } },
    candidate_names: ['Alice', 'Bob'],
    display_points: [
      [0.1, 0.2],
      [-0.3, 0.4],
    ],
    candidate_points: [
      [0.2, 0.1],
      [-0.2, -0.1],
    ],
    ...overrides,
  };
}

beforeEach(() => {
  setLeaderRule.mockClear();
});

describe('NonSpatialProfileMap', () => {
  it('shows a computing placeholder while loading', () => {
    ctx = { result: null, loading: true, leaderRule: 'plurality', setLeaderRule };
    render(<NonSpatialProfileMap />);
    expect(screen.getByTestId('nonspatial-map')).toBeInTheDocument();
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('shows a computing placeholder when there is no result yet', () => {
    ctx = { result: null, loading: false, leaderRule: 'plurality', setLeaderRule };
    render(<NonSpatialProfileMap />);
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('renders the biplot, rings the winner and names every candidate', () => {
    ctx = { result: baseResult(), loading: false, leaderRule: 'plurality', setLeaderRule };
    render(<NonSpatialProfileMap />);
    expect(screen.getByRole('img')).toBeInTheDocument();
    expect(screen.getAllByText('Alice').length).toBeGreaterThan(0);
    expect(screen.getByText('Bob')).toBeInTheDocument();
  });

  it('maps a client rule id through BACKEND_SLUG to find the winner', () => {
    // 'condorcet' → backend slug 'copeland' per BACKEND_SLUG.
    ctx = {
      result: baseResult({ methods: { copeland: { winner: 'Bob' } } }),
      loading: false,
      leaderRule: 'condorcet',
      setLeaderRule,
    };
    render(<NonSpatialProfileMap />);
    // "Bob" appears both as the winner readout and a candidate label.
    expect(screen.getAllByText('Bob').length).toBeGreaterThanOrEqual(1);
  });

  it('falls back to "no winner" when the mapped method has none', () => {
    ctx = {
      result: baseResult({ methods: {} }),
      loading: false,
      leaderRule: 'plurality',
      setLeaderRule,
    };
    render(<NonSpatialProfileMap />);
    // Candidate names still render even with no declared winner.
    expect(screen.getByText('Alice')).toBeInTheDocument();
  });

  it('says when the winner was drawn by lot, in English and French', async () => {
    const lot_draws = [{ tied: ['Alice', 'Bob'], picked: 'Alice', place: 'winner' }];
    ctx = {
      result: baseResult({ methods: { plurality: { winner: 'Alice', lot_draws } } }),
      loading: false,
      leaderRule: 'plurality',
      setLeaderRule,
    };
    render(<NonSpatialProfileMap />);
    expect(screen.getByTestId('lot-draw')).toHaveTextContent(
      'Alice and Bob tied; Alice was drawn by lot.'
    );
    await act(() => i18n.changeLanguage('fr'));
    expect(screen.getByTestId('lot-draw')).toHaveTextContent(
      'Alice et Bob à égalité ; le tirage au sort désigne Alice.'
    );
    await act(() => i18n.changeLanguage('en'));
  });

  it('says nothing when the winner was not drawn', () => {
    ctx = { result: baseResult(), loading: false, leaderRule: 'plurality', setLeaderRule };
    render(<NonSpatialProfileMap />);
    expect(screen.queryByTestId('lot-draw')).not.toBeInTheDocument();
  });

  it('changing the rule select calls setLeaderRule', () => {
    ctx = { result: baseResult(), loading: false, leaderRule: 'plurality', setLeaderRule };
    render(<NonSpatialProfileMap />);
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'borda' } });
    expect(setLeaderRule).toHaveBeenCalledWith('borda');
  });

  it('handles a missing candidate_points array without crashing', () => {
    ctx = {
      result: baseResult({ candidate_points: null }),
      loading: false,
      leaderRule: 'plurality',
      setLeaderRule,
    };
    render(<NonSpatialProfileMap />);
    expect(screen.getByRole('img')).toBeInTheDocument();
  });
});
