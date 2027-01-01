"""scripts/export_polity_parquet.py (E4): the Parquet files hold the call log's and the prompt
sidecar's own rows, and the manifest says what they ran under without carrying local paths."""
from __future__ import annotations

import importlib.util
import json
import platform
from pathlib import Path
from typing import Any

import duckdb
import pytest

from api.domain.polity.llm_call_log import CALL_LOG_FILENAME, PROMPT_LOG_FILENAME, call_context, call_logged

_SPEC = importlib.util.spec_from_file_location(
    "export_polity_parquet", Path(__file__).resolve().parents[2] / "scripts" / "export_polity_parquet.py"
)
assert _SPEC is not None and _SPEC.loader is not None
export = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(export)


class _Model:
    def complete_json(self, **kwargs: Any) -> str:
        if kwargs["user_prompt"] == "fails":
            raise ValueError("cut off")
        return '{"vote": "é — 1"}'


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _rows(path: Path) -> list[dict[str, Any]]:
    relation = duckdb.read_parquet(str(path))
    rows = [dict(zip(relation.columns, values, strict=True)) for values in relation.fetchall()]
    for row in rows:
        if row.get("extra_body") is not None:
            row["extra_body"] = json.loads(row["extra_body"])
    return rows


#: The version fields a run records; the manifest must keep every one.
VERSIONS = {
    "config_hash": "h", "prompt_source_sha256": "p", "model_profile": {"weights": "w.gguf"}, "vllm_version": "0.36.0",
    "vllm_image": "i:1", "vllm_image_id": "sha256:2", "served_model_name": "m", "served_model_repo": "r",
    "served_model_revision": "rev",
}


@pytest.fixture
def run_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A finished run's files, the two logs written by the engine's own writers, under a folder
    named like a Hive partition of one of their columns."""
    run = tmp_path / "seed=42" / "run"
    monkeypatch.setenv("POLITY_LOG_PROMPTS", "1")
    request = {"system_prompt": "tu es un citoyen", "json_schema": {"title": "B"}, "max_tokens": 9}
    with call_logged(_Model(), run / CALL_LOG_FILENAME, lambda: 3) as client:
        with call_context(decision_type="vote_cast", unit_ids=[4, 5], attempt=0):
            client.complete_json(**request, user_prompt="who?", temperature=0.6, seed=7,
                                 extra_body={"kwargs": {"thinking": True, "levels": [1, 2]}})
        with pytest.raises(ValueError, match="cut off"):
            client.complete_json(**request, user_prompt="fails")
    (run / "progress.json").write_text(json.dumps({"tick": 8, "total_ticks": 8}))
    (run / "events.jsonl").write_text("".join(json.dumps({"codebook_version": v}) + "\n" for v in ("9", "", "9")))
    (run / "run_metadata.json").write_text(json.dumps({
        "profile": "scenario", "profile_version": 18, "git_sha": "abc", "llm_model": "m",
        "llm_base_url": "http://secret-host/v1", "git_dirty_paths": ["x"], **VERSIONS, "llm_client_injected": "ReplayClient",
        "vllm_command": ["llama-server", "-m", "/home/Zoé Test/models/m.gguf"],
        "config_overrides": {"journal.output_dir": "/home/someone/runs", "llm.base_url": "u", "llm.enabled": True},
        "resumes": [{"git_sha": "def", "resumed_at": "later", "llm_base_url": "http://secret-host/v1"}],
    }))
    return run


def test_the_parquet_rows_are_the_sources_rows(run_dir: Path, tmp_path: Path) -> None:
    before = {path.name: path.read_bytes() for path in run_dir.iterdir()}
    export.main([str(run_dir), str(tmp_path / "out")])

    for source, columns in export.TABLES.items():
        expected = [{name: record.get(name) for name in columns} for record in _jsonl(run_dir / source)]
        assert _rows((tmp_path / "out" / source).with_suffix(".parquet")) == expected
    calls = _rows(tmp_path / "out" / "llm_calls.parquet")
    assert calls[0]["unit_ids"] == [4, 5] and calls[0]["extra_body"] == {"kwargs": {"thinking": True, "levels": [1, 2]}}
    assert calls[1]["error"] == "ValueError: cut off" and calls[1]["content"] is None
    assert {path.name: path.read_bytes() for path in run_dir.iterdir()} == before


def test_the_manifest_names_the_versions_and_no_local_path(run_dir: Path, tmp_path: Path) -> None:
    manifest = export.export_run(run_dir, tmp_path / "out")

    assert json.loads((tmp_path / "out" / "manifest.json").read_text()) == manifest
    assert manifest["run"] == {
        "profile": "scenario", "profile_version": 18, "git_sha": "abc", "llm_model": "m",
        "llm_client_injected": "ReplayClient",
        "vllm_command": ["llama-server", "-m", "~/models/m.gguf"],
        "config_overrides": {"llm.enabled": True},
        "resumes": [{"git_sha": "def", "resumed_at": "later"}], **VERSIONS,
    }
    assert manifest["codebook_versions"] == ["9"]
    assert manifest["exporter"]["duckdb"] == duckdb.__version__
    assert manifest["exporter"]["python"] == platform.python_version()
    assert manifest["exporter"]["git_sha"] == export.git_provenance()["git_sha"]
    assert manifest["tables"]["llm_calls.parquet"]["rows"] == 2
    assert manifest["tables"]["llm_prompts.parquet"]["rows"] == len(_jsonl(run_dir / PROMPT_LOG_FILENAME))
    assert set(manifest["sources"]) == {CALL_LOG_FILENAME, PROMPT_LOG_FILENAME, "events.jsonl", "run_metadata.json"}
    for name, table in manifest["tables"].items():
        assert table["sha256"] == export._sha256(tmp_path / "out" / name)
    assert manifest["sources"][CALL_LOG_FILENAME]["sha256"] == export._sha256(run_dir / CALL_LOG_FILENAME)


def test_a_run_without_metadata_or_prompts_still_exports(run_dir: Path, tmp_path: Path) -> None:
    for name in ("run_metadata.json", PROMPT_LOG_FILENAME, "events.jsonl"):
        (run_dir / name).unlink()
    manifest = export.export_run(run_dir, tmp_path / "out")
    assert manifest["run"] is None and manifest["codebook_versions"] is None
    assert list(manifest["tables"]) == ["llm_calls.parquet"]


@pytest.mark.parametrize(
    ("name", "text", "out", "message"),
    [
        ("progress.json", '{"tick": 4, "total_ticks": 8}', "out", "not a finished run"),
        (CALL_LOG_FILENAME, '{"call_id": "a", "new_field": 1}\n', "out", "new_field"),
        ("progress.json", None, "out", "not a finished run"),
        (CALL_LOG_FILENAME, None, "out", "nothing to export"),
        (None, None, "seed=42/run/out", "inside the run folder"),
        (None, None, ".", "already exists"),
    ],
)
def test_it_refuses_and_writes_nothing(
    run_dir: Path, tmp_path: Path, name: str | None, text: str | None, out: str, message: str
) -> None:
    if name is not None:
        if text is None:
            (run_dir / name).unlink()
        else:
            (run_dir / name).write_text(text)
    with pytest.raises(SystemExit, match=message):
        export.export_run(run_dir, tmp_path / out)
    assert not (tmp_path / "out").exists() and not (run_dir / "out").exists()
    assert not (tmp_path / "manifest.json").exists()


def test_a_failed_export_leaves_no_folder(run_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def disk_full(*args: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(export, "_write_tables", disk_full)
    with pytest.raises(OSError, match="disk full"):
        export.export_run(run_dir, tmp_path / "out")
    assert not (tmp_path / "out").exists()
