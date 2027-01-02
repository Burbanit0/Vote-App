import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

import { runAssembly } from '../assemblyApi';
import { toAssemblyPayload } from '../assemblyPayload';
import { runIssueVoting } from '../issuesApi';
import { runStructuralFairness } from '../structuralApi';
import { shownVoters } from '../shownVoters';
import { apiPost } from '../../api/client';
import { storiesForMode } from '../../lib/stories';
import { DEFAULT_CONFIG, DEFAULT_PLAYGROUND } from '../../stores/useElectionStore';

vi.mock('../../api/client', () => ({ apiPost: vi.fn().mockResolvedValue({}) }));
const apiPostMock = apiPost as unknown as ReturnType<typeof vi.fn>;

const BACKEND_TESTS = resolve(__dirname, '../../../../fast_api_voter/api/tests');

const ON_ONE_AXIS = {
  ...DEFAULT_PLAYGROUND,
  space: { ...DEFAULT_PLAYGROUND.space, dims: 1 as const },
  turnout: { model: 'alienation' as const, intensity: 0.8 },
};

describe('the parliament requests carry the voters on screen', () => {
  it('thinned by turnout and on the map’s axes, for the three endpoints', async () => {
    const voters = shownVoters(DEFAULT_CONFIG, ON_ONE_AXIS)!;
    expect(voters.length).toBeLessThan(DEFAULT_CONFIG.num_voters);
    expect(voters.every((v) => v.y === 0)).toBe(true);

    await runAssembly(DEFAULT_CONFIG, ON_ONE_AXIS);
    await runIssueVoting(DEFAULT_CONFIG, 3, ON_ONE_AXIS);
    await runStructuralFairness(DEFAULT_CONFIG, 0.5, 20, 5, ON_ONE_AXIS);

    expect(apiPostMock).toHaveBeenCalledTimes(3);
    for (const [, body] of apiPostMock.mock.calls) {
      expect(body.voters).toEqual(voters);
      expect(body.parties.every((p: { y: number }) => p.y === 0)).toBe(true);
    }
  });

  // The backend's story-figures test posts this body: it cannot run the client's sampler.
  // Regenerate with `npx vitest run shownVoters -u` after a change to a story or the sampler.
  // Skipped in a copy of voter-app alone (ci-local, Stryker's sandbox), where the file is not.
  it.skipIf(!existsSync(BACKEND_TESTS))('records the request for the backend test', async () => {
    const stories = storiesForMode('parliament');
    const requests = stories.flatMap((story) =>
      story.steps.map((step) =>
        toAssemblyPayload(
          { ...DEFAULT_CONFIG, ...story.steps[0].config },
          {
            ...DEFAULT_PLAYGROUND,
            mode: 'parliament',
            ...story.steps[0].playground,
            ...step.playground,
          }
        )
      )
    );
    // One electorate and one field behind every beat: only the assembly settings differ.
    const electorate = ({ parties, voters, num_voters, seed }: (typeof requests)[number]) =>
      JSON.stringify({ parties, voters, num_voters, seed });
    expect(new Set(requests.map(electorate)).size).toBe(1);

    await expect(JSON.stringify(requests[0]) + '\n').toMatchFileSnapshot(
      `${BACKEND_TESTS}/story_parliament_request.json`
    );
  });
});
