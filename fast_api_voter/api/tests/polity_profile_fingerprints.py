"""Fingerprints of the run profiles: one hash of each profile's resolved config, per engine, beside its version.

`api/tests/golden/polity_profiles.json` is committed. `test_polity_profiles.py` recomputes it, so a change to a
profile (or to the flagship base it overlays) fails there until `profiles.PROFILE_VERSIONS` moves and
`python scripts/gen_polity_profiles.py` is run. The generator refuses to write a changed hash under an unchanged
version: a regeneration cannot stand in for the bump.

The hash is `checkpoint.config_hash` of the config `flagship_config` builds for a fixed small run, with
`run.profile_version` set to 0 so the version is not part of what it fingerprints. It is the profile at the
runner's default flags: `years`, `population` and `seats` only fill fields (no profile branches on them), and the
flags and the server are run options, not part of a profile.
"""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

from api.domain.polity.checkpoint import config_hash
from api.domain.polity.profiles import PROFILE_VERSIONS, flagship_config

FINGERPRINTS = Path(__file__).parent / "golden" / "polity_profiles.json"
ENGINES = ("deterministic", "llm")


def compute() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for name, version in PROFILE_VERSIONS.items():
        row: dict[str, Any] = {"version": version}
        for engine in ENGINES:
            config = flagship_config(
                engine=engine, years=2, population=50, seats=8, seed=1, output_dir=Path("fingerprint"),
                max_batch_replays=0, provider=None, workers=1, profile=name,
            )
            row[engine] = config_hash(dataclasses.replace(config, run=dataclasses.replace(config.run, profile_version=0)))
        rows[name] = row
    return rows


def unversioned_changes(committed: dict[str, dict[str, Any]], current: dict[str, dict[str, Any]]) -> list[str]:
    """The profiles whose hash moved under the version it was committed with: each needs a bump."""
    return sorted(
        name for name, row in current.items()
        if name in committed and committed[name]["version"] == row["version"]
        and any(committed[name].get(engine) != row[engine] for engine in ENGINES)
    )


def lowered_versions(committed: dict[str, dict[str, Any]], current: dict[str, dict[str, Any]]) -> list[str]:
    """The profiles whose version went down: a number already used for another config would be used again."""
    return sorted(name for name, row in current.items() if name in committed and row["version"] < committed[name]["version"])


def load() -> dict[str, dict[str, Any]]:
    loaded: dict[str, dict[str, Any]] = json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
    return loaded
