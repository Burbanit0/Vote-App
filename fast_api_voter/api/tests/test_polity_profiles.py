"""The run profiles are versioned and stamped into the config they build (api/domain/polity/profiles.py)."""
from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from api.domain.polity.checkpoint import config_hash
from api.domain.polity.config import load_config
from api.domain.polity.profiles import PROFILE_VERSIONS, PROFILES, apply_profile, flagship_config
from api.tests import polity_profile_fingerprints as fingerprints


def _build(tmp_path: Path, profile: str, engine: str = "deterministic"):  # type: ignore[no-untyped-def]
    return flagship_config(
        engine=engine, years=2, population=50, seats=8, seed=1, output_dir=tmp_path,
        max_batch_replays=0, provider=None, workers=1, profile=profile,
    )


def test_every_profile_has_a_version_of_at_least_one() -> None:
    assert set(PROFILE_VERSIONS) == set(PROFILES)
    assert all(version >= 1 for version in PROFILE_VERSIONS.values())


def test_a_config_built_by_the_runner_names_its_profile_and_version(tmp_path: Path) -> None:
    for name in PROFILES:
        config = _build(tmp_path, name)
        assert (config.run.profile, config.run.profile_version) == (name, PROFILE_VERSIONS[name])


def test_a_config_built_by_hand_is_custom() -> None:
    config = load_config()
    assert (config.run.profile, config.run.profile_version) == ("custom", 0)


def test_the_profile_is_part_of_the_resume_hash(tmp_path: Path) -> None:
    config = _build(tmp_path, "scenario")
    other = dataclasses.replace(config, run=dataclasses.replace(config.run, profile_version=config.run.profile_version + 1))
    assert config_hash(config) != config_hash(other)


def test_a_hand_built_config_hashes_as_before_profiles_were_versioned() -> None:
    """The hash must not see the two new fields on a 'custom' config, or every committed hash would move."""
    config = load_config()
    legacy = dataclasses.asdict(config)
    legacy.pop("raw", None)
    legacy["journal"].pop("output_dir", None)
    del legacy["run"]["profile"], legacy["run"]["profile_version"]
    del legacy["budget"]  # ADR-053: off, it is not hashed either
    del legacy["citizens"]["orient_issues"]  # ADR-055: the same
    del legacy["campaign"]["outsiders"]  # ADR-056: the same
    del legacy["journal"]["reasons"]  # ADR-058: the same
    del legacy["vote"]["blame_discount"]  # ADR-059: the same
    import hashlib
    import json

    expected = hashlib.sha256(json.dumps(legacy, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    assert config_hash(config) == expected


def test_an_unknown_profile_is_refused() -> None:
    with pytest.raises(ValueError, match="one of"):
        apply_profile("nope", load_config())


def test_the_profiles_resolve_to_different_configs() -> None:
    current = fingerprints.compute()
    for engine in fingerprints.ENGINES:
        hashes = {row[engine] for row in current.values()}
        assert len(hashes) == len(PROFILES), f"two profiles resolve to the same config on the {engine} engine"


def test_the_committed_fingerprints_match_the_profiles() -> None:
    committed, current = fingerprints.load(), fingerprints.compute()
    assert set(committed) == set(current)
    unbumped = fingerprints.unversioned_changes(committed, current)
    assert not unbumped, (
        f"the resolved config of {unbumped} changed under an unchanged version: bump PROFILE_VERSIONS in "
        "api/domain/polity/profiles.py, then run `python scripts/gen_polity_profiles.py`"
    )
    assert not fingerprints.lowered_versions(committed, current), "a profile's version went down: a number is never reused"
    assert committed == current, "the fingerprints are stale: run `python scripts/gen_polity_profiles.py`"


def test_a_changed_profile_under_the_same_version_is_caught_and_a_bump_is_not() -> None:
    committed = {"scenario": {"version": 1, "deterministic": "a", "llm": "b"}, "flagship": {"version": 1, "deterministic": "c", "llm": "d"}}
    changed = {"scenario": {"version": 1, "deterministic": "a", "llm": "X"}, "flagship": {"version": 1, "deterministic": "c", "llm": "d"}}
    bumped = {"scenario": {"version": 2, "deterministic": "a", "llm": "X"}, "flagship": {"version": 1, "deterministic": "c", "llm": "d"}}
    assert fingerprints.unversioned_changes(committed, changed) == ["scenario"]
    assert fingerprints.unversioned_changes(committed, bumped) == []
    assert fingerprints.unversioned_changes(committed, committed) == []


def test_a_lowered_version_is_caught() -> None:
    committed = {"scenario": {"version": 3, "deterministic": "a", "llm": "b"}}
    assert fingerprints.lowered_versions(committed, {"scenario": {"version": 2, "deterministic": "X", "llm": "b"}}) == ["scenario"]
    assert fingerprints.lowered_versions(committed, {"scenario": {"version": 4, "deterministic": "X", "llm": "b"}}) == []
    assert fingerprints.lowered_versions(committed, {"fresh": {"version": 1, "deterministic": "a", "llm": "b"}}) == []
