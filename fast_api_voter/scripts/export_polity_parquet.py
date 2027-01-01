"""Exports a finished run's LLM call cache and prompt trace to Parquet, with a manifest of what
ran under which versions (PLAN_AI_TOOLING_2026-12.md, E4). It only reads the run.

    python scripts/export_polity_parquet.py <run_dir> <out_dir>

<run_dir> is the folder holding events.jsonl; <out_dir> must not exist yet. It gets:

- llm_calls.parquet: llm_calls.jsonl, the replay cache: one row per line, same names and values
  (a field a line does not carry is NULL);
- llm_prompts.parquet, when the run kept llm_prompts.jsonl: that file's rows as they are, the
  texts ({blob, text}) and the calls pointing at them ({call_id, system, user, schema});
- manifest.json, written last: the run's code, profile, model and server versions, row counts,
  and the sha256 of every source and output.

The Parquet rows are verbatim, prompts and model reasoning included: nothing is redacted. The
manifest keeps a chosen list of run_metadata.json's fields, without server URLs, the run's output
folder, or the user name in a home directory's path.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.indexer import read_journal  # noqa: E402
from api.domain.polity.llm_call_log import CALL_LOG_FILENAME, PROMPT_LOG_FILENAME  # noqa: E402
from api.domain.polity.run_provenance import SERVER_FIELDS, git_provenance  # noqa: E402

CALL_COLUMNS = {
    "call_id": "VARCHAR", "request_sha256": "VARCHAR", "kind": "VARCHAR", "decision_type": "VARCHAR",
    "tick": "BIGINT", "unit_ids": "BIGINT[]", "attempt": "BIGINT", "think": "BOOLEAN", "max_tokens": "BIGINT",
    "temperature": "DOUBLE", "seed": "BIGINT", "extra_body": "JSON", "started_at": "DOUBLE",
    "prompt_tokens": "BIGINT", "completion_tokens": "BIGINT", "reasoning_tokens": "BIGINT",
    "cached_tokens": "BIGINT", "finish_reason": "VARCHAR", "reasoning": "VARCHAR", "content": "VARCHAR",
    "error": "VARCHAR", "latency_ms": "DOUBLE",
}
PROMPT_COLUMNS = dict.fromkeys(("blob", "text", "call_id", "system", "user", "schema"), "VARCHAR")
TABLES = {CALL_LOG_FILENAME: CALL_COLUMNS, PROMPT_LOG_FILENAME: PROMPT_COLUMNS}

# run_metadata.json's fields the manifest keeps: a list of what goes in, so a new field stays out
# until it is added here. llm_base_url and git_dirty_paths are left out on purpose.
RUN_FIELDS = (
    "run_id", "started_at", "resumed_at", "engine", "profile", "profile_version", "seed", "population_size",
    "duration_years", "total_ticks", "config_hash", "config_overrides", "git_sha", "git_branch", "git_dirty",
    "prompt_source_sha256", "llm_provider", "llm_model", "llm_reproducibility", "llm_structured_output",
    "model_profile", "llm_client_injected", *SERVER_FIELDS, "gpu_driver_version", "gpu_cuda_version",
)
_LOCAL_OVERRIDES = {"journal.output_dir", "llm.base_url"}
_HOME = re.compile(r"/(?:home|Users)/[^/\"\\]+")


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _read_object(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return loaded


def _count_rows(path: Path, columns: dict[str, str]) -> int:
    """Also refuses a field no column holds: DuckDB would drop it without a word."""
    rows = 0
    for record in read_journal(path):
        unknown = record.keys() - columns.keys()
        if unknown:
            raise SystemExit(f"{path}: field(s) this export has no column for: {sorted(unknown)}")
        rows += 1
    return rows


def _run_record(metadata: dict[str, Any]) -> dict[str, Any]:
    record = {name: metadata[name] for name in RUN_FIELDS if name in metadata}
    if "config_overrides" in record:
        record["config_overrides"] = {k: v for k, v in record["config_overrides"].items() if k not in _LOCAL_OVERRIDES}
    if "resumes" in metadata:
        record["resumes"] = [_run_record(resume) for resume in metadata["resumes"]]
    return record


def export_run(run_dir: Path, out_dir: Path) -> dict[str, Any]:
    """Writes the Parquet files and manifest.json into `out_dir`; returns the manifest."""
    progress = _read_object(run_dir / "progress.json")
    if not progress or progress["tick"] < progress["total_ticks"]:
        raise SystemExit(f"{run_dir}: not a finished run (progress.json missing, or short of its last tick)")
    if not (run_dir / CALL_LOG_FILENAME).is_file():
        raise SystemExit(f"{run_dir}: no {CALL_LOG_FILENAME}, nothing to export")
    if out_dir.resolve().is_relative_to(run_dir.resolve()):
        raise SystemExit(f"{out_dir}: inside the run folder, which this export does not write to")
    if out_dir.exists():
        raise SystemExit(f"{out_dir}: already exists")

    # Everything that can refuse the run is read before out_dir is made.
    rows = {name: _count_rows(run_dir / name, columns) for name, columns in TABLES.items() if (run_dir / name).is_file()}
    events = run_dir / "events.jsonl"
    # "" is what the engine journals on an event no codebook applies to (a rule's, not a model's).
    codebook = sorted({e["codebook_version"] for e in read_journal(events)} - {""}) if events.is_file() else None
    sources = {
        name: {"bytes": (run_dir / name).stat().st_size, "sha256": _sha256(run_dir / name)}
        for name in (*rows, "events.jsonl", "run_metadata.json", "config.json")
        if (run_dir / name).is_file()
    }

    metadata = _read_object(run_dir / "run_metadata.json")
    # ensure_ascii=False: _HOME must see the name, not its \u escapes.
    run = json.loads(_HOME.sub("~", json.dumps(_run_record(metadata), ensure_ascii=False))) if metadata else None

    out_dir.mkdir(parents=True)
    try:
        tables = _write_tables(run_dir, out_dir, rows)
        exporter = git_provenance()
        manifest = {
            "manifest_version": 1,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            # The exporter's own code and libraries: a run does not record the libraries it ran on.
            "exporter": {
                "git_sha": exporter["git_sha"], "git_dirty": exporter["git_dirty"],
                "python": platform.python_version(), "duckdb": duckdb.__version__,
            },
            "run": run,  # null: the run has no run_metadata.json
            "codebook_versions": codebook,
            "sources": sources,
            "tables": tables,
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except BaseException:
        shutil.rmtree(out_dir)  # ours, made above: no half export for a later query to count
        raise
    return manifest


def _write_tables(run_dir: Path, out_dir: Path, rows: dict[str, int]) -> dict[str, dict[str, Any]]:
    tables = {}
    with duckdb.connect() as connection:
        for name, count in rows.items():
            target = out_dir / Path(name).with_suffix(".parquet")
            # hive_partitioning off: a run under `seed=42/` would else export the folder's value as its seed.
            connection.read_json(
                str(run_dir / name), format="newline_delimited", columns=TABLES[name], hive_partitioning=False
            ).write_parquet(str(target), compression="zstd")
            tables[target.name] = {"source": name, "rows": count, "bytes": target.stat().st_size, "sha256": _sha256(target)}
    return tables


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Export a finished run's call cache and prompt trace to Parquet.")
    parser.add_argument("run_dir", type=Path, help="the folder holding events.jsonl")
    parser.add_argument("out_dir", type=Path, help="a folder that does not exist yet")
    args = parser.parse_args(argv)
    for name, table in export_run(args.run_dir, args.out_dir)["tables"].items():
        print(f"{name}: {table['rows']} rows, {table['bytes']} bytes")


if __name__ == "__main__":
    main()
