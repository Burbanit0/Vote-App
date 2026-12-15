"""Regenerate the run-profile fingerprints (api/tests/golden/polity_profiles.json).

Run after bumping `profiles.PROFILE_VERSIONS` for a profile you changed. Refuses to write a profile whose
resolved config changed under the same version: the version is what tells two sweeps apart.

Usage (from fast_api_voter/):
    python scripts/gen_polity_profiles.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.tests import polity_profile_fingerprints as fingerprints  # noqa: E402


def main() -> int:
    current = fingerprints.compute()
    committed = fingerprints.load() if fingerprints.FINGERPRINTS.exists() else {}
    stale = fingerprints.unversioned_changes(committed, current)
    if stale:
        print(
            f"refused: {', '.join(stale)} changed under an unchanged version; bump it in "
            "api/domain/polity/profiles.py (PROFILE_VERSIONS) first",
            file=sys.stderr,
        )
        return 1
    lowered = fingerprints.lowered_versions(committed, current)
    if lowered:
        print(f"refused: {', '.join(lowered)} went down in version; a number is never reused", file=sys.stderr)
        return 1
    for name, row in current.items():
        old = committed.get(name)
        print(f"{name}: version {row['version']}" + ("" if old is None else (" (unchanged)" if old == row else " (updated)")))
    fingerprints.FINGERPRINTS.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
