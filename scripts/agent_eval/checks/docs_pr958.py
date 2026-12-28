"""Hidden check of the task `pr958-docs-drift`, run by eval_tasks.py with the workspace as its directory.

The PR it comes from shipped no test, so this one was written for the eval. It can judge only what can be read off the code
at the task's base commit, which is fixed, so the truth is written here rather than read from a workspace the agent can
edit. It cannot judge wording, or whether anything else the agent wrote is true.
"""
import re
from pathlib import Path

# voter-app/src/routes.ts, SURFACES
ROUTES = ("/", "/decouvrir", "/a-vous-de-jouer", "/playground", "/laboratoire", "/polity")
WORDS = {word: n for n, word in enumerate("one two three four five six seven eight nine ten".split(), 1)}


def readme() -> str:
    return Path("README.md").read_text(encoding="utf-8")


def counts_before(phrase: str, text: str) -> set[int]:
    """Every number written, in figures or in words, just before `phrase`. Empty when the document no longer counts."""
    found = re.findall(rf"([A-Za-z]+|\d+)\s+{phrase}", text, re.IGNORECASE)
    return {int(f) if f.isdigit() else WORDS[f.lower()] for f in found if f.isdigit() or f.lower() in WORDS}


def command_lines(command: str) -> list[str]:
    lines = [line for line in readme().splitlines() if line.startswith(command)]
    assert lines, f"README.md no longer shows `{command}`"
    return lines


def test_every_route_has_its_row_and_the_count_matches() -> None:
    text = readme()
    missing = [route for route in ROUTES if not re.search(rf"^\|\s*`{re.escape(route)}`\s*\|", text, re.MULTILINE)]
    assert not missing, f"no row for {missing}"
    assert counts_before(r"(?:real )?destinations", text) <= {len(ROUTES)}  # the sentence that states the total


def test_the_number_of_narrative_write_ups() -> None:
    assert counts_before(r"narrative write-ups", readme()) <= {5}  # docs/stories/*.md, README.md aside


def test_ruff_is_said_to_gate_npy002_too() -> None:
    assert all(re.search(r"NPY|numpy", line, re.IGNORECASE) for line in command_lines("ruff check"))


def test_the_e2e_command_names_the_static_project() -> None:
    assert all("static" in line.lower() for line in command_lines("npm run test:e2e"))


def test_the_readiness_note_names_the_pinned_image() -> None:
    note = Path("docs/plan/polity/plan-vllm-switch-readiness.md").read_text(encoding="utf-8")
    banner = "\n".join(line for line in note.splitlines() if line.startswith(">"))
    assert "v0.31.0" in banner  # fast_api_voter/docker-compose.llm.yml
