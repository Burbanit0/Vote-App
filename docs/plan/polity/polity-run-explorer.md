# The run explorer (the Vote App's Polity page)

> **status:** reference — feature documentation for /polity/explorer. (Set 2026-10-08; `docs/README.md` lists every plan.)

`/polity/explorer` replays a finished polity simulation run tick by tick. It shows:

- **Who governs, who runs, who votes and who protests**, on a map of the population.
- **The institutional timeline:** terms and events.
- **The run's curves:** legitimacy, pressure and elections.
- **One citizen's story.**

It reads a run's files and never writes to them. Nothing in it calls a model.

`/polity` itself is the public page (`voter-app/src/components/polity/live/`, `lib/polity/live.ts`).
It tells one run, a presidency at a time, from the same API: seed 2's reference run when the server
lists it, else the first run listed. The first names it gives presidents and the colours it names
parties by are invented there; the data holds numbers only. Its "public pressure" is the standing's
`ecart`. An explorer link from before the move (`/polity?run=…`) redirects to `/polity/explorer`.

## Opening a run

Unset, the API serves only the committed fixture run
(`fast_api_voter/polity_fixtures/runs/explorer-fixture`). To read real runs, name their roots:

```bash
cd fast_api_voter
POLITY_RUN_ROOTS=p500=/path/to/Vote-App-p500/fast_api_voter/scripts/seed_sweep_runs \
  uvicorn api.main:app --port 4434
cd ../voter-app && npm start        # then open http://localhost:3000/polity/explorer
```

- **Roots:** `POLITY_RUN_ROOTS` takes `label=path` pairs, separated by commas.
- **Run keys:** a run is known by a key derived from its root's label and its path inside that root. The same run has the same key on any machine that mounts it under the same label.
- **No paths leave the server:** no absolute path appears in a response.
- **When a run is listed:** it must have a journal (`events.jsonl`), a `config.json` and a census (`snapshots.jsonl`), and every file the explorer reads from it — those three plus `checkpoint.json`, `progress.json`, `run_metadata.json`, `digest.json` and `llm_calls_summary.json` — must resolve inside its root and be at most `POLITY_EXPLORER_MAX_JOURNAL_BYTES` (64 MB by default; each is read whole into memory). A run holding a file that escapes its root, by symlink or otherwise, is not listed at all, so no reader downstream has to be careful.
- **Crashed and interrupted runs** are listed too. Ticks after the last checkpoint are marked unconfirmed.
- **Caching:** the last `POLITY_EXPLORER_CACHE_RUNS` runs opened (4 by default) stay loaded. Each is reloaded when its journal changes.
- **E2E:** the e2e backend runs with `POLITY_RUN_ROOTS` unset (CLAUDE.md), so the Polity specs see exactly the fixture run.

## What a frame is, and how exact it is

A frame is the state after its tick, plus what happened in it. The API serves frames in chunks of 40 ticks.

**Per-citizen codes:**

- **Status:** elector, candidate or elected.
- **Chamber:** whether the citizen holds a sortition-chamber seat.
- **Pressure act.**
- **Ballot:** blank, for the winner, for another candidate, or none journaled.
- **Candidacy:** the furthest stage reached in the tick.

**The president:** position, pledge position, legitimacy, écart, mandate strength and lame duck. The écart is the weight of petitions and the street against them, plus the gap from the pledge when the run weighs it (`passive_erosion_weight`, 0 by default): the page calls it "public pressure".

**Replay.** `api/domain/polity/run_frames.py` replays the journal between the yearly censuses. Each event is applied the way `run_polity_simulation` applied the decision it records, and each year restarts from its census.

**The oracle** (`api/tests/polity_explorer_fixtures.replay_mismatches`) replays whole runs without that restart. It requires every census and the final checkpoint to come out exactly: roles, offices, pledges, revealed positions, chamber seats. It holds on:

- invalidated elections with reruns;
- staggered campaigns with recalls;
- the audited utility vote;
- the deterministic engine;
- opinion dynamics;
- p500 seeds 1 and 2.

**What is not exact:**

- **Dynamic runs:** with opinion dynamics, views move every tick but only the census records them. Citizens therefore move once a year on the map. A standing candidate's pledge between two censuses is placed at their view from the last census. The president's pledge comes whole from the journal, and it is the only pledge the map draws.
- **Ballots:** the vote lens shows what was journaled.
  - *All ballots:* LLM vote mode, and older runs.
  - *Audit sample:* S4.1's utility vote journals only the 10% audit sample.
  - *None:* the deterministic engine journals no ballot.

  The page says which case applies, and so does every election's blank share, which names its source.
- **Why people stayed home:** journaled since 2026-12-26 (#1301), shown beside each election's turnout as shares of the population. A run from before it says "unavailable".

## The map

**Factor-structure populations** use their two latent factors directly:

- **Citizens** sit at their factors, redrawn from the seed and checked against the tick-0 census.
- **Pledges, drift and party platforms** are placed by least squares in logit space against the same loadings.
- **Axes** read "Latent axis 1/2", with the issues loading most on each. The axes have no economic or societal names.

**Other populations** fall back to the census's first two principal components, as does a population whose redrawn structure doesn't reproduce the census.

**Drawing (ADR-013):** citizens are drawn on a canvas. Parties, the president, the selection and the axes are SVG over it. The tests check the scene and a recording context, not pixels.

## The record: what was said and done

`?view=record` replaces the player with a reading of the run (`&entry=` names the entry open). `api/domain/polity/run_record.py`
builds it from the journal and `GET /runs/{run_key}/record` serves it whole.

- **An entry gathers its events.** A bill's proposal, readings, chamber review and fate are one entry; an amendment's proposal,
  every member's ballot and its result are another. The others are elections (with the
  poll the nominees read), new assemblies, scandals, economic shocks, pledges, speeches, coalition talks, petitions, confidence
  votes, recalls, forum posts, citizens' turns, private messages and newspaper stories.
- **A link is something the journal records:** the same turn, an issue in the pledge, the last law on the same issue, the
  coalition in force, the petition a vote answers, the bill a story is about. It never says that one entry caused the other, and the page says so.
- **Texts exist only where a model spoke.** A rule run shows its decisions and says that nobody speaks. A law has no written
  text in any run, only the issues it moves.
- **Issues have names only where an agent plays:** its prompts name them (`agents.ISSUES`). Elsewhere they are numbers
  (`issues_named`).
- **A petition lapses** when the president it targets is recalled or a new mandate begins, since the kernel drops it then.
- **The pledge-gap lane** (the press's) appears only when the run journals `press_story`, which holds a gap and a readership, no headline.
- **The newspaper lane** appears only when the run journals a story: `press_news` (an editor, `vote.press_editor`) or
  `press_chosen` (`vote.press_journalist`). An entry shows the headline a model wrote, the story's topic, issues and date,
  who reads the paper, and the readers it moved toward its bill. That last number is the only reaction the journal holds,
  and only the first time a bill runs: what readers then think of the president is applied but not journaled per story.
- **Exported runs:** `scripts/export_polity_runs.py` writes the record in files of 500 entries (`record-<n>.json.gz`) and their count
  in `run.json.gz` (`record_files`).
  A copy exported before that answers 404 and the page asks for a new export.

## Measured on real runs

`fast_api_voter/scripts/check_polity_explorer_real_runs.py` reads every run under the given roots through the API and records times and sizes in `check_polity_explorer_real_runs_results.md`.

| p500 run (8 years) | Overview, cold / cached | All frames |
|---|---|---|
| seed 1 | 0.11 s / 5 ms | 210 KB |
| seed 2 | 0.10 s / 5 ms | 209 KB |
| seed 42 (crashed at tick 13) | 0.05 s / 5 ms | 89 KB, one tick unconfirmed |

The plan's budgets are 1.5 s cold, 50 ms cached and 400 KB of frames.

## Maintaining it

- **The fixture run:** regenerate with `python scripts/gen_polity_explorer_fixture.py` from `fast_api_voter/`.
  - **Manifest:** `MANIFEST.json` records each file's sha256 and the config hash. `test_polity_explorer_fixture.py` fails if the files, the config or the replay drift.
  - **Not regenerated in CI:** floats can differ in the last bits across BLAS builds, so regenerating is a reviewed change.
- **Screenshot baselines:** they come from the pinned Playwright image. A change to the page updates `surface-polity`, and a change to the map updates `polity-map-election`.
  1. Dispatch `e2e.yml` on the branch (`gh workflow run e2e.yml --ref <branch>`).
  2. Take the actual screenshots from its `playwright-report-visual` artifact.
  3. Check the diff against the change before committing them.
- **Pseudo-locale:** the sweep names the elements that overflow. Two WebKit-only overflows were found while building the page:
  - the React Query Devtools toggle, now kept out of automated browsers;
  - an option wider than its `<select>`, which WebKit counts into the page's scrollable width. The run picker's label clips horizontal overflow for that reason.

## Known limits

- **`GET /runs` is not paginated, and it re-walks every root on each request.** Each run costs a
  directory scan and its registry row (five small JSON reads and the journal's last 64 KB): measured
  at about 1 ms per run, so 100 runs answer in roughly 0.1 s and a root of a few thousand runs would
  take seconds. The three single-run routes pay only the scan, not the rows. Roots are a deliberate
  opt-in for a handful of batches; a root large enough for this to matter wants pagination and a
  cached scan, which v1 does not have.
- **The cache bounds runs, not bytes.** `POLITY_EXPLORER_CACHE_RUNS` counts runs, and a loaded run
  holds several times its journal in memory, so a large `POLITY_EXPLORER_MAX_JOURNAL_BYTES` and a
  large cache multiply. The defaults (4 runs, 64 MB) are sized for the p500 batch.

## Not in v1

- **Live runs:** following a run while it is still running.
- **Comparison:** comparing several runs side by side.
