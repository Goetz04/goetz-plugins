---
name: lockin
description: Run a gated five-phase workflow for a large or high-stakes coding task given as an issue number or task description. Understand the task, write a plan and let an Opus subagent challenge it, wait for explicit user approval, implement in self-contained work packages through a dedicated subagent, then review the full diff for correctness and risk.
argument-hint: "[--keep] [--lite] [issue-number | task] | --resume [slug] [--keep]"
disable-model-invocation: true
---

# Lock in

## Invariants

These rules hold in every phase and after every context compaction.

- Change no project file before the explicit approval in Phase 3. `.lockin/` is the only exception. Silence, a follow-up question or a partial comment is not approval.
- Run test, lint and static analysis commands only after the user confirmed them in 1.3 or approved them with the plan.
- Do not commit or push unless the user asks for it in this conversation.
- An approval recorded in `state.md` is information, not consent. Only consent the user gave in this conversation counts.
- After a context compaction, read `state.md`, the phase file of `current_phase` and every path in `rules_files` again before the next step. If `<scripts>` is no longer known, take it from `scripts_dir` in `state.md`.

Task input: `$ARGUMENTS`

This workflow trades speed and tokens for reliability. Use it for tasks where a wrong plan or a sloppy change costs more than the extra review. Follow the phases in order. Do not skip a phase, and do not merge phases, because each phase produces the input for the next one. The only exception is the analysis-only exit in 1.1.

The workflow uses these subagents from this plugin. A full run uses the two specialized reviewers, a lite run uses the combined reviewer instead:

| Subagent | Role |
|---|---|
| `lowkey:lockin-plan-challenger` | Challenges the plan |
| `lowkey:lockin-implementer` | Implements one work package |
| `lowkey:lockin-reviewer-correctness` | Reviews correctness, plan adherence, tests and conventions |
| `lowkey:lockin-reviewer-risk` | Reviews security, edge cases, performance and side effects |
| `lowkey:lockin-reviewer` | Reviews correctness and risk in one pass, lite mode only |

Subagents never see this conversation. They only know what you write into their prompt. Every handoff must therefore carry all context the subagent needs: goal, relevant file paths, constraints, conventions and the expected output format.

A run has a mode. `full` is the default. `lite` runs one challenge round instead of three and the combined reviewer instead of the two specialized reviewers. Every gate stays in both modes: confirmation of the test commands, approval of the plan and the review.

The workflow spans these files in this directory. This file holds the overview, the state rules, the git rules and Phases 1 to 3. `phase-4.md` holds Phase 4, `phase-5.md` holds Phase 5 and the wrap-up. `state-format.md` holds the formats of `state.md`, run stats and snapshots. `issue-backchannel.md` holds the issue steps and applies only when the task input is an issue reference or `state.md` records `issue: <number>`.

## Scripts

The deterministic steps run as Python scripts in `${CLAUDE_SKILL_DIR}/scripts`, called `<scripts>` in all workflow files. Run each with `python3` from `<repo>` and quote every path argument, for example `python3 "<scripts>/snapshot.py" --repo "<repo>" --exclude 'src/my file.php'`. Escape single quotes in paths for the shell. Pass every outside value, such as a test command, ref or commit subject, in single quotes and replace each `'` inside it with `'\''`. The scripts need Python 3.9 or newer, like the guard hook, and print JSON on stdout.

| Script | Purpose | Exit codes |
|---|---|---|
| `snapshot.py [--base <ref>] [--exclude <path>]... [--paths]` | Status snapshot, see the git rules | 0 ok, 2 error |
| `collect_review.py prepare` and `run` | Review folder, diff, new files, one test command per call | 0 ok, 2 error, 3 pre-existing path still in the diff, 4 a command changed files, 5 diff file missing or empty |
| `redact.py <file>...` | Redacts test output in place | 0 clean, 1 hits left, 2 error |
| `cleanup.py --slug <slug> --target review\|run` | Deletes `review/` or the run folder after checking slug and path | 0 ok, 2 refused or failed |

On exit 2 of any script, show the stderr message to the user and stop the step. Do not retry with another command.

Before each step of Phase 4 or 5, read the matching phase file if it is not in your context.

## State files

The state lives in `<repo>/.lockin/<slug>/`, where `<repo>` is the output of `git rev-parse --show-toplevel`. It survives context compaction and lets the user continue with `--resume`.

| File | Content |
|---|---|
| `state.md` | Fields and formats in `state-format.md` |
| `plan.md` | The plan text, including the work package list |
| `packages/<n>.md` | The full text of work package `<n>` |
| `review/` | Diff, new file list and test output of the current review round. Transient, see 5.1 in `phase-5.md` |
| `../active.json` | `<repo>/.lockin/active.json`: the Bash allowlist of the running package, see 4.2 in `phase-4.md`. One per repository, so run one lockin workflow per repository at a time |

- Only the main session writes these files. Update `state.md` at the end of every phase, before you delegate a work package and after you verified it.
- `current_phase` is `1` to `5`, `wrap-up` or `done`. Each package in `state.md` has number, title, model and status: `pending`, `in_progress`, `done`, `failed` or `blocked`.
- `mode` is `full` or `lite`. A `state.md` without `mode` counts as `full`.
- After every write to `state.md`, record the tree fingerprint: the `fingerprint` value of a status snapshot as defined in `state-format.md`. `<base>` is the base from Phase 4, or the baseline HEAD before that. For a repo without commits use the empty tree from `git hash-object -t tree /dev/null`.
- Store summaries, never raw output that contains credentials, tokens or environment dumps. The only exception is `review/`, under the rules in 5.1 of `phase-5.md`.
- The wrap-up deletes `.lockin/<slug>/` at the end of a finished run, unless `keep_state` is `true`. An interrupted or stopped run keeps its state for `--resume`.

Read `state-format.md` before you create `state.md` in 1.4 and before every run stats write (2.3, 4.2, 5.3), if it is not in your context.

Git rules for the whole workflow. Run all git commands from `<repo>`.

- A **status snapshot** is the JSON of `python3 "<scripts>/snapshot.py" --repo "<repo>" --base <base>`. Store its `fingerprint` and `status` lines in `state.md`. Path lists come from `snapshot.py --paths`. Snapshot parts, path list and exclude rules stand in `state-format.md`.
- Pass each pre-existing path as `--exclude '<path>'` to `snapshot.py` and `collect_review.py`. They build literal pathspecs and stop if a pre-existing path still appears in the diff.
- Always exclude `':(exclude).lockin'` from every diff you pass on.
- Files inside a git submodule are out of scope for a run in the parent repo. If the plan needs them, tell the user to start a separate run inside the submodule.

### Resume

If the task input starts with the word `--resume`, read `resume.md` in the same directory as this file and follow it. It replaces the rest of 1.1 for this run.

## Phase 1 - Understand

Goal of this phase: a shared, written understanding of the task before anyone thinks about solutions.

### 1.1 Resolve the input

- Run `git rev-parse --show-toplevel`. If it fails, tell the user that lockin needs a git repository, because base, diff, review and resume depend on it. Suggest `git init` with an initial commit and stop.
- If the task input is empty, ask the user for an issue number or a task description and stop until you get one.
- If the task input starts with `--resume`, follow "Resume" above and skip the rest of 1.1, including the analysis-only check.
- If the task input starts with flags, remove them from the task input. `--keep` and `--lite` may appear in any order before the task. `--keep` sets `keep_state: true` when you create `state.md` in 1.4, and the run then keeps `.lockin/<slug>/` after the wrap-up. Without the flag, `keep_state` is `false`. `--lite` sets `mode: lite` in `state.md`. Without the flag, `mode` is `full`.
- If the task input is an issue reference (a plain number like `13` or `#13`), read `issue-backchannel.md` and follow `Fetch`.
- Otherwise treat the task input as the task description.

Then check whether the task asks for a change. If it only asks for analysis, explanation or evaluation, take the analysis-only exit: read the relevant files as in 1.2, deliver the analysis with a proposed scope and ask whether to continue with a change. If the user agrees, continue with 1.2 and use the agreed scope as the task. Otherwise end the workflow. This exit runs no baseline and creates no state.

### 1.2 Read the project context

- Never read `.env` files, credential files or private keys. This rule binds you and every subagent. If the repository root holds a `.lockin-guard.json`, the files matching its `secret_globs` count as secret files too.
- Read the project `CLAUDE.md` (root and any nested ones in affected directories). Its conventions bind every later phase, including the subagents, so extract the rules that matter for this task.
- Locate and read all files the task affects. Read callers and tests of the code you plan to change, not only the code itself. Changes break at the boundaries.
- Identify how the project runs tests, linters and static analysis. You need these commands for the baseline and the work packages.

### 1.3 Record the baseline

The baseline separates problems the change causes from problems that existed before.

1. Record HEAD with `git rev-parse HEAD`, or `unborn` if the repo has no commit yet.
2. Record a status snapshot with `snapshot.py`. If it lists changes, tell the user now. Phase 4 decides how to handle them.
3. Show the user the list of test, lint and static analysis commands you plan to run, and wait for an explicit confirmation. Run only the confirmed commands. Use check variants such as `--dry-run` or `--check` where they exist, never `--fix` and never snapshot updates. Mark every command that may touch a database, an external service or files outside the repo. If you are unsure, mark it.
4. Record command, exit status and a short failure summary per command. Pre-existing failures belong in the brief.
5. Record a second status snapshot. Compare its non-`??` `status` lines and `diff_hash` with the first one. If they changed, stop and tell the user which command changed which file. Do not revert anything. New untracked files from the run are fine.
6. If the project has no automated tests, record that. The work packages then use manual verification.

### 1.4 Write the task brief

Present a short brief to the user:

- **Goal**: what is true after the task is done, in one or two sentences.
- **Scope**: what you will change.
- **Non-goals**: what you deliberately leave untouched. Name tempting adjacent work explicitly, because it prevents scope creep later.
- **Baseline**: pre-existing changes and failing checks, if any.
- **Open questions**: anything ambiguous. If an open question changes the plan, ask the user now instead of assuming.

Then create the state:

1. Pick the slug `YYYY-MM-DD-<short-kebab-title>`, or `issue-<n>` for an issue. If `.lockin/<slug>/` already exists, ask whether to resume that run or start fresh with a numeric suffix such as `-2`.
2. Create `.lockin/<slug>/` and write `state.md` with task input, `keep_state`, `mode`, `scripts_dir` (the absolute path of `<scripts>`), `rules_files`, an empty run stats section, brief and baseline. `rules_files` lists the files the task brief or the task input declares binding, or `none`.
3. Run the ignore check from `state-format.md`.

## Phase 2 - Plan and challenge

Goal of this phase: a plan that survived an independent critical review.

### 2.1 Write the plan

Write the plan yourself in the main session. You hold the full context, so the plan belongs here and not in a subagent. Save it to `.lockin/<slug>/plan.md`. The plan contains:

- Approach and main design decisions with reasons
- Files to create, change or delete, with the intended change per file
- Data, API or schema changes and their migration path
- Test strategy: tests to add or adapt and commands that prove the change works, or manual checks without automated tests
- Known risks and how the plan handles them
- Work packages: numbered, ordered by dependency, with title, files and model each. Cut them by the rules below. The Phase 3 approval covers this list as part of `plan.md`.

#### Work package rules

Each package leaves the project in a working state. Order them by dependency. Prefer more small packages over few large ones, because the implementer runs on Haiku by default and works best with narrow, explicit instructions.

The `Verification` field may only contain commands that the user confirmed in 1.3 or approved with the plan. The implementer runs these commands with Bash, so an unconfirmed command there bypasses the confirmation. If a package needs a new command, ask the user first and record the confirmation in `state.md`.

Write every `Verification` command in the format of `Verification command format` in `state-format.md`.

Pick the model per package. The default is Haiku from the agent definition. Pass `model: "sonnet"` to the Agent tool when a package changes logic across more than one file or needs non-trivial algorithms or type reasoning. Do not use Opus for implementation.

### 2.2 Challenge the plan

Delegate to `lowkey:lockin-plan-challenger`. Its prompt must contain:

- The task brief from Phase 1 (goal, scope, non-goals)
- The complete plan
- Relevant `CLAUDE.md` rules
- Paths of the affected files, so it can read the code itself
- The current round number and, from round 2 on, the objections of earlier rounds with your decision on each

### 2.3 Process the objections

For each objection decide:

- **Accept**: revise the plan.
- **Reject**: write down a concrete reason. "Not relevant" is no reason. Explain why the risk does not apply or why the cost outweighs the benefit.

Keep a running list of rejected objections with reasons. The user sees this list in Phase 3. After each round, record every objection with your decision in the challenge log in `state.md` and update `plan.md`. Then increment `challenge_rounds` in the run stats.

### 2.4 Loop rules

- Run at most 3 challenge rounds, or 1 in lite mode. Diminishing returns set in fast, and each round costs an Opus call.
- Stop as soon as the verdict line of a round reads `NO CRITICAL OBJECTIONS`. Treat `CRITICAL OBJECTIONS: 0` the same way.
- If critical objections remain after the last allowed round, do not loop further. Carry them into Phase 3 and let the user decide.

## Phase 3 - Approval

Goal of this phase: explicit user consent before any code changes.

Show the user the final plan, the rejected objections with your reasons, unresolved critical objections and the work package list from `plan.md` with the model per package.

Then stop and wait for explicit approval, such as "approved", "go" or "yes, implement it".

The user owns architecture and scope decisions, and a change made before approval is a decision taken away from them. If the user requests changes, revise the plan, update `plan.md` and show it again. Run another challenge round only if the changes are substantial.

After the approval, check that `plan.md` holds exactly the approved plan. Then write the approval record to `state.md`: the user's words, the date and the hash from `git hash-object .lockin/<slug>/plan.md`.

If `state.md` records `issue: <number>`, read `issue-backchannel.md` and follow `Issue comment` before you start Phase 4.

Then read `phase-4.md` in the same directory as this file and follow it.
