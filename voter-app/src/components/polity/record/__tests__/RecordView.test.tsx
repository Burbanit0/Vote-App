import React from 'react';
import type { Mock } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { QueryClientProvider } from '@tanstack/react-query';
import PolityPage from '../../../../pages/PolityPage';
import { makeTestQueryClient } from '../../../../test/queryWrapper';
import {
  makeSearchSpy,
  recordEntry,
  runOverview,
  runSummary,
  servePolity,
  type PolityResponses,
} from '../../../../test/polityApi';

vi.mock('../../../../api/client', () => ({
  apiClient: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn(), DELETE: vi.fn(), PATCH: vi.fn() },
}));
const { apiClient } = (await import('../../../../api/client')) as unknown as {
  apiClient: { GET: Mock };
};
const { SearchSpy, search } = makeSearchSpy();
const param = (name: string) => new URLSearchParams(search()).get(name);

const RECORD = {
  key: 'aaaa',
  issues_named: true,
  entries: [
    recordEntry(0, { tick: 0, kind: 'pledge', citizen_id: 7, positions: [0.2, 0.9] }),
    recordEntry(1, {
      tick: 2,
      kind: 'speech',
      citizen_id: 7,
      words: 'I keep my word.',
      rationale: 'I am weak.',
      other_initiative: 'a truce',
    }),
    recordEntry(2, {
      tick: 2,
      kind: 'law',
      citizen_id: 7,
      outcome: 'enacted',
      resolved_tick: 4,
      moves: [{ issue: 0, delta: -0.1, before: 0.5, after: 0.4, pledge: 0.2 }],
      readings: [
        {
          reading: 1,
          yes_seats: 60,
          no_seats: 40,
          yes_parties: [0],
          conceded: [0],
          passed: true,
          seats: [
            { party_id: 0, seats: 60 },
            { party_id: 1, seats: 40 },
          ],
        },
      ],
      review: { yes: 9, no: 2 },
    }),
    recordEntry(3, {
      tick: 5,
      kind: 'amendment',
      citizen_id: 7,
      outcome: 'rejected',
      article: 'institutions.president_term_limit',
      old: 2,
      new: null,
      threshold: 0.6,
      tally: { yes: 1, no: 2 },
      voices: [
        { citizen_id: 11, answer: 'yes', words: 'He earned it.' },
        { citizen_id: 12, answer: 'no', words: 'Never again.' },
        { citizen_id: 13, answer: 'none' },
      ],
    }),
    recordEntry(4, {
      tick: 6,
      kind: 'coalition',
      outcome: 'formed',
      coalition: [0, 1],
      voices: [
        { party_id: 0, answer: 'join', round: 1, words: 'With you.' },
        { party_id: 1, answer: 'decline', round: 1 },
        { party_id: 1, answer: 'join', round: 2 },
      ],
    }),
    recordEntry(5, {
      tick: 8,
      kind: 'petition',
      citizen_id: 3,
      to: 7,
      outcome: 'pending',
      signatures: 12,
      signed_ratio: 0.3,
    }),
    recordEntry(6, { tick: 9, kind: 'speech', citizen_id: 7, failed: true }),
    recordEntry(7, {
      tick: 9,
      kind: 'turn',
      citizen_id: 3,
      goal: 'policy:0',
      acts: ['party_move: join 2'],
    }),
    recordEntry(8, {
      tick: 10,
      kind: 'post',
      citizen_id: 3,
      words: 'Listen.',
      moves: [{ issue: 0, delta: 0.4 }],
    }),
  ],
  links: [
    { source: 0, target: 2, reason: 'pledged_issue' },
    { source: 1, target: 2, reason: 'same_turn' },
  ],
  press: [
    { tick: 1, gap: 0.1, readers: 20 },
    { tick: 2, gap: 0.3, readers: 20 },
  ],
};

async function open(url: string, responses: PolityResponses = {}) {
  servePolity(apiClient.GET, { record: RECORD, ...responses });
  render(
    <QueryClientProvider client={makeTestQueryClient()}>
      <MemoryRouter initialEntries={[url]}>
        <PolityPage />
        <SearchSpy />
      </MemoryRouter>
    </QueryClientProvider>
  );
  return screen.findByTestId('polity-record');
}
const reader = () => screen.getByTestId('record-reader');

describe('the record view', () => {
  beforeEach(() => {
    apiClient.GET.mockReset();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it('is asked for only when chosen, and opens at the player’s tick', async () => {
    servePolity(apiClient.GET, { record: RECORD });
    render(
      <QueryClientProvider client={makeTestQueryClient()}>
        <MemoryRouter initialEntries={['/polity?tick=3']}>
          <PolityPage />
          <SearchSpy />
        </MemoryRouter>
      </QueryClientProvider>
    );
    const asked = () => apiClient.GET.mock.calls.some(([path]) => path.endsWith('/record'));
    await screen.findByTestId('polity-player');
    expect(asked()).toBe(false);

    fireEvent.click(screen.getByTestId('polity-view-record'));
    expect(await screen.findByTestId('record-reader')).toHaveAttribute('data-entry', '1');
    expect(asked()).toBe(true);
    expect(param('view')).toBe('record');
    expect(screen.queryByTestId('polity-player')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('polity-view-replay'));
    expect(await screen.findByTestId('polity-player')).toBeInTheDocument();
    expect(param('view')).toBeNull();
  });

  type Story = NonNullable<ReturnType<typeof recordEntry>['story']>;
  const story = (fields: Partial<Story>): Story => ({
    topic: 'bill',
    issues: [0],
    story_tick: 1,
    ...fields,
  });
  const WITH_STORIES = {
    ...RECORD,
    entries: [
      ...RECORD.entries,
      recordEntry(9, {
        tick: 11,
        kind: 'story',
        words: 'Taxes come down',
        story: story({ readers: 58, moved: 31 }),
      }),
      recordEntry(10, {
        tick: 12,
        kind: 'story',
        story: story({ topic: 'petition', issues: [], story_tick: 12, note: 'no_news' }),
      }),
      recordEntry(11, {
        tick: 13,
        kind: 'story',
        story: story({ topic: 'scandal', issues: [], story_tick: 1 }),
      }),
    ],
    links: [...RECORD.links, { source: 2, target: 9, reason: 'told' }],
  };

  it('shows a quarter’s story, its readers and the bill it is about', async () => {
    await open('/polity?view=record&entry=9', { record: WITH_STORIES });
    expect(within(reader()).getByRole('heading', { level: 3 })).toHaveTextContent(
      'In the paper: a bill'
    );
    expect(screen.getByTestId('record-words')).toHaveTextContent('Taxes come down');
    const facts = screen.getByTestId('record-story');
    expect(facts).toHaveTextContent('Abouttaxation');
    expect(facts).toHaveTextContent('When the bill was proposedYear 1 · Q2');
    expect(facts).toHaveTextContent('Citizens who read the paper58');
    expect(facts).toHaveTextContent('Readers it moved toward the bill31');
    expect(facts).toHaveTextContent('A model wrote the headline');
    expect(screen.queryByTestId('record-story-note')).not.toBeInTheDocument();
    expect(screen.getByTestId('record-before')).toHaveTextContent('story about this bill');
    // Nobody wrote it: no citizen to show on the map, and no silent turn.
    expect(screen.queryByTestId('record-show-citizen')).not.toBeInTheDocument();
    expect(screen.queryByTestId('record-silent')).not.toBeInTheDocument();
    expect(screen.getByTestId('record-timeline').parentElement?.parentElement).toHaveTextContent(
      'Newspaper'
    );
    expect(screen.getByTestId('record-filter-press')).toHaveTextContent('Newspaper 3');
  });

  it('says why a story has no headline, and leaves out what was not recorded', async () => {
    await open('/polity?view=record&entry=10', { record: WITH_STORIES });
    expect(screen.getByTestId('record-story-note')).toHaveTextContent(
      'the last story still stands'
    );
    expect(screen.queryByTestId('record-words')).not.toBeInTheDocument();
    const facts = screen.getByTestId('record-story');
    for (const absent of ['About', 'When it happened', 'Readers it moved', 'A model wrote']) {
      expect(facts).not.toHaveTextContent(absent);
    }
  });

  it('dates a story that is not about a bill by what happened', async () => {
    await open('/polity?view=record&entry=11', { record: WITH_STORIES });
    expect(screen.getByTestId('record-story')).toHaveTextContent('When it happenedYear 1 · Q2');
  });

  it('shows no newspaper at all for a run that had none', async () => {
    await open('/polity?view=record');
    expect(screen.queryByTestId('record-filter-press')).not.toBeInTheDocument();
    expect(screen.getByTestId('polity-record')).not.toHaveTextContent('Newspaper');
    expect(screen.queryByTestId('record-story')).not.toBeInTheDocument();
  });

  it('shows a bill: what it moves, who voted for it, how it ended and what it follows', async () => {
    await open('/polity?view=record&entry=2');
    expect(within(reader()).getByRole('heading', { level: 3 })).toHaveTextContent('Bill: taxation');
    expect(screen.getByTestId('record-outcome')).toHaveTextContent('Enacted');
    expect(
      screen.getByRole('img', { name: 'taxation: from 0.50 to 0.40, pledge 0.20' })
    ).toBeInTheDocument();
    const votes = screen.getByTestId('record-votes');
    expect(votes).toHaveTextContent('Yes: 60');
    expect(votes).toHaveTextContent('Party 1');
    expect(votes).toHaveTextContent('coalition agreement binds them: Party 0');
    expect(screen.getByTestId('record-tally')).toHaveTextContent('Yes: 9');
    expect(reader()).toHaveTextContent('Settled in year 2 · Q1');
    expect(screen.queryByTestId('record-overridden')).not.toBeInTheDocument();

    expect(screen.getAllByTestId('record-link-line')).toHaveLength(2);
    const before = screen.getByTestId('record-before');
    expect(before).toHaveTextContent('the issue was in the pledge');
    expect(screen.getByTestId('record-after')).toHaveTextContent('Nothing recorded follows');

    fireEvent.click(within(before).getAllByTestId('record-open')[0]);
    expect(reader()).toHaveAttribute('data-kind', 'pledge');
    expect([param('entry'), param('tick')]).toEqual(['0', '0']);
    expect(screen.getByTestId('record-pledge')).toHaveTextContent('high taxes');
  });

  it('says when a law passed over the president’s block', async () => {
    const entries = RECORD.entries.map((e) => (e.id === 2 ? { ...e, overridden: true } : e));
    await open('/polity?view=record&entry=2', { record: { ...RECORD, entries } });
    expect(screen.getByTestId('record-outcome')).toHaveTextContent('Enacted');
    expect(screen.getByTestId('record-overridden')).toHaveTextContent('would have blocked');
  });

  it('sets what was said apart from what was kept private', async () => {
    await open('/polity?view=record&entry=1');
    expect(screen.getByTestId('record-words')).toHaveTextContent('I keep my word.');
    const hidden = screen.getByTestId('record-private');
    expect(hidden).toHaveTextContent('I am weak.');
    expect(hidden).toHaveTextContent('Wanted, but the rules do not offer it');
    expect(hidden).toHaveTextContent('a truce');
  });

  it('lets each member of the chamber be read', async () => {
    await open('/polity?view=record&entry=3');
    expect(screen.getByTestId('record-change')).toHaveTextContent(
      'terms a president may serve2no limit'
    );
    expect(reader()).toHaveTextContent('more than 60%');
    const words = screen.getByTestId('record-member-words');
    expect(words).toHaveTextContent('Citizen 11: yes.');
    fireEvent.click(screen.getAllByTestId('record-member')[1]);
    expect(words).toHaveTextContent('Never again.');
    fireEvent.click(screen.getAllByTestId('record-member')[2]);
    expect(words).toHaveTextContent('no usable answer');
  });

  it('shows coalition talks round by round, a petition, a citizen’s turn and a post', async () => {
    await open('/polity?view=record&entry=4');
    expect(reader()).toHaveTextContent('Partners: Party 0 and Party 1');
    expect(screen.getByTestId('record-talks')).toHaveTextContent(/Round 1.*With you\..*Round 2/);

    fireEvent.click(screen.getByTestId('record-next'));
    expect(reader()).toHaveTextContent('12 (30% of citizens)');
    expect(screen.getByTestId('record-outcome')).toHaveTextContent('Pending');

    fireEvent.click(screen.getByTestId('record-next'));
    expect(screen.getByTestId('record-silent')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('record-next'));
    expect(reader()).toHaveTextContent('the issue of taxation');
    expect(reader()).toHaveTextContent('party_move: join 2');

    fireEvent.click(screen.getByTestId('record-next'));
    expect(screen.getByTestId('record-moves')).toHaveTextContent('toward “high taxes”');
    expect(screen.getByTestId('record-moves')).not.toHaveTextContent('0.40');
    expect(screen.getByTestId('record-next')).toBeDisabled();
  });

  it('filters the marks, moves to one the filter shows, and leaves it to follow a link', async () => {
    await open('/polity?view=record&entry=3');
    fireEvent.click(screen.getByTestId('record-filter-laws'));
    expect(reader()).toHaveAttribute('data-entry', '2');
    const kinds = () => screen.getAllByTestId('record-mark').map((m) => m.dataset.kind);
    expect(kinds()).toEqual(['law', 'coalition']);

    fireEvent.click(within(screen.getByTestId('record-before')).getAllByTestId('record-open')[0]);
    expect(screen.getByTestId('record-filter-all')).toHaveAttribute('aria-pressed', 'true');
    expect(reader()).toHaveAttribute('data-entry', '0');
  });

  it('walks the marks with the arrow keys, from a single tab stop', async () => {
    await open('/polity?view=record&entry=2');
    const stop = () => screen.getAllByTestId('record-mark').filter((m) => m.tabIndex === 0);
    expect(stop()).toHaveLength(1);
    fireEvent.keyDown(stop()[0], { key: 'ArrowRight' });
    expect(reader()).toHaveAttribute('data-entry', '3');
    expect(stop()[0]).toHaveFocus();
    fireEvent.keyDown(stop()[0], { key: 'ArrowLeft' });
    expect(reader()).toHaveAttribute('data-entry', '2');
    fireEvent.keyDown(stop()[0], { key: 'a' });
    expect(reader()).toHaveAttribute('data-entry', '2');
    fireEvent.keyDown(stop()[0], { key: 'ArrowRight' });
    fireEvent.keyDown(stop()[0], { key: 'ArrowDown' });
    expect(reader()).toHaveAttribute('data-kind', 'petition');
    fireEvent.keyDown(stop()[0], { key: 'ArrowDown' });
    expect(reader()).toHaveAttribute('data-kind', 'petition');
    fireEvent.keyDown(stop()[0], { key: 'ArrowUp' });
    expect(reader()).toHaveAttribute('data-kind', 'coalition');
  });

  it('plays the story to its end, and starts it over from there', async () => {
    await open('/polity?view=record&entry=7');
    vi.useFakeTimers();
    const play = screen.getByTestId('record-play');
    fireEvent.click(play);
    act(() => void vi.advanceTimersByTime(3300));
    expect(reader()).toHaveAttribute('data-entry', '8');
    expect(play).toHaveAttribute('aria-pressed', 'false');

    fireEvent.click(play);
    expect(reader()).toHaveAttribute('data-entry', '0');
    act(() => void vi.advanceTimersByTime(3300));
    expect(reader()).toHaveAttribute('data-entry', '1');
    // Choosing an entry stops it.
    fireEvent.click(screen.getByTestId('record-previous'));
    expect(play).toHaveAttribute('aria-pressed', 'false');
  });

  it('draws the press’s curve and sends a citizen back to the map', async () => {
    await open('/polity?view=record&entry=5');
    expect(screen.getByTestId('record-press')).toHaveAccessibleName(/0\.30 at most/);
    fireEvent.click(screen.getByTestId('record-show-citizen'));
    expect(await screen.findByTestId('polity-player')).toBeInTheDocument();
    expect([param('view'), param('citizen')]).toEqual([null, '3']);
  });

  it('numbers the issues of a run that rules decide, and says that nobody speaks', async () => {
    const quiet = {
      ...RECORD,
      issues_named: false,
      entries: [RECORD.entries[2]].map((e) => ({ ...e, id: 0 })),
      links: [],
    };
    await open('/polity?view=record', {
      runs: [runSummary('aaaa', 'rules', 'deterministic')],
      record: quiet,
    });
    expect(screen.getByTestId('record-no-words')).toBeInTheDocument();
    expect(within(reader()).getByRole('heading', { level: 3 })).toHaveTextContent(
      'Bill: issue no. 1'
    );
  });

  it('shows an election with its poll, a new assembly, a scandal and a shock', async () => {
    const entries = [
      recordEntry(0, {
        tick: 0,
        kind: 'election',
        citizen_id: 7,
        outcome: 'elected',
        poll: [
          { citizen_id: 7, share: 0.4 },
          { citizen_id: 9, share: 0.2 },
        ],
      }),
      recordEntry(1, {
        tick: 0,
        kind: 'assembly',
        seats: [
          { party_id: 1, seats: 30 },
          { party_id: 2, seats: 70 },
        ],
      }),
      recordEntry(2, { tick: 1, kind: 'scandal', citizen_id: 7 }),
      recordEntry(3, { tick: 2, kind: 'shock', magnitude: -1.5 }),
      recordEntry(4, { tick: 2, kind: 'speech', citizen_id: 7, words: 'Hold on.' }),
    ];
    await open('/polity?view=record', { record: { ...RECORD, entries, links: [] } });
    expect(screen.getByTestId('record-outcome')).toHaveTextContent('Elected');
    expect(screen.getByTestId('record-poll')).toHaveTextContent(
      /Citizen 7\s*40%\s*Citizen 9\s*20%/
    );
    fireEvent.click(screen.getByTestId('record-next'));
    expect(screen.getByTestId('record-assembly')).toHaveTextContent(/100 seats\s*Party 2.*Party 1/);

    fireEvent.click(screen.getByTestId('record-filter-mandates'));
    const kinds = screen.getAllByTestId('record-mark').map((m) => m.dataset.kind);
    expect(kinds).toEqual(['election', 'assembly', 'scandal']);
    fireEvent.click(screen.getByTestId('record-filter-all'));
    fireEvent.click(screen.getByTestId('record-next'));
    fireEvent.click(screen.getByTestId('record-next'));
    expect(reader()).toHaveTextContent('Size of the shock: -1.50');
  });

  it('counts the entries a mark gathers, and lists every link on request', async () => {
    const posts = Array.from({ length: 8 }, (_, i) =>
      recordEntry(i + 1, { tick: 1, kind: 'post', citizen_id: i, words: 'Listen.' })
    );
    await open('/polity?view=record&entry=0', {
      record: {
        ...RECORD,
        entries: [RECORD.entries[0], ...posts],
        links: posts.map(({ id }) => ({ source: 0, target: id, reason: 'same_turn' })),
        press: [],
      },
    });
    expect(screen.queryByTestId('record-press')).not.toBeInTheDocument();
    const marks = screen.getAllByTestId('record-mark');
    expect(marks).toHaveLength(2);
    expect(marks[1]).toHaveAccessibleName(/8/);
    fireEvent.click(marks[1]);
    expect(reader()).toHaveAttribute('data-entry', '1');
    fireEvent.click(marks[0]);

    const after = within(screen.getByTestId('record-after'));
    expect(after.getAllByTestId('record-open')).toHaveLength(6);
    fireEvent.click(after.getByRole('button', { name: /2 more/i }));
    expect(after.getAllByTestId('record-open')).toHaveLength(8);
  });

  it('reads a party’s bill with no pledge behind it, and what rules decide without a word', async () => {
    const entries = [
      recordEntry(0, {
        tick: 0,
        kind: 'law',
        party_id: 1,
        moves: [{ issue: 0, delta: 0.1, before: 0.5, after: 0.6 }],
      }),
      recordEntry(1, {
        tick: 1,
        kind: 'post',
        citizen_id: 3,
        moves: [{ issue: 0, delta: -0.4 }],
      }),
      recordEntry(2, { tick: 2, kind: 'coalition', outcome: 'formed', coalition: [0, 1] }),
      recordEntry(3, {
        tick: 3,
        kind: 'amendment',
        article: 'institutions.electoral_threshold',
        old: 0.05,
        new: 0.1,
      }),
      recordEntry(4, {
        tick: 4,
        kind: 'amendment',
        article: 'institutions.electoral_system',
        old: 'two_round',
        new: 'ranked_choice',
      }),
    ];
    await open('/polity?view=record&entry=0', { record: { ...RECORD, entries, links: [] } });
    expect(reader()).toHaveTextContent('Party 1');
    expect(screen.getByRole('img', { name: 'taxation: from 0.50 to 0.60' })).toBeInTheDocument();
    const next = () => fireEvent.click(screen.getByTestId('record-next'));
    next();
    expect(screen.getByTestId('record-moves')).toHaveTextContent('toward “low taxes”');
    next();
    expect(reader()).toHaveTextContent('Partners: Party 0 and Party 1');
    expect(screen.queryByTestId('record-talks')).not.toBeInTheDocument();
    next();
    expect(screen.getByTestId('record-change')).toHaveTextContent(/5%.*10%/);
    expect(screen.queryByTestId('record-member-words')).not.toBeInTheDocument();
    next();
    expect(screen.getByTestId('record-change')).toHaveTextContent(/two round.*ranked choice/);
  });

  it('leaves the timeline where it is while the entry read is in view', async () => {
    const wide = vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(5000);
    const scrolled = vi.spyOn(HTMLElement.prototype, 'scrollLeft', 'set');
    try {
      await open('/polity?view=record&entry=3');
      expect(scrolled).not.toHaveBeenCalled();
    } finally {
      wide.mockRestore();
      scrolled.mockRestore();
    }
  });

  it('does not say that nobody speaks when only party leaders do', async () => {
    const talks = { ...RECORD, entries: [{ ...RECORD.entries[4], id: 0 }], links: [] };
    await open('/polity?view=record', { record: talks });
    expect(screen.queryByTestId('record-no-words')).not.toBeInTheDocument();
  });

  it.each([
    ['polity-record-missing', { failRecord: 'Not Found' }, 'export it again'],
    ['polity-record-error', { failRecord: "the run's journal" }, "the run's journal"],
    [
      'polity-record-empty',
      { record: { key: 'aaaa', entries: [], links: [], press: [] } },
      'Nothing',
    ],
  ])('says so when there is nothing to show: %s', async (testId, responses, text) => {
    servePolity(apiClient.GET, { overview: runOverview('aaaa'), ...responses });
    render(
      <QueryClientProvider client={makeTestQueryClient()}>
        <MemoryRouter initialEntries={['/polity?view=record']}>
          <PolityPage />
        </MemoryRouter>
      </QueryClientProvider>
    );
    await waitFor(() => expect(screen.getByTestId(testId)).toHaveTextContent(text));
  });
});
