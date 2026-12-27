# Publication checklist: the Zenodo archive and the arXiv preprint

Stage 5 of [`polity-state-2026-11.md`](../plan/polity/polity-state-2026-11.md) and W2.5 of
[`PLAN_BEYOND_CI.md`](../plan/PLAN_BEYOND_CI.md). State on **2026-12-27: nothing is uploaded or
submitted.**

**Dated note, to keep with anything published:** the archived runs (26-27 September 2026) predate
Polity's agent mechanisms (ADR-014 to ADR-023, from 28 September). The preprint's September
measurements predate them too; its threshold probe (9-10 October) asks an agent's forum turn. The
preprint does **not** use the three archived runs: they are two separate publications.

"Executor" means an agent can do it when you ask. Everything that names you, or leaves the machine,
is yours.

## 0. Decide first (owner)

| # | Decision | Suggested |
|---|---|---|
| D1 | Author name, affiliation, e-mail, for the preprint and the Zenodo creator field (`CITATION.cff` has only the alias) | |
| D2 | The disclosure of AI assistance (`main.tex`, section *Disclosure*) | |
| D3 | Licence of the data (the code is MIT, a software licence) | CC BY 4.0 |
| D4 | Shorten the local paths in the archive (15 files hold `/home/<user>/Documents/Dev/...`) | yes (step 2 does it) |
| D5 | Two statements of the preprint that are now too broad (below) | amend both |

**D5.** The draft was written on 10 October; OBS-054 (21 October) found that the 8B, cut at its
thinking budget on live prompts, often blanks against the prompt's own rule.

- *What changed in practice:* "**Validated, at the bar:** the ballot, on first-choice agreement."
  Proposed: "**Validated, at the bar, on the frozen case bank only:** the ballot, on first-choice
  agreement. A later audit of live prompts, where the thinking budget cuts most answers, found far
  lower agreement."
- *Limitations:* "The blank vote tracks its rule". Proposed: "On the clear-cut voters tested here,
  the blank vote tracks its rule (a later audit of live prompts found that it often does not when
  the reasoning is cut at its budget)".

## A. Zenodo (first, so that its DOI exists before the preprint)

| # | Step | Ready | Missing | Who |
|---|---|---|---|---|
| 1 | Check the three runs are intact | 48 files, 212 MB, in `/data/polity-runs/full/`; [`zenodo/SHA256SUMS.originals`](zenodo/SHA256SUMS.originals) | | executor |
| 2 | Build the archive (below) | [`zenodo/README.md`](zenodo/README.md), which carries the dated note; a trial gave a 30 MB zip | D3 and D4; write the licence in the README | executor |
| 3 | New upload on zenodo.org, reserve the DOI, attach the zip and the README, fill the metadata (below) | the text | an account; D1 | owner |
| 4 | Publish. **Files cannot be changed afterwards** (a correction is a new version); metadata can | | read step 3 once more | owner |
| 5 | Add the DOI to `CITATION.cff` (below), [`docs/runs/README.md`](../runs/README.md) and `docs/STATUS.md` | | the DOI | executor (PR) |

**Step 2.** From the root of the repository. Paste the whole block: it runs in its own `bash` and
stops at the first failure, so nothing is edited outside the copy.

```bash
bash <<'EOF'
set -euo pipefail
REPO=$PWD
OUT=$HOME/polity-zenodo
SHORTEN=yes   # D4: "no" keeps the local paths; then also drop the README's sentence on them
STAGE=$OUT/polity-full-runs
if grep -n 'OWNER' "$REPO/docs/preprint/zenodo/README.md"; then echo 'D3: write the licence first'; exit 1; fi
mkdir -p "$OUT"
mkdir "$STAGE"   # fails if a previous attempt is still there
cd /data/polity-runs/full
sha256sum -c --quiet "$REPO/docs/preprint/zenodo/SHA256SUMS.originals"   # step 1
cp -r full-30y-p500-seed{1,2,42}-20260926 "$STAGE/"                       # not the server logs beside them
cp "$REPO/docs/preprint/zenodo/README.md" "$STAGE/"
cd "$STAGE"
if [ "$SHORTEN" = yes ]; then
  grep -rlE '/home/' --include='*.json' --include='*.jsonl' . | xargs sed -i -E 's#/home/[^/"]+/Documents/Dev/##g'
  if grep -rlE '/home/[a-z]' .; then echo 'paths left in the files above'; exit 1; fi
fi
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
cd "$OUT" && zip -qr polity-full-runs.zip polity-full-runs && sha256sum polity-full-runs.zip
EOF
```

**Metadata for step 3.**

| Field | Value |
|---|---|
| Resource type | Dataset |
| Title | Polity: three 30-year runs of a simulated democracy with a language model (September 2026) |
| Creators | D1 |
| Description | the README's dated note, then its "The runs" and "Known limits" sections |
| Licence | D3 |
| Version | 1 |
| Keywords | agent-based simulation; large language models; social choice; electoral systems |
| Related works | `https://github.com/Burbanit0/Vote-App`, "is supplement to", software |

The model is Qwen3-8B (Apache 2.0); its answers are in the call logs.

**Step 5**, in `CITATION.cff`:

```yaml
identifiers:
  - type: doi
    value: 10.5281/zenodo.NNNNNNN
    description: "Three 30-year Polity runs (September 2026)"
```

## B. The preprint on arXiv

| # | Step | Ready | Missing | Who |
|---|---|---|---|---|
| 6 | An arXiv account, and the endorsement for cs.MA if arXiv asks for one. Start early: it can take days | | | owner |
| 7 | In `main.tex`: the author line, the disclosure, D5, and a fixed date instead of `\today` | draft, 17 references, data note | D1, D2, D5 | owner decides, executor can type |
| 8 | Build and read the PDF (command in [`README.md`](README.md)) | builds: 12 pages, no undefined reference, no overfull box | a last read after step 7 | executor, then owner |
| 9 | Package: from `docs/preprint/`, after the build, `tar -czf arxiv.tar.gz main.tex references.bib main.bbl` | | step 8 | executor |
| 10 | Submit: primary cs.MA, cross-list cs.CL, pick a licence; check arXiv's own PDF | | | owner |
| 11 | Add the arXiv id to the Zenodo record's related works and to `CITATION.cff` | | the id | owner, executor (PR) |

Citing the Zenodo DOI in the preprint is optional: its numbers come from the results files in the
repository, not from these runs.

## Not part of this publication

- The [expert review packet](../research/expert-review-packet.md) (outreach, W1.4) is current:
  regenerating it on 2026-12-27 changed nothing. Sending it is yours.
- The `/polity` explorer's runs are the three rule-engine reference runs, not these. Re-exporting
  them is yours.

## Checked on 2026-12-27, and not

- **Figures.** The preprint's numbers in the abstract, its tables, its figure and its text were read
  against the results files its data section names, and the counts against OBS-007 and OBS-045: they
  match. All those files exist, at commit
  `32569b6b` and today. [`traceability.md`](../research/traceability.md) maps the voting methods to
  their theory and says nothing of these measurements.
- **Citations.** The seven DOIs and two arXiv ids of `references.bib` resolve to the titles given.
  The eight entries without either were not looked up again (they were on 2026-10-10, #913), and no
  cited work was re-read.
- **Archive.** No e-mail address, token or private path in the run folders beyond D4's (text search,
  and a query of the three DuckDB files). On a copy with the paths shortened, every JSON file parses
  and the three run stories pass `check_timeline_claims.py` (0 contradicted anchors). The call logs'
  text was searched, not read.
- **Not checked:** that the code at `cca7d12a` still replays the runs from the call logs; arXiv's
  compiler; Zenodo's form.
