"""How often, and how far, the model's leaders acted in its recorded runs: the figures of
api/domain/polity/random_leaders.py (first-comparison.md, the third arm). Measured once, 2027-01-02.

Usage (from fast_api_voter/):  python scripts/archive/polity_random_rates.py [/data/polity-runs]

Only the call each turn ended with is counted (a retried turn once). Moves are the journal's: a president who only
restates a position has not moved.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from api.domain.polity.llm_call_log import read_prompts  # noqa: E402

GPU4 = "gpu4-8y-scenario18-p100-forum-vs-noforum-2026-12-30"
# every recorded run of the 27B's agents on the scenario profile from version 18, GPU-10's other model aside
RUNS = (
    *(f"{GPU4}/{arm}/seed{s}/run/seed{s}" for arm in ("on", "off") for s in (1, 2, 3, 42)),
    "gpu7c-30y-scenario18-p100-noforum-seed42-2026-12-28/seed42/run/seed42",
    "gpu8-30y-scenario20-p100-noforum-seed42-2026-12-30/seed42/run/seed42",
    "gpu7-30y-scenario18-p500-seed42-2026-12-28/seed42/run/seed42",
)


def main() -> None:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "/data/polity-runs")
    counts: Counter[str] = Counter()
    sizes: dict[str, list[float]] = {"president": [], "nominee": [], "bill": []}
    for run in (root / name for name in RUNS):
        prompts = read_prompts(run / "llm_prompts.jsonl")
        calls = {}  # the last attempt of each turn; the coalition's rounds are told apart by their request
        for line in (run / "llm_calls.jsonl").read_text(encoding="utf-8").splitlines():
            call = json.loads(line)
            if call.get("kind") == "decision":
                rounds = call["request_sha256"] if call["decision_type"] == "coalition_turn" else ""
                calls[call["decision_type"], call["tick"], tuple(call["unit_ids"]), rounds] = call
        for call in calls.values():
            kind, answer = call["decision_type"], json.loads(call["content"])
            counts[kind] += 1
            if kind == "president_turn":
                shown = prompts[call["call_id"]]["user"]
                if "The agenda is yours" in shown:
                    counts[f"agenda open, bill of {len(answer['bill'])}"] += 1
                counts["amendment"] += answer.get("amendment") is not None
                if "refusing to leave can be used now" in shown:
                    counts["refusal usable"] += 1
                    counts["refused"] += answer.get("extra_legal") == "refuse_to_leave"
            elif kind == "nominee_turn":
                counts["campaigned"] += answer.get("campaign") is not None
            elif kind == "coalition_turn":
                counts["joined"] += answer["join"] == "yes"
            elif kind == "amendment_vote":
                counts["voted yes"] += answer["vote"] == "yes"
            elif kind == "forum_post":
                counts["party move"] += answer["party_move"] != "none"
                counts["view changed"] += answer["shift_direction"] != "none"
        for line in (run / "events.jsonl").read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            if event["event_type"] == "agent_turn":
                role, payload = event["payload"]["role"], event["payload"]
                counts[f"{role} turn moving {len(payload['shifts'])}"] += 1
                sizes[role] += [abs(move["delta"]) for move in payload["shifts"]]
                sizes["bill"] += [abs(move["delta"]) for move in payload["bill"]]
    for name, count in sorted(counts.items()):
        print(f"{name}: {count}")
    for name, values in sizes.items():
        values.sort()
        print(name, len(values), tuple(round(values[int((i + 0.5) * len(values) / 20)], 3) for i in range(20)))


if __name__ == "__main__":
    main()
