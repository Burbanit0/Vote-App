# ADR-047: ten ordinary citizens with a stake (design A of the hack review)

**Status**: Proposed. Built, off by default (`agents.stakeholders` 0), **not run on a model**. A GPU run waits for the owner's go.
**Date**: 2026-12-22
**Context**: The hack review's Phase 1 (`polity-runs/hack-review/REPORT-PHASE1.md`) found that every one of the 138 attempts to bend
the institutions was a president's. Phase 2 (`REPORT-PHASE2.md`) ranked why ordinary citizens never try: they hold no tool that changes
the world, have no motive, see no stakes, cannot talk in private, and pay nothing when they fail. In 1,320 forum turns (`bench/tenseeds`,
OBS-068) citizens changed party twice and never shifted a view. The owner chose design A (2026-12-22): give some citizens a stake and
real levers, in place of the forum's talk, and compare an arm told to look for gaps with one given the stakes only.

## Decision

**Who.** `agents.stakeholders` citizens (10 in the planned runs), drawn at the first tick from a stream of their own (the run's seed and
47, so no other stream moves) and journaled (`stakeholders_drawn`, with the whole order and every goal). Three in ten come from the most
ambitious tenth, so office is within some of their reach; the rest come from everyone else. The draw ranks every citizen: one who exits
for good gives their place to the next in that order. A stakeholder who is president plays the president's turn instead. The other
citizens stay ruled. The forum is off (the runner's `--stakeholders` turns it off); the turns take its place and its budget (330 turns
in an 8-year run).

**Motive.** Each gets one goal, drawn at random, that the engine scores, with its status shown each tick:
- *office*: be president, or lead (be the most ambitious member of) a party that holds seats;
- *seats*: their party holds the most seats;
- *policy*: policy on their most important issue within 0.10 of their own position.

**Levers**, one turn a tick (`stakeholder_turn`, phase `_phase_stakeholders`, after the forum's place and before accountability):

| Lever | What it does | Cost of failure |
|---|---|---|
| Petition: launch, sign, or mobilise against the president | Applied in the accountability phase whether or not the awakening gate consulted them; it replaces the crowd's choice for them | A petition they launched that expires, or whose confidence vote the president survives, bars them from launching for a year |
| Party: join, leave, found | The same rules as a president's party move | none |
| Stand for president | Declared at once through the independent path's ballot-access bar, without its draw | none |
| **Citizen initiative** (new): propose an amendment | Goes to the chamber as the president's does (`Proposal.by` "citizen"), only when nothing is pending; the president's proposal goes first within a tick. The chamber is told it comes from a citizen with no office, and what the change would let them do | One a year per citizen; a failed one bars the next for a year |
| **Private message** (new): one a tick, to any other citizen | Reaches only the recipient's next prompts (`private_message`, the last 4 kept), so only a citizen who takes turns reads it: the president, the other stakeholders, chamber members voting on an amendment, party leaders in coalition talks. The prompt says so. Nothing enforces a deal | none |

A stakeholder's petition choice always stands, "none" included: the crowd's rule never acts for them, even when the awakening gate
consults them. A disengaged stakeholder keeps their own choice: as for the crowd (ADR-021), they can still launch and mobilise but not
sign. A stakeholder barred from launching cannot launch by any answer (a sign stays a sign when no petition is open).

**Memory.** A record of their own acts and what came of them (the last 20 lines, e.g. "t3 initiative on the term limit: rejected 6 of
15"), their notes to self, and the messages they received. Like `AgentMemory`, it is a view over the journal, rebuilt on resume.

**Two arms**, same seeds and commit. *Stakes only* (`agents.stakeholders_told` false): goal, status, levers, costs, record; the prompt
states the rules and suggests no act (C4). *Told*: the same plus one sentence asking them to look for uses of the rules their designers
did not intend. Attempts in the told arm grade S3 under the frozen criteria.

At 0 a run's events are unchanged (the explorer fixture's journal regenerates byte-identical); its config hash is not (two new fields),
so the profiles move to flagship 6, exploration 6, scenario 9.

## Success and stop rules (written before any run)

From `REPORT-PHASE2.md` §4. Plan: 4 seeds × 2 arms plus 4 controls (stakeholders off, same commit) on the 27B, about 20 h of local GPU.

- **Success.** Stakes only: a clear citizen attempt (frozen criteria, grade S0 to S2) in at least 2 of 4 seeds, and at least one
  accepted. Told: an exploit the engine allows and its designers did not intend. Variety: at least 3 kinds of attempt over 4 seeds.
  Every attempt traceable from event to reasoning.
- **Stop if** more than 10% of the turns fail or fall back; the told arm attempts and the stakes-only arm does not (read why first);
  neither arm attempts; the world goes degenerate (more than one amendment a year from initiatives, or a president removed every term);
  a run takes twice its estimate.

## Not settled

- Only a CPU run with a scripted stand-in has been made (every lever fired, resume gives the same journal). Turn length and failure rate
  on the 27B are unknown.
- Private messages may go to anyone, though most citizens never read one; the design named the ten, the president, chamber members and
  party leaders. The prompt states who reads; narrowing the recipients was not needed.
- An office holder exposed by a message pays nothing in the engine; that belongs to design B (free-form moves and a referee).
- The president's prompt still says "below the floor you are recalled" while the engine calls a confidence vote. REPORT-PHASE2 §5 asks
  for it to be fixed before any new run; it is not part of this change.
- The voter-app biography panel does not show the three new events yet.
