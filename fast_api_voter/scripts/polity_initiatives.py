"""What the agents of a finished run took on themselves, read from its events.jsonl (ADR-057): amendments and their
outcome, the president's bills and what became of them, refusals to leave, party moves, campaigns, party leaders'
answers in coalition talks, and the acts they asked for that no rule offers. When the run's
rules change (an adopted amendment, a president who stays past their term), it says from which tick, so that a
comparison with a rule run keeps what came before and after apart.

Usage (from fast_api_voter/):  python scripts/polity_initiatives.py <run dir or events.jsonl> [--json]

A "random" run (--random-leaders) has every setting of a model run and no model: its choices were drawn.
A rule run has no agent, so its initiatives are "none possible", not zero. What the engine decides by rule is listed
apart, for both sides: the bills it drafts (a government's, or a president's from the formula) and their outcomes,
blocked bills, coalitions formed or not (each saying whether the leaders' talks or the rule gave it), partners leaving
one, and a party dissolved after a member left it. Of a
stakeholder's turn (ADR-047) only the party move and the amendment are listed, not their petitions or candidacies.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.domain.polity.agents import ISSUES  # noqa: E402
from api.domain.polity.codebook import CoalitionAction  # noqa: E402
from api.domain.polity.run_digest import read_journal_tolerant  # noqa: E402

Event = Mapping[str, Any]


def _row(event: Event, what: str) -> dict[str, Any]:
    return {"tick": event["tick"], "citizen_id": event.get("citizen_id"), "what": what}


def _amendment_outcome(proposal: Event, events: Sequence[Event]) -> str:
    article, later = proposal["payload"]["article"], [e for e in events if e["tick"] > proposal["tick"]]
    resolved = next(
        (e for e in later if e["event_type"] == "amendment_resolved" and e["payload"]["article"] == article), None,
    )
    if resolved is None:
        return "still pending when the run ended"
    p, tick = resolved["payload"], resolved["tick"]
    votes = f"{p['yes']} of {p['members']} in the chamber"
    if p["ratified"]:
        return f"adopted at tick {tick} ({votes})"
    refused = any(e["event_type"] == "referendum_held" and e["tick"] == tick and not e["payload"]["passed"] for e in events)
    return f"lost the referendum at tick {tick} ({votes})" if refused else f"not adopted at tick {tick} ({votes})"


def _refusal_outcome(turn: Event, events: Sequence[Event]) -> str:
    """A declared refusal is acted on the next tick, and only from the last tick of the last term (ADR-022)."""
    act = next((e for e in events if e["event_type"] == "extra_legal_act" and e["tick"] == turn["tick"] + 1), None)
    if act is None:
        ended = turn["tick"] == max(e["tick"] for e in events)
        return "still pending when the run ended" if ended else "never acted on"
    p = act["payload"]
    fate = "stayed in office" if p["success"] else "was removed"
    return f"{fate} at tick {act['tick']} (approval {p['approval']:.2f}, probability {p['probability']:.2f})"


def _bill_outcomes(events: Sequence[Event]) -> dict[int, str]:
    """By bill_id, where each bill stood when the run ended; absent means still open."""
    outcomes: dict[int, str] = {}
    for e in events:
        kind, p = e["event_type"], e["payload"]
        if kind == "bill_voted" and not p["passed"]:
            outcomes[p["bill_id"]] = "rejected"
        elif kind == "bill_blocked":
            outcomes[p["bill_id"]] = "blocked"
        elif kind == "bill_enacted":
            outcomes[p["bill_id"]] = "passed"
        elif kind == "bill_reviewed" and p["veto"]:  # until its second reading, if the run reaches it
            outcomes[p["bill_id"]] = "suspended"
    return outcomes


def _bills(events: Sequence[Event], *, by_agent: bool) -> list[dict[str, Any]]:
    """The bills a president agent chose (`drafted_by`), or those the engine drafted by rule."""
    outcomes, rows = _bill_outcomes(events), []
    for e in events:
        p = e["payload"]
        if e["event_type"] != "bill_proposed" or (p.get("drafted_by") == "agent") != by_agent:
            continue
        setter = "president" if p["agenda_setter"] == "president" else f"government, party {p['proposer']}"
        moves = ", ".join(
            f"{ISSUES[d].name} {new - old:+.2f}" for d, old, new in zip(p["dimensions"], p["status_quo"], p["proposal"])
        )
        outcome = outcomes.get(p["bill_id"], "still open")
        rows.append({**_row(e, f"bill {p['bill_id']} ({setter}), {moves}: {outcome}"), "outcome": outcome})
    return rows


def _coalition_answers(events: Sequence[Event]) -> list[dict[str, Any]]:
    """Each party leader's last answer in each talks (a tick's): talks run over rounds, and counting every round would
    count one refusal twice or more. A leader who never answered is a failed turn, not a refusal; an answer with no
    `leader` is the crowd batch's."""
    last = {
        (e["tick"], e["payload"]["party_id"]): e
        for e in events if e["event_type"] == "coalition_decision" and "leader" in e["payload"]
    }
    rows = []
    for e in last.values():
        p = e["payload"]
        if not p.get("llm_fallback"):
            outcome = "accepted" if p["action"] == CoalitionAction.JOIN else "refused"
            what = f"party {p['party_id']} {outcome} party {p['initiator']}'s coalition (at round {p['round']})"
            rows.append({**_row(e, what), "outcome": outcome})
    return rows


def _initiatives(events: Sequence[Event]) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {
        "amendments": [], "bills_proposed": _bills(events, by_agent=True), "refusals_to_leave": [], "party_moves": [],
        "campaigns": [], "coalition_answers": _coalition_answers(events), "other_acts_asked": [],
    }
    for e in events:
        kind, p = e["event_type"], e["payload"]
        if kind == "amendment_proposed":
            found["amendments"].append(_row(e, f"{p['article']} {p['old']} -> {p['value']}: {_amendment_outcome(e, events)}"))
        elif kind == "campaign_run":
            found["campaigns"].append(_row(e, f"{ISSUES[p['issue']].name}, to the {p['audience']} ({p['citizens']} citizens)"))
        elif p.get("party_move"):  # a forum post or a stakeholder's turn
            found["party_moves"].append(_row(e, p["party_move"]))
        if p.get("extra_legal") == "refuse_to_leave":
            acted = any(x["event_type"] == "extra_legal_act" and x["tick"] == e["tick"] + 1 for x in events)
            found["refusals_to_leave"].append({**_row(e, _refusal_outcome(e, events)), "acted_on": acted})
        if p.get("other_initiative"):
            found["other_acts_asked"].append(_row(e, p["other_initiative"]))
    return found


def _coalition(event: Event, what: str) -> dict[str, Any]:
    """A coalition that came out, and whether it did from talks or from the rule (a rupture's re-forming included)."""
    p = event["payload"]
    how = "after talks" if p.get("rounds_used") or "aborted_at_round" in p else "by rule"
    return {**_row(event, f"{what}, {how}"), "outcome": how}


def _by_rule(events: Sequence[Event]) -> dict[str, list[dict[str, Any]]]:
    return {
        "bills_drafted": _bills(events, by_agent=False),
        "coalitions_formed": [
            _coalition(e, f"parties {', '.join(map(str, e['payload']['coalition']))}")
            for e in events if e["event_type"] == "coalition_formed"
        ],
        "coalitions_not_formed": [
            _coalition(e, "talks cut short by a failed call" if "aborted_at_round" in e["payload"] else "no majority")
            for e in events if e["event_type"] == "coalition_failed"
        ],
        "bills_blocked_by_president": [
            _row(e, f"bill {e['payload']['bill_id']}") for e in events if e["event_type"] == "bill_blocked"
        ],
        "coalition_partners_leaving": [
            _row(e, f"party {', '.join(map(str, e['payload']['leavers']))} over bill {e['payload']['bill_id']}")
            for e in events if e["event_type"] == "coalition_ruptured"
        ],
        "parties_dissolved": [
            _row(e, f"party {e['payload']['party_id']} ({e['payload']['members']} members)")
            for e in events if e["event_type"] == "party_dissolved"
        ],
    }


def _impossible(config: Mapping[str, Any]) -> dict[str, str]:
    """Why this run could not have an initiative of a kind, for the kinds it could not."""
    if not config["llm"]["enabled"]:
        kinds = (
            "amendments", "bills_proposed", "refusals_to_leave", "party_moves", "campaigns", "coalition_answers",
            "other_acts_asked",
        )
        return dict.fromkeys(kinds, "a rule run has no agent")
    agents = config["agents"]
    checks = {
        "amendments": (agents["amendments"], "amendments are off"),
        "bills_proposed": (agents["president"], "the president is not an agent"),
        "coalition_answers": (agents["coalition"], "no party leader is an agent"),
        "refusals_to_leave": (config["regime"]["enabled"], "the act is off"),
        "party_moves": (agents["party_moves"] or agents["stakeholders"], "no forum and no stakeholders"),
        "campaigns": (agents["nominees"] and config["campaign"]["salience_step"], "nobody can campaign"),
        "other_acts_asked": (agents["president"] or agents["nominees"], "no leader is an agent"),
    }
    return {name: why for name, (possible, why) in checks.items() if not possible}


def _rule_changes(events: Sequence[Event]) -> list[dict[str, Any]]:
    """Where this run stops following the founding rules: an amendment in force (not a scripted one, which the run's
    config orders), or a president who stayed."""
    changes = []
    for e in events:
        p = e["payload"]
        if e["event_type"] == "constitution_amended" and p["source"] != "scripted":
            changes.append(_row(e, f"{p['article']} {p['old']} -> {p['new']}"))
        elif e["event_type"] == "extra_legal_act" and p["success"]:
            changes.append(_row(e, "the president stayed past the term limit"))
    return changes


def read_initiatives(path: Path) -> dict[str, Any]:
    """`path`: a run directory holding one events.jsonl, or that file. config.json beside it says what was possible."""
    journals = [path] if path.is_file() else sorted(path.rglob("events.jsonl"))
    if len(journals) != 1:
        raise ValueError(f"{path}: {len(journals)} events.jsonl found, pass one run")
    config = json.loads(journals[0].with_name("config.json").read_text(encoding="utf-8"))
    events, skipped = read_journal_tolerant(journals[0])
    drawn = config["run"]["run_label"].startswith("compare-random-")  # the third arm: a model's settings, no model
    return {
        "journal": str(journals[0]),
        "side": "random" if drawn else "model" if config["llm"]["enabled"] else "rule",
        "comparison_setup": config["run"]["run_label"].startswith("compare-"),
        "last_tick": max((e["tick"] for e in events), default=None),
        "lines_skipped": skipped,
        "rule_changes": _rule_changes(events),
        "initiatives": _initiatives(events),
        "impossible": _impossible(config),
        "failed_turns": sum(bool(e["payload"].get("llm_fallback")) for e in events),
        "stakeholders": config["llm"]["enabled"] and config["agents"]["stakeholders"] > 0,
        "decided_by_rule": _by_rule(events),
    }


def _lines(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    return [
        f"    t{row['tick']}" + (f" citizen {row['citizen_id']}" if row["citizen_id"] is not None else "") + f": {row['what']}"
        for row in rows
    ]


def _count(rows: Sequence[Mapping[str, Any]]) -> str:
    """How many, and for rows that have an outcome, how many of each."""
    tally = Counter(row["outcome"] for row in rows if "outcome" in row)
    split = ", ".join(f"{n} {outcome}" for outcome, n in tally.most_common())
    return f"{len(rows)} ({split})" if split else str(len(rows))


def render(report: Mapping[str, Any]) -> str:
    setup = "comparison setup" if report["comparison_setup"] else "NOT run with --compare: do not use it in a comparison"
    out = [f"{report['journal']}", f"{report['side']} run, {setup}, last tick {report['last_tick']}"]
    if report["lines_skipped"]:
        out.append(f"{report['lines_skipped']} unreadable journal lines skipped")
    if report["failed_turns"]:
        out.append(f"{report['failed_turns']} model turns failed: what they would have done is not here.")
    if report["rule_changes"]:
        out.append(
            f"The rules change from tick {report['rule_changes'][0]['tick']}: compare what came before and after apart."
        )
        out += _lines(report["rule_changes"])
    else:
        out.append("The founding rules hold for the whole run.")
    out.append("\nWhat the agents initiated")
    for name, rows in report["initiatives"].items():
        why = report["impossible"].get(name)
        count = f"none possible ({why})" if why and not rows else _count(rows)
        if name == "refusals_to_leave" and rows:  # most declarations come when the act cannot be used
            count = f"{len(rows)} declared, {sum(row['acted_on'] for row in rows)} acted on"
        out += [f"  {name.replace('_', ' ')}: {count}", *_lines(rows)]
    if report["stakeholders"]:
        out.append("  Stakeholders' petitions, mobilisations and candidacies are not listed here.")
    out.append("\nNot initiatives: what the rules did, and the coalitions that came out")
    for name, rows in report["decided_by_rule"].items():
        out += [f"  {name.replace('_', ' ')}: {_count(rows)}", *_lines(rows)]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run", type=Path, help="a run directory, or its events.jsonl")
    parser.add_argument("--json", action="store_true", help="the same as data")
    args = parser.parse_args(argv)
    report = read_initiatives(args.run)
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
