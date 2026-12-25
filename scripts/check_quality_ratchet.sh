#!/usr/bin/env bash
# scripts/check_quality_ratchet.sh — the code-quality debt may shrink, never grow.
#
# vulture, radon, knip, jscpd and the others never fail on their own findings.
# That was the right call when they were added (the repo had never done a cleanup
# pass), but a signal that can never fail is a signal nobody reads — it decays
# into decoration, which is how the e2e suite rotted for two months.
#
# The middle ground is a ratchet: record today's counts, then fail only when a
# count INCREASES. Existing debt is grandfathered, new debt is not. The tools are
# run from here (--measure), so CI and a local run measure the same way.
#
# It also fails when a count DROPS, on purpose: a baseline that only a human
# remembers to lower never gets lowered, and the ratchet loosens by one finding
# every time someone cleans up. `--lower` measures and rewrites the file for you,
# so the fix is one command, not a hand-edited JSON.
#
# Usage:
#   ./scripts/check_quality_ratchet.sh --measure  # run the tools, then check (CI)
#   ./scripts/check_quality_ratchet.sh --lower    # run the tools, then lower the baseline;
#                                                 # writes nothing if any count rose
#   ./scripts/check_quality_ratchet.sh            # check the reports already there
#   ./scripts/check_quality_ratchet.sh --update   # accept the reports' counts, higher ones included
#
# Measuring needs Python 3.14 with requirements-dev.lock.txt installed (PYTHON=<path> to
# point at it) and voter-app's node_modules (`npm ci`).
#
# MEASURE THE BASELINE ON AN UP-TO-DATE BRANCH. CI runs these tools on the
# PR's merge result, so a branch cut before someone else's merge produces
# counts CI will not reproduce. The first version of this file was measured on a
# branch one merge behind and disagreed with CI by exactly one finding — the new
# file the missing merge had added. Merge polity before --lower.
#
# Reads, relative to the repo root (written by --measure):
#   fast_api_voter/vulture.txt  fast_api_voter/radon.txt  fast_api_voter/deptry.txt
#   voter-app/knip.txt          jscpd.txt          voter-app/sonarjs.txt
#   fast_api_voter/mypy-scripts.txt (strict mypy over fast_api_voter/scripts/*.py, top level only)

set -euo pipefail

# The report prints ✅/🔴/🟢. Python defaults its stdout encoding to the console
# codepage, which is cp1252 under Git Bash on Windows — every run there died on a
# UnicodeEncodeError instead of reporting. Linux CI never saw it.
export PYTHONIOENCODING=utf-8

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &>/dev/null && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

BASELINE=".github/quality-baseline.json"
PYTHON=${PYTHON:-python}
MEASURE=0 LOWER=0 UPDATE=0
case "${1:-}" in
  "") ;;
  --measure) MEASURE=1 ;;
  # Never from reports left by an earlier run: lowering measures first.
  --lower) MEASURE=1 LOWER=1 ;;
  --update) UPDATE=1 ;;
  *) echo "usage: $0 [--measure|--lower|--update]" >&2; exit 2 ;;
esac

# run <report> <dir> <exit codes meaning "it ran"> <command...>
# A tool that did not run leaves an empty report, which counts as 0: a fall in debt that
# --lower would write down. So stop on any other exit code, and on a non-zero one with
# nothing on stdout (Node's uncaught errors exit 1, like findings do).
run() {
  local report="$REPO_ROOT/$1" dir="$2" ok="$3" rc=0
  shift 3
  echo "── $(basename "$report")"
  (cd "$dir" && "$@") | tee "$report" || rc=${PIPESTATUS[0]}
  [[ " $ok " == *" $rc "* && ($rc -eq 0 || -s $report) ]] || {
    echo "🔴 '$*' exited $rc: it did not measure anything. Nothing was compared or written." >&2
    exit 1
  }
}

measure() {
  # run() changes directory: a relative PYTHON would stop resolving.
  PYTHON=$("$PYTHON" -c 'import sys; print(sys.executable)')
  # Another Python or another tool version gives other counts than CI's.
  "$PYTHON" - <<'PY'
import importlib.metadata as md, json, re, sys

lock = open("fast_api_voter/requirements-dev.lock.txt", encoding="utf-8").read()
wrong = [] if sys.version_info[:2] == (3, 14) else [f"Python {sys.version.split()[0]} (CI: 3.14)"]
for name in ("vulture", "radon", "deptry", "mypy"):
    want = re.search(rf"^{name}==([^\s;\\]+)", lock, re.M).group(1)
    try:
        have = md.version(name)
    except md.PackageNotFoundError:
        have = "not installed"
    if have != want:
        wrong.append(f"{name} {have} (lock: {want})")
npm = json.load(open("voter-app/package-lock.json", encoding="utf-8"))["packages"]
for name in ("knip", "eslint", "eslint-plugin-sonarjs"):
    want = npm[f"node_modules/{name}"]["version"]
    try:
        with open(f"voter-app/node_modules/{name}/package.json", encoding="utf-8") as f:
            have = json.load(f)["version"]
    except FileNotFoundError:
        have = "not installed"
    if have != want:
        wrong.append(f"{name} {have} (lock: {want})")
if wrong:
    sys.exit("🔴 Not CI's tools: " + ", ".join(wrong) + ".\n   Install fast_api_voter/requirements-dev.lock.txt "
             "in a Python 3.14 environment, pass PYTHON=<its python>, and run `npm ci` in voter-app/.")
PY
  run fast_api_voter/vulture.txt fast_api_voter "0 3" "$PYTHON" -m vulture api/ .vulture_whitelist.py --config pyproject.toml
  run fast_api_voter/radon.txt fast_api_voter "0" "$PYTHON" -m radon cc api/ -e "api/tests/*" -n C -s
  # deptry reports on stderr.
  run fast_api_voter/deptry.txt fast_api_voter "0 1" bash -c '"$0" -m deptry . 2>&1' "$PYTHON"
  # fast_api_voter/scripts, outside the mypy gate on api/, under the same strict mypy.ini.
  # --explicit-package-bases: two scripts import `scripts.run_polity_flagship`, which mypy
  # otherwise sees twice and stops at.
  run fast_api_voter/mypy-scripts.txt fast_api_voter "0 1" bash -c '"$0" -m mypy scripts/*.py --config-file mypy.ini --follow-imports=silent --explicit-package-bases' "$PYTHON"
  run voter-app/knip.txt voter-app "0 1" ./node_modules/.bin/knip --no-progress
  # eslint-plugin-sonarjs's full ruleset, which the blocking eslint.config.js does not run.
  run voter-app/sonarjs.txt voter-app "0 1" ./node_modules/.bin/eslint -c eslint.sonarjs.config.js . --ext .js,.jsx,.ts,.tsx
  run jscpd.txt . "0" npx --yes jscpd@5.4.0 --config .jscpd.json fast_api_voter/api voter-app/src
}

[[ $MEASURE -eq 1 ]] && measure

# jscpd and knip colourise their output even when piped; the counts live inside
# the escape sequences, so strip them before matching.
# $'…' hands sed a literal escape character: not every sed reads \x1B.
strip_ansi() { sed -E $'s/\x1B\\[[0-9;]*[mGKHF]//g'; }

# A missing file means the tool's step never ran (a broken install, a renamed
# path). Counting that as "0 findings" would let the ratchet pass green while
# measuring nothing at all — the failure mode this script exists to prevent.
require() {
  [[ -f "$1" ]] || {
    echo "🔴 $1 is missing — the code-quality job did not produce it." >&2
    echo "   Refusing to report a passing ratchet on absent data." >&2
    exit 1
  }
}

require fast_api_voter/vulture.txt
require fast_api_voter/radon.txt
require fast_api_voter/deptry.txt
require voter-app/knip.txt
require jscpd.txt
require voter-app/sonarjs.txt
require fast_api_voter/mypy-scripts.txt

# vulture: one finding per line.
vulture=$(strip_ansi < fast_api_voter/vulture.txt | grep -cve '^[[:space:]]*$' || true)

# radon (`cc -n C`): indented entries like "    F 34:0 _generate_rows - D (21)".
# The bare filename headers between them are not findings.
radon=$(strip_ansi < fast_api_voter/radon.txt | grep -cE '^[[:space:]]+[CMF] [0-9]+:[0-9]+ ' || true)

# deptry: one finding per line, each carrying exactly one DEPnnn code (the
# closing "Found N dependency issues." summary line has none, so it's never
# double-counted).
deptry=$(strip_ansi < fast_api_voter/deptry.txt | grep -cE 'DEP[0-9]{3}' || true)
# A crash exits 1 like a finding does, and an empty report would read as 0.
grep -qE 'No dependency issues found|Found [0-9]+ dependency issue' fast_api_voter/deptry.txt || {
  echo "🔴 fast_api_voter/deptry.txt has no deptry summary line — nothing was checked." >&2
  exit 1
}

# knip: sum its own section counts ("Unused exports (47)") rather than counting
# entry lines — the entry format changes between knip versions, the headers don't.
knip=$(strip_ansi < voter-app/knip.txt \
  | { grep -oE '^[A-Za-z].*\(([0-9]+)\)$' || true; } \
  | sed -E 's/.*\(([0-9]+)\)$/\1/' \
  | awk '{s+=$1} END {print s+0}')

# jscpd: its own summary line, "Found 49 clones."
jscpd=$(strip_ansi < jscpd.txt | sed -nE 's/^Found ([0-9]+) clones\..*/\1/p' | tail -1)
[[ -n "$jscpd" ]] || {
  echo "🔴 jscpd.txt has no \"Found N clones\" line — nothing was checked." >&2
  exit 1
}

# eslint-plugin-sonarjs (informational overlay, `npx eslint -c
# eslint.sonarjs.config.js` — none of its rules run in the blocking
# eslint.config.js, see that file's own comment): ESLint's stylish formatter
# prints its own summary line, "✖ 288 problems (...)", but drops the trailing
# "s" at exactly 1 ("✖ 1 problem (...)", confirmed against the formatter's own
# `pluralize()`) -- `problems?` covers both. The line is omitted entirely at
# zero findings, hence the same ${var:-0} fallback as jscpd above.
sonarjs=$(strip_ansi < voter-app/sonarjs.txt | sed -nE 's/^✖ ([0-9]+) problems?.*/\1/p' | tail -1)
sonarjs=${sonarjs:-0}

# mypy over fast_api_voter/scripts/*.py: its own summary line, "Found 150 errors in
# 50 files (checked 143 source files)", or "Success: no issues found in ..." at
# zero. Anything else means mypy never got to check the files ("errors
# prevented further checking", a crash, a bad flag): no count can be read from
# that, and reading it as 0 would pass the ratchet on absent data.
mypy_out=$(strip_ansi < fast_api_voter/mypy-scripts.txt)
if mypy_scripts=$(sed -nE 's/^Found ([0-9]+) errors? in [0-9]+ files? \(checked [0-9]+ source files?\)$/\1/p' <<< "$mypy_out" | tail -1) \
    && [[ -n "$mypy_scripts" ]]; then
  :
elif grep -qE '^Success: no issues found in [0-9]+ source files?$' <<< "$mypy_out"; then
  mypy_scripts=0
else
  echo "🔴 fast_api_voter/mypy-scripts.txt has no mypy summary line — mypy did not check the scripts:" >&2
  tail -5 <<< "$mypy_out" | sed 's/^/   /' >&2
  echo "   Refusing to report a passing ratchet on absent data." >&2
  exit 1
fi

if [[ $UPDATE -eq 1 ]]; then
  "$PYTHON" -c "
import json, sys
json.dump({'vulture': $vulture, 'radon_c_plus': $radon, 'deptry': $deptry, 'knip': $knip, 'jscpd_clones': $jscpd, 'sonarjs': $sonarjs, 'mypy_scripts': $mypy_scripts},
          open('$BASELINE', 'w'), indent=2)
open('$BASELINE', 'a').write('\n')
"
  echo "✅ Baseline updated: vulture=$vulture radon=$radon deptry=$deptry knip=$knip jscpd=$jscpd sonarjs=$sonarjs mypy_scripts=$mypy_scripts"
  exit 0
fi

[[ -f "$BASELINE" ]] || {
  echo "🔴 $BASELINE is missing. Create it with: $0 --update" >&2
  exit 1
}

# One python call does the compare + the report: the exit code and the table have
# to agree, and splitting them across bash and python is how they drift apart.
"$PYTHON" - "$BASELINE" "$LOWER" "$vulture" "$radon" "$deptry" "$knip" "$jscpd" "$sonarjs" "$mypy_scripts" <<'PY'
import json, sys

baseline_path, lower, *counts = sys.argv[1:]
vulture, radon, deptry, knip, jscpd, sonarjs, mypy_scripts = (int(c) for c in counts)

with open(baseline_path) as f:
    base = json.load(f)

rows = [
    ("vulture (Python dead code)",        "vulture",      vulture),
    ("radon (functions ranked C or worse)", "radon_c_plus", radon),
    ("deptry (unused/undeclared deps)",   "deptry",       deptry),
    ("knip (TS dead code / unused deps)", "knip",         knip),
    ("jscpd (duplicate clones)",          "jscpd_clones", jscpd),
    ("sonarjs (informational overlay)",   "sonarjs",      sonarjs),
    ("mypy strict (fast_api_voter/scripts)", "mypy_scripts", mypy_scripts),
]

grown, shrunk = [], []
print(f"{'tool':<38} {'baseline':>9} {'now':>6} {'delta':>7}")
print("-" * 63)
for label, key, now in rows:
    was = base[key]
    delta = now - was
    mark = "🔴" if delta > 0 else ("🟢" if delta < 0 else "  ")
    print(f"{label:<38} {was:>9} {now:>6} {delta:>+7} {mark}")
    if delta > 0:
        grown.append((label, was, now))
    elif delta < 0:
        shrunk.append((label, was, now))
print()

if grown:
    print("🔴 Code-quality debt increased:", file=sys.stderr)
    for label, was, now in grown:
        print(f"   {label}: {was} → {now}", file=sys.stderr)
    print("", file=sys.stderr)
    print("   These tools are non-blocking on their own, but the total may not grow.", file=sys.stderr)
    print("   Fix the new findings, or — if a finding is a false positive — silence it", file=sys.stderr)
    print("   at the source (.vulture_whitelist.py, fast_api_voter/pyproject.toml's", file=sys.stderr)
    print("   [tool.deptry], voter-app/knip.json, .jscpd.json, or for sonarjs a", file=sys.stderr)
    print("   `// eslint-disable-next-line sonarjs/<rule>` comment / rule override in", file=sys.stderr)
    print("   voter-app/eslint.sonarjs.config.js) rather than raising the baseline.", file=sys.stderr)
    print("   For mypy_scripts, type the new code (cd fast_api_voter && python -m mypy", file=sys.stderr)
    print("   scripts/*.py --config-file mypy.ini --follow-imports=silent", file=sys.stderr)
    print("   --explicit-package-bases lists every error).", file=sys.stderr)
    sys.exit(1)

if shrunk and lower == "1":
    base.update({key: now for _, key, now in rows})
    with open(baseline_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(base, indent=2) + "\n")
    print(f"✅ Lowered {baseline_path}. Commit it with this change.")
    sys.exit(0)

if shrunk:
    print("🟢 Debt went down — lock it in so the ratchet cannot loosen again:", file=sys.stderr)
    for label, was, now in shrunk:
        print(f"   {label}: {was} → {now}", file=sys.stderr)
    print("", file=sys.stderr)
    print("   Run ./scripts/check_quality_ratchet.sh --lower and commit", file=sys.stderr)
    print(f"   {baseline_path} with this change.", file=sys.stderr)
    sys.exit(1)

print("✅ Code-quality debt held at the baseline.")
PY
