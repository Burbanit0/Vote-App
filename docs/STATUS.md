# Status

> Where each part of the project stands and what comes next. One page, updated at
> the end of each phase of [`PLAN_BEYOND_CI.md`](plan/PLAN_BEYOND_CI.md) and whenever
> the next steps change. Last update: **2026-12-30** (a two-round runoff counts some ballots as blank: Polity's rule runs
> change). Before that, 2026-12-28 (the blank vote's first step is on in the scenario profile's rule runs),
> 2026-12-27 (Polity's step 3d is closed; the blank vote's first step built, its value picked and confirmed),
> 2026-12-25 (the owner's plan up to 0.4.0, and the list of
> what waits on them), and 2026-12-24 (Polity and the owner's list only): `polity` is
> synced into `develop` (#1256), and Polity's simulated society is to be made more realistic before
> the next release. Earlier that day: Polity's plan
> ([`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md)) is down to its close-out. Before that,
> 2026-11-15: Polity reviewed, with its own page; 2026-11-14: **v0.3.0 is released** (2026-11-12) and the static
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
| **Vote Lab** (the teaching app) | 29 methods, 14 stories, 63 Lab fiches, with 28 methods parity-locked across the two engines. Merged: the paradox story's Condorcet claim, nine criteria cells and several THEORY.md statements (#859); the playground's quick fixes (#860); two more story figures caught by the new claims checks (#868); a winner strip on every playground step, five methods by default, and "no fixed winner" for the lottery (#874); a "report a content error" form and an e2e winner oracle for the stories (#875); the Bilan says why each winner wins and why two methods disagree (#885); on a phone, a story's narration and the map stay on screen together (#883). **Ties no longer follow the order the candidates are listed in** (W5): the score rules draw a tie by a seeded lot, the same on both engines (#667, #887); a voter's own tie, their nearest option and their favourite are drawn per voter (#662, #890; #663 and #665, #894); campaign and information noise follow the candidate, not its slot (#664, #895). One registry for the criteria matrix, checked by both engines (#869); each matrix cell says what its verdict rests on, with a "report a content error" link (#899); a review packet for one social-choice researcher (#900). **Results a screen reader can follow** (W3.6): the winner is announced, both maps are described, and the hemicycle's label carries the seats (#903). On a phone, every playground, navbar and matrix control is at least 44 px, and the maps' handles take a finger-sized touch (#906). Phone drag jank, measured with the CPU throttled 4×: no blocking work during a drag (`npm run measure:jank`). **Hosting** (W6, option A, decided 2026-10-11): a static build whose engine is the backend's own routers, run in the page by Pyodide (#914, #916); a CI check that every route answers there as on the server (#917); Polity's explorer from a committed export of three 30-year runs (#921; the rule-engine reference runs on `polity` since #1240, live with the next release); served from GitHub Pages at https://burbanit0.github.io/Vote-App/, with the CI dashboard moving to `/ci/` (#924). It went live with v0.3.0 ([EXP-023](exploration/EXP-023-pyodide-web-worker-vs-fly-container.md) has the measurements). The two bugs the W6 spike found are fixed: the STV fiche runs on the default electorate (#910), and PCA maps no longer take their axes' signs from the LAPACK build (#911). **Since 2026-10-12:** loaders that count the vote (#1035); the 3D scene keeps its camera between the orbit and the plane, rings the elected candidate and the Condorcet winner, and no longer computes the hidden map's grids (#1040); apportionment property tests, and largest remainder's broken Droop quota dropped (#945); the production image has no pip and its base images are pinned by digest (#1004). **Since v0.3.0** ([plan](plan/vote-app/PLAN_GLOBAL_2026-11.md), Phases 2 and 3): the playground renames, adds and removes candidates (#1060) and adds one with a double-click on the map (#1078); the "Vous" diamond judges the methods for you (#1057, #1058); the winner strip says why it wins and when a drag flips it (#1061); the home example carries into the playground (#1062); the Lab has search and offers Compare only where it changes something (#1063); plain-language names for all 29 rules, and the Beginner/Expert switch retired (#1064, #1065). **Ties on both engines:** the lot is finalised with fmix32, so a two-way draw no longer follows the seed's parity (#1066); the ordinal rules and approval draw their final-answer ties by the seeded lot with the request's seed, the parity fixture regenerated (#1074); the workers' tallies draw too (#1076). **Stored settings are versioned and validated** (#1077). **A scenario can be shared as a link** (`/playground#s=<token>`: config, playground, rule, moment and lens; #1080). **Known gaps:** after a link replaces the visitor's scenario, "Back to my scenario" works only until the page is left (the previous scenario is kept in memory, not stored). | W1, W3, W5, W6 |
| **Polity** (LLM-society research) | **[`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md) is the page to read; of its plan, only the optional 4d and the publication half of Stage 5 are left (2026-12-27).** **Now (the owner's call, 2026-12-24): a more realistic society before the next release**, on the rule engine. Target ranges are accepted ([`realism-targets.md`](plan/polity/realism-targets.md), #1257); coalition discipline and an override of the president's block are on in the scenario profile's rule runs since 2026-12-27 (ADR-048, [test](plan/polity/coalition-rules-tests.md)). **Gate G2 failed on 2026-12-18 (#1229):** the rule engine and its catalogue are the instrument, the model an optional narrator. **Stage 4a** (EXP-033, #1225): seed noise carries most of a run's label. **Stage 4c:** ADR-032 is closed; ADR-031's option C is in the scenario profile at 0.55, the owner's call although it fails its registered gate (EXP-034, #1230, #1238). **Stage 5:** three reference runs on the rule engine, scenario profile 10, replace the 2026-09 runs in the static explorer's export (#1240, [`runs/`](runs/README.md)); they carry no ballots, so its vote lens is off, and the profile has since moved on (22 since 2026-12-30). Built alongside and off by default: a rule-only press (ADR-046, #1233, #1235) and citizens with a stake (ADR-047, #1234, #1243). The model journalist is in the engine, off too (#1244), and its 8-year run is preregistered, not run (#1253). `/polity` becomes a public page, with the explorer at `/polity/explorer` (#1250, and a zoomable map, #1255). The live site still shows v0.3.0: both changes reach it with the next release. The vLLM pin is 0.36.0 (was 0.35.0, #1154). Earlier: **the threshold experiment stops at its gate.** Told the seat threshold is 3% or 7%, founders found a party 59 times in 60 either way (exact McNemar p = 1), and at least 13 of the 14 whose backing is below 7 founded at 7% (OBS-045). By the plan's rule there is no pilot, no main run and no pre-registration, and Polity's Phase 2–3 time went to the write-up: the `docs/stories/` piece on the logprob instrument (W2.6). The instrumentation stays merged (#861–#866). **The preprint is drafted** (D5, #913: `docs/preprint/`), from the W2.6 piece; nothing is submitted. The phase11 ensemble is analysed (OBS-044, #876): with OBS-041–043 fixed, turnout recovers to about 85%, and fragmentation stays (4 of 10 seeds in the 1.5–8 band at the last election). Phase 4's exit is restated (D11, 2026-10-10): the band is reported, not gated, and the exit asks the polity to respond to its fragmentation, which phase11 meets (4 of 10 seeds ratify an amendment to party entry or seats). | W2 |
| **Process** (CI, agents, docs) | **Frozen to maintenance, in name.** Since 10-12 the CI has moved anyway (a pinned runtime image, Node read from `.nvmrc`, OpenTelemetry moved as one set, the Stryker dry run narrowed). Every plan states its status ([index](README.md#plans)); the journal, retired on 10-08, is reopened (D7 reversed 2026-10-12); the PR template and `/verify` are in English (#867). The e2e shards run in the pinned Playwright image (#886). A WebKit crash on `page.goto` (about 1% of runs) has its test-side trigger removed (#897); the upstream fix, Playwright 1.64, is in (`@playwright/test` ^1.64.1). | W4 |

## Rules while the plan runs

CI and process work is frozen to maintenance: see the plan's
[ground rules](plan/PLAN_BEYOND_CI.md#context). The plan lifts the freeze at the end of
Phase 4, which W6 was the last build item of; what remains of it waits on you (below).

## Next steps

**The plan up to 0.4.0 (the owner's call, 2026-12-25; settled, do not ask again what comes next):**
implement the new features in Polity and update the UI to match them before releasing 0.4.0. The release
also waits for every [work order](plan/vote-app/WORK_ORDERS_2026-11.md) (the three Phase 7 features
included) and for the realism work (item 3 below, put first on 2026-12-24). The Polity feature
list is [decided](plan/polity/features-0.4.0.md) since 2026-12-27: five are kept. Built and off by default today: the press (rule press and model journalist, ADR-046),
citizens with a stake (ADR-047) and the three
re-election settings (ADR-049). The blank vote's first step, some of those who stay home coming back to vote blank,
is on at 25% of both groups in the scenario profile's rule runs since 2026-12-28 (version 19; confirmed on seeds 1001-1030, though on 61-90 only [16 of 30 runs](plan/polity/realism-targets.md#results-at-version-19) keep turnout inside the band; off in runs with a model, untested there) ([ADR-051](adr/ADR-051-blank-return.md), [page](plan/polity/blank-vote.md)).
The budget (the money, its journal, the yearly vote, the bankruptcy ending, who reacts to a cut, the run explorer's screen #1360)
**is on in the scenario profile's rule runs since 2026-12-31 (version 23, the owner's call)**: half the interest covered, the
weak reaction, and a president who may block it under cohabitation; off in runs with a model, which cannot have one
([ADR-053](adr/ADR-053-budget-money-and-journal.md#turned-on-the-owners-2026-12-31)). Its [test on seeds](plan/polity/budget-test.md#results)
passed it and showed no gain in realism. Rule runs differ from version 22's, so **the realism figures below describe
version 22** and have not been read again.
Which ends of the issues go together (economy, society; the owner's choice, not data) is set in the scenario profile's
rule runs since 2026-12-30 (version 21, the owner's call; off in runs with a model, except under `--compare`) ([ADR-055](adr/ADR-055-oriented-issues.md)).
Its test on seeds found nothing worse, better, higher or lower, and four readings that cannot tell
([results](plan/polity/orient-issues-test.md), #1350).
Candidates without a party's nomination are now polled and campaign like the nominees, in the scenario profile's model
runs (version 20); the rule engine has no campaign, and no model run has tried it ([ADR-056](adr/ADR-056-outsiders-campaign.md)).
To compare a rule run with a model run, `--compare` gives both the same voting settings, coalition rules (off), press
sizes and oriented issues (the shared settings confirmed by the owner, 2026-12-30), and `scripts/polity_initiatives.py`
lists what the model took on itself; no comparison has been run yet, and how many model runs the first one has is not decided
([ADR-057](adr/ADR-057-rule-against-model-comparison.md)).
**Since 2026-12-30 a two-round runoff counts a ballot that ranks the Blank above both finalists as blank** (#1354, both
engines); before, it went to the finalist ranked higher. **Rule runs change**: over 30 years at 100 citizens, seeds 1-30,
who is elected president differs at some election in 7 runs of the scenario profile, 18 of the flagship and 12 of the
exploration one ([how it was counted](plan/polity/blank-vote.md#how-many-rule-runs-the-runoff-count-changes)). Model runs use the same count. No setting moved, so only the profile numbers tell the two apart (flagship
and exploration 13, scenario 22), and a run begun before does not resume. Realism was read again with both changes (item 3 below).

1. **Correctness** ([Phase 3](plan/vote-app/PLAN_GLOBAL_2026-11.md#phase-3-correctness)),
   what is left: one stated convention for truncated ballots per rule and one shared
   pairwise-defeat definition; one electorate for both engines; #926's leftovers (what `LISTING_ORDER_TIES.md`'s
   Open list still holds; the apportionment comparison is by design). The first two are high-risk paths.
2. **Process diet** ([Phase 6](plan/vote-app/PLAN_GLOBAL_2026-11.md#phase-6-process-diet)),
   now #692 (the scheduled check of the Playwright image digest is built, work order P6-6). Closing `PLAN_BEYOND_CI`: W3.5 (class mode) waits for the teacher
   outreach, and the preprint for its author line.
3. **Polity's realism, before the next release** (the owner's call, 2026-12-24): against the
   [targets](plan/polity/realism-targets.md), coalition discipline with an override (ADR-048, #1258) took
   bills enacted from 15% to about 60% (58% and 63% on two blocks of seeds at version 19) and is on in the scenario profile's rule runs
   since 2026-12-27. [Read at version 22](plan/polity/realism-targets.md#results-at-version-22) (2026-12-30), **no target is
   met** on both blocks of seeds: bills 55% and 56%, re-election 46% and 59%, legislative turnout change -0.110 and -0.055
   (on 120 new seeds, which do not decide: 61%, 51% and -0.080); 13 and 8 of 30 runs inside the plausibility band.
   Since 2027-01-02 a version is read on
   [one block of 120 seeds with its margin](plan/polity/realism-targets.md#amendment-2027-01-02-one-block-of-120-seeds)
   (the owner's call); none has been read that way yet. Re-election has three settings
   built, off too (ADR-049, #1260): with all three on, 78% of the presidents who run again win instead
   of 42%, inside the 60% to 80% target on seeds 1-30 (not yet checked on other seeds). With ADR-048 on as well
   it is 86%, above the target (neither was measured again at version 22). `develop` has the new `/polity` page and the reference runs since
   #1256; they reach the live site with the next release, which also waits on every
   [work order](plan/vote-app/WORK_ORDERS_2026-11.md) (the owner's rule).
4. **Polity's close-out** ([`polity-state-2026-11.md`](plan/polity/polity-state-2026-11.md)):
   - the publication checklist (Stage 5): the preprint and the Zenodo upload, with a dated note that the
     data predate the agency mechanisms;
   - optional, 4d: a written story for a run kept as an archetype's example.

## Waiting on the owner

- **The upstream vLLM request** drafted in EXP-026 is yours to file.
- **The budget and the rule-against-AI comparison** ([ADR-057](adr/ADR-057-rule-against-model-comparison.md#the-budget-version-23-the-two-sides-differ-not-decided)):
  since version 23 the rule side has a budget and the AI side cannot. Which way out, before any comparison run.
- **Re-election** (ADR-049): the settings tested with the coalition rules overshoot the target on fresh seeds (83%) and stay off
  ([test](plan/polity/coalition-rules-tests.md)). What to try next is open.
- **Work orders**: decisions D7, D8 and D9 block some of them
  ([work orders](plan/vote-app/WORK_ORDERS_2026-11.md)).
- **Draft PR**: #1202 (the December tech radar).
- **What to do with the free journalist** (ADR-046 step 5c): left to its own judgement, the 27B always runs the newest
  story ([third replay](plan/polity/press-journalist-replay.md)), as a script would. The 8-year run is not started; the
  CPU stage of its [preregistration](plan/polity/press-journalist-run.md) can still say what the press does.
- **`CI_HEALTH_PAT`** was renewed on 2026-12-23 and probably lasts 90 days: renew it before about
  2027-03-23, or the CI health snapshot goes stale.
- **#917's e2e path filter**, also in its body: three backend files the static check reads
  do not yet start the e2e job.
- **The preprint's author line and disclosure** (`docs/preprint/`, #913).
- **#869's CI filter, still not applied**: the 4-line path-filter patch in #869's body. Until then, a change to the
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
