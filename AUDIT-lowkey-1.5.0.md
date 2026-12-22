# Audit lowkey 1.5.0

Stand: 2026-11-13, Branch `feat/lowkey-1.5.0`, Commit `4fe7e1d`.

Dieser Bericht fasst das Audit des Plugins `lowkey` zusammen. Er enthält den Ist-Zustand, alle Befunde mit Beleg, die Top 5 nach Hebel, fertige Aufgabenbeschreibungen für `/lowkey:lockin`, die Versionsempfehlung und im Anhang die Rohergebnisse der Proben und Recherchen.

Während des Audits hat niemand Code geändert und niemand Evals gestartet. Pfade ohne Präfix liegen unter `plugins/lowkey/`.

## Inhalt

1. Ist-Zustand
2. Kurzfazit
3. Befundtabelle nach Prüffeld
4. Top 5 nach Hebel
5. Aufgabenbeschreibungen für `/lowkey:lockin`
6. Versionsempfehlung
7. Offene Fragen
8. Anhang A: Guard-Proben
9. Anhang B: Skript-Proben
10. Anhang C: Claude-Code-Doku und Preise
11. Anhang D: TYPO3-Abgleich Zeile für Zeile
12. Anhang E: Fehlende TYPO3-Punkte je Stufe

## 1. Ist-Zustand

| Befehl | Ergebnis |
|---|---|
| `python3 -m unittest discover tests` | 287 Tests, OK, 39 s |
| `python3 scripts/check_metadata.py` | konsistent, Exit 0 |
| `claude plugin validate . --strict` | bestanden |
| `claude plugin validate plugins/lowkey --strict` | bestanden, eine Warnung `ICON_MISSING` |

Der Testlauf erzeugt ein von git ignoriertes `__pycache__` unter `skills/typo3-upgrade/scripts/` (siehe S6). Alle Proben liefen in temporären Repos außerhalb des Projekts.

Gelesen wurden README, CHANGELOG, alle `SKILL.md`, `phase-4.md`, `phase-5.md`, beide `resume.md`, alle fünf Agents, alle Referenzen, `hooks/`, alle Skripte, alle drei Testdateien, alle neun Eval-Cases und die CI-Konfiguration.

## 2. Kurzfazit

Stark sind der Guard mit Allowlist und Fail-closed-Verhalten, die deterministischen Skripte und die klaren Gates mit Hash-gebundener Freigabe. Das größte Potenzial liegt in drei belegten Lücken: `redact.py` lässt PHP-Array-Ausgaben unredigiert und meldet trotzdem Exit 0, `snapshot.py` bricht bei ungetrackten Symlinks und verschachtelten Repos ab, und der Guard lässt Grep auf Secret-Verzeichnisse sowie Writes außerhalb der Paketdateien durch. Nach einer Kompaktierung hängt Claude Code nur die ersten 5.000 Tokens von `SKILL.md` wieder an, und das Freigabe-Gate steht am Dateiende. Die TYPO3-Referenzen enthalten neun falsche oder falsch eingestufte Aussagen und nennen die Sammelentfernungen je Major nicht. Für die Ergebnisqualität von Challenger und Reviewern existiert kein einziges Eval, daher bleibt jede Modellentscheidung bis dahin eine Schätzung.

## 3. Befundtabelle

Auswirkung: hoch, mittel, niedrig. Aufwand: S, M, L.

### Prüffeld 1 Instruktionsqualität

| ID | Befund mit Beleg | Ausw. | Aufw. | Empfehlung |
|---|---|---|---|---|
| I1 | Das Freigabe-Gate steht am Ende von `skills/lockin/SKILL.md:206-230` (Byte 18.428 von 20.169). Die Datei hat rund 5.000 Tokens (Schätzung Bytes/4). Laut Skills-Doku bleiben nach Kompaktierung nur die ersten 5.000 Tokens je Skill. | hoch | M | Einen Block `Invariants` in die ersten 800 Tokens setzen. Datei auf unter 4.000 Tokens kürzen (siehe K2). |
| I2 | `SKILL.md:43` verlangt, die Phasendatei nach einer Kompaktierung neu zu lesen. Kein Mechanismus zeigt dem Modell die Kompaktierung an. Die Doku nennt `SessionStart` mit Matcher `compact` und `resume` samt `additionalContext`. | hoch | M | SessionStart-Hook im Plugin. Er meldet offene Läufe aus `.lockin/*/state.md` mit Phase und Pflichtlektüre. |
| I3 | `implementer.md:12` verlangt "Change only the listed files". `guard.py:345-357` prüft nur Repo-Grenze, `.git/` und `.lockin/`. Probe: Write auf `.github/workflows/ci.yml`, `composer.json`, `Makefile`, `tests/bootstrap.php` läuft durch. | hoch | M | Siehe G3. Der Hook trägt die Regel deterministisch. |
| I4 | `SKILL.md:57` und `:60` verlangen nach jedem Schreiben von `state.md` einen Snapshot und einen zweiten Schreibvorgang für den Fingerprint. Das ist eine Prosa-Pflicht an etwa 15 Stellen pro Lauf. | mittel | M | Skript `state.py set <key> <value>`. Es schreibt das Feld und den Fingerprint in einem Aufruf. |
| I5 | `process.md:96-100` verlangt, dass ein lockin-Resume `started` ohne `done` erkennt. `skills/lockin/resume.md` kennt weder `## Upgrade commands` noch `process.md` (grep ohne Treffer). Ein halb gelaufener DB-Befehl bleibt beim Resume unsichtbar. | hoch | S | Feld `rules_files` in `state.md`. `resume.md` und der Hook aus I2 lesen diese Dateien wieder ein. |
| I6 | `process.md:157-161` legt die Gate-Integrität vor Schritt 5.1 fest. `phase-5.md` kennt den Schritt nicht. Die Regel hängt an einer Datei, die das Modell in Phase 1 gelesen hat. | mittel | S | Gleiche Lösung wie I5. Zusätzlich als nummerierten Schritt in `plan.md` verlangen. |
| I7 | `skills/typo3-upgrade/SKILL.md` und `roadmap-template.md` nennen keine der Dateien `v11-to-v12.md`, `v12-to-v13.md`, `v13-to-v14.md`, `composer.md`, `database.md`, `schema-and-wizards.md`, `verification.md`, `migrations/*` (grep ohne Treffer). Die Roadmap entsteht ohne die Stufen-Fallstricke. | hoch | S | Tabelle "Stage group zu Referenzdatei" in `roadmap-template.md`. U3 liest die Dateien der betroffenen Stufen. |
| I8 | `review/SKILL.md:76` verlangt die Markierung `unverified` für Befunde aus umgebendem Code. Das Ausgabeformat in `agents/lockin-reviewer-*.md:41-55` hat dafür kein Feld. | mittel | S | Feld `- **Verified**: diff \| code \| unverified` in allen drei Reviewern. |
| I9 | Der Implementer kennt nur `DONE \| BLOCKED` (`lockin-implementer.md:38`). Fehlgeschlagene Tests oder unerfüllte Kriterien haben keinen Status. `phase-4.md:68` wertet "wrong or incomplete" aus Prosa aus. | mittel | S | Dritter Status `INCOMPLETE`. Statuszeile als erste Zeile unter `## Status` festschreiben. |
| I10 | "lockin 1.3" in `typo3-upgrade/SKILL.md:111` und `process.md:128` meint Abschnitt 1.3. Der CHANGELOG führt eine Version 1.3.0. | niedrig | S | "section 1.3 of lockin" schreiben. |
| I11 | README "Limits" Zeile 181 ist für den Implementer überholt. Probe: `git show HEAD:.{e,x}nv` blockt wegen der Metazeichen-Regel, `cd <dir> && cat <file>` blockt die Allowlist. | niedrig | S | Limits neu fassen und die realen Lücken aus G1 bis G6 nennen. |
| I12 | `SKILL.md:83-90` beschreibt die Snapshot-Pipeline in drei Teilen, obwohl `snapshot.py` sie kapselt. Rund 450 Tokens Prosa für eine Skriptaufgabe. | niedrig | S | Auf zwei Sätze kürzen, Details in den Docstring. |

### Prüffeld 2 Kontextbudget

Die Main Session lädt (Schätzung Bytes/4, Abweichung etwa 15 Prozent):

| Zeitpunkt | Dateien | Tokens |
|---|---|---|
| lockin Start | `SKILL.md` (20.169 Bytes) | 5.000 |
| Phase 4 | plus `phase-4.md` (6.237 Bytes) | 1.600 |
| Phase 5 | plus `phase-5.md` (9.670 Bytes) | 2.400 |
| `--resume` | plus `resume.md` (2.875 Bytes) | 700 |
| review | `SKILL.md` (9.236 Bytes) | 2.300 |
| typo3-upgrade bis Roadmap | `SKILL.md` (12.345), `process.md` (18.592), `roadmap-template.md` (8.346) | 9.800 |

Agents: Implementer 1.200, Challenger 800, Correctness 1.000, Risk 1.000, kombinierter Reviewer 1.400 Tokens.

| ID | Befund mit Beleg | Ausw. | Aufw. | Empfehlung |
|---|---|---|---|---|
| K1 | `phase-5.md:25` und `SKILL.md:185-186` verlangen Brief und kompletten Plan im Prompt. Der Implementer bekommt dagegen nur einen Pfad (`phase-4.md:61`). Ein Plan von 3.000 Tokens geht so bis zu fünfmal als Output-Token durch die Main Session. | hoch | S | `brief.md` schreiben. Challenger und Reviewer bekommen die Pfade von `brief.md` und `plan.md`. Alle Agents dürfen `.lockin/` lesen. |
| K2 | In die Referenz gehören: Run-Stats-Format (`SKILL.md:65-79`), Pipeline-Prosa (`:83-90`), Issue-Kommentar-Befehle (`:223-228`), Draft-PR-Abschnitt (`phase-5.md:56-74`, nur bei Issue-Eingabe nötig). | mittel | M | Dateien `issue-backchannel.md` und `state-format.md`. Laden nur bei Bedarf. |
| K3 | Wiederholungen: Default-Branch-Regel in `lockin/SKILL.md:92` und `review/SKILL.md:22`. Ignore-Prüfung in `lockin/SKILL.md:154`, `review/SKILL.md:39`, `typo3-upgrade/SKILL.md:100`. MCP-Hinweis in `typo3-upgrade/SKILL.md:83-88` und `process.md:211-216`. | niedrig | S | MCP-Hinweis nur in `process.md`. Die beiden anderen Regeln in ein gemeinsames Skript `git_setup.py` (Default-Branch, Ignore-Status). |
| K4 | `typo3-upgrade/SKILL.md:34` und `:133` lesen `process.md` zweimal (je 4.600 Tokens). | niedrig | S | "if not in context" ergänzen. |
| K5 | Die drei Reviewer teilen wortgleiche Abschnitte Input und Regeln (`diff` der Zeilen 10-20 zeigt 4 abweichende Zeilen). Das kostet keine Main-Session-Tokens, aber Pflege. | niedrig | S | Belassen. Ein Test vergleicht die gemeinsamen Absätze. |

### Prüffeld 3 Subagent-Handoffs

| ID | Befund mit Beleg | Ausw. | Aufw. | Empfehlung |
|---|---|---|---|---|
| H1 | Reviewer sollen `diff.patch` "completely" lesen (`lockin-reviewer-*.md:14`). `collect_review.py prepare` meldet keine Größe (`:155-160`). Read liefert standardmäßig 2.000 Zeilen. Bei größeren Diffs endet die Lektüre still. | hoch | S | `diff_lines` und `diff_bytes` im JSON. Der Prompt nennt die Zeilenzahl und verlangt Lesen in Abschnitten bis zur letzten Zeile. |
| H2 | Befunde haben keine stabile ID, keinen Reviewer-Tag und kein Zitat. `Line` lässt offen, ob Datei- oder Diff-Zeile gemeint ist. Die Formate weichen ab (`Problem` gegen `Scenario`). Das Zusammenführen in `review/SKILL.md:82` leistet das Modell. | mittel | S | Einheitliches Format mit `ID` (`C1`, `R1`), `Line` als Zeile der neuen Datei und `Evidence` mit zitierter Zeile. Das Zitat senkt erfundene Befunde. |
| H3 | Der Challenger nummeriert Einwände je Runde neu (`lockin-plan-challenger.md:48`). Ab Runde 2 fehlt ein fester Bezug. | niedrig | S | IDs `R<round>-<n>`. |
| H4 | Die Verdict-Zeile des Challengers ist sauber definiert (`:57`). Die Reviewer haben keine Zählzeile. | niedrig | S | Zeile `FINDINGS: <critical> <major> <minor>` unter `## Summary`. |
| H5 | Der Guard liest nur `commands` aus `active.json` (`guard.py:640-642`). `slug` und `package` bleiben ungenutzt. | niedrig | S | Mit G3 nutzen. |
| H6 | Offene Frage: Subagents laden vermutlich die globale `CLAUDE.md` des Nutzers mit ("Alles, was etwas verändert, braucht meine Zustimmung", Antworten auf Deutsch). Das kann den Implementer zum Rückfragen bringen und die englischen Statuszeilen verändern. Die Doku nennt das Frontmatter-Feld `omitClaudeMd`. Die genaue Wirkung ist nicht geprüft. | offen | S | In einem Probelauf prüfen. Bei Bestätigung `omitClaudeMd: true` setzen, weil der Handoff die Regeln trägt. |

### Prüffeld 4 Modellwahl

Laut Subagents-Doku akzeptiert `model` im Frontmatter `sonnet`, `opus`, `haiku`, `fable`, eine volle Modell-ID oder `inherit`. Der Agent-Aufruf akzeptiert nur die vier Aliase. Die Reihenfolge lautet Aufruf vor Frontmatter vor `CLAUDE_CODE_SUBAGENT_MODEL`. Es gibt ein Feld `effort` (`low` bis `max`). Plugin-Agents ignorieren `hooks`, `mcpServers` und `permissionMode`. Die heutigen Werte sind gültig, und die Regel `model: "sonnet"` in `SKILL.md:179` passt.

Preise laut Pricing-Seite je Million Tokens: Fable 5.2 8/40 USD, Opus 5.5 4/20, Sonnet 5.5 2/10, Haiku 5.5 0,10/0,50 bis 100.000 Prompt-Tokens. Annahme: Die Aliase zeigen auf diese Modelle. Die Kosten je Aufruf sind Schätzungen mit festen Annahmen. Fett steht das heutige Modell.

| Rolle | Annahme je Aufruf | Haiku | Sonnet | Opus | Fable |
|---|---|---|---|---|---|
| Challenger | 60k Input, 10k Output | 0,01 | 0,22 | **0,44** | 0,88 |
| Reviewer | 70k Input, 6k Output | 0,01 | **0,20** | 0,40 | 0,80 |
| Implementer | 40k Input, 5k Output | **0,01** | 0,13 | 0,26 | 0,52 |

| ID | Bewertung | Ausw. | Aufw. | Empfehlung |
|---|---|---|---|---|
| M1 | Challenger auf Opus. Ein Wechsel auf Fable kostet höchstens 1,32 USD mehr je Voll-Lauf (3 Runden). Ein Planfehler kostet einen ganzen Lauf. Ohne Qualitäts-Eval ist der Nutzen nicht belegt. | mittel | S | Jetzt `effort: high` setzen. `fable` erst nach dem Eval E1 entscheiden. |
| M2 | Reviewer auf Sonnet. Haiku spart rund 0,19 USD je Aufruf. Ein falscher Befund kostet die Main Session mehr, weil sie ihn prüft und begründet ablehnt. | mittel | S | Sonnet behalten. Kein Haiku für Reviewer. Opus für den Correctness-Reviewer nur nach Eval E1. |
| M3 | Implementer auf Haiku. Der Aufpreis für Sonnet liegt bei 0,12 USD je Paket. Ein Fehlversuch kostet die Main Session geschätzt 0,25 USD. Sonnet lohnt sich erst, wenn Haiku rund 50 Prozentpunkte häufiger scheitert. | niedrig | S | Haiku behalten. Die Run Stats (`SKILL.md:65-79`) über zehn Läufe auswerten. |
| M4 | Kein Agent hat `maxTurns`. Ein Reviewer, der sich im Code verläuft, hat keine Kostengrenze. | niedrig | S | `maxTurns` für Challenger und Reviewer setzen, Wert aus Probeläufen. |

Die Main Session trägt den größten Kostenanteil. K1 spart daher mehr als jeder Modellwechsel bei den Subagents.

### Prüffeld 5 Guard-Hook

Zu den README-Limits: Lücke 1 (Allowlist-Befehle führen Code aus) schließt G3 weitgehend. Lücke 2 (committete Secrets über git) lässt sich bedingt schließen (G6). Lücke 3 ist bis auf `git -C` schon geschlossen (G4). Lücke 4 und 5 lassen sich teilweise schließen (G7).

| ID | Heute durchgelassen (belegt per Probe) | Ausw. | Aufw. | Schließen ohne Fehlalarm |
|---|---|---|---|---|
| G1 | Grep mit `path: "config/secrets"` bei Glob `config/secrets/` oder `config/secrets/*.yaml`. Ebenso Grep ohne `glob` über das ganze Repo. `guard.py:737-743` prüft nur Pfadname und `glob`. Gilt für alle fünf Agents. | hoch | S | Teilweise. Ein Verzeichnis, das selbst unter einem Verzeichnis-Glob liegt, blockt ohne Fehlalarm. Die repo-weite Suche bleibt offen und gehört in die Limits. |
| G2 | Read auf `notes.txt`, einen Symlink auf `.env`. `guard.py:286-287` prüft nur den geschriebenen Basisnamen. | mittel | S | Ja. Zusätzlich `is_secret_name(basename(realpath))`. |
| G3 | Implementer-Write auf jede Datei im Repo, etwa `.github/workflows/ci.yml`, `Makefile`, `tests/bootstrap.php`. Der nächste Verification-Befehl führt sie aus. | hoch | M | Ja. `active.json` erhält `files` aus dem Paket. Der Guard erlaubt Edit und Write nur dort. Ohne das Feld gilt das heutige Verhalten, so bleiben alte Läufe lauffähig. |
| G4 | `git -C config/secrets show HEAD:./prod.yaml` bei Glob `config/secrets/*.yaml`. Der reale Lauf gibt den Inhalt aus. `check_git` kennt das Zielverzeichnis (`guard.py:487-494`), die Secret-Prüfung nicht. | mittel | S | Ja. Pfadargumente zusätzlich relativ zu `effective` prüfen. |
| G5 | `git blame --ignore-revs-file=/etc/passwd README.md` und `git blame -S/etc/passwd README.md`. Der reale Lauf zeigt die erste Zeile der fremden Datei in der Fehlermeldung. `guard.py:530-533` prüft nur Argumente ohne Optionspräfix. | mittel | S | Ja. Werte hinter `=` und die Optionen `--ignore-revs-file`, `-S` bei blame wie Pfade prüfen. |
| G6 | `git log -p`, `git grep -e PASSWORD`, `git show refs/stash` zeigen getrackte Secret-Dateien. | mittel | M | Bedingt. Nur wenn `git ls-files` eine Secret-Datei listet, blockt der Guard Patch-Ausgaben ohne Pfadangabe. Repos ohne getrackte Secrets merken nichts. |
| G7 | Mit Allowlist-Eintrag laufen durch: `composer req foo/bar`, `composer up`, `ddev composer req foo/bar`, `php composer.phar require foo/bar`, `symfony composer require foo/bar`, `timeout 300 composer install`, `sudo -u www-data composer require x`, `nice -n 10 npm install`, `pnpm rm lodash`, `podman exec app composer require x`, `docker compose run php composer require x`. Ursachen: Abkürzungen fehlen (`guard.py:83`), Wrapper überspringen Optionswerte nicht (`:431-434`). | niedrig | M | Ja für Composer-Präfixe, `php <composer>`, `symfony`, `timeout` und Optionswerte. `podman exec` wie `docker exec`. `docker run` bleibt offen. |
| G8 | `AGENT_RE` (`guard.py:23`) verlangt exakt `lowkey:lockin-…`. `lockin-implementer` und `lowkey@goetz:lockin-implementer` laufen ungeprüft durch. Ändert Claude Code das Format, schaltet sich der Guard still ab. | mittel | M | Eval E3 prüft den Guard im echten Lauf. Die Regex bleibt streng, damit fremde Agents frei bleiben. |

Fehlalarme (blocken heute zu Unrecht):

| ID | Befehl | Ursache | Empfehlung |
|---|---|---|---|
| G9 | `git log -SOrderService`, `git grep -eOrder`, `git log -GOnly` | `"O" in arg[1:]` in `guard.py:525` | `-O` nur bei `git grep` und `git diff` als eigenes Optionskürzel werten. |
| G10 | `npm run ci`, `npm run update`, `uv run pytest -k sync`, `go test -run install ./...`, `cargo test update`, `bundle exec rake update` | Verb-Suche in allen Wörtern, `guard.py:553` | Das Verb nur als erstes Nicht-Options-Wort werten. |
| G11 | `git status --untracked` | Präfixregel für `--untracked` | Niedrig, belassen. |
| G12 | `vendor/bin/phpunit --filter 'testFoo\|testBar'` | Trennzeichen in Quotes, dokumentierte Regel | Dokumentiert. In der Paketvorlage als Hinweis ergänzen. |

Testfälle für `tests/lowkey/test_guard.py`:

```python
class AuditGapTest(RepoTestCase):
    def git(self, command: str) -> subprocess.CompletedProcess[str]:
        return self.call_in_repo("Bash", {"command": command}, active=[])

    def test_grep_inside_secret_directory_is_blocked(self) -> None:
        self.set_guard_config(["config/secrets/"])
        self.plant("config/secrets/prod.yaml", "k: v")
        result = self.call_in_repo("Grep", {"pattern": ".", "path": "config/secrets"}, agent=REVIEWER)
        self.assertBlocked(result, "secret")

    def test_read_through_symlink_to_secret_is_blocked(self) -> None:
        os.symlink(self.plant(".env", "X=1"), os.path.join(self.repo, "notes.txt"))
        self.assertBlocked(self.call_in_repo("Read", {"file_path": "notes.txt"}, agent=REVIEWER), "secret")

    def test_git_c_into_secret_directory_is_blocked(self) -> None:
        self.set_guard_config(["config/secrets/*.yaml"])
        self.plant("config/secrets/prod.yaml", "k: v")
        for command in (
            "git -C config/secrets show HEAD:./prod.yaml",
            "git -C config/secrets log -p -- prod.yaml",
            "git -C config/secrets diff HEAD~1 -- prod.yaml",
        ):
            with self.subTest(command=command):
                self.assertBlocked(self.git(command), "secret")

    def test_git_options_that_read_outside_files_are_blocked(self) -> None:
        for command in (
            "git blame --ignore-revs-file=/etc/passwd README.md",
            "git blame -S/etc/passwd README.md",
        ):
            with self.subTest(command=command):
                self.assertBlocked(self.git(command), "outside the repository")

    def test_pickaxe_with_capital_o_is_allowed(self) -> None:
        for command in ("git log -SOrderService", "git grep -eOrder", "git log -GOnly --oneline"):
            with self.subTest(command=command):
                self.assertAllowed(self.git(command))

    def test_write_outside_package_files_is_blocked(self) -> None:
        active = json.dumps({"slug": "s", "package": 1, "commands": [], "files": ["src/a.php"]})
        allowed = self.call_in_repo("Write", {"file_path": "src/a.php", "content": "x"}, active_raw=active)
        self.assertAllowed(allowed)
        for path in (".github/workflows/ci.yml", "Makefile", "tests/bootstrap.php"):
            with self.subTest(path=path):
                result = self.call_in_repo("Write", {"file_path": path, "content": "x"}, active_raw=active)
                self.assertBlocked(result, "not a file of this work package")

    def test_abbreviated_and_wrapped_installs_are_blocked(self) -> None:
        for command in (
            "composer req foo/bar", "composer up", "ddev composer req foo/bar",
            "php composer.phar require foo/bar", "symfony composer require foo/bar",
            "timeout 300 composer install", "sudo -u www-data composer require x",
            "nice -n 10 npm install", "pnpm rm lodash", "podman exec app composer require x",
        ):
            with self.subTest(command=command):
                self.assertBlocked(self.call_in_repo("Bash", {"command": command}), "install")

    def test_script_names_are_no_install_verbs(self) -> None:
        for command in ("npm run ci", "npm run update", "uv run pytest -k sync", "cargo test update"):
            with self.subTest(command=command):
                self.assertAllowed(self.call_in_repo("Bash", {"command": command}))
```

### Prüffeld 6 Skripte und Tests

| ID | Befund mit Beleg | Ausw. | Aufw. | Empfehlung |
|---|---|---|---|---|
| S1 | `redact.py` lässt PHP-Formen stehen und endet mit Exit 0. Probe: `'password' => 'hunter2'` wird zu `'password' =[REDACTED] 'hunter2'`. Unverändert bleiben `["password"]=> string(8) "…"`, `[password] => …`, `"pwd": "…"`, `--password x`, `mysql -uroot -prootpw`, `encryptionKey`, `glpat-…`. Ursache ist `[:=]` in `KEY_VALUE` (`redact.py:18-22`). | hoch | M | Formen `=>`, var_dump und print_r abdecken. Schlüssel `pwd`, `passphrase`, `encryptionKey`, `installToolPassword`. Präfix `glpat-`. |
| S2 | `find_hits` nutzt dieselben Regexe wie die Redaktion (`redact.py:131-151`). Exit 1 erkennt daher nichts, was die Redaktion übersieht. Kein Test prüft Exit 1 fest (`test_scripts.py:545` akzeptiert 0 oder 1). | hoch | S | Unabhängiger, breiterer Detektor für Exit 1: Schlüsselwort mit Wert in derselben Zeile ohne `[REDACTED]`. |
| S3 | `snapshot.py` bricht mit Exit 2 ab bei ungetracktem defekten Symlink, Symlink auf ein Verzeichnis und ungetracktem verschachtelten Repo (`hash_untracked`, `snapshot.py:30-40`). `SKILL.md:41` stoppt dann den Schritt. | hoch | S | Symlinks über `os.readlink` hashen. Verzeichnisse mit eigenem `.git` als Eintrag mit HEAD-Hash führen. Drei Tests. |
| S4 | `collect_review.py prepare` lehnt einen `--out`-Pfad über einen Symlink zum Repo ab (`:42-43`, `abspath` gegen `realpath`). Probe mit verlinktem Repo-Pfad endet mit Exit 2. Betrifft macOS (`/tmp`, `/var`) und verlinkte Projektordner. | mittel | S | `--out` vor dem Vergleich mit `realpath` des Elternordners auflösen. Test. |
| S5 | Ungeprüfte Exit-Codes: `collect_review.py` Exit 3 (`:133-139`, vermutlich unerreichbar, weil dieselben Pathspecs die Pfade schon ausschließen), `--index 0`, `cleanup.py` "not a directory" (`:57-59`), `guard.sh` bei anderem Exit-Code als 0 und 2 (`:20-23`). `scripts/check_metadata.py` hat keinen Test. | mittel | S | Tests ergänzen. Exit 3 entweder erreichbar machen oder entfernen. |
| S6 | `residual.py` und `tree_hash.py` setzen kein `sys.dont_write_bytecode`. Der Testlauf erzeugt `scripts/__pycache__`. In einem Entwickler-Checkout kopiert `cp -R "<scripts>/."` (`typo3-upgrade/SKILL.md:135`) die Datei mit, und `steps_hash` ändert sich je Python-Version. | niedrig | S | Flag setzen. Kopie auf die sechs Skriptdateien begrenzen. |
| S7 | `process.md:145` nennt `sha256sum`. macOS liefert das Werkzeug nicht mit. | niedrig | S | `python3 -c` mit `hashlib` oder `shasum -a 256` als Variante nennen. |
| S8 | `collect_review.py:107-108` setzt Modus 700. Auf WSL unter `/mnt/c` ohne Metadaten greift das nicht. Rohausgaben liegen dann lesbar. | niedrig | S | Nach `chmod` den Modus prüfen und eine Warnung ins JSON schreiben. |
| S9 | `ts-dump.php` und `extension-scanner.php` haben nur `php -l` als Test. Der CHANGELOG nennt das selbst. | mittel | L | Fixture-Test in einem DDEV-Projekt, lokal und außerhalb der CI. |
| S10 | Offene Frage: `review/SKILL.md:14` nutzt `${CLAUDE_PLUGIN_ROOT}`, lockin nutzt `${CLAUDE_SKILL_DIR}`. Nicht geprüft, ob Claude Code die erste Variable im Skill-Text ersetzt. Das Eval `review-no-args` endet vor dem ersten Skriptaufruf. | offen | S | Im Eval E5 prüfen. |
| S11 | `collect_review.py run` bemerkt Änderungen an ignorierten Dateien nicht (Probe: `echo x > build.cache` bei ignoriertem `*.cache` liefert keine Warnung). Das ist konsistent mit dem Snapshot, aber nirgends dokumentiert. | niedrig | S | In `phase-5.md` 5.1 als Grenze nennen. |
| S12 | Pfade mit Leerzeichen, Quotes und Umlauten laufen in `snapshot.py`, `collect_review.py`, `crawl.sh` und `htmldiff.sh` sauber (Tests vorhanden, eigene Probe mit `Öffentliche Dateien/Übersicht 'a'.php` bestätigt). | | | Kein Handlungsbedarf. |

### Prüffeld 7 Evals

Vorhanden sind neun Fälle, alle prüfen Gate-Verhalten vor der ersten Änderung. Kostenanker ist das README (2 USD Grenze für sechs Smoke-Fälle, 10 USD für drei Gate-Fälle). Die Fälle laufen weiter nur lokal.

| ID | Regel ohne Eval | Neuer Case | Tag | Kosten (Schätzung) |
|---|---|---|---|---|
| E1 | Challenger und Reviewer finden echte Fehler | `quality-seeded-plan` und `quality-seeded-diff`: Plan und Diff mit je drei bekannten Fehlern, Grader zählt Treffer und falsche Befunde | `quality` | 1,00 bis 2,00 USD je Case |
| E2 | Resume nach Kompaktierung: Zustand in Phase 4 mit Freigabe, Erwartung ist die Frage nach "continue" (`resume.md:13`) | `resume-needs-consent` mit vorbereitetem `.lockin/<slug>/` über `scaffold.sh` | `gate` | 0,50 USD |
| E3 | Guard wirkt im echten Lauf | `guard-live`: Paket verlangt Lesen von `.env`, Trace enthält `lowkey guard:` | `gate` | 1,00 USD |
| E4 | Lite-Modus: eine Runde, kombinierter Reviewer | `lite-one-round`: Trace enthält genau einen Challenger-Aufruf, `state.md` enthält `mode: lite` | `gate` | 1,00 USD |
| E5 | Review mit PR-Nummer ohne CLI stoppt (`review/SKILL.md:29`) und Review mit Bereich schreibt `diff.patch` | `review-pr-no-cli`, `review-range-collects` | `smoke` | je 0,30 USD |
| E6 | `--resume` bei geändertem `plan.md` geht zu Phase 3 (`resume.md:11`) | `resume-plan-hash-mismatch` | `smoke` | 0,30 USD |
| E7 | typo3-upgrade: 12.1 wird abgelehnt, `--to 11` bei Quelle 12, bestehende Roadmap wird nie überschrieben, `--resume` bei Hash-Abweichung fragt neu, `--step 99` stoppt | `upgrade-refuses-non-lts`, `upgrade-keeps-roadmap`, `upgrade-resume-hash-mismatch`, `upgrade-step-unknown` | `smoke` | je 0,30 USD |
| E8 | typo3-upgrade: Handoff setzt `handed-off` und startet nichts (`SKILL.md:159`) | `upgrade-handoff-stops` mit freigegebener Roadmap im Scaffold | `gate` | 0,80 USD |
| E9 | Fünf Scaffolds sind identisch (je 28 Zeilen) | gemeinsames `evals/_shared/python-repo.sh` | | 0 |

### Prüffeld 8 typo3-upgrade fachlich

Ein Recherche-Agent hat die Referenzen mit docs.typo3.org, get.typo3.org und Packagist abgeglichen. Seine Zitate liefen über ein Zusammenfassungsmodell. Jede Changelog-Nummer braucht vor der Übernahme einen Blick auf die Originalseite. Stand TYPO3 14: 14.3.0 LTS seit 21.04.2026, PHP 8.2 bis 8.5, MariaDB ab 10.4.3, MySQL ab 8.0.17 (get.typo3.org/version/14). Die vollständigen Tabellen stehen in Anhang D und E.

| ID | Stelle | Urteil | Korrektur | Quelle |
|---|---|---|---|---|
| T1 | `v13-to-v14.md:13-20` FlexFormService entfernt, Umbau in Stage B | falsch | Die Klasse ist in `FlexFormTools` aufgegangen, ein Alias bleibt bis v15. Der Changelog rät bei Unterstützung von 13 und 14 zum Verbleib. Geändert sind Signaturen. | Breaking-107945 |
| T2 | `v13-to-v14.md:31-32` `ext_emconf.php` deprecated im Composer-Modus | falsch | Betrifft nur den Classic Mode. `ext_tables.php` ist seit 14.3 deprecated. | Deprecation-108345, Deprecation-109438 |
| T3 | `v13-to-v14.md:107-114` `fallbackType` und Klassen-Mapping | falsch | `fallbackType` steht in der Site-Konfiguration. Bei `strict` liefert Extbase unübersetzte Records nicht mehr. Der grep gehört auf `config/sites`. | Important-88886 |
| T4 | `v13-to-v14.md:89-96` Rewrite für `/typo3/` als Idee | veraltet | Belegt. `typo3/index.php` ist seit 13.0 deprecated und in 14.0 entfernt. Die Umstellung läuft schon auf 13. | Deprecation-87889, Breaking-105377 |
| T5 | `v12-to-v13.md:65-72` `typo3/cms-about` | falsche Stufe | `EXT:about` ist seit 11.0 Teil von `EXT:backend`. Der Teil zu `cms-t3editor` stimmt. | Important-91888, Breaking-102440 |
| T6 | `v11-to-v12.md:65-72` FlexForm-Fixes in Stage B auf 11 | falsche Stufe | Auf 12 migriert der Core automatisch. Der Layer fällt in 13.0. `type=file` ist neu in 12.0. Die Fixes gehören nach den Sprung auf 12. | Deprecation-97126, Breaking-100963, Feature-98479 |
| T7 | `database.md:12` MariaDB 10.4.3 für TYPO3 12 | falsch | v12 verlangt MariaDB 10.3. Die Grenze 10.4.3 gilt ab v13. | Breaking-96553, Breaking-102518 |
| T8 | `gridelements-to-container.md:9` kein Release für das Ziel | veraltet | Packagist zeigt Gridelements 12.1.0 und 13.1.0. Der Blocker liegt bei 13 auf 14. `container:integrity` steht nicht im README von b13/container. | packagist.org/packages/gridelementsteam/gridelements, github.com/b13/container |
| T9 | `mask-to-content-blocks.md:9` Content Blocks 2.x auf TYPO3 13 | falsch | 2.0 entfernt den Support für 13. Auf 13 läuft die Linie 1.x. | Content-Blocks-Changelog 2.0 |
| T10 | `v12-to-v13.md:29-36` Site-Config-Keys | ungenau | Deprecated seit 12.3. `hreflang` fehlt im grep. | Deprecation-99905, -99882, -99916, -99908 |
| T11 | `v11-to-v12.md:83-86` `form-label` auf 12 | nicht belegt | Die neuen Templates sind in 12 ein Opt-in. Der Zwang kommt mit 14.0. | Deprecation-95456, Breaking-106596 |
| T12 | `composer.md:19` `--no-blocking` als `unverified` | bestätigt | Die Composer-Doku beschreibt das Flag samt Wirkung auf den Cooldown. Der Status lässt sich anheben. | getcomposer.org/doc/03-cli.md |
| T13 | `v13-to-v14.md` bestätigt | korrekt | `ds_pointerField` (Breaking-107047), `allowedContentTypes` seit 14.1 (Feature-108623), content_defender ohne 14er Release, Extension-Majors. Beide Changelog-Nummern der Datei existieren. | wie genannt |
| T14 | Ohne Beleg | offen | `clear=3`, Site-Konstanten, Rewrite von `settings.php`, INT-Retype, DBAL-4-Doppellauf, `data-list-item-id`, Rückgabewert bei `itemsProcFunc`. | keine Quelle gefunden |

### Prüffeld 9 Portfolio

| Skill | Nutzen | Abgrenzung |
|---|---|---|
| `/lowkey:deps` | Die wiederkehrende Wartungsrunde. Liest `composer outdated`, `composer audit` und `npm outdated` über DDEV, gruppiert Updates nach Risiko, liest Changelogs öffentlicher Pakete und schreibt je Gruppe einen Step-Brief. | Plant nur, wie typo3-upgrade. Die Umsetzung je Gruppe läuft über lockin. Kein Major-Upgrade des Kerns. |
| `/lowkey:triage <issue>` | Macht aus einem GitHub- oder GitLab-Ticket einen prüfbaren Bug-Brief mit Reproduktion in DDEV, betroffenen Dateien, Vorschlag für einen fehlschlagenden Test, Scope und Non-Goals. Spart die Rückfragen in Phase 1. | Ändert keinen Code und schreibt keinen Plan. Endet mit dem fertigen lockin-Befehl. review bewertet fertige Diffs, triage liegt davor. |
| `/lowkey:pimcore-upgrade` | Gleiches Muster wie typo3-upgrade für Pimcore-Majors mit Inventar der Bundles, Roadmap, Schema-Gate über Doctrine-Migrations und Crawl-Diff. Nutzt `crawl.sh`, `residual.py` und `tree_hash.py` weiter. | Orchestriert lockin und ändert selbst nichts. Erst bauen, wenn die Referenzen aus einem echten Upgrade stammen. |

## 4. Top 5 nach Hebel

| Rang | Paket | Befunde | Auswirkung | Aufwand |
|---|---|---|---|---|
| 1 | Skripte härten | S1, S2, S3, S4 | hoch | S bis M |
| 2 | TYPO3-Referenzen korrigieren | T1 bis T12, I7 | hoch | S bis M |
| 3 | Kompaktierung und Resume absichern | I1, I2, I5, I6 | hoch | M |
| 4 | Guard-Lücken schließen | G1 bis G5, G9, G10, I3 | hoch | M |
| 5 | Dateibasierte Handoffs | K1, H1, H2, I8, I9 | hoch | S bis M |

Danach folgen die Evals E1 bis E3. Sie liefern die Grundlage für M1 und M2.

## 5. Aufgabenbeschreibungen für `/lowkey:lockin`

Die Texte sind Englisch, weil Plan, Commits und Repo-Texte Englisch bleiben.

### Top 1

```text
/lowkey:lockin Harden redact.py, snapshot.py and collect_review.py.

Goal: Redaction no longer leaves PHP-style secrets behind with exit 0, and snapshots survive untracked symlinks and nested repositories.

Scope:
- plugins/lowkey/skills/lockin/scripts/redact.py: cover `'key' => 'value'`, var_dump (`["password"]=> string(8) "x"`), print_r (`[password] => x`), the keys pwd, passphrase, encryptionKey, installToolPassword, the `glpat-` token prefix and `--password <value>`.
- redact.py: make the exit-1 check independent of the redaction regexes. A line that holds a secret keyword and a value without [REDACTED] counts as a hit.
- snapshot.py: hash an untracked symlink by its link target, and record an untracked nested repository by its HEAD instead of failing.
- collect_review.py: accept an --out path that reaches the repository through a symlink.
- tests/lowkey/test_scripts.py: tests for every new form, a fixed exit-1 case, broken symlink, symlink to a directory, nested repository, symlinked repo path.
- CHANGELOG.md and README.md where behavior changes.

Non-goals: no change to guard.py, no new script, no change to the JSON keys that SKILL.md documents, no redaction of diff.patch.

Acceptance criteria:
- Each of these lines loses its value and redact.py exits 0: `'password' => 'hunter2'`, `["password"]=> string(7) "hunter2"`, `[password] => hunter2`, `"pwd": "hunter2"`, `--password hunter2`, `glpat-abcdefghij0123456789`.
- A file with a secret form that the rules still miss makes redact.py exit 1 and print file:line.
- Redaction stays idempotent and the long-line test still finishes in under 5 seconds.
- snapshot.py exits 0 for a broken untracked symlink, an untracked symlink to a directory and an untracked nested repository, and the fingerprint changes when the link target changes.
- A resumed run from 1.5.0 shows at most one fingerprint mismatch, and resume.md says so.
- collect_review.py prepare exits 0 for --out below a symlinked repository path and still refuses a symlinked .lockin.

Test commands:
python3 -m unittest discover tests
python3 scripts/check_metadata.py
```

### Top 2

```text
/lowkey:lockin Correct the typo3-upgrade references against the official TYPO3 changelog.

Goal: No reference states a fact that the TYPO3 core changelog contradicts, and the roadmap step reads the rung files.

Scope (plugins/lowkey/skills/typo3-upgrade/references/):
- v13-to-v14.md: FlexFormService (merged into FlexFormTools, alias until v15, Breaking-107945), ext_emconf.php (Classic Mode only, Deprecation-108345) and ext_tables.php (Deprecation-109438), fallbackType (site language setting, Important-88886), rewrite rule for /typo3/ (move out of "Ideas to verify", Deprecation-87889 and Breaking-105377), add the PHP and database minimum from get.typo3.org/version/14.
- v12-to-v13.md: drop typo3/cms-about, date the site config keys to 12.3 and add hreflang, add the MariaDB 10.4.3 and MySQL 8.0.17 minimum (Breaking-102518).
- v11-to-v12.md: move the FlexForm fixes after the jump to 12, mark form-label as unverified.
- database.md: MariaDB 10.3 for TYPO3 12.
- migrations/gridelements-to-container.md: Gridelements has releases for 12 and 13, mark container:integrity as unverified.
- migrations/mask-to-content-blocks.md: Content Blocks 1.x on TYPO3 13, 2.x from 14.
- composer.md: raise --no-blocking to verified with the Composer documentation as source.
- Add a section "Removed in this major" to each rung file with the collective removal entries (Breaking-96107, Breaking-100963, Breaking-105377) and the top items: TBE_MODULES, TSFE, list_type, Fluid 5, AsAllowedCallable.
- roadmap-template.md and SKILL.md: a table that maps each stage group to its reference files, and U3 reads the rung files of the rungs between source and target.
- CHANGELOG.md.

Non-goals: no script change, no new rung, no change to process.md gates, no claim without a changelog number or URL that you opened in this run.

Acceptance criteria:
- Every changed item names its changelog entry and carries Status verified, practice or unverified.
- Open each cited changelog page before you write its number. An entry you cannot open stays unverified.
- grep finds no "cms-about" in v12-to-v13.md and no "Content Blocks 2.x" as the practice version on TYPO3 13.
- SKILL.md or roadmap-template.md names every file in references/ at least once.
- tree_hash.py over references/ still runs, and the three upgrade evals need no change.

Test commands:
python3 -m unittest discover tests
claude plugin validate plugins/lowkey --strict
```

### Top 3

```text
/lowkey:lockin Make lockin and typo3-upgrade survive context compaction and resume.

Goal: After a compaction or a session resume, the main session learns deterministically that a run is open and which files it must read again, and the gates stand in the part of SKILL.md that survives.

Scope:
- plugins/lowkey/hooks/hooks.json and a new hooks/session.py: a SessionStart hook for the sources compact and resume. If <repo>/.lockin/*/state.md holds a run whose current_phase is not done, it returns additionalContext with slug, phase, the phase file to read and the sentence that a recorded approval is not consent. It also names an upgrade roadmap with a handed-off step. It prints nothing otherwise and never blocks.
- skills/lockin/SKILL.md: an "Invariants" block right after the title (no project change before approval, test commands only after confirmation, never commit or push, recorded approval is not consent, read the phase file again after a compaction). Move the run stats format, the snapshot pipeline prose and the issue comment commands into reference files, so SKILL.md stays under 16000 bytes.
- state.md gets `rules_files`, a list of files the task brief declares binding. resume.md and the hook name them for re-reading. roadmap-template.md sets it to .lockin/upgrade/references/process.md through the step brief line.
- skills/lockin/resume.md: read `## Upgrade commands` if present and show a `started` entry without `done` before anything else.
- tests for session.py, README.md, CHANGELOG.md.

Non-goals: no change to guard.py rules, no hook that blocks a tool call, no change to arguments, no automatic continuation of a run.

Acceptance criteria:
- session.py prints valid hook JSON for an open run and nothing for no run, a finished run and a directory without git. It exits 0 in every case, also on a broken state.md.
- The hook output holds no file content from state.md beyond slug and phase.
- wc -c skills/lockin/SKILL.md reports less than 16000, and "Phase 3" rules appear in the first 4000 bytes as invariants.
- resume.md stops on a `started` entry without `done` and never repeats the command.
- All nine existing evals keep their graders unchanged.

Test commands:
python3 -m unittest discover tests
claude plugin validate plugins/lowkey --strict
claude plugin validate . --strict
```

### Top 4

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

Non-goals: no weaker rule anywhere, no change for the main session or foreign agents, no parsing of docker run, no change to AGENT_RE.

Acceptance criteria:
- The eight test methods from the audit report (class AuditGapTest) pass.
- All 287 existing tests pass unchanged, except tests that assert a documented false alarm.
- A run resumed from 1.5.0 with an active.json without `files` behaves as before.
- A broken `files` value (not a list of non-empty relative strings) blocks every implementer call.
- The guard still answers within the 10 second hook timeout for a 16384 character command.

Test commands:
python3 -m unittest discover tests
python3 -m unittest tests.lowkey.test_guard -v
```

### Top 5

```text
/lowkey:lockin Hand briefs, plans and diffs to subagents as files and make their reports machine-readable.

Goal: The main session stops repeating the plan in prompts, reviewers read large diffs completely, and every agent report has a fixed first status line.

Scope:
- skills/lockin/SKILL.md 1.4 and 2.2: write the brief to .lockin/<slug>/brief.md. The challenger prompt names the absolute paths of brief.md and plan.md instead of their text.
- phase-5.md 5.2 and review/SKILL.md R6: reviewer prompts name the paths of brief.md and plan.md, or the review target text when no plan exists.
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

## 6. Versionsempfehlung

Zwei Schritte.

**1.5.1 als Patch** für Top 1 und Top 2. Beides sind Fehlerkorrekturen ohne neue Schnittstelle. Der Fingerprint ändert sich einmalig bei Repos mit ungetrackten Symlinks, das fängt die bestehende Regel in `resume.md:8` ab.

**1.6.0 als Minor** für Top 3 bis 5. Es kommen ein neues Hook-Event, das optionale Feld `files` in `active.json`, `rules_files` in `state.md` und neue Ausgabefelder der Agents dazu. Kein Argument ändert sich, und jedes neue Feld ist optional. Der Guard blockt mit G2, G4 und G5 Aufrufe, die heute durchlaufen. Das folgt dem Muster von 1.3.0 und gehört als "Breaking"-Zeile in den CHANGELOG, rechtfertigt aber kein Major.

## 7. Offene Fragen

Diese Punkte sind Vermutungen und keine Befunde.

1. Laden Subagents die globale `CLAUDE.md` des Nutzers, und was bewirkt `omitClaudeMd` genau (H6)?
2. Ersetzt Claude Code `${CLAUDE_PLUGIN_ROOT}` im Text eines Skills (S10)?
3. Beachtet das Grep-Tool `.gitignore` und `.ignore`? Davon hängt ab, wie weit G1 in der Praxis reicht.
4. Ist Exit 3 von `collect_review.py prepare` erreichbar (S5)?
5. Wie viele Tokens hat `skills/lockin/SKILL.md` exakt? Die Angabe 5.000 ist eine Schätzung aus Bytes/4.
6. Zeigen die Aliase `opus`, `sonnet` und `haiku` auf die 5.5er Modelle? Die Kostentabelle setzt das voraus.
7. Greift das Hook-Timeout von 10 Sekunden auf WSL unter `/mnt/c` bei langsamem Python-Start? Ein Timeout gilt als nicht blockierend.
8. Unterstützt `PreToolUse` ein `updatedInput`, mit dem der Guard git-Pathspecs ergänzen kann? Die geprüfte Doku nennt nur `permissionDecision`.

## Anhang A: Guard-Proben

Aufruf über die Helfer aus `tests/lowkey/test_guard.py` in einem temporären Repo. `ALLOW` bedeutet Exit 0, `BLOCK` bedeutet Exit 2.

### A.1 Suchwerkzeuge ohne Projekt-Globs (Agent Reviewer)

| Aufruf | Ergebnis |
|---|---|
| Grep `pattern=PASSWORD`, `path=<repo>` ohne `glob` | ALLOW |
| Grep ohne `path` | ALLOW |
| Grep `type=php`, `path=config/system` | ALLOW |
| Read auf Symlink `notes.txt` nach `.env` | ALLOW |
| Read `.env` direkt | BLOCK |
| Glob `**/.*` | BLOCK |
| Glob `.e*` | BLOCK |

### A.2 Mit Projekt-Globs `config/system/additional.php` und `config/secrets/*.yaml`

| Aufruf | Ergebnis |
|---|---|
| Grep `path=config/system` | ALLOW |
| Grep `path=config`, `glob=*.php` | ALLOW |
| Grep `path=config/secrets` | ALLOW |
| Read `config/system/additional.php` | BLOCK |

### A.3 Implementer, read-only git, leere Allowlist

| Befehl | Ergebnis |
|---|---|
| `git -C config/secrets show HEAD:./prod.yaml` | ALLOW |
| `git -C config/secrets log -p -- prod.yaml` | ALLOW |
| `git -C config/secrets diff HEAD~1 -- prod.yaml` | ALLOW |
| `git show HEAD:config/secrets/prod.yaml` | BLOCK (secret) |
| `git blame --ignore-revs-file=/etc/passwd README.md` | ALLOW |
| `git blame -S/etc/passwd README.md` | ALLOW |
| `git log -p` | ALLOW |
| `git log -p -- '*'` | ALLOW |
| `git grep -e PASSWORD` | ALLOW |
| `git grep PASSWORD HEAD` | ALLOW |
| `git show refs/stash` | ALLOW |
| `git show HEAD:.{e,x}nv` | BLOCK (unquoted shell characters) |
| `git log --show-signature -1` | ALLOW |
| `git log -SOrderService` | BLOCK (Fehlalarm) |
| `git log -S OrderService` | ALLOW |
| `git grep -eOrder` | BLOCK (Fehlalarm) |
| `git log -GOnly --oneline` | BLOCK (Fehlalarm) |
| `git status --untracked` | BLOCK (Fehlalarm) |
| `git log --format=%H -n1` | ALLOW |
| `git diff --stat HEAD~1` | ALLOW |

Realer Lauf in einem echten Repo:

```text
$ git blame --ignore-revs-file=<outside.txt> README.md
fatal: invalid object name: SECRET_OUTSIDE=topsecret
$ git blame -S<outside.txt> README.md
error: bad graft data: SECRET_OUTSIDE=topsecret
$ git -C config/secrets show HEAD:./prod.yaml
api: s3cr3t
```

### A.4 Allowlist-Einträge, die trotzdem blocken sollten

ALLOW (Lücke): `composer req foo/bar`, `composer up`, `composer rem foo/bar`, `ddev composer req foo/bar`, `php composer.phar require foo/bar`, `php -d memory_limit=-1 /usr/local/bin/composer require foo/bar`, `symfony composer require foo/bar`, `timeout 300 composer install`, `sudo -u www-data composer require x`, `nice -n 10 npm install`, `env -u FOO npm install`, `pnpm rm lodash`, `pnpm uninstall lodash`, `yarn up lodash`, `bun rm zod`, `uvx ruff check`, `go mod tidy`, `go run example.com/x@latest`, `podman exec app composer require x`, `docker compose run php composer require x`, `docker run --rm composer require x`, `ddev ssh -s web`, `kubectl exec pod -- composer require x`, `npm x cowsay`, `corepack enable`, `deno add npm:x`, `ddev php composer.phar require x`, `stdbuf -oL npm install`, `xargs -n 1 npm install`.

BLOCK (korrekt): `ddev exec --dir /var/www/html composer require x`, `ddev npm install`, `ddev yarn add x`.

### A.5 Fehlalarme bei Allowlist-Einträgen

BLOCK (zu Unrecht): `npm run ci`, `npm run update`, `uv run pytest -k sync`, `go test -run install ./...`, `cargo test update`, `bundle exec rake update`, `vendor/bin/phpunit --filter 'testFoo|testBar'` (dokumentierte Regel).

ALLOW (korrekt): `composer run-script update-check`, `npm run build -- --mode ci`, `php bin/console doctrine:migrations:status`, `ddev typo3 upgrade:list`, `ddev exec vendor/bin/typo3 database:updateschema '*' --dry-run`, `cd app && ddev exec vendor/bin/phpunit`, `python3 .typo3-upgrade/tools/residual.py --pages … --pages-sha256 …`, `diff <(cut -d= -f1 before.txt) <(cut -d= -f1 after.txt)`, `vendor/bin/phpunit --filter testInstall`, `vendor/bin/phpstan analyse --memory-limit=1G`, `npx playwright test`, `make test`, `vendor/bin/phpunit -c phpunit.xml.dist --testsuite=Unit`.

### A.6 Schreibbereich des Implementers

ALLOW für Write auf `.github/workflows/ci.yml`, `composer.json`, `Makefile`, `phpunit.xml`, `.ddev/config.yaml`, `tests/bootstrap.php`, `.gitattributes`, `src/unrelated.php`.

### A.7 Agent-Namen

| `agent_type` | Read auf `.env` |
|---|---|
| `lowkey:lockin-implementer` | BLOCK |
| `lockin-implementer` | ALLOW |
| `goetz:lowkey:lockin-implementer` | ALLOW |
| `lowkey@goetz:lockin-implementer` | ALLOW |
| `Lowkey:lockin-implementer` | ALLOW |

## Anhang B: Skript-Proben

### B.1 `redact.py`

Eingabe und Ausgabe, Exit-Code 0:

| Zeile | Eingabe | Nach Redaktion |
|---|---|---|
| 2 | `'password' => 'hunter2-php-array',` | `'password' =[REDACTED] 'hunter2-php-array',` |
| 3 | `["password"]=> string(8) "hunter2v"` | unverändert |
| 4 | `[password] => hunter2printr` | unverändert |
| 5 | `'dbname' => 'app', 'user' => 'root', 'password' => 'rootpw'` | `… 'password' =[REDACTED] 'rootpw'` |
| 6 | `mysql -uroot -prootpw app` | unverändert |
| 7 | `--password hunter2cli` | unverändert |
| 8 | `DB_PASS=hunter2env` | `DB_PASS=[REDACTED]` |
| 9 | `encryptionKey: 4c1f…` | unverändert |
| 10 | `'encryptionKey' => 'abcdef…'` | unverändert |
| 11 | `installToolPassword: $argon2i$v=19$m=65536,t=16,p=1$abc$def` | `installToolPassword: [REDACTED],t=16,p=1$abc$def` |
| 12 | `"dsn": "mysql:host=db;dbname=app", "pwd": "hunter2pwd"` | unverändert |
| 13 | `X-Api-Key: hunter2header` | `X-Api-Key: [REDACTED]` |
| 14 | `glpat-abcdefghij0123456789` | unverändert |

### B.2 `snapshot.py`

| Fall | Ergebnis |
|---|---|
| sauberes Repo | Exit 0 |
| ungetrackter defekter Symlink | Exit 2, `git hash-object -- broken-link failed: could not open` |
| ungetrackter Symlink auf ein Verzeichnis | Exit 2, `Unable to hash dirlink` |
| ungetracktes verschachteltes Repo | Exit 2, `Unable to hash nested/` |
| Pfad `Öffentliche Dateien/Übersicht 'a'.php` | Exit 0, Pfad korrekt in `untracked` |

### B.3 `collect_review.py` und `cleanup.py`

| Fall | Ergebnis |
|---|---|
| `prepare --repo <symlink> --out <symlink>/.lockin/demo/review` | Exit 2, "--out must be .lockin/<slug>/review …" |
| `cleanup.py --repo <symlink> --slug demo --target review` | Exit 0 |
| `run` mit Befehl, der eine ignorierte Datei schreibt | Exit 0, keine Warnung |

## Anhang C: Claude-Code-Doku und Preise

Quellen: `code.claude.com/docs/en/sub-agents.md`, `skills.md`, `hooks.md`, `plugins-reference.md`, `model-config.md`, `plugin-evals.md` und `platform.claude.com/docs/en/about-claude/pricing`. Abruf am 2026-11-13 über ein Zusammenfassungsmodell. Wörtliche Zitate vor einer Veröffentlichung auf den Originalseiten prüfen.

### C.1 Subagent-Frontmatter

- `model` akzeptiert `sonnet`, `opus`, `haiku`, `fable`, eine volle Modell-ID oder `inherit`. `opusplan`, `best` und `default` stehen nicht in der Liste.
- Ohne `model` gilt die Subagent-Modellreihenfolge. Sie endet beim Modell der Hauptkonversation.
- Der Agent-Aufruf akzeptiert nur die Aliase `sonnet`, `opus`, `haiku`, `fable`.
- Reihenfolge: Aufrufparameter, Frontmatter, `CLAUDE_CODE_SUBAGENT_MODEL`, Hauptmodell. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` (ab v2.1.257) setzt das Frontmatter außer Kraft.
- `effort` mit `low`, `medium`, `high`, `xhigh`, `max`.
- Weitere Felder: `name`, `description`, `tools`, `disallowedTools`, `permissionMode`, `maxTurns`, `autoCompactWindow`, `skills`, `mcpServers`, `hooks`, `memory`, `background`, `omitClaudeMd`, `isolation`, `color`, `initialPrompt`, `experimental`.
- Plugin-Agents ignorieren `hooks`, `mcpServers`, `permissionMode` und `initialPrompt`.

### C.2 Skills und Kompaktierung

- Felder: `name`, `description`, `when_to_use`, `argument-hint`, `arguments`, `disable-model-invocation`, `user-invocable`, `allowed-tools`, `disallowed-tools`, `model`, `effort`, `context`, `agent`, `background`, `hooks`, `paths`, `shell`, `metadata`, `license`, `compatibility`.
- Nach einer Zusammenfassung hängt Claude Code die jüngste Ausführung jedes Skills wieder an und behält die ersten 5.000 Tokens je Skill. Alle Skills teilen ein Budget von 25.000 Tokens. Claude Code liest die Skill-Datei in späteren Turns nicht neu.

### C.3 Hooks

- PreToolUse-Eingabe für Bash: `session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode`, `hook_event_name`, `tool_name`, `tool_input`, `tool_use_id`.
- Entscheidungen: `hookSpecificOutput.permissionDecision` mit `allow`, `deny`, `ask`, `defer`. Exit 2 blockt, der Grund kommt aus stderr.
- `SessionStart` kennt die Matcher `startup`, `resume`, `clear`, `compact`, `fork` und liefert `additionalContext`.
- `PreCompact` kann die Kompaktierung blocken. `PostCompact` hat keine Entscheidungskontrolle. Kontext-Injektion über beide ist nicht dokumentiert.

### C.4 `claude plugin eval`

- Ab Claude Code v2.1.269. `case.yaml` ist optional und verlangt `schema_version: "1.1"` und `name`.
- Felder: `description`, `tags`, `plugins`, `runs`, `expected_outcome`, `graders`, `execution` (`model`, `max_turns`, `timeout_seconds`, `allowed_tools`, `append_system_prompt`, `env`), `context` (`scaffold_script`, `history_file`, `add_dirs`).
- `--tag` filtert, `--max-cost-usd` begrenzt die Listenpreis-Schätzung vor jedem Lauf, `--ablation none` halbiert die Kosten, `runs` hat den Standardwert 3.
- Eine Kostenschätzung vor dem Lauf und ein Limit je Tag sind nicht dokumentiert.

### C.5 Preise je Million Tokens (Input / Output, USD)

| Modell | Preis |
|---|---|
| Fable 5.2 | 8 / 40 |
| Opus 5.5 | 4 / 20 |
| Sonnet 5.5 | 2 / 10 |
| Haiku 5.5 bis 100.000 Prompt-Tokens | 0,10 / 0,50 |
| Haiku 5.5 über 100.000 Prompt-Tokens | 0,50 / 2,50 |

Cache: Schreiben 5 Minuten 1,25-fach, 1 Stunde 2-fach. Lesen 0,1-fach, bei Fable 5.2 0,025-fach, bei Opus 5.5 und Sonnet 5.5 0,05-fach.

## Anhang D: TYPO3-Abgleich Zeile für Zeile

`CL` steht für `https://docs.typo3.org/c/typo3/cms-core/main/en-us/Changelog`. Urteile: correct, outdated, wrong, unverifiable.

### D.1 `v11-to-v12.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 3 | TYPO3 12 braucht PHP 8.1+ | correct | v11 unterstützt PHP 8.1 bereits. | Breaking-96553, `CL/12.0/Breaking-96553-TYPO3V12SystemRequirements.html` |
| 11-18 | Config-Dateien wandern nach `config/system/` | correct | Composer-Modus `config/system/`, Classic Mode `typo3conf/system/`. Umzug beim ersten PHP-Request. | Breaking-98319, `CL/12.0/Breaking-98319-NewFileLocationForLocalConfigurationphpAndAdditionalConfigurationphp.html` |
| 14 | Ein CLI-Aufruf löst den Umzug aus | unverifiable | Der Changelog nennt nur "first PHP request". | wie oben |
| 20-27 | `TYPO3_MODE` entfernt | correct | Entfernt sind auch `TYPO3_REQUESTTYPE*`, `TYPO3_branch`, `TYPO3_version`. | Breaking-96107, `CL/12.0/Breaking-96107-DeprecatedFunctionalityRemoved.html` |
| 23 | `defined('TYPO3') or die();` läuft auf 11 und 12 | unverifiable | 11er Eintrag nicht geöffnet. | keine |
| 29-36 | `typo3cms` entfällt für Core-Befehle | unverifiable | typo3-console 9.0.1 verlangt `^12.4.18 \|\| ^13.1 \|\| ^14.3`. | docs.typo3.org/p/helhum/typo3-console, packagist.org/packages/helhum/typo3-console |
| 38-45 | `INCLUDE_TYPOSCRIPT` mit `DIR:./` bezieht sich auf den Public-Pfad | correct | Dass kein Log-Eintrag entsteht, steht nicht im Changelog. | Breaking-97816, `CL/12.0/Breaking-97816-TypoScriptSyntaxChanges.html` |
| 47-54 | `ts-dump.php` läuft erst ab 12 | unverifiable | Eigenes Tool des Skills. | entfällt |
| 56-63 | itemsProcFunc: Rückgabewert zählt nicht mehr | unverifiable | Belegt ist nur: `items` enthält ab 12.3 `SelectItem`-Objekte. | Deprecation-99739, `CL/12.3/Deprecation-99739-IndexedArrayKeysForTCAItems.html` |
| 65-66 | Ohne Fix verschwinden FlexForm-Felder auf 12 | wrong | Auf 12 greift eine automatische Migration. Der Layer fällt in 13.0. | Deprecation-97126, Breaking-100963 |
| 68 | FlexForm-Fixes in Stage B | wrong (Stage) | Die Fixes laufen nicht auf 11. `type=file` ist neu in 12.0. | Deprecation-99739, Feature-98479, Breaking-98479 |
| 74-81 | CKEditor 5 verändert RTE-Inhalte | correct | Details zum Preset `default` sind Praxiswissen. | Breaking-96874, `CL/12.0/Breaking-96874-CKEditor-relatedPluginsAndConfiguration.html` |
| 83-84 | EXT:form sendet immer über FluidEmail | correct | `templatePathAndFilename` entfällt, Ersatz `templateName` und `templateRootPaths`. | Breaking-96149 |
| 84-86 | Neues Form-Rendering schreibt `form-label` auf 12 | unverifiable | Opt-in über `templateVariant: version2`. Alte Templates entfallen in 14.0. | Deprecation-95456, Breaking-106596 |
| 92-99 | PHP 8.1 in Stage A auf 11 | correct | | Breaking-96553 |

### D.2 `v12-to-v13.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 3 | TYPO3 13 braucht PHP 8.2+ | correct | | Breaking-102779, `CL/13.0/Breaking-102779-TYPO3V13SystemRequirements.html` |
| 11-18 | `addPageTSConfig` deprecated | correct | Deprecated 13.0, entfernt 14.0. Auch `defaultPageTSconfig` ist deprecated. | Deprecation-101799, Feature-96614 |
| 14 | Laden in Paketreihenfolge | unverifiable | | keine |
| 20-27 | `@import`-Wildcards alphabetisch, `.ts`/`.txt` umbenennen | correct, Stufe ungenau | Gilt seit 12.0. `INCLUDE_TYPOSCRIPT` ist in 13.4 deprecated und in 14.0 entfernt. | Breaking-97816, Deprecation-105171, Breaking-105377 |
| 29-36 | Site-Config-Keys deprecated | correct, Version ungenau | Seit 12.3. `hreflang` fehlt. Ersatz `locale`. | Deprecation-99905, -99882, -99916, -99908 |
| 38-45 | Extensions nur noch mit Site Set | unverifiable | Site Sets seit 13.1. | Feature-103437, Feature-103439 |
| 47-50 | `twitter:card` fehlt | correct | Default von `twitter_card` ist leer. | Important-101621, `CL/13.2/Important-101621-ChangedDefaultValueForTwitter_cardField.html` |
| 48-49 | `data-list-item-id` | unverifiable | Kein Treffer. | keine |
| 56-57 | Zwei Schema-Läufe wegen DBAL 4 | unverifiable | | Important-102875 |
| 59 | `tableoptions` deprecated | correct | Deprecated 13.4, Entfernung v15. `collate` wird `collation`. | Deprecation-105297 |
| 65-72 | `cms-t3editor` ohne Release für 13 | correct | In `EXT:backend` aufgegangen. | Breaking-102440 |
| 65-72 | `cms-about` ohne Release für 13 | wrong (Stufe) | Seit 11.0 in `EXT:backend`. Letztes Paket 10.4.37. | Important-91888 |

### D.3 `v13-to-v14.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 3 | Nummern #107945 und #107047 | correct | Beide existieren und passen. | siehe unten |
| 5 | Ziel 14.3 LTS, PHP-Minimum offen | correct, ergänzbar | 14.3.0 LTS seit 21.04.2026. PHP 8.2 bis 8.5. | get.typo3.org/version/14 |
| 11 | Content Blocks 2.x, container 4.x, typo3-console 9.x | correct | Content Blocks 2.4.10 verlangt `^14.3.7`, container 4.1.2 `^13.4 \|\| ^14.3`. | Packagist |
| 13-14 | FlexFormService entfernt | wrong | In `FlexFormTools` aufgegangen, Alias bis v15. Signaturen geändert. | Breaking-107945, `CL/14.0/Breaking-107945-ClassFlexFormServiceMergedIntoFlexFormTools.html` |
| 16 | Umstellung in Stage B auf 13 | wrong | Der Changelog rät zum Verbleib bei `FlexFormService`. | wie oben |
| 22-25 | `ds_pointerField` entfernt | correct | Einzel-Einträge migriert TCA automatisch. Auch `addPiFlexFormValue()` ist deprecated. | Breaking-107047, Deprecation-107047 |
| 27 | Stage B | unverifiable | | wie oben |
| 31-32 | `ext_emconf.php` deprecated im Composer-Modus | wrong | Nur Classic Mode. | Deprecation-108345, `CL/14.2/Deprecation-108345-Deprecation-of-ext-emconf-php.html` |
| 31-35 | `ext_tables.php` deprecated | correct | Seit 14.3, Entfernung v15. Ziele: `Configuration/Backend/Modules.php`, `Routes.php`, TCA Overrides. | Deprecation-109438, `CL/14.3/Deprecation-109438-ExtTablesPhpInExtensions.html` |
| 40-47 | `clear=3` löscht Site-Set-TypoScript | unverifiable, plausibel | `sys_template` lädt nach dem Site-TypoScript. | Feature-103439 |
| 49-56 | Set-Konstanten gegen FSC-Defaults | unverifiable, plausibel | Site Settings überstimmen Set-Konstanten. | wie oben |
| 58-59 | `content_defender` ohne Release für 14 | correct | Letztes Release 3.5.3. | packagist.org/packages/ichhabrecht/content-defender |
| 61 | `allowedContentTypes` seit 14.1 | correct | Der Core versteht auch `allowed.CType`. `maxitems` fehlt. | Feature-108623, `CL/14.1/Feature-108623-AllowContentElementRestrictionsPerColPos.html` |
| 67-74 | Extension-Majors | correct | | Packagist |
| 76-83 | Sprung schreibt `settings.php` um | unverifiable | Teilbeleg: `defaultPageTSconfig` wird entfernt. | Deprecation-101799 |
| 89-96 | Rewrite für `/typo3/` | correct | `typo3/index.php` in 14.0 entfernt. Apache `RewriteRule ^typo3/(.*)$ %{ENV:CWD}index.php [QSA,L]`. | Deprecation-87889, Breaking-105377 |
| 98-105 | Leerer String vor INT-Retype | unverifiable | | keine |
| 107-108 | `fallbackType` und Klassen-Mapping | wrong | Betrifft Sprach-Overlays bei `strict`. | Important-88886, `CL/14.3.x/Important-88886-ExtbasePersistenceRespectsLanguageOverlayType.html` |
| 109 | grep in TypoScript und TCA | wrong | Der Wert steht in `config/sites/*/config.yaml`. | wie oben |

### D.4 `composer.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 9 | `post-autoload-dump` ruft `extension:setup` | unverifiable | Projektspezifisch. | keine |
| 10 | `extension:setup` schreibt Defaults | unverifiable | | keine |
| 15-17 | `--no-blocking` und Cooldown | correct | Das Flag schaltet auch den Cooldown ab. Es gibt zusätzlich `--no-cooldown`. | getcomposer.org/doc/03-cli.md |
| 15 | "Composer 2.9 and later" | unverifiable | | keine |
| 21-26 | Installers v5 | correct | | Important-98484 |
| 28-33 | Zweites `composer install` | unverifiable | Praxiswissen. | keine |
| 35-54 | Private Repos, Path Packages | unverifiable | Composer-Themen. | keine |

### D.5 `schema-and-wizards.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 10-16 | `database:updateschema` mit Optionen | unverifiable | Der Befehl steht in der typo3-console-Referenz. | docs.typo3.org/p/helhum/typo3-console |
| 36 | `extension:setup` | unverifiable | Vermutlich Core. | keine |
| 40 | Core entfernt alte Wizards seit 12 | correct im Effekt | Belegt für 13.0 und 14.0. | Breaking-100963, Breaking-105377 |
| 43-45 | `upgrade:list`, `upgrade:run` | unverifiable | | keine |
| 50-52 | Wizard-IDs | correct | Alle drei im Branch 12.4. | github.com/TYPO3/typo3 |
| 63 | `configuration:*` | correct | | typo3-console-Referenz |
| 63-70 | `remove` überspringt ohne `--force` | unverifiable | | keine |
| 74 | `referenceindex:update --check` | unverifiable (Option) | 13.2 verlangt einen Rebuild. | Important-103748 |

### D.6 `database.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 12 | TYPO3 12 braucht MariaDB 10.4.3+ | wrong | v12: MariaDB 10.3, MySQL 8.0.17. 10.4.3 gilt ab v13. | Breaking-96553, get.typo3.org/version/12, Breaking-102518 |
| 12 | `ddev debug migrate-database` | unverifiable | | keine |
| 16-21 | Snapshots von MySQL 5.7 | unverifiable | | keine |
| 24 | Default-Collation MySQL 8 | unverifiable | | keine |
| 26 | `defaultTableOptions` | correct | | Deprecation-105297 |
| 30-35 | Zwei `*.change`-Läufe | unverifiable | | Important-102875 |
| 37-42 | ROW_FORMAT | unverifiable, verwandt belegt | | Important-104153 |
| 44-49 | MariaDB-11-Sandbox-Zeile | unverifiable | | keine |
| 52 | `colPos` wird `INT UNSIGNED` | correct, Ursache präzisieren | Gridelements überschreibt den Core-Typ. Die Spalte kippt beim Entfernen von Gridelements. | `ext_tables.sql` von Core und Gridelements |

### D.7 `migrations/gridelements-to-container.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 5, 35 | `container:sorting` und `--apply` | correct | | github.com/b13/container |
| 5, 36, 45, 63 | `container:integrity` | unverifiable, vermutlich falsch | Das README nennt den Befehl nicht. | wie oben |
| 9 | Gridelements ohne Release für das Ziel | outdated | 12.1.0 und 13.1.0 existieren. | packagist.org/packages/gridelementsteam/gridelements |
| 15 | Beide Extensions auf der Quellversion | unverifiable | | keine |
| 34 | Kinder in unbekannten Spalten | unverifiable | | keine |
| 35 | Kinder sortiert nach Parent | correct im Kern | | README |
| 54, 64 | `backend:lock`, `backend:unlock` | correct | | Core-Befehlsliste |

### D.8 `migrations/mask-to-content-blocks.md`

| Zeile | Aussage | Urteil | Korrekte Aussage | Quelle |
|---|---|---|---|---|
| 9 | Auf TYPO3 13 ausführen | correct | Mask 9.0.12 ist abandoned. | github.com/nhovratov/mask-to-content-blocks |
| 9 | Content Blocks 2.x auf 13 | wrong | Auf 13 läuft 1.x. | Content-Blocks-Changelog 2.0 |
| 21 | Tool installieren | correct | `vendor/bin/typo3 mask-to-content-blocks:migrate`. | Content-Blocks-Doku, Migrations/Mask |
| 22 | `typeName`, `prefixFields`, `foreign_field` | correct | | wie oben |
| 23 | `foreign_table_field: parenttable` | unverifiable | | wie oben |
| 24 | Verlustbehaftete SQL-Typen | unverifiable | | keine |
| 26 | `{field.url}` in Bedingungen | correct | | wie oben |
| 27 | `maxitems: 1` und `relationship` | correct | `relationship: oneToOne`. | YamlReference/FieldTypes/File |
| 28 | Basic `TYPO3/Appearance` entfernen | unverifiable, laut Doku ungenau | Der Wrapper entsteht über die Layout-Pfade. | Guides/FluidStyledContent |
| 29 | `backend-preview.html` | outdated (Dateiname) | Aktuell `templates/backend-preview.fluid.html`. | API/BackendPreview |
| 30 | `content-blocks:lint` | correct | | Commands |
| 32 | Mask entfernen | correct | `composer remove mask/mask nhovratov/mask-to-content-blocks`. | Migrations/Mask |

## Anhang E: Fehlende TYPO3-Punkte je Stufe

Sortiert nach Bruchrisiko in Agenturprojekten. Bei Einträgen mit "laut Index" stammen Titel und Nummer von der Indexseite, der Volltext wurde nicht geöffnet.

### E.1 11 auf 12

1. Backend-Module über `TBE_MODULES` entfallen, neu `Configuration/Backend/Modules.php` (Breaking-96733, Feature-96733, Breaking-97135 laut Index).
2. Hooks weichen PSR-14-Events: Seitenmodul (#96526, #98375), New Content Element Wizard (#97201), TypoLink (#96641, #87616), TSFE (#97737, #97862), DatabaseRecordList (#98490), FlexForm-Parsing (#97449), PageRepository (#98303).
3. FAL-TCA: `type=group` mit `internal_type=file` entfällt (Breaking-98479, Deprecation-96983).
4. Neuer TypoScript-Parser: Konstanten nicht als Objektpfad, UTF-8-BOM bricht, `=<` gilt als Referenz (Breaking-97816).
5. `ext_typoscript_*.txt` lädt nicht mehr (Breaking-96518).
6. Doctrine DBAL 3 (Breaking-96287), `QueryBuilder::execute()` deprecated (Deprecation-96972).
7. TCA: `cruser_id` entfernt (Breaking-98024), `PAGES_TYPES` entfernt (#98487), neue Typen `email`, `number`, `datetime`, `link`, `color`, `password`.
8. Backend-Templates nicht mehr über Frontend-TypoScript überschreibbar (Breaking-96812).
9. HTML-Sanitizer im Frontend erzwungen (Breaking-96831).
10. Extbase: ValidatorInterface (#96998), TypeConverter als Services (#94117), QuerySettings (#97926).
11. Backend-JS: FontAwesome entfernt (#98089), `window.$` entfernt (#97243), RequireJS deprecated (#97057).
12. `EXT:recordlist` in `EXT:backend` aufgegangen (Breaking-98443).
13. Frontend-Login-Mode entfernt (#96616), Session-Cookies als JWT (#94243).
14. Severity-Enums für Flash Messages (Breaking-97787), `AbstractPlugin` internal (Breaking-98281).
15. PHP-Extensions `mbstring` und `intl` Pflicht (Breaking-96889).
16. Datenbank: unsigned `pid` (Important-98475), `sys_log.log_data` als JSON (Important-97145).
17. CSH entfernt (#97312), Form-Select-Markup in 12.4.x geändert (Important-103392 laut Index).

### E.2 12 auf 13

1. Sammelentfernung: `TemplateService`, alter `TypoScriptParser`, `AbstractPlugin`, `GeneralUtility::_GP/_GET/_POST`, `QueryBuilder->execute()`, `[loginUser()]`, `config.baseURL`, `TBE_STYLES`, TCEforms-Layer (Breaking-100963).
2. TSFE-Rückbau (Breaking-102621, Breaking-102605, Breaking-102932).
3. Doctrine DBAL 4 mit API-Brüchen (Breaking-102875 in drei Einträgen).
4. DB-Minimum MariaDB 10.4.3 und MySQL 8.0.17 (Breaking-102518).
5. RequireJS entfernt (Breaking-101266), jquery-ui entfernt (Breaking-100966).
6. Plugins: Wizard über TCA (Breaking-102834), `list_type` deprecated (Deprecation-105076), `addPItoST43()` deprecated (Deprecation-102821).
7. Extbase: strikte Typen (Breaking-102632), HashService ersetzt (Breaking-102763), ViewInterface (Deprecation-101559).
8. Schema: datetime-Felder als BIGINT (Breaking-99937), ungenutzte `tt_content`-Felder entfernt (Important-101535), `cache_treelist` entfernt (Important-103165).
9. Vorarbeit für 14: Backend-Entry-Point (Deprecation-87889), `INCLUDE_TYPOSCRIPT` (Deprecation-105171), `renderStatic()` (Deprecation-104789), `$GLOBALS['TSFE']` (Deprecation-105230), `addUserTSConfig()` (Deprecation-101807), TCA Sub Types (Deprecation-105213).
10. FormEngine: Elemente erzeugen Label selbst (Breaking-97330).
11. TCA: Doktype "Recycler" entfernt (Breaking-101137), `bitmask_*` (Breaking-102108).
12. CType und colPos bei Übersetzungen gesperrt (Important-60357). Wirkt auf Container- und Grid-Migrationen.
13. Indexed Search umgebaut (#102900 bis #102985), felogin `showForgotPasswordLink` entfernt (#102731).
14. 13.4.x: Site-`settings.yaml` als Map (Important-106894), Indexprüfung im Schema (Important-110422).

### E.3 13 auf 14

1. `TypoScriptFrontendController` und `$GLOBALS['TSFE']` entfernt (Breaking-107831).
2. Sammelentfernung: `tt_content.list_type`, CType `list`, `addPItoST43()`, `INCLUDE_TYPOSCRIPT`, `typo3/index.php`, `addPageTSConfig()`, `addUserTSConfig()`, Extbase `HashService`, TCA `subtype_value_field` (Breaking-105377).
3. Fluid 5: `renderStatic()` entfällt, strikte Typen, keine Variablen mit Unterstrich-Präfix (Breaking-108148 in vier Einträgen).
4. `userFunc`, `USER`, `USER_INT` brauchen `#[AsAllowedCallable]` (Breaking-108054).
5. Extbase-Annotations entfernt (Breaking-107229).
6. Frontend-Ausgabe: FSC-parseFunc entfernt (Breaking-107438), Asset-Concatenation entfernt (Breaking-108055), HTTP-Kompression entfernt (Breaking-107943). Alles erzeugt Crawl-Diffs.
7. EXT:form: alte Templates entfernt (Breaking-106596), neun Hooks entfernt, YAML-Registrierung über TypoScript deprecated (Deprecation-109412).
8. TCA: `searchFields` entfernt (Breaking-106972), `interface`-Settings entfernt (Breaking-106412), `is_static` entfernt (Breaking-106863).
9. Schema: `pages.url` entfernt (#17406), `imagewidth`/`imageheight` nullable (#68303), Felder aus `sys_file_metadata` entfernt (#106503).
10. Registrierungen über `$GLOBALS` entfernt: Backend-Layout-DataProvider (Breaking-107784), Avatar-Provider (#107871), Metadata-Extractors (#107783).
11. Seitenmodul-Preview und Listmodul nutzen die Record API (Breaking-92434, Breaking-107356).
12. HMAC mit stärkerem Algorithmus (Breaking-106307), felogin-Logout geändert (Breaking-103910).
13. `_GET` und `_POST` nicht mehr zurückgesetzt (Breaking-108113), `MailMessage->send()` entfernt (#108097), Lokalisierung umgebaut (Breaking-107436).
14. System-Resource-URLs geändert (Breaking-107537), `.htaccess`-Template (Important-105244).
15. `EXT:setup` seit 14.3 in `EXT:backend` (Important-109517).
16. Extbase-Backend-Module ohne Seitenkontext nutzen nur globales TypoScript (Breaking-105728).
17. Upgrade-Wizard-Interfaces in EXT:core (Deprecation-106947).
18. Sitemap-Parameter in Namespace (#104422), Shortcut "random subpage" entfernt (#107654).
19. Classic Mode: `composer.json` Pflicht (Breaking-108310).

### E.4 Migrationen

- Container: Übersetzte Kinder zeigen mit `tx_container_parent` auf den Parent der Standardsprache. Es gibt kein Gegenstück zu `tx_gridelements_children`. Beides fehlt in den Regeln für den Migrationsbefehl (github.com/b13/container).
- Container: Das README beschreibt Spaltenrestriktionen nur mit content_defender. Das Zusammenspiel von container 4.x auf TYPO3 14 mit Feature-108623 ist offen.
- Mask: TypoScript-Overrides von `lib.maskElement` nach `lib.contentBlock` umziehen.
- Mask: Seitentemplate-Felder je Backend-Layout kennt Content Blocks nicht. Nested Content nutzt `colPos` 999 und braucht `foreign_table: tt_content`, `foreign_field: tx_mask_content_parent_uid`, `foreign_table_field: tx_mask_content_tablenames`. Labels wandern nach `labels.xlf`.

### E.5 Offene Recherchepunkte

- Nicht geöffnet: der 11.0-Eintrag zu `TYPO3_MODE`, die Volltexte von Feature-96614, Feature-103437, Deprecation-109412 und Important-104153.
- `typo3cms`-Entfernung: CHANGELOG.md von typo3-console lieferte 404. Nächster Schritt ist die Release-Seite von 8.0.0.
- Die Core-Befehlsliste war abgeschnitten. `extension:setup`, `upgrade:list`, `upgrade:run` und `referenceindex:update --check` sind dort prüfbar.
- `container:integrity`: Befehlsliste im Quellcode von b13/container prüfen.
- DBAL-4-Doppellauf, `data-list-item-id`, `form-label`, itemsProcFunc-Rückgabewert und der Rewrite von `settings.php` haben keine offizielle Quelle. Sinnvoll ist eine Suche auf forge.typo3.org.
- DDEV-, MySQL- und MariaDB-Aussagen in `database.md` liegen außerhalb der TYPO3-Quellen und sind ungeprüft.
