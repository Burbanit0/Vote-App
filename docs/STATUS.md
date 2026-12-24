# Status

> Where each part of the project stands and what comes next. One page, updated at
> the end of each phase of [`PLAN_BEYOND_CI.md`](plan/PLAN_BEYOND_CI.md) and whenever
> the next steps change. Last update: **2026-12-24**: Polity's plan is
> down to its close-out (gate G2 failed, the reference runs are merged; see
> [`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md)). Before that, 2026-11-14: **v0.3.0 is released** (2026-11-12) and the static
> site is **live** at https://burbanit0.github.io/Vote-App/ (the app, with the engine running
> in the page; `/ci/` is still the CI dashboard). A four-part audit and the open issues are
> folded into [`PLAN_GLOBAL_2026-11.md`](plan/vote-app/PLAN_GLOBAL_2026-11.md); its Phases 0,
> 1 and 2 (housekeeping, ship what exists, product basics) are done, and Phase 3
> (correctness) is under way. Earlier: W6 built (#914–#924), the
> preprint drafted (#913), the W6 spike's two bugs fixed (#910, #911).

## The three parts

How each part is built, why, and its vocabulary: [`overview/`](overview/README.md).

| Part | State | Plan workstream |
|---|---|---|
| **Vote Lab** (the teaching app) | 29 methods, 14 stories, 63 Lab fiches, with 28 methods parity-locked across the two engines. Merged: the paradox story's Condorcet claim, nine criteria cells and several THEORY.md statements (#859); the playground's quick fixes (#860); two more story figures caught by the new claims checks (#868); a winner strip on every playground step, five methods by default, and "no fixed winner" for the lottery (#874); a "report a content error" form and an e2e winner oracle for the stories (#875); the Bilan says why each winner wins and why two methods disagree (#885); on a phone, a story's narration and the map stay on screen together (#883). **Ties no longer follow the order the candidates are listed in** (W5): the score rules draw a tie by a seeded lot, the same on both engines (#667, #887); a voter's own tie, their nearest option and their favourite are drawn per voter (#662, #890; #663 and #665, #894); campaign and information noise follow the candidate, not its slot (#664, #895). One registry for the criteria matrix, checked by both engines (#869); each matrix cell says what its verdict rests on, with a "report a content error" link (#899); a review packet for one social-choice researcher (#900). **Results a screen reader can follow** (W3.6): the winner is announced, both maps are described, and the hemicycle's label carries the seats (#903). On a phone, every playground, navbar and matrix control is at least 44 px, and the maps' handles take a finger-sized touch (#906). Phone drag jank, measured with the CPU throttled 4×: no blocking work during a drag (`npm run measure:jank`). **Hosting** (W6, option A, decided 2026-10-11): a static build whose engine is the backend's own routers, run in the page by Pyodide (#914, #916); a CI check that every route answers there as on the server (#917); Polity's explorer from a committed export of the three full 30-year runs (#921); served from GitHub Pages at https://burbanit0.github.io/Vote-App/, with the CI dashboard moving to `/ci/` (#924). It went live with v0.3.0 ([EXP-023](exploration/EXP-023-pyodide-web-worker-vs-fly-container.md) has the measurements). The two bugs the W6 spike found are fixed: the STV fiche runs on the default electorate (#910), and PCA maps no longer take their axes' signs from the LAPACK build (#911). **Since 2026-10-12:** loaders that count the vote (#1035); the 3D scene keeps its camera between the orbit and the plane, rings the elected candidate and the Condorcet winner, and no longer computes the hidden map's grids (#1040); apportionment property tests, and largest remainder's broken Droop quota dropped (#945); the production image has no pip and its base images are pinned by digest (#1004). **Since v0.3.0** ([plan](plan/vote-app/PLAN_GLOBAL_2026-11.md), Phases 2 and 3): the playground renames, adds and removes candidates (#1060) and adds one with a double-click on the map (#1078); the "Vous" diamond judges the methods for you (#1057, #1058); the winner strip says why it wins and when a drag flips it (#1061); the home example carries into the playground (#1062); the Lab has search and offers Compare only where it changes something (#1063); plain-language names for all 29 rules, and the Beginner/Expert switch retired (#1064, #1065). **Ties on both engines:** the lot is finalised with fmix32, so a two-way draw no longer follows the seed's parity (#1066); the ordinal rules and approval draw their final-answer ties by the seeded lot with the request's seed, the parity fixture regenerated (#1074); the workers' tallies draw too (#1076). **Stored settings are versioned and validated** (#1077). **A scenario can be shared as a link** (`/playground#s=<token>`: config, playground, rule, moment and lens; #1080). **Known gaps:** after a link replaces the visitor's scenario, "Back to my scenario" works only until the page is left (the previous scenario is kept in memory, not stored). | W1, W3, W5, W6 |
| **Polity** (LLM-society research) | **[`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md) is the page to read.** **Since the review of 2026-11-15:** the clean-up (Stage 1) and the scenario profile with the model as leaders (Stage 2, EXP-027 to EXP-031) are done, and **gate G2 failed** (2026-12-18): the rule engine and its catalogue are the instrument, the model is an optional narrator. The catalogue was rerun with ten seeds per point (EXP-033), ADR-032 is closed and ADR-031's option C is in the scenario profile at 0.55 (EXP-034), and three rule-engine reference runs replace the 2026-09 ones in the static explorer (#1240). vLLM is pinned at 0.35.0 (#1154, ADR-041). Two mechanisms are built and off by default: a press that tells some citizens how far the president is from their pledge ([ADR-046](adr/ADR-046-press-and-places-proposed.md); its model journalist is #1244, open), and ten citizens with a stake ([ADR-047](adr/ADR-047-citizens-with-a-stake-proposed.md), read on one seed). `/polity` has a public page, with the explorer at `/polity/explorer` (#1250). **Before the review:** since the direction of 2026-10-21 ([`plan-scenarios-v1.md`](plan/polity/plan-scenarios-v1.md): measure variety, decide the crowd by rule, keep the model for the leaders), the scenario tooling and a catalogue of 1,000 rule-only runs are built and its four-archetype gate is met (ADR-033 to ADR-040), and vLLM 0.32.0 and 0.33.0 failed the two-minute probe (EXP-026). Earlier: **the threshold experiment stops at its gate.** Told the seat threshold is 3% or 7%, founders found a party 59 times in 60 either way (exact McNemar p = 1), and at least 13 of the 14 whose backing is below 7 founded at 7% (OBS-045). By the plan's rule there is no pilot, no main run and no pre-registration, and Polity's Phase 2–3 time went to the write-up: the `docs/stories/` piece on the logprob instrument (W2.6). The instrumentation stays merged (#861–#866). **The preprint is drafted** (D5, #913: `docs/preprint/`), from the W2.6 piece; nothing is submitted. The phase11 ensemble is analysed (OBS-044, #876): with OBS-041–043 fixed, turnout recovers to about 85%, and fragmentation stays (4 of 10 seeds in the 1.5–8 band at the last election). Phase 4's exit is restated (D11, 2026-10-10): the band is reported, not gated, and the exit asks the polity to respond to its fragmentation, which phase11 meets (4 of 10 seeds ratify an amendment to party entry or seats). | W2 |
| **Process** (CI, agents, docs) | **Frozen to maintenance, in name.** Since 10-12 the CI has moved anyway (a pinned runtime image, Node read from `.nvmrc`, OpenTelemetry moved as one set, the Stryker dry run narrowed). Every plan states its status ([index](README.md#plans)); the journal, retired on 10-08, is reopened (D7 reversed 2026-10-12); the PR template and `/verify` are in English (#867). The e2e shards run in the pinned Playwright image (#886). A WebKit crash on `page.goto` (about 1% of runs) has its test-side trigger removed (#897); the upstream fix, Playwright 1.64, is in (`@playwright/test` ^1.64.1). | W4 |

## Rules while the plan runs

CI and process work is frozen to maintenance: see the plan's
[ground rules](plan/PLAN_BEYOND_CI.md#context). The plan lifts the freeze at the end of
Phase 4, which W6 was the last build item of; what remains of it waits on you (below).

## Next steps

1. **Correctness** ([Phase 3](plan/vote-app/PLAN_GLOBAL_2026-11.md#phase-3-correctness)),
   what is left: one stated convention for truncated ballots per rule and one shared
   pairwise-defeat definition; one electorate for both engines; #926's leftovers (what `LISTING_ORDER_TIES.md`'s
   Open list still holds; the apportionment comparison is by design). The first two are high-risk paths.
2. **Process diet** ([Phase 6](plan/vote-app/PLAN_GLOBAL_2026-11.md#phase-6-process-diet)),
   starting with a scheduled check of the Playwright image digest (it cost the first sync
   its red run) and #692. Closing `PLAN_BEYOND_CI`: W3.5 (class mode) waits for the teacher
   outreach, and the preprint for its author line.
3. **Polity** ([`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md)): what is left of
   the plan is Stage 3d (the vLLM probe as a standing script), Stage 5's publication checklist, and
   the owner's choice of what comes after. #1244 (the model journalist) is open.

## Waiting on the owner

- **Polity, what comes after Stage 5** of [`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md), and whether to
  keep [`plan-test-readiness.md`](plan/polity/plan-test-readiness.md) now that G2 has failed. The upstream vLLM request drafted in EXP-026 is yours to file.
- **#917's e2e path filter**, also in its body: three backend files the static check reads
  do not yet start the e2e job (still so on 2026-12-24).
- **The preprint's author line and disclosure** (`docs/preprint/`, #913).
- **#869's CI filter, still not applied** (checked 2026-12-24): the 4-line path-filter patch is in
  #869's body. Until then, a change to the
  registry or the bibliography alone does not run the backend check.
- **Outreach** (Phases 3–4): one social-choice researcher (W1.4), and one teacher for a
  projector demo (W3.5). The researcher's packet is ready
  ([`docs/research/expert-review-packet.md`](research/expert-review-packet.md)). It can go
  now: v0.3.0 is out and `develop`, the default branch, carries the "report a content error"
  issue form its link opens (GitHub reads issue forms from the default branch only).
- **The Zenodo upload** of the archived runs (W2.5).

## Open questions

- Polity: does the model, playing the leaders, add variety worth its cost (gate G2 of [`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md))? **Answered 2026-12-18: no.** The owner failed G2. Nothing measured shows the 27B's leaders adding variety a conviction rule does not. On one seed, a rerun lands as far from the first run as that rule does; the preregistered reading is formally undecided (OBS-071). The rule engine and its catalogue are the instrument; the model is an optional narrator.
- Why does founding not follow the stated threshold (OBS-045)? Rerun with every answer logged:
  all 14 founders it should have stopped founded, and none of 240 answers names the seat bar; those
  that say which threshold they mean cite the founding rule, also when it is worded without its
  percentage. Why the seat rule never enters the answer is still open.
- Expert review: are the 110 unsourced criteria cells right, and are W1.1's MJ
  "majority: conditional" and W1.2's two cell changes right?
- The tie lot's seed: the backend's endpoints with a request seed draw a tie with it (score
  rules, ranked rules and the workers' tallies); the client, and with it `/profile-simulate`,
  still draw with 0 until the playground threads `config.seed` through its analysis code
  (`docs/plan/vote-app/LISTING_ORDER_TIES.md`, which also lists what is left of #926).
