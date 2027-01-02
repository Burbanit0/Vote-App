# Architecture decision records

One file per binding decision, with the alternatives that were rejected. ADRs are numbered in the
order they were written. Each file's own `**Status**` line is authoritative; this index summarises
it. For the decisions in context, see [`docs/overview/`](../overview/README.md); for their history,
the [journal](../journal/JOURNAL_DE_BORD.md) and the pull requests each ADR cites.

Area: **app** (Vote Lab), **polity** (the simulator's model), **LLM** (serving and inference).

| ADR | Decision | Area | Date | Status |
|---|---|---|---|---|
| [001](ADR-001-serving-layer-ollama-vs-llama-server.md) | Stay on Ollama, not native llama-server (later superseded in practice by the move to vLLM: [`plan-vllm-switch-readiness.md`](../plan/polity/plan-vllm-switch-readiness.md)) | LLM | 2026-08-19 | Accepted |
| [002](ADR-002-ambition-threshold-blocks-candidacy.md) | `ambition_threshold` 0.7 → 0.30: the shipped candidacy config could not hold an election | polity | 2026-08-29 | Accepted (calibrated) |
| [003](ADR-003-ballot-access-filter-is-inert.md) | The ballot-access filter is inert on both candidacy paths | polity | 2026-08-29 | Resolved |
| [004](ADR-004-dual-voting-engine-with-parity-lock.md) | Two voting engines (client and backend), locked identical by a golden-fixture parity test | app | 2026-06-27 | Adopted (FR) |
| [005](ADR-005-svg-native-core-recharts-for-exploration-only.md) | Native SVG for the always-mounted views; Recharts only in on-demand panels | app | 2026-05-23 | Adopted (FR) |
| [006](ADR-006-playground-single-five-moment-instrument.md) | One 5-moment Playground instrument, not a gallery of pages | app | 2026-06-15 | Adopted (FR) |
| [007](ADR-007-no-authentication-stateless-anonymous-app.md) | No accounts, no authentication: the app is anonymous and stateless | app | 2026-07-06 | Adopted (FR) |
| [008](ADR-008-law-system-seam-bounds-and-comparability.md) | The law system: seam, bounded amendment, comparability | polity | 2026-09-11 | Proposed (design only) |
| [009](ADR-009-ordinary-legislation.md) | Ordinary legislation: a policy status quo, bills, the chamber's suspensive veto | polity | 2026-09-13 | Accepted |
| [010](ADR-010-phase-clock-and-campaign-windows.md) | The phase clock and campaign windows | polity | 2026-09-13 | Accepted |
| [011](ADR-011-utility-vote-with-turnout.md) | The utility vote, with turnout and an LLM audit sample | polity | 2026-09-13 | Accepted |
| [012](ADR-012-dynamic-citizens.md) | Dynamic citizens: opinion dynamics and emotions | polity | 2026-09-13 | Accepted |
| [013](ADR-013-canvas-2d-for-dense-point-clouds.md) | Canvas 2D for dense point clouds, a bounded exception to ADR-005 | app | 2026-09-15 | Adopted (FR) |
| [014](ADR-014-agent-tier.md) | The agent tier: citizens the model plays in the first person | polity | 2026-09-28 | Accepted |
| [015](ADR-015-typed-constitution.md) | A typed constitution: amendable articles over the founding config | polity | 2026-09-28 | Accepted |
| [016](ADR-016-forum.md) | The forum: citizens who talk | polity | 2026-09-28 | Accepted |
| [017](ADR-017-opinion-change.md) | Opinion change: a forum turn may move its speaker | polity | 2026-09-28 | Accepted |
| [018](ADR-018-mutable-parties.md) | Mutable parties: join, leave, found; a party too small is dissolved | polity | 2026-09-28 | Accepted |
| [019](ADR-019-leader-coalition.md) | Coalition talks between party leaders | polity | 2026-09-28 | Accepted |
| [020](ADR-020-referendum.md) | A referendum on a voting-method change | polity | 2026-09-28 | Accepted |
| [021](ADR-021-engagement.md) | Citizens who give up (engagement) | polity | 2026-09-28 | Accepted |
| [022](ADR-022-extra-legal-acts.md) | A president who refuses to leave | polity | 2026-09-30 | Accepted |
| [023](ADR-023-campaigning.md) | Campaigning | polity | 2026-10-02 | Accepted |
| [024](ADR-024-strategic-voting.md) | Strategic voting at legislative elections | polity | 2026-10-10 | Accepted (exploration profile; parked by D11) |
| [025](ADR-025-majority-recall.md) | A recall needs the population against the president | polity | 2026-10-11 | Accepted (exploration profile) |
| [026](ADR-026-amendment-stakes.md) | The president knows what a rule change would do | polity | 2026-10-11 | Accepted (exploration profile) |
| [027](ADR-027-forward-method-stakes.md) | A voting method is weighed by the next election, not the last | polity | 2026-10-12 | Accepted (exploration profile) |
| [028](ADR-028-ambition-shapes-the-presidents-goal.md) | A president's goal follows their ambition (supersedes roadmap D8) | polity | 2026-10-12 | Accepted; since 2026-12-14 one conviction goal for every president |
| [029](ADR-029-referendum-is-a-new-vote.md) | A referendum is a new vote, each citizen for their own interest (amends ADR-020) | polity | 2026-10-13 | Accepted |
| [030](ADR-030-field-order-is-part-of-the-prompt.md) | The order of a schema's fields is part of the prompt, chosen by measurement | polity | 2026-10-19 | Accepted |
| [031](ADR-031-an-accountability-signal-with-range-proposed.md) | An accountability signal with range: a president who can lose (option C, `petition.confidence_retain_ratio`, adopted at 0.55 in the scenario profile on 2026-12-22 although C fails the registered gate over 0.5-0.7, EXP-034; B closed after G2) | polity | 2026-10-21 | Accepted: C at 0.55 (scenario profile 9) |
| [032](ADR-032-opinion-that-persists-proposed.md) | Opinion that persists: B adopted (the scenario profile's drift 0.18), D built and off, C and E not pursued | polity | 2026-10-21 | Closed (2026-12-22) |
| [033](ADR-033-radicalisation.md) | Radicalisation: once events have shaken the polity, angry citizens step away from the president (scenario profile) | polity | 2026-10-21 | Accepted (scenario profile) |
| [034](ADR-034-economic-voting-and-scripted-events.md) | Voters judge the economy (scenario profile), and a scenario names its crises (`events.scripted`) | polity | 2026-10-22 | Accepted (scripted events everywhere; economic voting in the scenario profile) |
| [035](ADR-035-generational-replacement.md) | Generations turn over: ordinary citizens are replaced in place by newcomers formed in their circle (scenario profile) | polity | 2026-10-22 | Accepted (scenario profile) |
| [036](ADR-036-homophilous-rewiring.md) | The social ties can move toward like views (`social_graph.evolving`), built and off everywhere: it halves the tie gap but does not move the divergence test | polity | 2026-10-24 | Accepted (off) |
| [037](ADR-037-realignment-against-the-populations-spread.md) | A realignment is a shift of half the population's own spread, not a fixed 0.1 (archetype version 3) | polity | 2026-10-24 | Accepted |
| [038](ADR-038-economic-voting-calibrated-on-volatility.md) | Economic voting at 0.3 in the scenario profile: at ADR-034's 1.0 it swung whole blocs between elections (volatility 0.36) | polity | 2026-10-24 | Accepted |
| [039](ADR-039-turnout-cost.md) | A voter whose best candidate is within 0.02 of the blank ballot stays home (scenario profile): at 0 turnout sat above the band in 42% of runs | polity | 2026-10-24 | Accepted |
| [040](ADR-040-party-leaders-move-their-platform.md) | Party leaders move their platform by Laver and Sergenti's rules (sticker, aggregator, hunter, explorer), off by default; hunters make churn | polity | 2026-10-25 | Accepted (off) |
| [041](ADR-041-json-spacing-is-part-of-the-prompt.md) | The JSON spacing of an answer is part of the prompt: the vLLM client sends each schema as its EBNF grammar (a generated artifact), so the server's separators default no longer decides it | polity | 2026-11-17 | Proposed (built) |
| [042](ADR-042-coalition-agreement-proposed.md) | A coalition agreement that binds: each partner owns a few issues, the others stop opposing it there, and a law passed against an owner's issue breaks the coalition | polity | 2026-12-14 | Accepted, option D (scenario profile; adds laws, not variety on the CPU test; 2026-12-17; measured on the 27B, guard A fails (91%; 92% without it here, 84% in fixed4), kept on: 2026-12-18) |
| [043](ADR-043-leaders-persuade-proposed.md) | A president's restated position persuades the citizens who already trust them | polity | 2026-12-14 | Closed: built, not adopted (fixed, but no step up to 0.2 passes; 2026-12-17) |
| [044](ADR-044-opposition-and-conviction-proposed.md) | A president who governs by conviction (tested); an opposition leader and a lead to defend (prototyped, not built) | polity | 2026-12-14 | Part 1 accepted (#1176; A 84% on two 27B blocks; 2026-12-18); parts 2 and 3 proposed |
| [045](ADR-045-habitual-abstention.md) | Some citizens stay home at a vote for reasons outside politics (0.05, scenario profile, model engine): without it a median-following president took turnout above the band | polity | 2026-12-16 | Accepted (scenario profile, model engine) |
| [046](ADR-046-press-and-places-proposed.md) | A press that decides who is informed of what, then a model journalist, before more places to talk; the forum moves nobody and costs half a run's tokens | polity | 2026-12-18 | Proposed (the press and its model journalist, #1244, are built and off) |
| [047](ADR-047-citizens-with-a-stake-proposed.md) | Ten ordinary citizens with a stake (a goal the engine scores, real levers, a record, costs), in the forum's place; a told arm and a stakes-only arm | polity | 2026-12-22 | Proposed (built, off; run on the 27B on one seed) |
| [048](ADR-048-coalition-discipline-and-block-override.md) | A coalition partner backs its government's bill unless it harms an issue the partner owns, and a large enough assembly majority overrides the president's cohabitation block | polity | 2026-12-24 | Accepted (on in the scenario profile's rule runs, 2026-12-27) |
| [049](ADR-049-re-election-of-a-sitting-president.md) | An outsider president may run again, the president moves toward the mean citizen, and voters are unsure where a candidate who never held the office stands | polity | 2026-12-24 | Proposed (built, off) |
| [050](ADR-050-alternation-is-a-change-of-camp.md) | A run alternates when the presidency changes camp (nominating party, or an outsider) at half or more of a block's elections, not when the person changes twice | polity | 2026-12-24 | Accepted |
| [051](ADR-051-blank-return.md) | Some of those who gave up or left come back at a presidential election to vote blank (amends ADR-021) | polity | 2026-12-27 | Accepted (on in the scenario profile's rule runs, 2026-12-28) |
| [052](ADR-052-llama-server-for-the-27b-runs.md) | The 27B runs are served by llama-server (speculation, a shared cache, 8 slots), on a setup that passed four tests; a setup is a baseline; vLLM stays the default provider and the alternative | LLM | 2026-12-27 | Proposed |
| [053](ADR-053-budget-money-and-journal.md) | The budget's money: spending, revenue, debt and interest computed from the policy in force, journaled yearly and voted; a debt above 200% of GDP ends the run; who reacts to a cut, weak or strong | polity | 2026-12-28 | Accepted (on in the scenario profile's rule runs since 2026-12-31) |
| [054](ADR-054-owner-only-local-admin-page.md) | An owner-only admin page, local only: added only with `POLITY_ADMIN=1`, locked to a loopback address, a local `Host` and no forwarding header, and the Vite proxy announces itself (completes ADR-007, no accounts) | app | 2026-12-29 | Accepted (step 1 built) |
| [055](ADR-055-oriented-issues.md) | The ends of the issues the owner grouped (economy, society) go together in every run; the drawn strengths stay | polity | 2026-12-30 | Accepted (on in the scenario profile's rule runs, version 21) |
| [056](ADR-056-outsiders-campaign.md) | Candidates without a party's nomination are in the vote-intention poll and take a campaign turn like a nominee, with no party | polity | 2026-12-30 | Accepted (on in the scenario profile's model runs, never run with a model) |
| [057](ADR-057-rule-against-model-comparison.md) | A rule run and a model run are compared under a separate setup (`--compare`): same voting settings, coalition rules and press sizes; the model stays free to change rules and parties | polity | 2026-12-30 | Accepted (built; no comparison run yet) |
| [058](ADR-058-reasons-in-the-journal.md) | With `journal.reasons`, the journal says what each choice was made from (seven decision points); it records only | polity | 2027-01-01 | Accepted (built, off) |
| [059](ADR-059-blame-filter.md) | A citizen who approved of the president at the last reading discounts their bad results (rule engine only) | polity | 2027-01-02 | Proposed (built, off; tested 2027-01-02, 0.33 passes) |

Also in this folder, not ADRs:

- [`BACKLOG-alternatives.md`](BACKLOG-alternatives.md): options already evaluated and set aside (FR).
- [`v3-readiness-checklist.md`](v3-readiness-checklist.md): what to verify before moving Polity
  from 100 to 1000 citizens (an open gate).

Dates: the ADR's own `Date` line. ADR-005's is the date of the first Recharts chunking it records.
