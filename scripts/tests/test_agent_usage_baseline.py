"""Tests for the agent usage baseline (scripts/agent_eval/usage_baseline.py), on synthetic transcripts only.

Run: python3 -m unittest discover -s scripts/tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, ClassVar
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent_eval"))

import usage_baseline as ub  # noqa: E402

PRICING = ub.load_pricing()


def line(
    msg_id: str, *, model: str = "claude-sonnet-5-5", branch: str = "feat/x", ts: str = "2026-12-01T10:00:00Z", session: str = "s1",
    input_tokens: int = 10, output_tokens: int = 5, cache_write: int = 0, cache_read: int = 0,
    detail: dict[str, int] | None = None, text: str = "hello",
) -> str:
    usage: dict[str, Any] = {
        "input_tokens": input_tokens, "output_tokens": output_tokens,
        "cache_creation_input_tokens": cache_write, "cache_read_input_tokens": cache_read,
    }
    if detail is not None:
        usage["cache_creation"] = detail
    return json.dumps({
        "type": "assistant", "timestamp": ts, "sessionId": session, "gitBranch": branch,
        "message": {"id": msg_id, "model": model, "usage": usage, "content": [{"type": "text", "text": text}]},
    })


class Workspace:
    """A throwaway ~/.claude/projects with one Vote-App project and a ledger path."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.projects = self.root / "projects"
        self.project = self.projects / "-Users-me-Vote-App"
        self.project.mkdir(parents=True)
        self.ledger = self.root / "out" / "ledger.jsonl"

    def transcript(self, name: str, *lines: str, subagent_of: str | None = None) -> Path:
        directory = self.project / subagent_of / "subagents" if subagent_of else self.project
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{name}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def close(self) -> None:
        self._tmp.cleanup()


class ReadingTranscripts(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_a_request_repeated_on_several_lines_is_one_request_with_the_largest_counters(self) -> None:
        path = self.ws.transcript(
            "s1", line("m1", output_tokens=10), line("m1", output_tokens=50), line("m1", output_tokens=30), line("m2", output_tokens=7),
        )
        requests = ub.read_requests(path)
        self.assertEqual(sorted(requests), ["m1", "m2"])
        self.assertEqual(requests["m1"]["output"], 50)

    def test_the_synthetic_model_zero_usage_and_garbage_lines_are_skipped(self) -> None:
        path = self.ws.transcript(
            "s1", line("m1", model="<synthetic>"), line("m2", input_tokens=0, output_tokens=0), "not json {", json.dumps({"type": "user"}),
            line("m3"),
        )
        self.assertEqual(sorted(ub.read_requests(path)), ["m3"])

    def test_cache_writes_are_split_by_ttl_and_unaccounted_ones_count_as_five_minute(self) -> None:
        detailed = ub.read_requests(self.ws.transcript("a", line("d", cache_write=1000, detail={"ephemeral_5m_input_tokens": 300, "ephemeral_1h_input_tokens": 600})))["d"]
        self.assertEqual((detailed["cache_write_5m"], detailed["cache_write_1h"]), (400, 600))
        plain = ub.read_requests(self.ws.transcript("b", line("p", cache_write=250)))["p"]
        self.assertEqual((plain["cache_write_5m"], plain["cache_write_1h"]), (250, 0))

    def test_a_session_that_changed_branch_is_split_by_the_branch_on_each_line(self) -> None:
        path = self.ws.transcript("s1", line("m1", branch="feat/a"), line("m2", branch="feat/b"), line("m3", branch=""))
        branches = {key: record["branch"] for key, record in ub.read_requests(path).items()}
        self.assertEqual(branches, {"m1": "feat/a", "m2": "feat/b", "m3": ub.UNKNOWN_BRANCH})

    def test_subagent_transcripts_are_found_and_flagged(self) -> None:
        self.ws.transcript("s1", line("m1"))
        self.ws.transcript("agent-1", line("a1", session=""), subagent_of="s1")
        found = {path.name for path in ub.transcript_files(self.ws.projects)}
        self.assertEqual(found, {"s1.jsonl", "agent-1.jsonl"})
        record = ub.read_requests(self.ws.project / "s1" / "subagents" / "agent-1.jsonl")["a1"]
        self.assertTrue(record["subagent"])
        self.assertEqual(record["session"], "s1")  # a subagent with no session id is attributed to its parent session

    def test_requests_with_no_id_do_not_collide_on_one_key(self) -> None:
        bare = json.dumps({"type": "assistant", "message": {"model": "claude-sonnet-5-5", "usage": {"input_tokens": 3, "output_tokens": 1}}})
        requests = ub.read_requests(self.ws.transcript("s1", bare, bare))
        self.assertEqual(sorted(requests), ["s1.jsonl:1", "s1.jsonl:2"])

    def test_other_projects_are_not_read(self) -> None:
        other = self.ws.projects / "-Users-me-Elsewhere"
        other.mkdir()
        (other / "x.jsonl").write_text(line("zz") + "\n", encoding="utf-8")
        self.ws.transcript("s1", line("m1"))
        self.assertEqual({path.parent.name for path in ub.transcript_files(self.ws.projects)}, {"-Users-me-Vote-App"})


class TheLedger(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def test_collecting_twice_adds_nothing_the_second_time(self) -> None:
        self.ws.transcript("s1", line("m1"), line("m2"))
        first = ub.collect(self.ws.projects, self.ws.ledger)
        second = ub.collect(self.ws.projects, self.ws.ledger)
        self.assertEqual((first["new"], first["ledger"]), (2, 2))
        self.assertEqual((second["new"], second["updated"], second["ledger"]), (0, 0, 2))

    def test_the_ledger_keeps_a_request_after_its_transcript_is_deleted(self) -> None:
        path = self.ws.transcript("s1", line("m1"))
        ub.collect(self.ws.projects, self.ws.ledger)
        path.unlink()
        counts = ub.collect(self.ws.projects, self.ws.ledger)
        self.assertEqual(counts["ledger"], 1)
        self.assertEqual(list(ub.load_ledger(self.ws.ledger)), ["m1"])

    def test_a_request_caught_while_streaming_is_updated_upward_and_never_down(self) -> None:
        path = self.ws.transcript("s1", line("m1", output_tokens=5))
        ub.collect(self.ws.projects, self.ws.ledger)
        path.write_text(line("m1", output_tokens=80) + "\n", encoding="utf-8")
        self.assertEqual(ub.collect(self.ws.projects, self.ws.ledger)["updated"], 1)
        path.write_text(line("m1", output_tokens=20) + "\n", encoding="utf-8")
        ub.collect(self.ws.projects, self.ws.ledger)
        self.assertEqual(ub.load_ledger(self.ws.ledger)["m1"]["output"], 80)

    def test_a_request_first_seen_without_a_branch_is_repaired_but_a_known_branch_is_never_replaced(self) -> None:
        path = self.ws.transcript("s1", line("m1", branch=""), line("m2", branch="feat/a"))
        ub.collect(self.ws.projects, self.ws.ledger)
        path.write_text(line("m1", branch="feat/b") + "\n" + line("m2", branch="feat/z") + "\n", encoding="utf-8")
        ub.collect(self.ws.projects, self.ws.ledger)
        ledger = ub.load_ledger(self.ws.ledger)
        self.assertEqual((ledger["m1"]["branch"], ledger["m2"]["branch"]), ("feat/b", "feat/a"))

    def test_a_malformed_ledger_line_stops_the_run_with_its_position_and_keeps_the_file(self) -> None:
        self.ws.ledger.parent.mkdir(parents=True)
        good = json.dumps({"key": "m1", "ts": "", "branch": "b", "model": "m", "session": "s", "subagent": False, **dict.fromkeys(ub.COUNTERS, 1)})
        self.ws.ledger.write_text(good + "\n{truncated\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"ledger\.jsonl:2: not a ledger record"):
            ub.collect(self.ws.projects, self.ws.ledger)
        self.assertIn("{truncated", self.ws.ledger.read_text(encoding="utf-8"))  # nothing was overwritten

    def test_a_failed_save_leaves_the_old_ledger_and_no_temporary_file(self) -> None:
        self.ws.transcript("s1", line("m1"))
        ub.collect(self.ws.projects, self.ws.ledger)
        before = self.ws.ledger.read_text(encoding="utf-8")
        self.ws.transcript("s2", line("m9"))
        with mock.patch.object(ub.os, "replace", side_effect=OSError("disk full")), self.assertRaises(OSError):
            ub.collect(self.ws.projects, self.ws.ledger)
        self.assertEqual(self.ws.ledger.read_text(encoding="utf-8"), before)
        self.assertEqual(sorted(p.name for p in self.ws.ledger.parent.iterdir()), ["ledger.jsonl", "ledger.jsonl.lock"])

    def test_the_ledger_holds_no_message_text(self) -> None:
        self.ws.transcript("s1", line("m1", text="SECRET-PROMPT-TEXT"))
        ub.collect(self.ws.projects, self.ws.ledger)
        body = self.ws.ledger.read_text(encoding="utf-8")
        self.assertNotIn("SECRET-PROMPT-TEXT", body)
        self.assertEqual(
            set(json.loads(body)), {"key", "model", "ts", "session", "branch", "subagent", *ub.COUNTERS},
        )


class Cost(unittest.TestCase):
    def record(self, **fields: Any) -> dict[str, Any]:
        return {"model": "claude-sonnet-5-5", **dict.fromkeys(ub.COUNTERS, 0), **fields}

    def test_a_request_is_priced_from_the_table(self) -> None:
        # sonnet 5.5: input 2, 5m write 2.5, 1h write 4, read 0.10, output 10 (USD per million tokens)
        cost = ub.request_cost(self.record(input=1_000_000, output=1_000_000, cache_write_5m=1_000_000, cache_write_1h=1_000_000, cache_read=1_000_000), PRICING)
        self.assertAlmostEqual(cost or 0, 2 + 10 + 2.5 + 4 + 0.10)

    def test_a_model_with_no_price_is_unpriced_not_guessed(self) -> None:
        self.assertIsNone(ub.request_cost(self.record(model="claude-some-future-model", input=5), PRICING))

    def test_haiku_is_priced_by_the_length_of_the_prompt_cache_tokens_included(self) -> None:
        short = ub.request_cost(self.record(model="claude-haiku-5-5", input=100_000, output=1_000_000), PRICING)
        self.assertAlmostEqual(short or 0, 100_000 * 0.10 / 1e6 + 0.50)
        long_by_cache = ub.request_cost(self.record(model="claude-haiku-5-5", input=1, cache_read=100_000, output=1_000_000), PRICING)
        self.assertAlmostEqual(long_by_cache or 0, 1 * 0.50 / 1e6 + 100_000 * 0.05 / 1e6 + 2.50)

    def test_the_shipped_price_table_is_complete_and_dated(self) -> None:
        self.assertTrue(PRICING["source"].startswith("https://") and PRICING["as_of"])
        for name, model in PRICING["models"].items():
            for tier in ("standard", *(["long_prompt"] if "long_prompt_threshold" in model else [])):
                self.assertEqual(set(model[tier]), set(ub.COUNTERS), f"{name} {tier}")


class TheReport(unittest.TestCase):
    def requests(self) -> list[dict[str, Any]]:
        def record(key: str, branch: str, ts: str, *, model: str = "claude-sonnet-5-5", session: str = "s1", subagent: bool = False, **tokens: int) -> dict[str, Any]:
            return {"key": key, "model": model, "ts": ts, "session": session, "branch": branch, "subagent": subagent, **dict.fromkeys(ub.COUNTERS, 0), **tokens}

        return [
            record("1", "feat/a", "2026-12-01T00:00:00Z", output=1_000_000),
            record("2", "feat/a", "2026-12-02T00:00:00Z", session="s2", subagent=True, input=1_000_000),
            record("3", "feat/b", "2026-12-03T00:00:00Z", output=3_000_000),
            record("4", "feat/c", "2026-12-04T00:00:00Z", model="claude-unknown", output=7),
        ]

    PRS: ClassVar[dict[str, dict[str, Any]]] = {
        "feat/a": {"number": 11, "state": "MERGED"},
        "feat/b": {"number": 12, "state": "MERGED"},
        "feat/c": {"number": 13, "state": "OPEN"},
    }

    def test_rows_are_per_branch_with_their_pr_and_sorted_by_size(self) -> None:
        rows = ub.summarise(self.requests(), self.PRS, PRICING)
        self.assertEqual([row["branch"] for row in rows], ["feat/b", "feat/a", "feat/c"])
        a = next(row for row in rows if row["branch"] == "feat/a")
        self.assertEqual((a["pr"], a["state"], a["sessions"], a["requests"], a["subagent_requests"]), (11, "merged", 2, 2, 1))
        self.assertAlmostEqual(a["cost"], 10 + 2)

    def test_an_unpriced_model_is_counted_as_tokens_and_flagged(self) -> None:
        c = next(row for row in ub.summarise(self.requests(), self.PRS, PRICING) if row["branch"] == "feat/c")
        self.assertEqual((c["tokens"], c["cost"], c["unpriced_requests"]), (7, 0.0, 1))

    def test_a_branch_with_no_pr_says_so(self) -> None:
        rows = ub.summarise(self.requests(), {}, PRICING)
        self.assertTrue(all(row["pr"] is None and row["state"] == "no pr" for row in rows))

    def test_since_is_inclusive_and_until_exclusive(self) -> None:
        rows = ub.summarise(self.requests(), self.PRS, PRICING, since="2026-12-02", until="2026-12-04")
        self.assertEqual(sorted(row["branch"] for row in rows), ["feat/a", "feat/b"])
        self.assertEqual(next(row for row in rows if row["branch"] == "feat/a")["requests"], 1)

    def test_the_baseline_is_the_median_over_merged_prs_only(self) -> None:
        summary = ub.merged_summary(ub.summarise(self.requests(), self.PRS, PRICING))
        self.assertEqual(summary["merged_prs"], 2)
        self.assertEqual(summary["median_tokens"], 2_500_000)  # (2,000,000 + 3,000,000) / 2
        self.assertEqual(ub.merged_summary(ub.summarise(self.requests(), {}, PRICING)), {"merged_prs": 0})

    def test_a_request_with_no_timestamp_is_kept_by_a_date_filter(self) -> None:
        undated = [{**self.requests()[0], "key": "x", "ts": ""}]
        rows = ub.summarise(undated, self.PRS, PRICING, since="2026-12-01")
        self.assertEqual(rows[0]["requests"], 1)

    def test_a_pr_from_an_integration_branch_does_not_claim_its_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prs.json"
            path.write_text(json.dumps([
                {"number": 7, "headRefName": "develop", "state": "MERGED"},
                {"number": 8, "headRefName": "polity", "state": "MERGED"},
                {"number": 9, "headRefName": "feat/a", "state": "MERGED"},
            ]), encoding="utf-8")
            self.assertEqual(sorted(ub.load_prs(path)), ["feat/a"])

    def test_unpriced_models_are_named_and_their_requests_are_called_out_in_the_headline(self) -> None:
        prs = {**self.PRS, "feat/c": {"number": 13, "state": "MERGED"}}
        rows = ub.summarise(self.requests(), prs, PRICING)
        summary = ub.merged_summary(rows)
        self.assertEqual(summary["unpriced_models"], ["claude-unknown"])
        text = ub.render_markdown(rows, summary, PRICING)
        self.assertIn("leave out 1 requests of models with no price (claude-unknown)", text)
        self.assertIn("Models with no price in pricing.json", text)

    def test_a_reused_branch_name_takes_the_latest_pr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prs.json"
            path.write_text(json.dumps([{"number": 5, "headRefName": "x", "state": "CLOSED"}, {"number": 9, "headRefName": "x", "state": "MERGED"}]), encoding="utf-8")
            self.assertEqual(ub.load_prs(path)["x"]["number"], 9)
        self.assertEqual(ub.load_prs(None), {})

    def test_the_markdown_names_the_price_source_and_says_it_is_not_an_invoice(self) -> None:
        rows = ub.summarise(self.requests(), self.PRS, PRICING)
        text = ub.render_markdown(rows, ub.merged_summary(rows), PRICING)
        self.assertIn("`feat/a`", text)
        self.assertIn("as of " + PRICING["as_of"], text)
        self.assertIn("not an invoice", text)
        self.assertIn("unpriced", text)
        self.assertIn("working directory", text)  # the attribution caveat travels with every report


def stamp_line(
    msg_id: str, *, model: str = "claude-sonnet-5-5", effort: str = "high", advisor: str = "claude-opus-5-5", version: str = "2.1.325",
    branch: str = "feat/x",
) -> str:
    """A line shaped like a real transcript's assistant line (the extra keys are the ones a real one carries)."""
    entry: dict[str, Any] = {
        "type": "assistant", "gitBranch": branch, "perTurnEffort": effort, "requestedModel": model, "madeBy": "user",
        "message": {"id": msg_id, "model": model, "usage": {"input_tokens": 1, "output_tokens": 1}},
    }
    entry.update({key: value for key, value in (("effort", effort), ("advisorModel", advisor), ("version", version)) if value})
    return json.dumps(entry)


class Stamp(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.addCleanup(self.ws.close)

    def stamp(self, *lines: str) -> str:
        return ub.render_stamp(ub.session_stamp([self.ws.transcript("s1", *lines)]))

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ub.main(["stamp", "--projects-dir", str(self.ws.projects), "--project-glob", "*Vote-App*", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_one_session_is_one_line_with_model_effort_advisor_and_version(self) -> None:
        self.assertEqual(self.stamp(stamp_line("a"), stamp_line("b")), "claude-sonnet-5-5, effort high, advisor claude-opus-5-5, Claude Code 2.1.325")

    def test_fields_the_transcript_does_not_have_are_left_out_not_invented(self) -> None:
        self.assertEqual(self.stamp(stamp_line("a", effort="", advisor="", version="")), "claude-sonnet-5-5")

    def test_a_value_that_is_not_text_is_ignored_rather_than_printed(self) -> None:
        odd = json.loads(stamp_line("a"))
        odd["advisorModel"], odd["version"] = {"unexpected": 1}, 325
        self.assertEqual(self.stamp(json.dumps(odd)), "claude-sonnet-5-5, effort high")

    def test_a_request_written_on_several_lines_counts_once_so_the_commonest_model_is_the_one_with_most_requests(self) -> None:
        busy = [stamp_line("a")] * 5  # one request streamed over five lines
        steady = [stamp_line("b", model="claude-opus-5-5", effort="low", advisor="", version="2.1.347"), stamp_line("c", model="claude-opus-5-5", effort="low", advisor="", version="2.1.347")]
        stamp = ub.session_stamp([self.ws.transcript("s1", *busy, *steady)])
        self.assertEqual([combo["requests"] for combo in stamp["combinations"]], [2, 1])
        self.assertEqual(self.stamp(*busy, *steady), "claude-opus-5-5, effort low, Claude Code 2.1.347 + claude-sonnet-5-5, effort high, advisor claude-opus-5-5, Claude Code 2.1.325")

    def test_synthetic_replies_and_garbage_lines_are_ignored_and_the_result_is_exact(self) -> None:
        text = self.stamp("{broken", stamp_line("a", model="<synthetic>"), json.dumps({"type": "user"}), stamp_line("b"))
        self.assertEqual(text, "claude-sonnet-5-5, effort high, advisor claude-opus-5-5, Claude Code 2.1.325")
        self.assertEqual(ub.session_stamp([self.ws.transcript("only-synthetic", stamp_line("a", model="<synthetic>"))])["combinations"], [])

    def test_a_branch_filter_keeps_only_that_branchs_lines_across_sessions(self) -> None:
        one = self.ws.transcript("one", stamp_line("a", branch="feat/a"), stamp_line("b", branch="feat/other", model="claude-haiku-5-5"))
        two = self.ws.transcript("two", stamp_line("c", branch="feat/a", model="claude-opus-5-5", version="2.1.347"))
        stamp = ub.session_stamp([one, two], "feat/a")
        self.assertEqual(sorted(combo["model"] for combo in stamp["combinations"]), ["claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertEqual(ub.session_stamp([one, two], "feat/none")["combinations"], [])

    def test_the_same_message_id_in_two_sessions_is_two_requests(self) -> None:
        stamp = ub.session_stamp([self.ws.transcript("one", stamp_line("a")), self.ws.transcript("two", stamp_line("a"))])
        self.assertEqual(stamp["combinations"][0]["requests"], 2)

    def test_the_project_directory_is_the_current_directory_with_every_odd_character_a_dash(self) -> None:
        self.assertEqual(
            ub.claude_project_dir(Path("/p"), Path("/Users/me/Documents/Projet_Dev/Vote-App")), Path("/p/-Users-me-Documents-Projet-Dev-Vote-App"),
        )

    def test_the_latest_session_is_the_most_recently_written_main_transcript_and_not_a_subagent(self) -> None:
        old = self.ws.transcript("old", stamp_line("a"))
        new = self.ws.transcript("new", stamp_line("b"))
        sub = self.ws.transcript("agent-1", stamp_line("c"), subagent_of="old")
        os.utime(old, (1_000, 1_000))
        os.utime(new, (2_000, 2_000))
        os.utime(sub, (3_000, 3_000))
        self.assertEqual(ub.latest_session([self.ws.project]), new)
        self.assertIsNone(ub.latest_session([self.ws.root / "nowhere"]))

    def test_the_command_prints_the_line_selects_a_session_and_fails_loudly(self) -> None:
        self.ws.transcript("s1", stamp_line("a"))
        self.ws.transcript("s2", stamp_line("b", model="claude-opus-5-5", effort="low", advisor="", version="2.1.347", branch="feat/y"))
        code, out, _ = self.run_cli("--session", "s1")
        self.assertEqual(code, 0)
        self.assertIn("claude-sonnet-5-5, effort high", out)
        code, out, _ = self.run_cli("--session", "s2", "--json")
        self.assertEqual((code, json.loads(out)["combinations"][0]["claude_code"]), (0, "2.1.347"))
        code, out, _ = self.run_cli("--branch", "feat/y")
        self.assertEqual((code, out.strip()), (0, "claude-opus-5-5, effort low, Claude Code 2.1.347"))
        self.assertEqual(self.run_cli("--session", "nope")[0], 1)
        self.assertIn("no model reply found on branch feat/zzz", self.run_cli("--branch", "feat/zzz")[2])

    def test_a_session_value_that_could_match_or_reach_other_files_is_refused(self) -> None:
        self.ws.transcript("s1", stamp_line("a"))
        for bad in ("*", "s?", "../s1", "s1/../s1", "/etc/passwd"):
            code, _, err = self.run_cli("--session", bad)
            self.assertEqual((code, "not a session id" in err), (1, True), bad)

    def test_with_no_project_for_the_current_directory_it_says_so_instead_of_guessing_another(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ub.main(["stamp", "--projects-dir", str(self.ws.projects)])  # cwd is not a project of the workspace
        self.assertEqual(code, 1)
        self.assertIn("no session transcript found for this directory", err.getvalue())


class CommandLine(unittest.TestCase):
    def test_collect_then_report_end_to_end(self) -> None:
        ws = Workspace()
        self.addCleanup(ws.close)
        ws.transcript("s1", line("m1", output_tokens=1_000_000, branch="feat/a"))
        prs = ws.root / "prs.json"
        prs.write_text(json.dumps([{"number": 1, "headRefName": "feat/a", "state": "MERGED"}]), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(ub.main(["collect", "--projects-dir", str(ws.projects), "--ledger", str(ws.ledger)]), 0)
            out.truncate(0), out.seek(0)
            self.assertEqual(ub.main(["report", "--ledger", str(ws.ledger), "--prs", str(prs), "--json"]), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["summary"]["merged_prs"], 1)
        self.assertEqual(report["rows"][0]["pr"], 1)


if __name__ == "__main__":
    unittest.main()
