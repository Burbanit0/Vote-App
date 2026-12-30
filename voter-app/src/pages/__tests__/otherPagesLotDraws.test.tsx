import React from 'react';
import { render, screen, fireEvent, within, act } from '@testing-library/react';
import '@testing-library/jest-dom';
import { MemoryRouter } from 'react-router';

// Outside the Playground and the replay, a winner drawn by lot is said so, and nothing is
// said where there was no draw: Découvrir, À vous de jouer and the Laboratoire's fiches.

vi.mock('../../hooks/useMetaTags', () => ({ useMetaTags: () => {} }));

let ctx: unknown;
vi.mock('../../components/playground/PlaygroundController', () => ({
  useInstrumentCtx: () => ctx,
  useStoreCtx: () => ({ blank: { intensity: 0 } }),
}));

import DecouvrirPage from '../DecouvrirPage';
import AVousDeJouerPage from '../AVousDeJouerPage';
import MethodsMatrix from '../../components/lab/MethodsMatrix';
import MethodGallery from '../../components/lab/MethodGallery';
import MethodDuel from '../../components/lab/MethodDuel';
import BlankVotePanel from '../../components/lab/BlankVotePanel';
import SincerityModule from '../../components/playground/SincerityModule';
import EquilibriumModule from '../../components/playground/EquilibriumModule';
import { drawName } from '../../lib/tieLot';

const draws = () => screen.queryAllByTestId('lot-draw').map((p) => p.textContent);

/** Alice and Bob on one spot tie exactly under every score; Carol is far off. */
const TWINS = [
  { name: 'Alice', x: 0, y: 0 },
  { name: 'Bob', x: 0, y: 0 },
  { name: 'Carol', x: 0.9, y: 0.9 },
];
/** Two candidates and every voter beside Alice: no method has anything to draw. */
const CLEAR = [
  { name: 'Alice', x: 0, y: 0 },
  { name: 'Bob', x: 0.9, y: 0.9 },
];
const voters = Array.from({ length: 30 }, (_, i) => ({ x: (i % 5) / 100, y: (i % 7) / 100 }));
const picked = drawName(['Alice', 'Bob']);
const sentence = `Alice and Bob tied; ${picked} was drawn by lot.`;
const lab = (candidates: typeof TWINS) => {
  ctx = {
    votingVoters: voters,
    expressedVoters: voters,
    leaderCandidates: candidates,
  };
};

describe('Découvrir', () => {
  it('draws a three-way approval tie and shows the drawn restaurant as the winner', () => {
    render(
      <MemoryRouter>
        <DecouvrirPage />
      </MemoryRouter>
    );
    expect(draws()).toEqual([]); // plurality: Pizza, outright
    fireEvent.click(screen.getByTestId('discover-rule-approval'));
    expect(draws()).toEqual([]); // top two: Thaï, outright
    fireEvent.click(screen.getByTestId('discover-approve-3'));
    const drawn = drawName(['Pizza', 'Sushi', 'Thaï']);
    expect(draws()).toEqual([`Pizza, Sushi, and Thaï tied; ${drawn} was drawn by lot.`]);
    expect(screen.getByTestId('discover-winner')).toHaveTextContent(drawn);
    // The count below flags the drawn pile too, though all three hold twelve.
    const flagged = document.querySelectorAll('.lucide-check');
    expect(flagged).toHaveLength(1);
    expect(flagged[0].parentElement).toHaveTextContent(drawn);
  });
});

describe('À vous de jouer', () => {
  const page = () =>
    render(
      <MemoryRouter>
        <AVousDeJouerPage />
      </MemoryRouter>
    );
  const cast = () => {
    fireEvent.click(screen.getByTestId('play-cast'));
  };

  it('says nothing when no camp ties', () => {
    page();
    fireEvent.click(screen.getByTestId('play-vote-open'));
    cast();
    expect(screen.getByTestId('play-winner')).toHaveTextContent('Alice');
    expect(draws()).toEqual([]);
  });

  it('says nothing of an abstention that tied nothing', () => {
    page();
    fireEvent.click(screen.getByTestId('play-vote-open'));
    fireEvent.click(screen.getByTestId('play-posture-abstain'));
    cast();
    expect(draws()).toEqual([]);
  });

  // Nine who put Diane first level her with Alice; their tactical ballot ends the tie.
  it.each([
    ['sincere', true],
    ['strategic', false],
  ])('the method chips follow the %s ballot’s draw', (posture, tied) => {
    page();
    fireEvent.click(screen.getByTestId('play-vote-open'));
    [0, 30, 0, 60].forEach((value, i) =>
      fireEvent.change(screen.getByTestId(`play-affinity-${i}`), { target: { value } })
    );
    fireEvent.click(screen.getByTestId(`play-posture-${posture}`));
    cast();
    fireEvent.change(screen.getByTestId('play-bloc'), { target: { value: '9' } });
    const chips = `Alice and Diane tied; ${drawName(['Alice', 'Diane'])} was drawn by lot. (Plurality (1 round))`;
    expect(draws().includes(chips)).toBe(tied);
  });

  it('tells the draw at the leading camp, the chips and the why, not under the result', () => {
    page();
    fireEvent.click(screen.getByTestId('play-vote-open'));
    // Bruno first: his camp becomes 16, level with Alice's.
    fireEvent.change(screen.getByTestId('play-affinity-1'), { target: { value: '100' } });
    cast();
    const drawn = drawName(['Alice', 'Bruno']);
    const tie = `Alice and Bruno tied; ${drawn} was drawn by lot.`;
    expect(screen.getByTestId('play-winner')).toHaveTextContent(drawn);
    const said = draws();
    expect(said).toContain(tie); // camp, replay, why
    expect(
      within(screen.getByTestId('winner-explanation')).getByTestId('lot-draw')
    ).toHaveTextContent(tie);
    // The result sits just below "Why this winner?": the owner had its own line removed.
    const result = screen.getByTestId('play-winner').closest('section')!;
    expect(within(result).queryByTestId('lot-draw')).not.toBeInTheDocument();
    expect(said).toContain(`${tie} (Plurality (1 round))`); // the chips
    expect(within(screen.getByTestId('play-crowd')).getByTestId('lot-draw')).toHaveTextContent(tie);
  });
});

describe.each([
  ['the methods matrix', <MethodsMatrix key="m" />],
  ['the method gallery', <MethodGallery key="g" />],
])('the Laboratoire: %s', (_, fiche) => {
  it('tells the draw behind a tied winner', () => {
    lab(TWINS);
    render(fiche);
    expect(draws().some((s) => s!.startsWith(sentence))).toBe(true);
  });

  it('says nothing without a tie', () => {
    lab(CLEAR);
    render(fiche);
    expect(draws()).toEqual([]);
  });
});

describe('the Laboratoire: the duel', () => {
  const winnerSideDraws = () =>
    within(screen.getByTestId('duel-side-a'))
      .queryAllByTestId('lot-draw')
      .map((p) => p.textContent);
  const show = () => {
    render(<MethodDuel />);
    fireEvent.change(screen.getByTestId('duel-rule-a'), { target: { value: 'score' } });
  };

  it('tells the draw under a tied side, once, before and after the replay ends', () => {
    vi.useFakeTimers();
    lab(TWINS);
    show();
    expect(winnerSideDraws()).toEqual([sentence]);
    expect(screen.getByTestId('duel-winner-a')).toHaveTextContent(picked);
    // One beat per ballot: run them all, each timer scheduling the next.
    for (let i = 0; i < 100; i++) act(() => void vi.advanceTimersByTime(2000));
    expect(winnerSideDraws()).toEqual([sentence]);
    vi.useRealTimers();
  });

  it('says nothing without a tie', () => {
    lab(CLEAR);
    show();
    expect(winnerSideDraws()).toEqual([]);
  });

  it('says nothing before there is anyone to count', () => {
    lab([]);
    render(<MethodDuel />);
    expect(screen.queryByTestId('duel-winner-a')).not.toBeInTheDocument();
    expect(draws()).toEqual([]);
  });
});

describe('the Laboratoire: the blank vote', () => {
  it('tells the draw between tied leaders, once for the four regimes', () => {
    lab(CLEAR);
    render(<BlankVotePanel />);
    expect(draws()).toEqual([]); // 38 / 32 / 10
    fireEvent.change(screen.getByTestId('blank-cand-1'), { target: { value: '38' } });
    expect(draws()).toEqual([`A and B tied; ${drawName(['A', 'B'])} was drawn by lot.`]);
  });
});

describe('the Laboratoire: strategy', () => {
  const sincerity = (candidates: typeof TWINS) => (
    <SincerityModule
      voters={voters}
      candidates={candidates}
      dims={2}
      you={{ x: 0, y: 0 }}
      onYouChange={() => {}}
    />
  );

  it.each([
    ['sincerity', TWINS, true],
    ['sincerity', CLEAR, false],
    ['equilibrium', TWINS, true],
    ['equilibrium', CLEAR, false],
  ])('%s says a draw only where there was one (%#)', (module, candidates, tied) => {
    if (module === 'sincerity') render(sincerity(candidates));
    else {
      render(<EquilibriumModule voters={voters} candidates={candidates} />);
      fireEvent.click(screen.getByTestId('equilibrium-run'));
    }
    if (tied) expect(draws().some((s) => s!.includes('tied;'))).toBe(true);
    else expect(draws()).toEqual([]);
  });
});
