import React from 'react';
import type { Mock } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { QueryClientProvider } from '@tanstack/react-query';
import PolityLivePage from '../PolityLivePage';
import { makeTestQueryClient } from '../../test/queryWrapper';
import { servePolity, type PolityResponses } from '../../test/polityApi';
import { liveOverview } from '../../test/polityLive';

vi.mock('../../api/client', () => ({
  apiClient: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn(), PATCH: vi.fn() },
}));
const { apiClient } = (await import('../../api/client')) as unknown as {
  apiClient: { GET: Mock };
};

/** Citizen 3 is in the streets at tick 2, and nobody else ever is. */
const frame = (tick: number) => ({
  tick,
  act: tick === 2 ? [0, 0, 0, 3, 0, 0] : [],
  chamber: [0, 0, 0, 1, 0, 0],
});

const Explorer: React.FC = () => <div data-testid="explorer">{useLocation().search}</div>;

function renderAt(url = '/polity', responses: PolityResponses = { overview: liveOverview() }) {
  servePolity(apiClient.GET, { frame, ...responses });
  return render(
    <QueryClientProvider client={makeTestQueryClient()}>
      <MemoryRouter initialEntries={[url]}>
        <Routes>
          <Route path="/polity" element={<PolityLivePage />} />
          <Route path="/polity/explorer" element={<Explorer />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

const scrub = (tick: number) =>
  fireEvent.change(screen.getByTestId('live-slider'), { target: { value: String(tick) } });
const slider = () => screen.getByTestId('live-slider');

describe('PolityLivePage', () => {
  beforeEach(() => {
    apiClient.GET.mockReset();
  });

  it('opens, still, on the first election', async () => {
    renderAt();
    expect(screen.getByTestId('live-loading')).toHaveTextContent('Waking the society up');
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent(
      'Camille is elected.'
    );
    expect(screen.getByTestId('live-date')).toHaveTextContent('Year 1 of 2, quarter 1');
    expect(screen.getByTestId('live-story')).toHaveTextContent(
      '83 out of 100 citizens voted. Camille takes office. Party: Blue.'
    );
    expect(screen.getByTestId('live-stamp')).toHaveTextContent('Elected');
    expect(screen.getByTestId('live-president')).toHaveTextContent('Camille');
    expect(within(screen.getByTestId('live-legitimacy')).getByText('80')).toBeInTheDocument();
    expect(screen.getByTestId('live-play')).toHaveAttribute('aria-pressed', 'false');
    expect(document.title).toBe('Vote Lab — Polity, a simulated democracy');
  });

  it('shows who is in the streets, and a president losing hold', async () => {
    renderAt();
    await screen.findByTestId('live-map');
    scrub(2);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Camille is holding on.');
    expect(screen.getByTestId('live-story')).toHaveTextContent(
      'Legitimacy is at 50 out of 100, down from 80 on election day. 2 citizens are protesting in the streets this quarter. A scandal breaks. A bill is blocked.'
    );
    const dots = screen.getByTestId('live-map').querySelectorAll('circle');
    await waitFor(() => expect(dots[3]).toHaveAttribute('data-streets'));
    expect(dots[0]).not.toHaveAttribute('data-streets');
    expect(screen.queryByTestId('live-stamp')).not.toBeInTheDocument();
  });

  it('empties the office on a removal, then until the next election', async () => {
    renderAt();
    await screen.findByTestId('live-map');
    scrub(3);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Camille is removed.');
    expect(screen.queryByTestId('live-president')).not.toBeInTheDocument();
    scrub(4);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Nobody governs.');
    expect(screen.getByTestId('live-story')).toHaveTextContent('The presidency is empty');
  });

  it('lists the presidencies, and jumps to the one picked', async () => {
    renderAt();
    const terms = await screen.findAllByTestId('live-term');
    expect(screen.getByRole('heading', { name: '3 presidencies' })).toBeInTheDocument();
    expect(terms[0]).toHaveTextContent('Year 1');
    expect(terms[1]).toHaveTextContent('Sacha');
    expect(terms[0]).toHaveTextContent('Legitimacy');
    expect(terms[0]).toHaveTextContent('from 80 to 50 out of 100');
    expect(terms[0]).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(terms[2]);
    expect(terms[2]).toHaveAttribute('aria-pressed', 'true');
    expect(slider()).toHaveValue('7');
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Sacha is re-elected.');
    expect(screen.getByTestId('live-to-explorer')).toHaveAttribute(
      'href',
      '/polity/explorer?run=aaaa&tick=7'
    );
  });

  it('marks the quarter shown on the current presidency, and nowhere while the office is empty', async () => {
    renderAt();
    const terms = await screen.findAllByTestId('live-term');
    scrub(1);
    expect(within(terms[0]).getByTestId('live-term-now')).toHaveStyle({ left: '50%' });
    expect(screen.getAllByTestId('live-term-now')).toHaveLength(1);
    scrub(4);
    expect(screen.queryByTestId('live-term-now')).not.toBeInTheDocument();
  });

  it('draws no legitimacy for a president removed in the quarter they won', async () => {
    const [first] = liveOverview().terms;
    renderAt('/polity', {
      overview: liveOverview({ terms: [{ ...first, holder: 3, end_tick: 0 }] }),
    });
    expect(await screen.findByTestId('live-term')).toHaveTextContent('Camille');
    expect(screen.queryByTestId('live-term-legitimacy')).not.toBeInTheDocument();
  });

  it('says a term’s years when it spans several, and a citizen’s number once names run out', async () => {
    const terms = Array.from({ length: 13 }, (_, i) => ({
      holder: i,
      start_tick: i,
      end_tick: i + 1,
    }));
    const standings = Array.from({ length: 20 }, (_, tick) => ({
      ...liveOverview().standings[0],
      tick,
      president: Math.min(tick, 12),
    }));
    renderAt('/polity', { overview: liveOverview({ last_tick: 20, terms, standings }) });
    const slips = await screen.findAllByTestId('live-term');
    expect(slips[12]).toHaveTextContent('Citizen 12');
    expect(slips[12]).toHaveTextContent('Years 4 to 5');
    expect(slips[12]).toHaveTextContent('none');
    // The map holds six citizens: a holder it does not place is not drawn.
    fireEvent.click(slips[12]);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Citizen 12 is elected.');
    expect(screen.queryByTestId('live-president')).not.toBeInTheDocument();
  });

  it('names a party by its number when an earlier one wore its colour', async () => {
    renderAt('/polity', {
      overview: liveOverview({
        citizen_parties: [
          { year: 0, parties: [0, 0, 0, 0, 0, 0] },
          { year: 1, parties: [9, 9, 9, 9, 9, 9] },
        ],
      }),
    });
    const slips = await screen.findAllByTestId('live-term');
    expect(slips[0]).toHaveTextContent('Party 0');
    expect(slips[1]).toHaveTextContent('Party 9');
  });

  it('names a party by its number once colours serve twice', async () => {
    renderAt('/polity', {
      overview: liveOverview({ citizen_parties: [{ year: 0, parties: [7, 1, 2, 3, 4, 5, 6] }] }),
    });
    expect(await screen.findByTestId('live-story')).toHaveTextContent('Party: Party 7.');
  });

  it('zooms the map in, out, and back to the whole of it', async () => {
    renderAt();
    const view = await screen.findByTestId('live-view');
    const [zoomIn, zoomOut, reset] = ['in', 'out', 'reset'].map((name) =>
      screen.getByTestId(`live-zoom-${name}`)
    );
    expect(zoomOut).toBeDisabled();
    fireEvent.click(zoomIn);
    expect(view.getAttribute('transform')).toContain('scale(1.6)');
    fireEvent.click(zoomOut);
    expect(view.getAttribute('transform')).toContain('scale(1)');
    // Two in, two out rounds to just above 1: the whole map all the same.
    [zoomIn, zoomIn, zoomOut, zoomOut].forEach((button) => fireEvent.click(button));
    expect(zoomOut).toBeDisabled();
    for (let i = 0; i < 6; i++) fireEvent.click(zoomIn);
    expect(view.getAttribute('transform')).toContain('scale(12)');
    expect(zoomIn).toBeDisabled();
    fireEvent.click(reset);
    expect(view.getAttribute('transform')).toBe('translate(0,0) scale(1)');
  });

  it('leaves a plain wheel to the page, and zooms on Ctrl + wheel', async () => {
    renderAt();
    const map = await screen.findByTestId('live-map');
    const view = screen.getByTestId('live-view');
    // fireEvent says whether the browser keeps the event for itself.
    expect(fireEvent.wheel(map, { deltaY: -120 })).toBe(true);
    expect(view.getAttribute('transform')).toContain('scale(1)');
    // Already the whole map: the browser must not zoom the page in its place.
    expect(fireEvent.wheel(map, { deltaY: 120, ctrlKey: true })).toBe(false);
    fireEvent.wheel(map, { deltaY: -120, ctrlKey: true });
    expect(view.getAttribute('transform')).toContain('scale(1.41');
  });

  it('zooms on Cmd + wheel and on a double click, but not a Ctrl one, which opens a menu', async () => {
    renderAt();
    const map = await screen.findByTestId('live-map');
    const view = screen.getByTestId('live-view');
    fireEvent.doubleClick(map, { ctrlKey: true });
    expect(fireEvent.wheel(map, { deltaY: 120, metaKey: true })).toBe(false);
    expect(view.getAttribute('transform')).toContain('scale(1)');
    fireEvent.doubleClick(map, { clientX: 500, clientY: 300 });
    await waitFor(() => expect(view.getAttribute('transform')).toContain('scale(2)'));
  });

  it('pans once zoomed; before that, one finger scrolls the page', async () => {
    renderAt();
    const map = await screen.findByTestId('live-map');
    const view = screen.getByTestId('live-view');
    const finger = (clientX: number) => {
      const touch = { identifier: 1, target: map, clientX, clientY: 300 };
      return { touches: [touch], changedTouches: [touch] };
    };
    const swipe = () => {
      fireEvent.touchStart(map, finger(500));
      const left = fireEvent.touchMove(map, finger(560));
      fireEvent.touchEnd(map, { ...finger(560), touches: [] });
      return left;
    };
    expect(swipe()).toBe(true);
    fireEvent.click(screen.getByTestId('live-zoom-in'));
    const before = view.getAttribute('transform');
    expect(swipe()).toBe(false);
    expect(view.getAttribute('transform')).not.toBe(before);
  });

  it('follows the citizen picked, by click or by keyboard', async () => {
    renderAt();
    const surface = await screen.findByTestId('live-surface');
    expect(screen.getByTestId('live-citizen')).toHaveTextContent('Click a dot');
    scrub(2);
    // Unlaid out, the map's units are the pointer's: citizen 3 stands at the top, in the middle.
    fireEvent.click(surface, { clientX: 500, clientY: 16 });
    const card = screen.getByTestId('live-citizen');
    expect(card).toHaveAttribute('aria-live', 'polite');
    await waitFor(() => expect(card).toHaveTextContent('Protests in the streets this quarter.'));
    expect(card).toHaveTextContent('Citizen 3');
    expect(card).toHaveTextContent('Party: Amber.');
    expect(card).toHaveTextContent('Sits in the chamber drawn by lot.');
    expect(screen.getByTestId('live-picked')).toBeInTheDocument();
    expect(screen.getByTestId('live-citizen-story')).toHaveAttribute(
      'href',
      '/polity/explorer?run=aaaa&tick=2&citizen=3'
    );
    fireEvent.click(surface, { clientX: 20, clientY: 20 });
    expect(screen.queryByTestId('live-picked')).not.toBeInTheDocument();

    fireEvent.keyDown(surface, { key: 'ArrowDown' });
    expect(card).toHaveTextContent('Citizen 0');
    fireEvent.keyDown(surface, { key: 'ArrowDown' });
    expect(card).toHaveTextContent('Citizen 4');
    expect(card).toHaveTextContent('Party: none.');
    expect(card).toHaveTextContent('Is not protesting this quarter.');
    // Nobody stands further down; other keys do nothing.
    fireEvent.keyDown(surface, { key: 'ArrowDown' });
    fireEvent.keyDown(surface, { key: 'a' });
    expect(card).toHaveTextContent('Citizen 4');
    fireEvent.keyDown(surface, { key: 'Escape' });
    expect(card).toHaveTextContent('Click a dot');
  });

  describe('the player', () => {
    beforeEach(() => vi.useFakeTimers({ shouldAdvanceTime: true }));
    afterEach(() => vi.useRealTimers());
    const wait = (ms: number) => act(async () => void vi.advanceTimersByTime(ms));

    it('holds an election, moves on, and stops at the end; then plays from the start', async () => {
      renderAt();
      await screen.findByTestId('live-map');
      scrub(7);
      const play = screen.getByTestId('live-play');
      fireEvent.click(play);
      expect(play).toHaveTextContent('Pause');
      await wait(1000);
      expect(slider()).toHaveValue('7');
      await wait(1100);
      expect(slider()).toHaveValue('8');
      expect(play).toHaveAttribute('aria-pressed', 'false');
      fireEvent.click(play);
      expect(slider()).toHaveValue('0');
      await wait(2100);
      expect(slider()).toHaveValue('1');
      expect(play).toHaveAttribute('aria-pressed', 'true');
    });

    it('stops when paused, and when the visitor picks a quarter', async () => {
      renderAt();
      await screen.findByTestId('live-map');
      const play = screen.getByTestId('live-play');
      fireEvent.click(play);
      fireEvent.click(play);
      await wait(3000);
      expect(slider()).toHaveValue('0');
      fireEvent.click(play);
      scrub(4);
      await wait(3000);
      expect(slider()).toHaveValue('4');
      expect(play).toHaveAttribute('aria-pressed', 'false');
    });
  });

  it('sends a link made for the explorer to the explorer', () => {
    renderAt('/polity?run=bbbb&tick=3');
    expect(screen.getByTestId('explorer')).toHaveTextContent('?run=bbbb&tick=3');
  });

  it('says why there is nothing to show', async () => {
    const { unmount } = renderAt('/polity', { failRuns: true });
    expect(await screen.findByTestId('live-error')).toHaveTextContent('roots unreadable');
    expect(screen.getByRole('link')).toHaveAttribute('href', '/polity/explorer');
    unmount();
    const second = renderAt('/polity', { failRun: true });
    expect(await screen.findByTestId('live-error')).toHaveTextContent('run not found');
    second.unmount();
    const third = renderAt('/polity', { runs: [] });
    expect(await screen.findByTestId('live-empty')).toBeInTheDocument();
    third.unmount();
    renderAt('/polity', { overview: liveOverview({ terms: [] }) });
    expect(await screen.findByTestId('live-empty')).toHaveTextContent('elected nobody');
  });
});
