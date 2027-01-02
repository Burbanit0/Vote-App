import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import {
  DEFAULT_CONFIG,
  DEFAULT_PLAYGROUND,
  useElectionStore,
} from '../../../stores/useElectionStore';
import { storyById } from '../../../lib/stories';

// Mock the controller context: StoryPlayer must drive the live setters, so we spy
// on them. The visitor's "current sandbox" is in the real store, which keeps it.
const setConfig = vi.fn();
const setPlayground = vi.fn();
const setMode = vi.fn();
const setLeaderRule = vi.fn();
const setActiveMoment = vi.fn();
const setStoryOpen = vi.fn();
const SNAP_CONFIG = { ...DEFAULT_CONFIG, seed: 999 };
const SNAP_PLAYGROUND = { ...DEFAULT_PLAYGROUND, behavior: 'strategic' as const };
// Mutable so a test can flip the Dirigeant/Assemblée toggle between renders.
const ctxState = { mode: 'leader' as 'leader' | 'parliament', linkOpens: 0 };

// StoryPlayer composes useStoreCtx() + useJourneyCtx(); it only reads its own
// fields from each, so one flat fixture serves both. A factory (not a const) so
// `mode` is re-read on every render after a test flips ctxState.mode.
const ctxFixture = () => ({
  mode: ctxState.mode,
  linkOpens: ctxState.linkOpens,
  leaderRule: 'borda',
  activeMoment: 'campaign',
  lens: 'winner',
  setConfig,
  setPlayground,
  setMode,
  setLeaderRule,
  setActiveMoment,
  setGuessOpen: vi.fn(),
  setStoryOpen,
});

vi.mock('../PlaygroundController', () => ({
  useStoreCtx: () => ctxFixture(),
  useJourneyCtx: () => ctxFixture(),
}));

import StoryPlayer from '../StoryPlayer';

beforeEach(() => {
  vi.clearAllMocks();
  ctxState.mode = 'leader';
  ctxState.linkOpens = 0;
  window.history.replaceState({}, '', '/playground');
});

const spoiler = storyById('spoiler')!;

describe('StoryPlayer', () => {
  it('opens the picker and starts a story, applying its first beat', () => {
    render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));

    // First beat patches applied through the live setters.
    expect(setMode).toHaveBeenCalledWith('leader');
    expect(setLeaderRule).toHaveBeenCalledWith('plurality');
    expect(setActiveMoment).toHaveBeenCalledWith('method');
    expect(setConfig).toHaveBeenCalledWith(spoiler.steps[0].config);
    // The beat sentence renders (English, per the test locale).
    expect(screen.getByTestId('story-beat')).toHaveTextContent('under plurality, Gore beats Bush');
    expect(screen.getByTestId('story-bar')).toHaveTextContent('Scene 1 / 4');
    // The challenges step aside while it plays.
    expect(setStoryOpen).toHaveBeenLastCalledWith(true);
  });

  it('next applies the following beat', () => {
    render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    setLeaderRule.mockClear();
    setConfig.mockClear();

    fireEvent.click(screen.getByTestId('story-next'));
    expect(setLeaderRule).toHaveBeenCalledWith('plurality'); // step 2 keeps plurality
    expect(setConfig).toHaveBeenCalledWith(spoiler.steps[1].config);
    expect(screen.getByTestId('story-bar')).toHaveTextContent('Scene 2 / 4');
    expect(screen.getByTestId('story-beat')).toHaveTextContent('That is the spoiler');
  });

  it('each beat links to the content-error form, naming the story and the beat', () => {
    render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    fireEvent.click(screen.getByTestId('story-next'));
    const href = screen.getByTestId('report-content-error').getAttribute('href')!;
    expect(new URL(href).searchParams.get('where')).toBe(`story:spoiler/${spoiler.steps[1].id}`);
  });

  // The setters are spies here: stand in for what the beats wrote to the store.
  const storyWrites = () =>
    useElectionStore.setState({ config: DEFAULT_CONFIG, playground: DEFAULT_PLAYGROUND });
  const sandbox = () =>
    useElectionStore.setState({ config: SNAP_CONFIG, playground: SNAP_PLAYGROUND });

  it('quit restores the pre-story sandbox verbatim', () => {
    sandbox();
    render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    storyWrites();

    fireEvent.click(screen.getByTestId('story-quit'));
    expect(useElectionStore.getState().config).toBe(SNAP_CONFIG);
    expect(useElectionStore.getState().playground).toBe(SNAP_PLAYGROUND);
    expect(setLeaderRule).toHaveBeenCalledWith('borda');
    expect(setActiveMoment).toHaveBeenCalledWith('campaign');
    expect(setStoryOpen).toHaveBeenLastCalledWith(false);
    // Back to the idle launcher.
    expect(screen.getByTestId('story-launch')).toBeInTheDocument();
    expect(screen.queryByTestId('story-bar')).not.toBeInTheDocument();
  });

  it('the picker only offers the stories of the current instrument', () => {
    const { unmount } = render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    expect(screen.getByTestId('story-pick-spoiler')).toBeInTheDocument();
    expect(screen.queryByTestId('story-pick-seuil')).not.toBeInTheDocument();
    unmount();

    ctxState.mode = 'parliament';
    render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    expect(screen.getByTestId('story-pick-seuil')).toBeInTheDocument();
    expect(screen.queryByTestId('story-pick-spoiler')).not.toBeInTheDocument();
  });

  it('switching instrument ends the running story and restores the sandbox on the new mode', () => {
    sandbox();
    const { rerender } = render(<StoryPlayer />);
    fireEvent.click(screen.getByTestId('story-launch'));
    fireEvent.click(screen.getByTestId('story-pick-spoiler'));
    storyWrites();
    setMode.mockClear();

    ctxState.mode = 'parliament';
    rerender(<StoryPlayer />);

    expect(screen.queryByTestId('story-bar')).not.toBeInTheDocument();
    // Sandbox back, but on the mode the user just picked — not the story's.
    expect(useElectionStore.getState().playground).toBe(SNAP_PLAYGROUND);
    expect(setMode).toHaveBeenCalledWith('parliament');
  });

  it('auto-starts from the ?story= query param', () => {
    window.history.replaceState({}, '', '/playground?story=squeeze');
    render(<StoryPlayer />);
    expect(screen.getByTestId('story-bar')).toBeInTheDocument();
    expect(setActiveMoment).toHaveBeenCalledWith('method');
    expect(screen.getByTestId('story-beat')).toHaveTextContent('Left, Centre, Right');
  });

  describe('a scenario link opened mid-story', () => {
    const play = () => {
      const view = render(<StoryPlayer />);
      fireEvent.click(screen.getByTestId('story-launch'));
      fireEvent.click(screen.getByTestId('story-pick-spoiler'));
      return view;
    };

    it('ends the story and leaves the scenario of the link, restoring nothing over it', () => {
      const view = play();
      setConfig.mockClear();
      setPlayground.mockClear();
      ctxState.linkOpens = 1;
      view.rerender(<StoryPlayer />);
      expect(screen.queryByTestId('story-bar')).toBeNull();
      expect(screen.getByTestId('story-launch')).toBeInTheDocument();
      expect(setConfig).not.toHaveBeenCalled();
      expect(setPlayground).not.toHaveBeenCalled();
    });

    it('does nothing when no story is playing', () => {
      const view = render(<StoryPlayer />);
      ctxState.linkOpens = 1;
      view.rerender(<StoryPlayer />);
      expect(screen.getByTestId('story-launch')).toBeInTheDocument();
      expect(setConfig).not.toHaveBeenCalled();
    });

    it('leaves a story that began in the same render as the link', () => {
      window.history.replaceState({}, '', '/playground?story=spoiler');
      // The link opens (the count changes) in the render that the story's own start causes.
      setActiveMoment.mockImplementationOnce(() => {
        ctxState.linkOpens = 1;
      });
      render(<StoryPlayer />);
      expect(screen.getByTestId('story-bar')).toBeInTheDocument();
    });
  });
});
