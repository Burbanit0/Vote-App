import { buildBaseVoters, projectCandidates } from '../lib/campaignTimeline';
import { applyTurnout } from '../lib/playgroundVoting';
import type { ElectionConfig, PlaygroundState } from '../stores/useElectionStore';

// The electorate the requests carry, so the backend reads the voters on screen instead of
// sampling its own.

/** The playground's voters, thinned by its turnout. Null when the backend would refuse them. */
export function shownVoters(config: ElectionConfig, pg: PlaygroundState) {
  // Over 1000 the backend refuses the request on num_voters: do not upload the points too.
  if (config.num_voters > 1000) return null;
  const { voters } = applyTurnout(
    buildBaseVoters(config, pg),
    projectCandidates(config.candidates, pg.space.dims),
    pg.turnout.model,
    pg.turnout.intensity
  );
  return voters.length >= 2 ? voters.map(({ x, y, z = 0 }) => ({ x, y, z })) : null;
}

/** The parties where the map draws them: on one axis they sit on it, like the voters. */
export function shownParties(config: ElectionConfig, pg?: PlaygroundState) {
  return projectCandidates(config.candidates, pg?.space.dims ?? 2).map(({ name, x, y }) => ({
    name,
    x,
    y,
  }));
}
