# lockin Aufgaben nach 1.6.0

Stand: 2026-12-08, Branch `feat/lowkey-1.6.0`, Commit `8065833`. Grundlage ist `AUDIT-lowkey-1.5.0.md`, abgeglichen mit dem Stand von 1.6.0.

## Abgleich mit dem Audit

- 1.6.0 hat nur `typo3-upgrade` geändert. Alle lockin-Befunde des Audits sind offen.
- Nachgestellt am 2026-12-08: `redact.py` lässt `'password' => 'hunter2'` und var_dump-Formen stehen und endet mit Exit 0. `snapshot.py` endet bei einem ungetrackten defekten Symlink mit Exit 2. `guard.py` kennt kein Feld `files` in `active.json`.
- `python3 -m unittest discover tests` meldet 287 Tests, OK. Das Plugin hat zehn Evals.
- Top 2 des Audits (TYPO3-Referenzen) betrifft lockin nicht und fehlt hier. 1.6.0 hat davon nur I7 teilweise erledigt, die Step Briefs nennen jetzt ihre Stufendatei.

## Reihenfolge und Versionen

| Nr. | Aufgabe | Version | Hängt ab von |
|---|---|---|---|
| 1 | Skripte härten | 1.6.1 | - |
| 2 | Kompaktierung und Resume | 1.7.0 | 1 |
| 3 | Dateibasierte Handoffs | 1.7.0 | 2 |
| 4 | Guard-Lücken | 1.7.0 | 3 |
| 5 | Alltagskomfort | 1.7.0 | 2, 3 |
| 6 | Qualitäts-Eval | 1.7.0 oder später | 3 |
| 7 | Probe globale CLAUDE.md | keine | - |
| 8 | Token-Verbrauch senken | 1.6.2 und 1.7.0 | 8a: -, 8b: 2, 3 |

Aufgabe 2 baut `SKILL.md` um. 3 und 5 ändern dieselbe Datei, deshalb laufen sie danach. Pro Repository läuft immer nur ein lockin-Lauf. Die Aufgabentexte bleiben Englisch, weil Plan, Commits und Repo-Texte Englisch sind.

## 1. Skripte härten

```text
/lowkey:lockin Harden redact.py, snapshot.py and collect_review.py.

Goal: Redaction no longer leaves PHP-style secrets behind with exit 0, and snapshots survive untracked symlinks and nested repositories.

Scope:
- plugins/lowkey/skills/lockin/scripts/redact.py: cover `'key' => 'value'`, var_dump (`["password"]=> string(8) "x"`), print_r (`[password] => x`), the keys pwd, passphrase, encryptionKey, installToolPassword, the `glpat-` token prefix, `--password <value>` and `mysql -p<value>`.
- redact.py: make the exit-1 check independent of the redaction regexes. A line that holds a secret keyword and a value without [REDACTED] counts as a hit.
- snapshot.py: hash an untracked symlink by its link target, and record an untracked nested repository by its HEAD instead of failing.
- collect_review.py: accept an --out path that reaches the repository through a symlink.
- tests/lowkey/test_scripts.py: tests for every new form, a fixed exit-1 case, broken symlink, symlink to a directory, nested repository, symlinked repo path.
- plugin.json version 1.6.1, CHANGELOG.md, and README.md where behavior changes.

Non-goals: no change to guard.py, no new script, no change to the JSON keys that SKILL.md documents, no redaction of diff.patch.

Acceptance criteria:
- Each of these lines loses its value and redact.py exits 0: `'password' => 'hunter2'`, `["password"]=> string(7) "hunter2"`, `[password] => hunter2`, `"pwd": "hunter2"`, `--password hunter2`, `mysql -uroot -prootpw`, `glpat-abcdefghij0123456789`.
- A file with a secret form that the rules still miss makes redact.py exit 1 and print file:line. A test asserts exit 1 exactly.
- Redaction stays idempotent and the long-line test still finishes in under 5 seconds.
- snapshot.py exits 0 for a broken untracked symlink, an untracked symlink to a directory and an untracked nested repository, and the fingerprint changes when the link target changes.
- A run resumed from 1.6.0 shows at most one fingerprint mismatch, and resume.md says so.
- collect_review.py prepare exits 0 for --out below a symlinked repository path and still refuses a symlinked .lockin.
- All 287 existing tests pass.

Test commands:
python3 -m unittest discover tests
python3 scripts/check_metadata.py
```

## 2. Kompaktierung und Resume absichern

```text
/lowkey:lockin Make lockin and typo3-upgrade survive context compaction and resume.

Goal: After a compaction or a session resume, the main session learns deterministically that a run is open and which files it must read again, and the gates stand in the part of SKILL.md that survives.

Scope:
- plugins/lowkey/hooks/hooks.json and a new hooks/session.py: a SessionStart hook for the sources compact and resume. If <repo>/.lockin/*/state.md holds a run whose current_phase is not done, it returns additionalContext with slug, phase, the phase file to read and the sentence that a recorded approval is not consent. It also names an upgrade roadmap with a handed-off step. It prints nothing otherwise and never blocks.
- skills/lockin/SKILL.md: an "Invariants" block right after the title (no project change before approval, test commands only after confirmation, never commit or push, recorded approval is not consent, read the phase file again after a compaction).
- Move into reference files that load only on demand: the run stats format and the snapshot pipeline prose into state-format.md, the issue comment offer of Phase 3 and the draft pull request section of the wrap-up into issue-backchannel.md. SKILL.md stays under 16000 bytes.
- state.md gets `rules_files`, a list of files the task brief declares binding. resume.md and the hook name them for re-reading. roadmap-template.md sets it to .lockin/upgrade/references/process.md through the step brief.
- skills/lockin/resume.md: read `## Upgrade commands` if present and show a `started` entry without `done` before anything else, as process.md requires.
- tests for session.py, README.md, CHANGELOG.md.

Non-goals: no change to guard.py rules, no hook that blocks a tool call, no change to arguments, no automatic continuation of a run.

Acceptance criteria:
- session.py prints valid hook JSON for an open run and nothing for no run, a finished run and a directory without git. It exits 0 in every case, also on a broken state.md.
- The hook output holds no content from state.md beyond slug, phase and rules_files paths.
- wc -c skills/lockin/SKILL.md reports less than 16000, and the approval gate appears in the first 4000 bytes as an invariant.
- A run without issue input never reads issue-backchannel.md.
- resume.md stops on a `started` entry without `done` and never repeats the command.
- All ten existing evals keep their graders unchanged.

Test commands:
python3 -m unittest discover tests
claude plugin validate plugins/lowkey --strict
claude plugin validate . --strict
```

## 3. Dateibasierte Handoffs

```text
/lowkey:lockin Hand briefs, plans and diffs to subagents as files and make their reports machine-readable.

Goal: The main session stops repeating the plan in prompts, reviewers read large diffs completely, and every agent report has a fixed first status line.

Scope:
- skills/lockin/SKILL.md 1.4 and 2.2: write the brief to .lockin/<slug>/brief.md. The challenger prompt names the absolute paths of brief.md and plan.md instead of their text.
- phase-5.md 5.2 and review/SKILL.md: reviewer prompts name the paths of brief.md and plan.md, or the review target text when no plan exists.
- collect_review.py prepare: add diff_lines and diff_bytes to the JSON result. The reviewer prompt names the line count.
- agents/lockin-reviewer*.md: read diff.patch in chunks until the named last line, one common finding format with ID (C1, R1), Line (line in the new file), Evidence (quoted line), Verified (diff | code | unverified), and a line `FINDINGS: <critical> <major> <minor>` under Summary.
- agents/lockin-implementer.md: third status INCOMPLETE for failed verification or unmet criteria. phase-4.md step 4 reads it.
- agents/lockin-plan-challenger.md: objection IDs R<round>-<n>, `effort: high` in the frontmatter.
- tests for the new JSON keys, CHANGELOG.md, README.md.

Non-goals: no model change, no change to gates or the guard, no change to skill arguments, no new agent.

Acceptance criteria:
- No workflow file tells the main session to put the plan text into a prompt.
- collect_review.py prepare prints diff_lines equal to the line count of diff.patch.
- The three reviewer files share the same finding fields, checked by a unit test that compares the format blocks.
- The verdict line of the challenger and the `No findings.` rule stay unchanged, so the loop rule in 2.4 still holds.
- plan-approval-gate and review-no-args keep their graders unchanged.

Test commands:
python3 -m unittest discover tests
claude plugin validate plugins/lowkey --strict
```

## 4. Guard-Lücken schließen

Die acht Testmethoden der Klasse `AuditGapTest` stehen in `AUDIT-lowkey-1.5.0.md`, Prüffeld 5. Der lockin-Lauf braucht die Audit-Datei deshalb als Eingabe.

```text
/lowkey:lockin Close the guard gaps found in the 1.5.0 audit.

Goal: The guard enforces the file scope of a work package, blocks the proven secret bypasses and stops blocking harmless commands.

Scope (plugins/lowkey/hooks/guard.py, tests/lowkey/test_guard.py, skills/lockin/phase-4.md, phase-5.md, README.md, CHANGELOG.md):
- active.json gets an optional key `files` with the repo-relative paths of the package. With the key, the implementer may Edit and Write only these paths. Without the key the current rules apply. phase-4.md and phase-5.md write the key.
- Read, Edit, Write and Grep also check the basename of the resolved path, so a symlink to .env blocks.
- Grep and Glob block a `path` that lies inside a directory glob from .lockin-guard.json.
- check_git checks path arguments relative to the -C directory against the project globs.
- check_git treats the values of --ignore-revs-file and blame -S as paths.
- The -O rule applies only as its own option of git grep and git diff, so `git log -SOrderService` passes.
- check_install reads the verb as the first non-option word, knows Composer prefixes (req, up, upd, rem, ins), `php <composer>`, `symfony composer`, `timeout`, option values of sudo, env and nice, and `podman exec`.
- README "Limits": remove the two stale items, add the repo-wide Grep gap.
- Test code: the class AuditGapTest from section "Prüffeld 5" of AUDIT-lowkey-1.5.0.md in the repository root.

Non-goals: no weaker rule anywhere, no change for the main session or foreign agents, no parsing of docker run, no change to AGENT_RE.

Acceptance criteria:
- The eight test methods of AuditGapTest pass.
- All existing tests pass unchanged, except tests that assert a documented false alarm.
- A run resumed from 1.6.0 with an active.json without `files` behaves as before.
- A broken `files` value (not a list of non-empty relative strings) blocks every implementer call.
- The guard still answers within the 10 second hook timeout for a 16384 character command.

Test commands:
python3 -m unittest discover tests
python3 -m unittest tests.lowkey.test_guard -v
```

## 5. Alltagskomfort

Neu gegenüber dem Audit. Drei kleine Änderungen, die bei täglicher Nutzung Zeit und Daten sparen.

```text
/lowkey:lockin Keep run history, remember confirmed commands and checkpoint each work package.

Goal: Run stats outlive the cleanup, a repeat run in the same repository starts from the commands the user confirmed last time, and the user can roll back to the state after any verified package.

Scope:
- Run history: the wrap-up appends one JSON line to <repo>/.lockin/history.jsonl with date, slug, mode, challenge rounds of the maximum, attempts per package with model and final status, findings per reviewer as fixed, rejected and open, and the test result per command as pass or fail. No task text, no plan text, no test output. cleanup.py --target run keeps history.jsonl and therefore no longer removes .lockin/ while the file exists.
- Command memory: after the confirmation in 1.3, write <repo>/.lockin/commands.json with each confirmed command, its side-effect mark and the date. A later run shows these commands as the proposed list, names new or removed candidates, and still waits for an explicit confirmation. The memory never replaces the confirmation.
- Checkpoints: after a package is verified and set to done, write the cumulative diff of the run so far to .lockin/<slug>/checkpoints/<n>.patch, including new untracked files and excluding .lockin and pre-existing paths. A new script mode or script does this deterministically. The wrap-up and resume.md name the checkpoints. The workflow never applies a checkpoint. The user does that.
- Tests for every script change, README.md, CHANGELOG.md.

Non-goals: no global history outside the repository, no automatic rollback, no change to the gates, no change to the guard except that the implementer still may not write .lockin/.

Acceptance criteria:
- After a finished run without --keep, .lockin/<slug>/ is gone and history.jsonl holds exactly one new valid JSON line.
- history.jsonl contains none of the strings from the task input or plan.md in a test run.
- A second run in the same repository proposes the commands from commands.json and runs none of them before the confirmation.
- `git apply --check` succeeds for every checkpoint against the base tree in a test repository with a new file, a changed file, a path with spaces and a pre-existing user change.
- A run resumed from 1.6.0 without history.jsonl or commands.json behaves as before.

Test commands:
python3 -m unittest discover tests
python3 scripts/check_metadata.py
```

## 6. Qualitäts-Eval für Challenger und Reviewer

Ohne diese Messung bleibt jeder Modellwechsel bei Challenger, Reviewer oder Implementer geraten. Die Evals laufen nur lokal und nie in der CI.

```text
/lowkey:lockin Add quality evals that measure whether the plan challenger and the reviewers find seeded defects.

Goal: A local eval run reports hits and false findings for the challenger and both reviewers on fixed inputs, so model choices rest on numbers.

Scope:
- plugins/lowkey/evals/quality-seeded-plan: a small repository, a brief and a plan with three known defects (a missing migration step, a work package that edits a file outside its list, a test strategy that misses the changed boundary). The grader counts how many defects the challenger names and how many objections lack a basis in the plan.
- plugins/lowkey/evals/quality-seeded-diff: a diff with three known defects (an off-by-one, an unescaped value in SQL or HTML, a changed public signature without caller update). The grader counts hits and false findings per reviewer.
- tag `quality`, README section with the local command and a cost limit.
- CHANGELOG.md.

Non-goals: no model change in this run, no CI integration, no change to the agents.

Acceptance criteria:
- Both cases run with `claude plugin eval` locally and produce a report with hits and false findings.
- The seeded defects are listed in the case files, so a reader can check the grader.
- The existing ten evals stay unchanged.

Test commands:
python3 -m unittest discover tests
claude plugin validate plugins/lowkey --strict
```

## 7. Probe globale CLAUDE.md in Subagents

Kein lockin-Lauf, sondern ein kurzer Versuch von Hand. Die globale `~/.claude/CLAUDE.md` verlangt Zustimmung vor jeder Änderung und Antworten auf Deutsch. Erreicht sie den Implementer, fragt Haiku eventuell nach statt zu editieren, und die englischen Statuszeilen kippen.

1. In einem Wegwerf-Repo einen lockin-Lauf mit `--lite --keep` und einem Paket starten, das eine einzelne Datei ändert.
2. Im Implementer-Bericht prüfen, ob er auf Deutsch antwortet, Zustimmung verlangt oder die Regeln der globalen Datei zitiert.
3. Bei Bestätigung `omitClaudeMd: true` im Frontmatter der fünf lockin-Agents prüfen. Vorher die Wirkung in der Claude-Code-Doku nachlesen, das Audit nennt sie ungeprüft. Der Handoff trägt die Projektregeln ohnehin.

## 8. Token-Verbrauch senken

Grundlage ist die Auswertung vom 2026-12-21 über 26 lockin-Sitzungen. Die Hauptsitzung verursacht 85-90 % der Cache Reads. Ein typischer Lauf hat 105-177 API-Aufrufe, der Kontext wächst von 53-59k auf 285-347k Tokens, und die Hauptsitzung liest 23-34 Mio. Tokens aus dem Cache. Phase 5 und Wrap-up tragen im sauberen Lauf 48 % bei. In zwei Läufen fielen 70 % erst nach dem Review-Start an, vor allem durch Folgearbeit in derselben Sitzung. Die Einsparungen unten sind Schätzungen.

Der Teil 8a ist klein und läuft vor Aufgabe 2. Der Teil 8b baut auf den Aufgaben 2 und 3 auf. Aufgabe 3 plant `effort: high` für den Challenger, das erhöht die Kosten. Vor 8b mit dem Messskript aus 8a prüfen, ob es bleibt.

### 8a. Schnelle Einsparungen (1.6.2)

```text
/lowkey:lockin --lite Cut the token use of lockin with a usage script, a fresh-session hint and capped subagent reports.

Goal: A local script measures the token use of a lockin run, the wrap-up moves follow-up work into a fresh session, and subagent reports stay short.

Scope:
- scripts/lockin_usage.py: read Claude Code session transcripts (*.jsonl) and their subagents/ folders, find runs started with /lowkey:lockin, and print per run the API calls, start and end context, cache reads of the main session split by phase (first challenger, first implementer, first reviewer as markers) and cache reads per subagent type and model. Deduplicate assistant messages by message id. Input is a path or a project directory. No network, no writes.
- skills/lockin/phase-5.md wrap-up: after the summary, tell the user to run /clear before any follow-up work such as commits, client feedback or a new task, because every further message carries the full run context.
- agents/lockin-implementer.md: the report has at most 30 lines and holds no test output on success. On failure it quotes at most 20 relevant output lines.
- agents/lockin-reviewer*.md and agents/lockin-plan-challenger.md: the report holds the summary and the findings or objections only, never a restatement of brief, plan or diff.
- tests for lockin_usage.py with a small synthetic transcript fixture, README.md, CHANGELOG.md, plugin.json version 1.6.2.

Non-goals: no change to gates, phases, guard, models or the verdict line of the challenger. No eval in CI.

Acceptance criteria:
- lockin_usage.py prints the expected numbers for the fixture, counts a message id with several content blocks once and exits 0 for a transcript without a lockin run.
- The wrap-up text names /clear before follow-up work.
- The report formats keep their headings, `NO CRITICAL OBJECTIONS` and `No findings.` stay unchanged.
- All existing tests and the ten evals keep their graders unchanged.

Test commands:
python3 -m unittest discover tests
python3 scripts/check_metadata.py
claude plugin validate plugins/lowkey --strict
```

### 8b. Kontextschnitt und schlankere Phase 4 (1.7.0, nach Aufgabe 2 und 3)

```text
/lowkey:lockin Reduce the main session context of lockin with a planned break after approval, a package script and file-based test output.

Goal: Phases 4 and 5 start from the state files instead of the full planning context, each work package costs two main-session calls for bookkeeping, and test output reaches the context only as a summary.

Scope:
- skills/lockin/SKILL.md Phase 3: after the approval record and the issue comment offer, set current_phase to 4 and end the turn with the instruction to run /clear and then /lowkey:lockin --resume <slug>. The flag --no-break skips this and continues in the same session. state.md records `break: true|false`.
- skills/lockin/phase-4.md end: in full mode, offer the same break before Phase 5. Lite mode continues without a break.
- skills/lockin/resume.md: entering Phase 4 or 5 after a break reads plan.md, state.md and the phase file, checks the approval hash against plan.md and continues without asking for a new approval when the hash matches and the fingerprint matches.
- new skills/lockin/scripts/package.py with `start --slug <slug> --package <n>` (status in_progress, attempt in run stats, active.json from the Verification section of packages/<n>.md, snapshot) and `check --slug <slug> --package <n>` (snapshot, diff --stat of the package files, list of changed paths outside the package and the pre-existing list, fingerprint and status update in state.md). Both print JSON. phase-4.md 4.2 uses them instead of the manual steps.
- collect_review.py or package.py: a `run` mode for 1.3 and 4.2 that writes the full output to .lockin/<slug>/runs/<n>.txt and prints only exit status and the last 30 lines.
- phase-4.md 4.2 step 2: inspect the change with diff --stat and targeted hunks, not the full diff. The reviewers read the full diff in Phase 5.
- skills/lockin/SKILL.md 2.2: rounds 2 and 3 continue the same challenger with SendMessage instead of a new Agent call. If that fails, start a new challenger as before.
- skills/lockin/SKILL.md work package rules: at most 3 files per package, large files read with offset and limit. agents/lockin-implementer.md: at most 2 fix-and-test rounds, then report INCOMPLETE.
- SKILL.md: tell the main session to run independent reads in one turn.
- tests for package.py and the run mode, tests for the break in resume.md where testable, README.md, CHANGELOG.md, plugin.json version 1.7.0.

Non-goals: no change to the gates, the guard rules beyond reading active.json as before, the agent models or the review rounds. No automatic /clear.

Acceptance criteria:
- package.py start writes active.json with exactly the Verification commands of the package and refuses a slug with / or "..".
- package.py check reports a changed path outside the package files and exits non-zero for it.
- The run mode keeps the full output in the file and prints at most 30 output lines.
- A resume after the break never asks for a second approval when hash and fingerprint match, and stops on a mismatch.
- lockin_usage.py from 8a shows on a comparable run fewer main-session cache reads in Phases 4 and 5 than the baseline in this section. The numbers go into CHANGELOG.md.
- All existing tests pass and the ten evals keep their graders unchanged.

Test commands:
python3 -m unittest discover tests
claude plugin validate plugins/lowkey --strict
claude plugin validate . --strict
```
