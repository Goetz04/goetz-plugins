# Lock in - Issue backchannel

This file belongs to `SKILL.md` in the same directory. It applies only when the task input is an issue reference or `state.md` records `issue: <number>`. A run without issue input never reads it.

## Fetch

Fetch the issue:

1. Check which CLI is available with `command -v gh` and `command -v glab`.
2. If the git remote points to GitHub and `gh` exists, run `gh issue view <number> --comments`.
3. If the git remote points to GitLab and `glab` exists, run `glab issue view <number> --comments`.
4. If neither works (CLI missing, not authenticated, issue not found), tell the user what failed and ask them to paste the issue text or describe the task. Do not guess the content of an issue.

If the fetch worked, record `issue: <number>` and `issue_cli: gh` or `glab` in `state.md` when you create it in 1.4. Only runs with `issue: <number>` get the issue comment offer in Phase 3 and the draft PR offer in the wrap-up.

Read the issue comments too. They often contain decisions or constraints that the issue body lacks.

## Issue comment

Run this after the approval of Phase 3, before you start Phase 4.

Ask once whether to post the approved plan as a comment on the issue. Say that the comment is visible to everyone who can read the issue, show the exact text from `plan.md` that you would post and the exact command:

- GitHub: `gh issue comment <issue> --body-file "<repo>/.lockin/<slug>/plan.md"`
- GitLab: `glab issue note <issue> --message "$(cat "<repo>/.lockin/<slug>/plan.md")"`

Run it only after an explicit yes. Record `issue_comment: posted`, `declined` or `failed` in `state.md`. On a failure, report the error and do not retry. Wait for the answer before you start Phase 4.

## Draft pull request

Ask once whether to open a draft pull request (GitHub) or merge request (GitLab) for the issue, and set `draft_pr: pending` in `state.md` while the question is open. Without an explicit yes, record `draft_pr: declined` and continue with the cleanup. You never commit and never push. The user does both.

On yes, check the preconditions:

1. The current branch from `git rev-parse --abbrev-ref HEAD` is not the default branch. The default branch is the output of `git symbolic-ref --quiet --short refs/remotes/origin/HEAD`, for example `origin/main`. If that fails, use a local `main`, then a local `master`, each checked with `git rev-parse --verify --quiet refs/heads/<name>`. If none exists, ask the user.
2. `git rev-list --count <default>..HEAD` is greater than 0.
3. The branch has an upstream, so `git rev-parse --abbrev-ref --symbolic-full-name @{upstream}` succeeds, and `git rev-list --count @{upstream}..HEAD` is 0.
4. No path from the staging list of the commit proposal shows up in `changed` or `untracked` of `snapshot.py --base HEAD --paths` with one `--exclude` per pre-existing path.

If a precondition fails, name it and tell the user to commit and push. Then wait. When the user reports the push, check again. When the user wants to skip, print the PR description draft in the chat, record `draft_pr: skipped` and continue with the cleanup.

If all preconditions hold, write the PR description draft plus a last line `Closes #<issue>` to `.lockin/<slug>/pr-body.md`. Show the user the complete body and the exact command, and say that the pull request is visible to everyone who can read the repository. If the findings list holds open security findings, warn about them. Run the command only after an explicit yes to this text:

- GitHub: `gh pr create --draft --title '<commit subject>' --body-file "<repo>/.lockin/<slug>/pr-body.md"`
- GitLab: `glab mr create --draft --title '<commit subject>' --description "$(cat "<repo>/.lockin/<slug>/pr-body.md")" --yes`

Put the title in single quotes and replace each `'` in it with `'\''`. Never put the title in double quotes, because the shell expands `$`, backticks and backslashes there. Record `draft_pr: <url>` from the output, or `draft_pr: failed` with the error. On a failure, report the error and do not retry. Then continue with the cleanup, which also deletes `pr-body.md`.
