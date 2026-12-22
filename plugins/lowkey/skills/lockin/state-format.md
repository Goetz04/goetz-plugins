# Lock in - State format

This file belongs to `SKILL.md` in the same directory. Read it before you create `state.md` in 1.4, before every write of the run stats, before 4.2, before 5.1 and before the staging list of the wrap-up, whenever it is not in your context.

## state.md fields

Write `state.md` only with the Write or Edit tool, never through Bash. The session hook of the plugin recognizes the run of this conversation by these tool calls. Keep `current_phase`, `rules_files` and the other single-line fields in the header block at the top of `state.md`, before the first `## ` heading. The session hook reads `current_phase` and `rules_files` only there.

`state.md` holds the task input, `keep_state`, `mode`, `scripts_dir`, `rules_files`, brief, baseline, challenge log, approval record, work package list, review findings, run stats, `issue`, `issue_cli`, `issue_comment`, `draft_pr`, `current_phase` and the tree fingerprint.

- Write the phase as the exact line `current_phase: <value>`. The session hook reads only this form.
- `rules_files` lists the files that the task brief or the task input declares binding, as repo-relative paths. Write it as `rules_files:` followed by one `- <path>` line per file, or as `rules_files: none`. It holds paths only. 1.4 fills it. After a context compaction and on resume, read every listed file again. Never list secret files, files that match `secret_globs` in `.lockin-guard.json` or files under `.git/`. The session hook drops them.
- Write `issue: <number>` and `issue_cli` only when the task input was an issue reference and the fetch worked. Otherwise omit both fields.

## Run stats

`state.md` keeps a `## Run stats` section in this form:

```
challenge_rounds: <n> of <max>
attempts:
- package <n>: <model> x<k>[, sonnet x<k>][, main session]
findings:
- <reviewer>: fixed <a>, rejected <b>, open <c>
```

- 2.3 increments `challenge_rounds` after each round. `<max>` is 3 in full mode and 1 in lite mode.
- 4.2 counts every delegation of a package with its model before it starts, and adds `main session` when you implement a package yourself. A fix package from 5.3 gets its own line.
- 5.3 counts every finding per reviewer agent with its final decision. A finding still open at the end counts as `open`.

## Status snapshot and path lists

- A **status snapshot** consists of three parts:
  1. The output of `git -c core.quotePath=false status --porcelain -uall` without lines under `.lockin/`.
  2. The hash from `git diff --no-color --no-ext-diff --no-textconv <base> | git hash-object --stdin`. It catches changes to files that were already dirty.
  3. The hash from `git ls-files --others --exclude-standard -z -- ':(exclude).lockin' | xargs -0 -r git hash-object -- | git hash-object --stdin`. It catches content changes to untracked files, which the first two parts miss. `snapshot.py` hashes an untracked symlink by its link target, like git does, and records an untracked nested repository by its HEAD commit or `nested-repo:no-head`, so changes inside a nested work tree do not show.

  Take a snapshot with `python3 "<scripts>/snapshot.py" --repo "<repo>" --base <base>`. Its `status`, `diff_hash` and `untracked_hash` are the three parts. Store `fingerprint` and the `status` lines in `state.md`.
- Get path lists from `snapshot.py --paths`. Its `changed` and `untracked` lists hold the paths unquoted. The script builds them only from `git -c core.quotePath=false diff <ref> --name-only --no-renames` for changed files and `git -c core.quotePath=false ls-files --others --exclude-standard` for untracked files, never from porcelain lines. `--no-renames` lists both paths of a rename. Git still wraps a path in double quotes if it contains a quote or control character. Unquote such paths before you use them.
- Exclude a path from a diff with `':(exclude,literal)<path>'`, so spaces and characters like `[` or `*` match literally. Escape single quotes in a path for the shell. After you build the excludes, run the diff with `--name-only` and stop if a pre-existing path still appears. `snapshot.py` and `collect_review.py` take each pre-existing path as `--exclude '<path>'`, build the literal pathspec and run the check themselves. `collect_review.py prepare` exits with 3 if a pre-existing path still appears.
- Always exclude `':(exclude).lockin'` from every diff you pass on.

## Verification command format

Write every `Verification` command as the exact command line the implementer runs. The guard compares each segment between `&&`, `||`, `;`, `|` and `&` with the allowlist, after shell-style tokenizing. Do not put `;`, `|`, `&` or parentheses inside quotes, because the guard blocks such commands. Write `ddev exec vendor/bin/phpunit && ddev exec vendor/bin/phpstan`, not `ddev exec "vendor/bin/phpunit && vendor/bin/phpstan"`. Do not combine `cd` and git in one command line.

## Ignore check

Run `git check-ignore -q .lockin/`. If `.lockin/` is not ignored, ask once whether to append `/.lockin/` to the file that `git rev-parse --git-path info/exclude` names. That file is local and not versioned. Add a newline first if the file does not end with one, so you do not corrupt the last rule. Run `git check-ignore -q .lockin/` again and warn if it still fails. Never edit `.gitignore`. If the user declines, warn that `.lockin/` must never be committed.
