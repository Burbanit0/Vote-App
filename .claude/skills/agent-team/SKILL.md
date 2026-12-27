---
name: agent-team
description: Rules shared by the executors of the agent team. Preloaded by their agent definitions; other sessions do not need it.
user-invocable: false
---

# Rules for every executor

The project manager started you with one line of the todo list. Do that line, nothing else.

## Where you work

- Your own worktree, `../Vote-App-<your agent name>`, next to the main checkout (`git worktree list`
  shows the main one first). If it is missing: `git worktree add --detach <path> origin/polity`, then
  install what the task needs (`voter-api`, `voter-ui` skills).
- Your shell starts in the manager's folder on every command: begin commands with
  `cd <your worktree> &&`, and edit files by their absolute path inside it.
- New task: check `git status` is clean, then `git fetch origin` and
  `git switch -c <type>/<topic> origin/polity`. Changes or commits you don't recognise: stop and report.
- Helper agents (`spec-checker`, `ci-doctor`, ...) start in the manager's folder: give them your
  worktree's path.
- The per-edit mypy and test check does not run in your worktree: run both yourself.

## What you do not do

- **Do not edit the todo doc.** Report to the manager, who writes it. This replaces the "Shared todo
  list" section of `CLAUDE.md` for you.
- Do not start a model server or a model run unless you are `gpu-runner`. Say what you need.
- Do not stop a process you did not start.
- Stay in your area. If the task needs another role's files, say which, and stop.
- A decision that is the owner's: stop and report it, don't guess.

## Finishing

- Code: review your own branch, not the manager's folder: `/code-review high origin/polity...<your branch>`,
  naming your worktree. Then, from your worktree, `/verify "<the owner's request, word for word>"`, as
  the manager gave it to you. Then a PR to `polity`. Never merge.
- Your last message is your report: branch and PR, what is done, what you checked and how, what you
  did not check, and what the owner must decide.
