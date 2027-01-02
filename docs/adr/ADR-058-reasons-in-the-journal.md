# ADR-058: the journal can say what each choice was made from

**Status**: Accepted (built, off by default)
**Date**: 2027-01-01
**Context**: the atlas's Flow page (ADR-054) shows what a run journaled and recomputes nothing with the engine's
rules. A rule run journals outcomes only, so the page cannot say why a citizen woke, stayed home or voted as they did.
PR #1368 listed the seven decision points whose inputs are missing.

## Decision

The owner's line, go given 2026-12-31 and confirmed 2027-01-01: "Record in the journal why each choice was made, for
the Atlas page, off by default: all seven decision points listed in PR 1368."

A setting, `journal.reasons` (`run_polity_flagship.py --reasons`), off in the base file and in every profile. It records
only. The numbers come from the code that decided with them, not from a second computation in the journal's layer.

| Fork | Where | What |
|---|---|---|
| Wake up? | new event `wake_check`, one per president per tick | every citizen's `distance`, `base`, `threshold`; `moved`, what each term (`mandate`, `election`, `events`, `contacts`, `emotions`) added to the factor on `base`; `woken` |
| Too far to accept? | `wake_check` | `limit` (the citizen's blank threshold) and anger's `scale` on it, for those the rule decided for |
| Can they sign? | `wake_check` | `no_sign` and `no_launch`: the woken citizens, grouped by reason (`disengaged`, `exited`, `no_petition`, `closed`, `already_signed`; `open`, `cooldown`, `barred`) |
| Keep the president? | `confidence_vote_result.why` | who voted `keep` and `remove`; in neither, no ballot |
| Election | `why` on `elected`, `election_no_winner`, `election_invalidated` | `candidates`; each citizen's `ballot` (-1 is the Blank), `limit`, `distance` and `score` per candidate; `home` by reason (`disengaged`, `exited`, `away`, `indifferent`); `returned` (ADR-051); `runoff` finalists and choices; tie `lot` |
| Party votes on bills | `why` on `bill_voted`, `budget_voted` | each seated party's distance to the policy in force and to the bill's, and why it voted so (`closer`, `agreement`, `discipline`, `not_closer`) |
| Chamber review | `why` on `bill_reviewed` | each member's vote and two distances |

Columns are indexed by `citizen_id`, with `null` for who has no value (the president; `limit` and `scale` for who was
not woken). To save room, each term of `moved`, and `scale`, is a single number instead of a column when every citizen
who has one shares it: a reader takes both shapes. Floats are rounded to 4 places, so a reader takes an outcome from its own key
(`woken`, `ballot`, `yes_parties`) and not by comparing two rounded numbers.

`score` is not in PR #1368's list: a rule voter ranks by score, which is distance plus the partisan, retrospective and
newcomer terms, so distance alone would not say why.

`wake_check` carries `holder` and no `citizen_id`: the gate is the whole population's, not an act in the president's
record. The per-citizen `why` is left out of the run digest. Agents are not shown it: their memory lists a public
event's short fields only.

## Not recorded

- A ballot a model cast has no `distance` or `score`, and a pressure act a model chose has no `limit`: neither was
  computed from them. Their reason is the model's own `motif`.
- Who stays home for having given up or being away has no `distance`: the candidates were not weighed.
- A recorded model run cannot be replayed (`--replay-calls-from`) with `--reasons` added or removed: the replay asks
  for the same config hash. The setting changes no request, so this could be lifted.
- The atlas's Flow page shows them (UI-8), except a budget's votes: it draws no card for a budget.
- The polls, legislative elections, amendment votes and referendums are not among the seven.
- A `--resume` of a run started with `--reasons` needs the flag again (the setting is in the config hash while it is on,
  and absent from it while it is off).

## Effect

With the setting off, a run is what it was: on eight 30-year rule runs (`scenario` seeds 42, 1, 2, 3, `exploration`,
`flagship` and `scenario --compare` at 100 citizens, `scenario` at 500), `events.jsonl` and `snapshots.jsonl` are byte
for byte those of the code before. With it on, the journal is the same once the `wake_check` lines and the `why` keys
are removed and the event ids closed up; snapshots are the same.

Size of `events.jsonl` with the runner's default run id (every line carries the id, so it moves the "Off" column):

| Run | Off | On | Added |
|---|---|---|---|
| `scenario`, 100 citizens, seeds 42, 1, 2, 3 | 1.29 to 2.11 MB | 2.11 to 2.97 MB | 0.79 to 0.86 MB (+41 to +64%) |
| `exploration`, `flagship`, 100 citizens | 0.92, 0.96 MB | 1.58, 1.77 MB | 0.66, 0.81 MB (+71, +84%) |
| `scenario --compare`, 100 citizens, seed 42 | 1.16 MB | 1.91 MB | 0.75 MB (+64%) |
| `scenario`, 500 citizens, seed 42 | 4.98 MB | 9.14 MB | 4.16 MB (+83%) |

The estimate was about 500 KB at 100 citizens and 2.5 MB at 500. The seed 42 run adds 820 KB: 614 KB of `wake_check`
(estimated 395), 121 KB of elections (55, and `score` was not counted), 85 KB for bills, budgets, the chamber and the
confidence vote (25, of which the chamber's review is the most). The owner accepted the overrun on 2027-01-01 on a
figure of 760 KB, which left the chamber's review out.

## Alternatives set aside

- **Recomputing in the page**: a second copy of the engine's rules, which would drift.
- **A smaller file** (`base` and `limit` once per citizen, not once per tick; or a side file): about a quarter smaller at
  most for the first, and a reader would have to join. To do if the size matters.
