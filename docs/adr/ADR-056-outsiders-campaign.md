# ADR-056: candidates without a party's nomination are polled and campaign

**Status**: Accepted (on in the scenario profile's model runs, version 20; never run with a model)
**Date**: 2026-12-30
**Context**: the vote-intention poll and the campaign turns (ADR-014, ADR-023) were given to the parties' nominees
only. The other candidates, who stand by rupture, as a citizen with a stake (ADR-047) or as a sitting outsider
(ADR-049), were added to the ballot after the campaign, even when they had declared many ticks earlier. In one 30-year
model run (GPU-7: scenario 18, 100 citizens, seed 42, forum off) they won 2 of the 8 presidential elections, never
polled and without a turn, and 1 to 5 of them stood at each of the 7 elections after the first. No decision record
said this was intended.

## Decision (the owner's, 2026-12-30)

Asked whether they should be in the polls and the campaign like the others, the owner answered "Yes, include them
(Recommended)": "They appear in polls and can campaign. An engine change, so it waits for a free engine slot."

`campaign.outsiders` (off in the shipped config):

- The campaign turns are taken once the field is closed: nominees, then standing candidates, then the sitting outsider.
  Everyone on the first-round ballot is in the poll and takes one `nominee_turn`, in parallel, on the same poll.
- An outsider has no party in the campaign. The others see them as "no party", nothing gives them a programme, and a
  campaign addressed to `base` reaches nobody (ADR-023's rule for a candidate without a party). This holds too for a
  party member who stands on their own: the party's members are its nominee's base, not theirs.
- Their system prompt says "You are a candidate for president in your own name, without a party's nomination." where a
  nominee's says "You are your party's nominee for president.", and, where campaigning is on, adds the rule
  "No party stands behind you, so a campaign addressed to "base" reaches nobody." A nominee's prompt does not change.
  The persona is unchanged and still says which party the citizen belongs to, if any.
- The journal keeps `role: nominee` on the turn, so the run explorer replays it as any campaign.
- It needs `agents.nominees` and is refused with `institutions.staggered_election`, whose campaign runs before the field
  is closed. Off, it is left out of the resume hash and the profile fingerprints.

The scenario profile turns it on where nominees are agents (version 20). The rule engine has no poll and no campaign, so
no rule run changes and the realism readings stand.

## Expected effect (not measured)

Outsiders can move their platform (up to 3 issues by 0.3) and raise an issue's weight among the undecided, like any
nominee. The nominees see their shares of first choices and their platforms. One more model call per outsider per
presidential election: in the GPU-7 run, about 18 on top of 40 over 8 elections. Whether outsiders win more or less
often, what a model does with their turns, and whether runs differ more or less from one another, is unverified.

**Diversity measurement: not run.** The mechanism exists only where a model plays the candidates, so the rule engine
cannot measure it.

**The run that would check it**: the scenario profile at version 20 or later with a model, 30 years, 100 citizens, forum off.
Seed 42 (GPU-7's settings) shows the behaviour: the outsiders' `agent_turn` rows (moves, campaigns, failed turns), who
they address, and the elections they win. The diversity needs several seeds, their runs compared with each other.

## Not settled

- **A dissident member's base.** A candidate standing against their own party could be given that party's members as
  `base`. Not done: it would be a party's field.
- **The ballot still reads the membership.** Outside the campaign, `vote.partisanship` and `vote.approval_party_carryover`
  go by the candidate's `party_affiliation`, nominee or not (the scenario profile has the second at 0.5). Unchanged.
- **The staggered campaign** (off in every profile) would need its campaign moved to election day.
