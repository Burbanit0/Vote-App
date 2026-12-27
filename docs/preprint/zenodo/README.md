# Polity: three 30-year runs of a simulated democracy (September 2026)

This file goes at the root of the Zenodo archive.

## Dated note, 2026-12-27: these data predate the agent mechanisms

The three runs were made on **26 and 27 September 2026** (UTC). Polity's agent mechanisms were
first added to the code on **28 September 2026**, after all three. These runs therefore contain
none of them: no agent played one at a time (president, party leaders, chosen citizens), no forum
and no change of opinion through one, no founding or joining of parties, no coalition talks between leaders, no
amendable constitution or referendum, no citizens who give up, no president who refuses to leave,
no campaigning by agents (ADR-014 to ADR-023 in the repository's `docs/adr/`). Nor do they contain anything
of ADR-024 and later (from 10 October 2026).

Here the model answers the nine batched decisions of the earlier design. Do not read these runs as
a picture of Polity today.

## The runs

500 citizens, 30 simulated years (120 ticks), a 75-seat sortition chamber; events and the social
graph on; legislation, emotions and opinion dynamics off; a population that does not turn over.
Model `Qwen/Qwen3-8B-AWQ` (revision `4da05a8edb55c6046cce958586c33b61da07bb79`) with the EAGLE-3
speculator `RedHatAI/Qwen3-8B-Thinking-speculator.eagle3` (revision
`7073be9cfb319c1cbf84d3f4c7592ee9fcdc31a5`), served by
`vllm/vllm-openai@sha256:8a69ffad015f138d7170c4ddc429e230a3bc1c1719f67e14324749df200a4b90`
(0.30.0) on one 16 GB GPU, in the "relaxed" reproducibility mode: a new live run need not give the
same answers.

| Folder | Seed | Code commit | Started (UTC) |
|---|---|---|---|
| `full-30y-p500-seed1-20260926` | 1 | `cca7d12a` | 2026-09-27 00:00 |
| `full-30y-p500-seed2-20260926` | 2 | `cca7d12a` | 2026-09-27 01:59 |
| `full-30y-p500-seed42-20260926` | 42 | `e362f4d3` | 2026-09-26 19:45 |

Code: https://github.com/Burbanit0/Vote-App (MIT).

## Files of each run

In the folder itself: `config.json`, `metrics.json`, `replays.log` (answers rejected and asked
again). In `run/<run id>/`:

| File | Content |
|---|---|
| `events.jsonl`, `events.duckdb` | the journal: one line per event (a decision, an election, a petition...), with its citizen and tick |
| `snapshots.jsonl` | the population over time |
| `llm_calls.jsonl`, `llm_prompts.jsonl` | every model call: answer, reasoning, token counts; the prompts |
| `run_metadata.json`, `config.json` | code commit, server, model, settings |
| `digest.json`, `digest.jsonl`, `viz_export.json` | summaries |
| `checkpoint.json`, `progress.json`, `llm_calls_summary.json` | state and counters at the end |

`SHA256SUMS`, at the root, covers every file. The citizens are synthetic: no personal data. Local
folder paths were shortened in `config.json`, `run_metadata.json` and `digest.json(l)`; nothing
else was edited.

## Known limits

Recorded in `docs/plan/polity/observations.md` of the repository. In particular:

- **The model's ballots are an uncounted 10% sample, and often wrong.** Counted ballots come from
  a utility rule. In the sample, the answers whose reasoning was cut at the 2,048-token budget
  voted blank against the prompt's own rule for 47 to 54% of voters (OBS-023, OBS-054). Do not use
  them as the electorate's behaviour.
- `representative_response` and `coalition_decision` answer almost the same whatever the input
  (OBS-007).
- **Some answers are a rule's, not the model's** (`llm_fallback` in the event). Mostly the chamber:
  6 to 7% of its deliberations, a rejected batch of five not being asked again (OBS-021). Also a few
  ballots and reactions (OBS-024, OBS-025) and president's responses.
- Some positioning calls hit the token limit (OBS-022).
- Recalls follow the rule of the time: pressure alone could remove a president who still had a
  majority. A later option, off by default, requires a majority against (OBS-047, ADR-025).

## Licence

[OWNER: licence of the data]
