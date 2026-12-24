# Test readiness: what the Polity architecture must settle before the experiments

> **status:** live — A2 is merged (#1179, 2026-12-15); A1, B1, B2 and D are not done; C1 and C2 are not done as written, though EXP-027 (one local seed) and the seed-2 reruns of OBS-071 cover part of them. Since this was written the model arm has run (weak point 2: EXP-027 and EXP-028) and gate G2 has failed (2026-12-18), so the owner is to decide whether the steps that prepare model-against-rules tests are still wanted. (Set 2026-11-10, updated 2026-12-24; `docs/README.md` lists every plan.)

**What this is.** An assessment of 2026-11-09 of whether the Polity code is a sound base for the tests the
owner wants to run next (does the agent tier move a run away from its rule-only twin; is the catalogue's typology
real), and the work that comes before them. It reads code and plans; no simulation was run for it. The
engineering base is strong. The weak points are in the *experimental* architecture: places where a result could
not be attributed to what it claims to measure.

## 1. What holds

- **Reproducibility.** Same-seed runs are byte-identical (tested per mechanism); a run resumes from its per-tick
  checkpoint; replaying the call log reproduced a 30-year, 500-citizen run byte for byte (20,297 calls, 86 s on CPU,
  [EXP-020](../../exploration/EXP-020-replay-calls-vs-seed-determinism-full-run.md)).
- **Provenance.** `run_metadata.json` records commit, config hash, prompt-source hash, vLLM version and the resolved
  config beside the journal.
- **Tests.** 113 Polity test files, a committed golden manifest of prompts and journals, CI green on the `polity` tip.
- **Statistics.** Paired contrasts, bootstrap intervals, repeat-divergence and fallback flags, trajectory metrics,
  the divergence test and the catalogue exist and are tested.

## 2. Weak points, most blocking first

| # | Weak point | Evidence | Why it matters |
|---|---|---|---|
| 1 | **The rule arm and the model arm are not the same society.** `--engine deterministic` also switches off the president agent, nominees, amendments and their stakes, forum, leader coalitions, party moves and founding, stance shifts, regime acts and campaign salience, and uses another turnout cost (0.02 against 0.04 in the scenario profile; 0 against 0.04 in the exploration profile). | `profiles.py`, `exploration_config` and `scenario_config`: each mechanism is `config.llm.enabled`; `flagship_config` sets `LLM_TURNOUT_COST` only on the LLM engine | A difference between the arms cannot be attributed to the model. The catalogue's society has no forum and no party founding. |
| 2 | **The model arm of the scenario profile has never run.** | plan-scenarios-v1 step 2: "no server was up"; no recorded run | No timing, fallback rate or smoke test for the arm the experiments need. |
| 3 | **Streams described as independent are identical.** Population, parties, social graph, rupture, events, sortition, dynamics, regime and campaign are all `default_rng(config.run.seed)`; only the newest three use `SeedSequence([seed, k])`. Re-counted 2026-12-14: six such streams in `run_polity_simulation.py`, three `SeedSequence` ones, unchanged. | `run_polity_simulation.py` `_fresh_tick_state`; `citizen.py`, `parties.py`, `social_graph.py` | The same uniform draws feed unrelated mechanisms (a scandal and a rupture candidacy see one sequence). The effect on results is unmeasured. |
| 4 | **Profiles lived in a script and had no version.** `_scenario_config` changed twice in the days after it shipped (ADR-038, ADR-039). | catalogue results: sweeps 1–4 are reproducible only at the commits they ran on | Two sweeps could not be told apart from their run directories. **Fixed by A2.** |
| 5 | **Labels and parameters were tuned on the data they label.** ADR-037's threshold is "a round fraction picked knowing the old distribution"; ADR-038's weight came from a table that also showed archetypes. | ADR-037, ADR-038, catalogue results | A typology read from the data that shaped it overstates how well it separates runs. |
| 6 | **The model arm's noise floor is unknown at trajectory level.** The server flips about 10% of answers between identical repeats at temperature 0. | OBS-054 (the 2048 arm's two repeats flip on 10.4% of units) | Only replay is reproducible, not the seed. How far two repeats of one seed drift apart is the yardstick for any effect. |
| 7 | **Maintainability, not blocking.** `llm_behavior_engine.py` is 5,499 lines and `run_polity_simulation.py` 3,581; `scripts/` holds 123 scripts and 88 result files; the list of decision types flagged unverified in digests is a two-item tuple (`viz_export.py`) shorter than [fit-for-inference](fit-for-inference.md). | line counts | Slows review. Splitting the files is deferred until after the tests: it adds risk and no validity. |

## 3. Plan

| Step | What | Done when | State |
|---|---|---|---|
| A1 | Give every concern its own `SeedSequence([seed, k])` stream | Golden manifest, explorer fixture and other seeded fixtures regenerated and explained (`scripts/oracle_diff_report.py`); sweep 5 re-run still shows four archetypes at 5% | To do. Changes every journal, so it needs the sweep re-run (8 minutes of CPU) |
| A2 | Name and version the profiles; record them in every run | A run directory alone says which profile version it ran; a profile cannot change without a version bump | **Merged** (#1179; below); the first build, on `run_profiles.py`, was dropped when #1089 moved the profiles into `profiles.py` |
| B1 | Make "who plays the agents" one config axis (model, rule, off), separate from which mechanisms are on; the same turnout cost in both arms | Two arms differ in that axis only, checked by a test on the two resolved configs | To do. Needs a decision, below |
| B2 | Commit a short recorded model run and replay it in CI | The model arm of the scenario profile is tested end to end without a GPU | To do. The recording needs one GPU run |
| C1 | One rented-pod seed, 8 years, 100 citizens, scenario profile | Time, calls and fallback rate per decision type recorded; CPU replay byte-identical | To do. About an hour rented ([plan-rented-gpu-runs](plan-rented-gpu-runs.md)) |
| C2 | The same seed three times on the model arm | Distance between repeats is known against distance between seeds | To do. Three GPU runs |
| D | Freeze the archetype version, the band, the primary outcome (the continuous trajectory distance), unused seeds and the stop rule | Pre-registration committed before the first test run | To do |

**Order.** A1 and A2 first, because they change what every later run records or draws. B1 before C1, so the first
model run is of the final arm. D last, after C2 has said how large an effect must be.

**Decision for B1 (open).** The president and the coalition already have rule counterparts; the forum and amendments
have none. Recommended: run those two as "off" in both arms at first and vary one tier at a time, rather than
inventing rules for them now.

## 4. A2, as built

#1089 (`refactor/polity-profiles`) had already moved the profiles out of `scripts/run_polity_flagship.py` into
`api/domain/polity/profiles.py`, which fixes the "lived in a script" half of weak point 4. A2 adds what was still
missing, on top of that module and without a second one:

- `PROFILE_VERSIONS` and `apply_profile` in `profiles.py`. `flagship_config` stamps the config through
  `apply_profile`; the flagship base stays in `flagship_config`, and the flagship profile *is* that base.
- `run.profile` and `run.profile_version` on `RunConfig` (`custom` and 0 for a config built by hand), so they reach
  `config.json`, `run_metadata.json` (also as `profile` and `profile_version` in its run shape) and the resume hash.
  A `custom` config hashes exactly as before, so the committed explorer fixture stays valid (tested against the
  old recipe). A run built by the runner is stamped, so one begun before this change cannot be resumed after it:
  finish or restart it on its own commit.
- `api/tests/golden/polity_profiles.json` holds one hash of each profile's resolved config per engine, beside its
  version. `test_polity_profiles.py` recomputes it. `scripts/gen_polity_profiles.py` refuses to write a changed
  hash under an unchanged version, so a regeneration cannot stand in for the bump. Checked by hand on 2026-12-14:
  changing the scenario profile's economic-voting weight (0.3 to 0.31) without a bump fails the test and the
  generator refuses; the edit was then reverted.
- Versions count from this change (all 1); earlier states of the scenario profile are not numbered. The version
  names the profile at default flags: `--threshold`, `--freeze-amendments`, `--without` and the like are in
  `config_overrides`, so two runs are the same experiment only when profile, version and overrides agree.
- `/code-review high` (2026-12-14) gave eight findings. Fixed: the resume claim above (it was wrong for
  profile-built runs), the missing guard against a lowered version, the scope of the version. Left: the single
  fingerprint size (no profile branches on years, population or seats), `run.profile` repeated in
  `config_overrides` (`run.seed` and `run.duration_years` already are), the two parallel dicts (a test ties them),
  computing the fingerprints twice (under a second), and a YAML default moving every hash (it does change every
  resolved config).
- `scripts/engine_atlas/content.json`: one reference moved by five lines (`--relocate`), nothing else.

## Not verified

- Weak points 1–3 and 7 come from reading the code, not from a run. The effect of weak point 3 is unmeasured.
- The model arm (weak point 2) was not run, here or by A2.
- Polity, atlas, checkpoint and config-hash tests on the A2 branch: 2,386 passed, 46 skipped, 2 failed. One is
  `test_polity_explorer_hardening` (file vanishes), which the 2026-11-10 notes already had failing on the base; I did
  not re-run it on the base this time. The other, the atlas line check, was mine and is fixed. `test_schema_contract.py`
  could not be collected here (`schemathesis` is missing). `mypy api/` shows 7 errors in 2 files, the same 7 on the
  base. CI is the only check of the rest.
