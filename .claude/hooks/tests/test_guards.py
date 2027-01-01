"""Decision tests for the Claude Code guardrail hooks (stdlib only).

Run: python3 -m unittest discover -s .claude/hooks/tests -v
Each case feeds a real hook payload on stdin, the way Claude Code does, and
checks the decision printed (deny / ask / nothing).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))

import session_ci_status  # noqa: E402


def run(hook: str, payload: dict, env: dict | None = None) -> dict | None:
    res = subprocess.run([sys.executable, str(HOOKS / hook)], input=json.dumps(payload), capture_output=True,
                         text=True, timeout=60, env={**os.environ, **(env or {})})
    assert res.returncode == 0, res.stderr
    out = res.stdout.strip()
    return json.loads(out) if out else None


def decision(out: dict | None) -> str | None:
    if out is None:
        return None
    if "decision" in out:
        return out["decision"]
    spec = out.get("hookSpecificOutput", {})
    return spec.get("permissionDecision") or ("context" if "additionalContext" in spec else None)


# Built at runtime so this file's own source never reads as the commands it tests.
PUSH = "git " + "push"


class BashGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ok = Path(self.tmp.name, "ok.sh")
        self.ok.write_text("echo 'all good'; exit 0\n")
        self.bad = Path(self.tmp.name, "bad.sh")
        self.bad.write_text("echo 'F401 unused import'; exit 1\n")
        self.env = {"GUARD_FAST_GATE": str(self.ok)}

    def tearDown(self):
        self.tmp.cleanup()

    def bash(self, cmd: str, env: dict | None = None) -> str | None:
        return decision(run("bash_guard.py", {"tool_name": "Bash", "tool_input": {"command": cmd}}, env or self.env))

    def test_denies_history_rewrites_and_protected_pushes(self):
        for cmd in [f"{PUSH} --force origin feat/x", f"{PUSH} -f", f"{PUSH} origin +feat/x",
                    f"{PUSH} origin polity", f"{PUSH} origin HEAD:refs/heads/develop",
                    f"{PUSH} origin feat/x:main", f"{PUSH} --no-verify origin feat/x",
                    "git reset --hard HEAD~1", "git commit --no-verify -m x",
                    f"cd x && {PUSH} --force-with-lease"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd), "deny")

    def test_denies_self_approval_and_merges(self):
        for cmd in ["gh pr merge 724 --merge", "gh pr comment 724 --body '/reviewed abc1234'",
                    "gh pr edit 724 --add-label reviewed",
                    "gh api repos/o/r/statuses/abc -f state=success -f context=human-review",
                    "gh api -X PUT repos/o/r/pulls/1/merge"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd), "deny")

    def test_asks_before_oracle_regeneration_and_ratchet_updates(self):
        for cmd in ["PYTHONHASHSEED=0 python fast_api_voter/scripts/gen_engine_parity.py",
                    "cd fast_api_voter && python -m pytest --snapshot-update",
                    "npx playwright test --update-snapshots",
                    "./scripts/check_quality_ratchet.sh --update"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd), "ask")

    def test_asks_before_shell_writes_to_guardrail_files(self):
        for cmd in ["echo x > .mergify.yml", "sed -i 's/a/b/' .github/workflows/e2e.yml",
                    "cat a | tee .claude/settings.json", "rm .claude/hooks/bash_guard.py",
                    "cp /tmp/x .github/quality-baseline.json",
                    "git checkout polity -- .github/workflows/audit.yml"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd), "ask")

    def test_reads_and_unrelated_commands_pass(self):
        for cmd in ["cat .mergify.yml", "python3 scripts/check_mergify_protected_paths.py 2>/dev/null",
                    "grep -n x .github/workflows/e2e.yml > /tmp/out.txt", "git status", "npm run lint",
                    "cp .mergify.yml /tmp/backup.yml"]:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.bash(cmd))

    def test_heredoc_bodies_are_data_not_commands(self):
        cmd = f"cat > /tmp/notes.txt <<'EOF'\n{PUSH} --force origin polity\nEOF\necho done"
        self.assertIsNone(self.bash(cmd))

    def test_review_findings_bypasses_are_closed(self):
        # Separators inside a quoted body, multi-line bodies, git global options,
        # background `&`, here-strings and unterminated heredocs.
        for cmd in ['gh pr comment 1 --body "ok; /reviewed abc1234"',
                    'gh pr comment 1 --body "looks good\n/reviewed abc1234"',
                    "gh pr comment 1 --body-file - <<'EOF'\n/reviewed abc1234\nEOF",
                    f"git -C . {PUSH[4:]} --force", f"git --no-pager -c x=y {PUSH[4:]} -f",
                    f"sleep 1 & {PUSH} --force", f'cat <<< "x"; {PUSH} --force',
                    f"cat <<EOF\nnot closed\n{PUSH} --force"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd), "deny")

    def test_implicit_push_destination_is_the_current_branch(self):
        on_polity = {**self.env, "GUARD_CURRENT_BRANCH": "polity"}
        for cmd in [PUSH, f"{PUSH} origin", f"{PUSH} -u origin HEAD", f"git -C sub {PUSH[4:]}"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd, on_polity), "deny")
        on_feature = {**self.env, "GUARD_CURRENT_BRANCH": "feat/x"}
        self.assertIsNone(self.bash(f"{PUSH} -u origin HEAD", on_feature))
        self.assertIsNone(self.bash(f"{PUSH} origin feat/x", on_polity))  # explicit destination wins

    def test_mentioning_reviewed_in_prose_is_fine(self):
        msg = "git commit -q -F - <<'EOF'\nfix: deny /reviewed when a command calls gh or the API\nEOF"
        self.assertIsNone(self.bash(msg))
        self.assertIsNone(self.bash("grep -rn '/reviewed' .github/workflows/human-review.yml"))

    def test_redirections_stay_whole(self):
        self.assertEqual(self.bash("echo hi 2>&1 | tee .mergify.yml"), "ask")
        self.assertIsNone(self.bash("python3 x.py 2>&1 | tail -5"))

    def test_audit_bypasses_are_closed(self):
        """The 2026-10-06 CI audit: routes to merge or approve that the REST
        path checks above did not see."""
        rv = "/review" + "ed"
        flagged = Path(self.tmp.name, "flagged.md")
        flagged.write_text(f"looks good\n{rv} abc1234\n")
        plain = Path(self.tmp.name, "plain.md")
        plain.write_text("looks good\n")
        for cmd in ['gh api graphql -f query="mutation { mergePullRequest(input: {pullRequestId: 1}) { clientMutationId } }"',
                    'gh api graphql -f query="mutation { enablePullRequestAutoMerge(input: {pullRequestId: 1}) { clientMutationId } }"',
                    "curl -X PUT -H 'Authorization: token t' https://api.github.com/repos/o/r/pulls/1/merge",
                    "curl -d '{\"state\":\"success\"}' https://api.github.com/repos/o/r/statuses/abc",
                    "wget --post-data=x https://api.github.com/graphql",
                    f"gh pr comment 1 --body-file {flagged}",
                    f"gh pr comment 1 --body-file={flagged}",
                    f"gh api repos/o/r/issues/1/comments -F body=@{flagged}",
                    "gh pr comment 1 --body-file -",
                    "gh issue edit 5 --add-label reviewed"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd), "deny")
        for cmd in ['gh api graphql -f query="{ viewer { login } }"',
                    "curl -s https://api.github.com/repos/o/r/pulls/1",
                    f"gh pr comment 1 --body-file {plain}",
                    "gh issue edit 5 --add-label bug"]:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.bash(cmd))

    def test_file_borne_bodies_and_queries_are_read(self):
        """Review of the audit fix: every way gh takes a body, field or query from
        a file, resolved against the command's own working directory."""
        rv = "/review" + "ed"
        d = Path(self.tmp.name)
        (d / "c.md").write_text(f"{rv} abc1234\n")
        (d / "c.json").write_text('{"body": "%s abc1234"}' % rv)
        (d / "m.graphql").write_text("mutation { merge" + "PullRequest(input: {pullRequestId: 1}) { clientMutationId } }")
        (d / "q.graphql").write_text("{ viewer { login } }")
        (d / "ok.md").write_text("looks good\n")

        def at(cmd: str) -> str | None:  # run with the payload's cwd set to the temp dir
            payload = {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(d)}
            return decision(run("bash_guard.py", payload, self.env))

        for cmd in ["gh pr comment 1 -F c.md", "gh issue comment 1 --body-file c.md",
                    "gh api repos/o/r/issues/1/comments --input c.json",
                    "gh api repos/o/r/issues/1/comments --field=body=@c.md",
                    "gh api repos/o/r/issues/1/comments -Fbody=@c.md",
                    "gh api graphql -F query=@m.graphql",
                    "gh pr comment 1 --body-file missing.md",
                    "gh pr comment 1 --body-file -",
                    "gh api repos/o/r/issues/1/comments --input -",
                    "gh api -X POST repos/o/r/merges -f base=polity -f head=feat/x",
                    "gh pr edit 1 --add-label=reviewed",
                    "gh api graphql -f query='mutation{addLabelsToLabelable(input:{labelableId:\"PR_x\",labelIds:[\"LA_1\"]}){clientMutationId}}'",
                    "gh api graphql -f query='mutation{submitPullRequestReview(input:{pullRequestReviewId:\"R\",event:APPROVE}){clientMutationId}}'",
                    "curl -X POST -d '{\"labels\":[\"x\"]}' https://api.github.com/repos/o/r/issues/1/labels",
                    "https POST api.github.com/repos/o/r/pulls/1/merge"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(at(cmd), "deny")
        (d / "pr.md").write_text(f"Held: the owner comments {rv} abc1234 after reading.\n")
        for cmd in ["gh pr comment 1 -F ok.md", "gh api graphql -F query=@q.graphql",
                    "gh pr create --title t --body-file -", "gh pr edit 1 --add-label=bug",
                    # A PR description may quote the approval command; only comments count.
                    "gh pr create --title t --body-file pr.md",
                    "gh api repos/o/r/pulls --input -", "gh api repos/o/r/pulls/9 -X PATCH --input pr.md"]:
            with self.subTest(cmd=cmd):
                self.assertIsNone(at(cmd))

    def test_shell_writes_to_generated_oracles_ask(self):
        for path in ["voter-app/src/lib/__fixtures__/engineParity.json", "fast_api_voter/openapi.gen.json",
                     "voter-app/src/api/types.gen.ts", "CLAUDE.md", "scripts/oracle_diff_report.py",
                     "fast_api_voter/api/domain/polity/journal_invariants.py"]:
            with self.subTest(path=path):
                self.assertEqual(self.bash(f"sed -i s/a/b/ {path}"), "ask")

    def test_push_runs_the_fast_gate(self):
        self.assertIsNone(self.bash(f"{PUSH} -u origin feat/x"))
        out = run("bash_guard.py", {"tool_input": {"command": f"{PUSH} -u origin feat/x"}},
                  {"GUARD_FAST_GATE": str(self.bad)})
        self.assertEqual(decision(out), "deny")
        self.assertIn("F401", out["hookSpecificOutput"]["permissionDecisionReason"])


def edit(path: str, old: str, new: str) -> str | None:
    return decision(run("edit_guard.py", {"tool_name": "Edit", "tool_input": {
        "file_path": path, "old_string": old, "new_string": new}}))


class ModelServerGuard(unittest.TestCase):
    STARTS = [
        "llama-server -m m.gguf --port 8080",
        "/opt/llama.cpp/llama-server -m m.gguf",
        "vllm serve Qwen/Qwen3-8B-AWQ",
        "python3 -m vllm.entrypoints.openai.api_server --model x",
        "cd fast_api_voter && docker compose -f docker-compose.llm.yml up -d",
        "docker run --gpus all ghcr.io/ggml-org/llama.cpp:server-cuda -m /m.gguf",
        "systemd-run --user --unit=polity-x docker compose -f docker-compose.llm.yml up",
        "nohup llama-server -m m.gguf &",
        "bash -lc 'ollama serve'",
        "docker start ollama-polity",
        "docker run --gpus all -d ollama/ollama",
        "for m in a b; do llama-server -m $m; done",
        "(llama-server -m m.gguf)",
        "exec llama-server -m m.gguf",
        "COMPOSE_FILE=docker-compose.llm.yml docker compose up -d",
        "bash fast_api_voter/scripts/vllm_bump_protocol.sh v0.37.0",
        "setsid nohup scripts/vllm_bump_protocol.sh v0.37.0 > /dev/null 2>&1 &",
        "./scripts/schema_order_live_ab.sh",
    ]
    HARMLESS = [
        "llama-server --version",
        "docker compose -f docker-compose.llm.yml down",
        "docker logs vllm",
        "docker ps --filter name=llama",
        "docker compose up -d",
        "grep -r 'vllm serve' docs",
        "nvidia-smi",
    ]

    def bash(self, cmd: str, agent: str | None, busy: str) -> str | None:
        payload = {"tool_name": "Bash", "tool_input": {"command": cmd}}
        if agent:
            payload["agent_type"] = agent
        return decision(run("bash_guard.py", payload, {"GUARD_GPU_BUSY": busy}))

    def test_only_gpu_runner_starts_a_server(self):
        for cmd in self.STARTS:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.bash(cmd, "polity-engine", "0"), "deny")
                self.assertIsNone(self.bash(cmd, "gpu-runner", "0"))
                self.assertIsNone(self.bash(cmd, None, "0"))

    def test_no_second_server_on_a_busy_card(self):
        for agent in ("gpu-runner", None):
            with self.subTest(agent=agent):
                self.assertEqual(self.bash(self.STARTS[0], agent, "1"), "deny")

    def test_two_servers_in_one_command(self):
        self.assertEqual(self.bash("llama-server -m a & llama-server -m b &", "gpu-runner", "0"), "deny")

    def test_other_commands_pass(self):
        for cmd in self.HARMLESS:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.bash(cmd, "polity-engine", "1"))


class OtherWorktree(unittest.TestCase):
    """The hooks in a throwaway repository, with a second worktree beside it."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        main, self.tree = self.tmp / "main", self.tmp / "tree"
        shutil.copytree(HOOKS, main / ".claude/hooks", ignore=shutil.ignore_patterns("__pycache__", "tests"))
        self.gate(main, "exit 0")
        git = ["git", "-C", str(main), "-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-q", "-b", "polity"], ["add", "-A"], ["commit", "-qm", "x"],
                     ["worktree", "add", "-q", "-b", "feat/x", str(self.tree)]):
            subprocess.run([*git, *args], check=True, capture_output=True)
        self.gate(self.tree, "echo 'gate of the other worktree'; exit 1")
        self.hooks = main / ".claude/hooks"
        self.main = main

    def gate(self, checkout: Path, body: str):
        path = checkout / "scripts/fast-gate.sh"
        path.parent.mkdir(exist_ok=True)
        path.write_text(body + "\n")

    def hook(self, name: str, payload: dict) -> dict | None:
        return run(str(self.hooks / name), payload)

    def bash(self, cmd: str) -> dict | None:
        return self.hook("bash_guard.py", {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(self.main)})

    def reason(self, out: dict | None) -> str:
        self.assertEqual(decision(out), "deny")
        return out["hookSpecificOutput"]["permissionDecisionReason"]

    def test_a_push_runs_the_gate_of_the_worktree_it_leaves_from(self):
        for cmd in [f"cd {self.tree} && {PUSH} origin feat/x", f"git -C {self.tree} push origin feat/x",
                    f"(cd {self.tree} && {PUSH} origin feat/x)"]:
            with self.subTest(cmd=cmd):
                self.assertIn("gate of the other worktree", self.reason(self.bash(cmd)))

    def test_an_implicit_push_reads_the_branch_of_the_directory_it_leaves_from(self):
        self.assertIn("current branch, polity", self.reason(self.bash(f"cd -P . && {PUSH}")))

    def test_denies_a_push_from_a_directory_it_cannot_resolve(self):
        for cmd in [f'cd "$WT" && {PUSH}', f"cd - && {PUSH}", f'cd "$(pwd)" && {PUSH}',
                    f"cd /nonexistent && {PUSH} origin feat/x", 'git -C "$WT" push']:
            with self.subTest(cmd=cmd):
                self.assertIn("can't tell which directory", self.reason(self.bash(cmd)))

    def test_a_folder_that_only_looks_like_a_checkout_runs_nothing(self):
        fake = self.tmp / "fake"
        shutil.copytree(self.hooks, fake / ".claude/hooks")
        self.gate(fake, f"touch {self.tmp / 'ran'}; exit 1")
        self.assertIsNone(decision(self.bash(f"git -C {fake} push origin feat/x")))
        self.assertFalse((self.tmp / "ran").exists())

    def test_guardrail_files_of_another_worktree_are_guarded(self):
        def asked(rel: str) -> str | None:
            return decision(self.hook("edit_guard.py", {"tool_name": "Edit", "tool_input": {
                "file_path": str(self.tree / rel), "old_string": "a", "new_string": "b"}}))

        self.assertEqual(asked("voter-app/vitest.config.ts"), "ask")
        self.assertIsNone(asked("voter-app/src/lib/x.ts"))


class EditGuard(unittest.TestCase):
    def test_asks_on_added_silencers(self):
        cases = [("voter-app/src/lib/x.test.ts", "it('a', f)", "it.skip('a', f)"),
                 ("voter-app/src/lib/x.ts", "const a = b", "const a = b as any"),
                 ("fast_api_voter/api/x.py", "import os", "import os  # noqa: F401"),
                 ("fast_api_voter/api/tests/test_x.py", "def test_a():", "@pytest.mark.skip\ndef test_a():"),
                 ("voter-app/src/x.tsx", "f()", "// @ts-expect-error\nf()"),
                 ("fast_api_voter/api/x.py", "for x in xs:", "for x in xs:  # pragma: no branch"),
                 ("voter-app/src/lib/x.ts", "if (a) {", "/* v8 ignore else */\nif (a) {")]
        for path, old, new in cases:
            with self.subTest(path=path, new=new):
                self.assertEqual(edit(path, old, new), "ask")

    def test_asks_on_the_disablers_the_ci_integrity_check_counts(self):
        """Kept in step with scripts/check_test_integrity.py: what CI holds, the
        local edit asks about."""
        for new in ["suite.skip('x', () => {})", "it.concurrent.skip('x', () => {})", "test.fixme('x', () => {})",
                    "it.skipIf(cond)('x', () => {})", "pytest.importorskip('numpy')"]:
            with self.subTest(new=new):
                self.assertEqual(edit("voter-app/src/lib/x.test.ts", "", new), "ask")

    def test_removing_a_silencer_is_fine(self):
        self.assertIsNone(edit("fast_api_voter/api/x.py", "import os  # noqa: F401", "import os"))

    def test_asks_on_weakened_thresholds(self):
        self.assertEqual(edit("voter-app/package.json", '"atLeast": 99.76', '"atLeast": 99.5'), "ask")
        self.assertEqual(edit("fast_api_voter/api/tests/x.py", "FAST_CEILING_S = 0.5", "FAST_CEILING_S = 2.0"), "ask")
        self.assertIsNone(edit("voter-app/package.json", '"atLeast": 99.76', '"atLeast": 99.8'))

    def test_asks_on_guardrail_files(self):
        for path in [".mergify.yml", ".github/workflows/e2e.yml", ".claude/settings.json",
                     ".github/quality-baseline.json", "fast_api_voter/api/tests/golden/polity_golden.json",
                     "voter-app/vitest.config.ts"]:
            with self.subTest(path=path):
                self.assertEqual(edit(path, "a", "b"), "ask")

    def test_ordinary_edit_passes(self):
        self.assertIsNone(edit("voter-app/src/lib/x.ts", "const a = 1", "const a = 2"))


def gh(tool: str, tool_input: dict) -> str | None:
    return decision(run("github_guard.py", {"tool_name": f"mcp__github__{tool}", "tool_input": tool_input}))


class GithubWiring(unittest.TestCase):
    """The hook only runs if settings.json names both forms of the GitHub tools."""

    def test_matcher_and_deny_list_cover_the_plugin_names(self):
        settings = json.loads((HOOKS.parent / "settings.json").read_text())
        matcher = next(h["matcher"] for h in settings["hooks"]["PreToolUse"] if "github" in h["matcher"])
        for tool in ("mcp__github__push_files", "mcp__plugin_github_github__push_files"):
            self.assertRegex(tool, matcher)
        deny = set(settings["permissions"]["deny"])
        web = {d for d in deny if d.startswith("mcp__github__")}
        self.assertTrue(web)
        self.assertEqual({d.replace("mcp__github__", "mcp__plugin_github_github__") for d in web} - deny, set())


class FastGateThatDidNotRun(unittest.TestCase):
    def test_timeout_and_launch_error_say_skipped(self):
        import bash_guard

        for error in (subprocess.TimeoutExpired("fast-gate", 1), OSError("no bash")):
            with mock.patch.object(bash_guard.subprocess, "run", side_effect=error):
                code, out = bash_guard.run_fast_gate(HOOKS.parents[1])
            self.assertEqual(code, 0)
            self.assertIn("SKIPPED", out)


class GithubGuard(unittest.TestCase):
    def test_denies_merges_direct_writes_and_self_approval(self):
        self.assertEqual(gh("merge_pull_request", {"pullNumber": 1}), "deny")
        self.assertEqual(gh("enable_pr_auto_merge", {"pullNumber": 1}), "deny")
        self.assertEqual(gh("push_files", {"files": []}), "deny")
        self.assertEqual(gh("delete_repository", {"repo": "x"}), "deny")
        self.assertEqual(gh("add_issue_comment", {"issue_number": 1, "body": "/reviewed abc1234"}), "deny")
        self.assertEqual(gh("issue_write", {"method": "update", "labels": ["ci", "reviewed"]}), "deny")

    def test_plugin_tool_names_are_guarded(self):
        call = {"tool_name": "mcp__plugin_github_github__merge_pull_request", "tool_input": {"pullNumber": 1}}
        self.assertEqual(decision(run("github_guard.py", call)), "deny")

    def test_ordinary_calls_pass(self):
        self.assertIsNone(gh("add_issue_comment", {"issue_number": 1, "body": "Fixed in abc1234, thanks."}))
        self.assertIsNone(gh("pull_request_read", {"method": "get", "pullNumber": 1}))


class StopGuard(unittest.TestCase):
    def test_loop_guard(self):
        self.assertIsNone(decision(run("stop_engine_parity.py", {"stop_hook_active": True})))

    def test_blocks_once_per_engine_state(self):
        import contextlib
        import io

        import stop_engine_parity as hook

        state = {"v": "state-1"}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(hook, "changed_files", return_value={next(iter(hook.ENGINE))}), \
                mock.patch.object(hook, "engine_state", side_effect=lambda _t: state["v"]), \
                mock.patch.dict(os.environ, {"GUARD_PARITY_ACK": str(Path(tmp, "ack"))}):
            def stop() -> str | None:
                buf = io.StringIO()
                with mock.patch.object(sys, "stdin", io.StringIO("{}")), contextlib.redirect_stdout(buf):
                    hook.main()
                return decision(json.loads(buf.getvalue())) if buf.getvalue().strip() else None

            self.assertEqual(stop(), "block")
            self.assertIsNone(stop())  # same state: already told, not re-blocked every turn
            state["v"] = "state-2"
            self.assertEqual(stop(), "block")  # a further engine edit blocks again
            with mock.patch.object(hook, "changed_files", return_value={next(iter(hook.ENGINE)), hook.FIXTURE}):
                state["v"] = "state-3"
                self.assertIsNone(stop())  # fixture regenerated alongside: fine


class CiStatus(unittest.TestCase):
    def run_(self, name, conclusion, attempt=1, status="completed"):
        return {"name": name, "conclusion": conclusion, "status": status, "run_attempt": attempt,
                "created_at": "2026-10-02T15:00:00Z", "html_url": f"https://x/{name}", "display_title": "t"}

    def test_red_when_latest_attempt_failed(self):
        text = session_ci_status.summarize("abc1234def", [self.run_("Frontend CI", "failure")], False)
        self.assertIn("RED", text)
        self.assertIn("https://x/Frontend CI", text)

    def test_a_green_rerun_supersedes_the_failed_attempt(self):
        runs = [self.run_("Frontend CI", "failure", 1), self.run_("Frontend CI", "success", 2)]
        self.assertIn("green", session_ci_status.summarize("abc1234def", runs, False))

    def test_no_runs_yet(self):
        self.assertIn("no CI runs yet", session_ci_status.summarize("abc1234def", [], False))


if __name__ == "__main__":
    unittest.main()
