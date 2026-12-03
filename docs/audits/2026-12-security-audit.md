# Security and dual-use audit, December 2026: dagztagz-bills

A defensive, local review of **dagztagz-bills** as of **Thursday, Dec 3, 2026, America/Chicago**. It follows the two audit styles used for the DagzTagz suite: the November 30 dual-use and responsible-use review, and the November 25 worst-case review. Nothing was pushed, published, or posted. The project has no remote.

- **Audited commit:** `b16737e` (tag `audit-base`), version 0.1.0.
- **Fixed in:** branch `audit/2026-12`, version 0.2.0.
- **Companion report:** [2026-12-state-machine-audit.md](2026-12-state-machine-audit.md).
- **Citations** are `path:Lstart-Lend` at `b16737e`, before the fixes. Findings marked **Reproduced** were confirmed by running the code at that commit in a scratch directory with fictional data.
- **No exploit code.** The reproductions are described by effect. Where a payload is needed to explain a finding, it is a malformed fictional data file, and that is all.

## 1. Executive summary

dagztagz-bills is a local command-line organizer for bills and deadlines. It has no network code, no telemetry, no bank connection, and no account. The code does not import `socket`, `urllib`, `http`, `requests`, `subprocess`, `smtplib`, or `ftplib`, and a test fails if it ever does. That claim held under review: a search of `src/` found no network, no shell-out, no `eval`, no `exec`, no `pickle`, and no unsafe YAML loader (`yaml.safe_load` and `yaml.safe_dump` only: `core.py:261`, `core.py:333`).

**Dual-use risk: Low.** The tool organizes the user's own data on the user's own machine. The realistic misuse is dishonest record-keeping, not an attack (section 2).

**Findings: 17. No High. 5 Medium, 11 Low, 1 Info.** 13 are fixed and covered by tests, 4 are left open on purpose and documented (section 5).

| Severity | Count | Fixed | Open |
|---|---|---|---|
| High | 0 | 0 | 0 |
| Medium | 5 | 5 | 0 |
| Low | 11 | 8 | 3 |
| Info | 1 | 0 | 1 |

The Medium findings, in plain language:

1. **S1: a stale `YES` could silently undo another change.** `pay`, `edit`, and the other gated commands read the file, waited for the typed `YES`, and then wrote back their stale copy. A bill added in another terminal during the wait was lost. **Reproduced.**
2. **S2: exports followed symlinks and truncated in place.** A symlink planted at the output path made `export` write the user's data to a place the planter chose, and `--force` overwrote the link's target. **Reproduced.**
3. **S3: a crafted data file could inject calendar properties.** A bill `id` with a line break went unescaped into the `.ics` UID line and added forged lines to the calendar file. **Reproduced.**
4. **S4: the account-number and SSN filter had easy bypasses.** A no-break space, a zero-width space, an en dash, dots, or an underscore between digit groups all got through, as did a number grouped like a date (`1234-56-78`). **Reproduced.**
5. **S5: the git history of the working tree contained an old example amount in a help string.** It is a bare number with no name, but this project must never carry anyone's real figures. Publish from a fresh history, not from `main` as it stands. **Reproduced by search.** No names, case numbers, or other details were found.

## 2. Dual-use and responsible-use assessment

This follows the November 30 brief: strictly defensive, no exploit code.

### 2.1 Risk rating

| Item | Risk | One-sentence reason |
|---|---|---|
| dagztagz-bills overall | **Low** | A local organizer with no network, no agent, and no execution of user input, so there is no attack workflow to repurpose. |
| Backdating or editing the payment log to mislead a court, landlord, lender, or agency | **Low** | The log is a plain editable file and the tool says it is not proof, but a person could still present it as one. |
| Keeping another person's financial data without their knowledge | **Low** | There is one local file and no sharing feature, so it takes deliberate effort, and the harm is limited to the data the person already holds. |
| Use inside a collection, debt-settlement, or credit-repair business | **Low** | There is no multi-client model, no messaging, and no credit or settlement feature, and the notices rule these claims out. |
| Calendar export copying bill data into a cloud calendar | **Low** | It is the user's own choice at import time, and the tool warns when it writes the file. |
| Sensitive-number filter mistaken for a guarantee | **Low** | It is a pattern check with known gaps, stated in section 4 and in RESPONSIBLE_USE.md. |

### 2.2 Intended-use controls

Compared with what Dagz-Scaffold, vesper-bind, vesper-runtime, and dagztagz-hypothesis-engine received in the November 30 review:

| Control | Suite repos | dagztagz-bills |
|---|---|---|
| Authorized-use section in the README | Yes | Yes ("Authorized use") |
| `RESPONSIBLE_USE.md` | Yes | Yes, with misuse items specific to financial records |
| `DISCLAIMER.md` | Yes | Yes, plus a "not advice" section |
| `NOTICE` | vesper-bind, vesper-runtime | Yes |
| Additional notice at the end of `LICENSE` | Yes | Yes, saying plainly that the notice does not restrict the license |
| `SECURITY.md` with GitHub private reporting and the backup email | Yes | Yes, with `[SECURITY]` and `[MISUSE]` subjects for dagztagz369@proton.me |
| "Not advice" and court-clerk notice | n/a | Printed under every report, in `notice`, and in calendar events for court/legal bills |

It stays free to use, copy, modify, and share under the **Apache License 2.0**. The notices state intent. They are not a field-of-use restriction and they do not make the license non-OSI.

### 2.3 Technical friction

| Friction | Status |
|---|---|
| Typed `YES` for `pay`, `unpay`, `edit`, `remove` (or `--yes`) | Present at 0.1.0. Hardened in 0.2.0: a stale confirmation is refused, Ctrl-C changes nothing, deletes need an exact name. |
| Opt-in for dangerous actions | `--overpay` (new), `--force` for overwriting an export, `--yes`. Nothing else is dangerous. There is no `--replay`, no network option, and no executor. |
| Refusal to store sensitive numbers | Present. Hardened (S4). |
| Logging or audit hook | New: each payment records `logged_at` (UTC time of entry), and the `pay` summary flags a payment dated more than 31 days back. This makes backdating visible. A person who edits the file can still change it. A separate audit-log file was considered and not added (section 5). |
| Rate limits | Not applicable. Nothing is metered. |

### 2.4 Licensing signals

Apache-2.0 with the same additional notice the suite uses. Copyright line "DagzTagz contributors". No third-party code is vendored. PyYAML is optional and installed by the user.

### 2.5 Monitoring and reporting

`SECURITY.md` has a reporting section: GitHub private vulnerability reporting first, then dagztagz369@proton.me with `[SECURITY] dagztagz-bills` or `[MISUSE] dagztagz-bills`. The project is not published, so there is nothing to fork-monitor yet. When it is published, turn on the same settings the five existing repos have: private vulnerability reporting, secret scanning, push protection, Dependabot alerts, and Dependabot security updates.

### 2.6 Recommendations (prioritized checklist)

- [x] Keep the notice, RESPONSIBLE_USE.md, DISCLAIMER.md, NOTICE, and the LICENSE addendum in step with the suite.
- [x] Make backdating visible (`logged_at`, backdate line in the summary).
- [x] State that the log is not evidence, in README, DISCLAIMER, RESPONSIBLE_USE, and the data format page.
- [ ] Before publishing: build a fresh single-commit history (S5), enable the GitHub settings in 2.5, and re-run the history search below.
- [ ] Optional: an `--audit-log` file for mutating commands, like the hypothesis engine's.

## 3. Method

1. Read every file in `src/` and `tests/`.
2. Searched for network, process, `eval`, `exec`, `pickle`, `os.system`, unsafe YAML, and `chmod` or `open` calls.
3. Wrote a threat list for personal financial data: file modes, temp files, atomic writes, backups, umask, symlinks, exports, injection into CSV and `.ics`, YAML loading, `--file` handling, the sensitive-number filter, concurrency, dependencies, notices, and US compliance framing.
4. Ran each suspected issue against a scratch copy of `b16737e` with fictional data and kept it only if it reproduced or the code showed it directly.
5. Fixed every Medium and the cheap Low findings, with a regression test that fails on `b16737e` and passes on the fix. Ran the suite on Python 3.13 and 3.10.
6. Searched the full git history for the owner's real figures and names (result in section 6).

Severity here: **High** is data exposure or loss through a likely path with no unusual precondition. **Medium** is data loss, leak, or a bypass of a stated safety property, with a plausible precondition. **Low** is a robustness, display, or hardening issue, or a limit that is documented. **Info** is not a defect.

## 4. Findings

### S1 (Medium): a stale confirmation overwrites later changes

- **Where:** `cli.py:75-90` (`confirm`), `cli.py:252-292` (`cmd_pay`), `core.py:325-347` (`save`). The same pattern is in `unpay`, `edit`, and `remove`.
- **Scenario:** the user runs `pay`, which loads the file and prints its summary. The prompt can sit for minutes. Another command (a second terminal, a script, a phone sync of the data folder) changes the file. The user types `YES`, and `pay` saves the copy it loaded earlier. There was no lock and no re-read.
- **Precondition:** two writers within one prompt. Likelihood: plausible for one person with two terminals. Impact: silent loss of a bill or a payment record.
- **Reproduced:** started `pay` and held the prompt open, ran `add` in another process, then answered `YES`. The added bill was gone and the payment was recorded.
- **Fix (0.2.0):** `core.locked()` takes an exclusive `flock` on `<file>.lock` (mode `0600`, `O_NOFOLLOW`) for every write. The lock is not held during the prompt. Instead each gated command keeps the sha256 of the bytes it read and calls `require_unchanged` under the lock. If the file differs, it exits 1 with "the data file changed while waiting for your answer. Nothing was changed." `add` and `init` read, change, and write inside the lock. Tests: `test_s_lost_update_during_confirmation_is_refused`, `test_s_concurrent_writers_do_not_lose_updates` (12 parallel processes).
- **Residual:** POSIX only. Where `fcntl` is missing the lock is skipped and only the digest check remains. A cloud-sync client that rewrites the file is a writer the lock does not control.

### S2 (Medium): exports follow symlinks and write in place

- **Where:** `cli.py:133-141` (`write_private_file`): `path.exists()` then `os.open(path, O_WRONLY | O_CREAT | O_TRUNC, 0o600)`.
- **Scenario A, no `--force`:** the output path is a dangling symlink (for example in a shared temp directory). `exists()` follows the link and says no. `open` with `O_CREAT` follows it too and creates the target. The user's data lands where the planter pointed. If the planter already owns the target, they can read it.
- **Scenario B, `--force`:** a symlink to an existing file. `O_TRUNC` truncates and overwrites the target.
- **Scenario C, any export:** the write is not atomic. A crash or full disk after the truncate leaves a half-written file and loses the previous good one.
- **Precondition:** a directory the attacker can write, and the user exporting there. Likelihood: low in a home directory, plausible in a shared one. Impact: private data written to a chosen location, or an unrelated file overwritten. Also `makedirs` for a new output directory used the default mode (755).
- **Reproduced:** a dangling link at `out.ics` caused `victim` to be created with the full calendar. `--force` over a link replaced the target's text. A new output directory was created `755`.
- **Fix:** without `--force`, create with `O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW`, mode `0600`, fsync, and remove the file on failure. With `--force`, write a private temp file in the same directory, fsync, then `os.replace` it over the path (this replaces a symlink and does not follow it), then fsync the directory. New directories are created `0700` (`core.make_private_dirs`), and an existing directory is never changed. Tests: `test_s_export_refuses_dangling_symlink`, `test_s_export_force_replaces_symlink_not_target`, `test_s_export_creates_private_directories`, `test_s_export_is_atomic_on_force`.

### S3 (Medium): calendar-line injection through a bill `id`

- **Where:** `core.py:285` (`id` taken from the file without checks) and `export.py:121` (`UID:{b['id']}-...` written without escaping).
- **Scenario:** someone gives the user a data file (a template, a shared "starter" file). One `id` contains a line break followed by iCalendar lines. The `.ics` then carries forged properties on every event of that bill. Names and notes were escaped (`export.py:68-72`) and the same payload in a name stayed harmless. Only `id` was missed.
- **Precondition:** the user loads a hand-edited file from someone else. Impact: forged event content, or properties a calendar app might act on (such as an alarm type that asks the app to do something). Whether any app acts on them depends on the app.
- **Reproduced:** a fictional file with a line break in one `id` produced extra lines in the `.ics`.
- **Fix:** `normalize` requires `id` to match `[a-z0-9][a-z0-9-]{0,63}`. Text fields reject control characters. Tests: `test_s_id_must_be_a_slug`, `test_s_control_characters_rejected`, `test_s_bidi_override_rejected`.

### S4 (Medium): the sensitive-number filter had bypasses

- **Where:** `guards.py:17-20` and `guards.py:26-39`.
- **What it stated:** refuse text that looks like an SSN or a run of 8 or more digits. **What it did:** only ASCII spaces and hyphens counted as separators, and any `NNNN-NN-NN` group was treated as a date and removed first.
- **Reproduced (allowed before the fix):** digit groups joined by a no-break space, a zero-width space, an en dash, dots, or an underscore; `1234-56-78` (date-shaped, not a date); an SSN with dots (`123.45.6789`). Fullwidth and Arabic-Indic digits were already refused, because Python's `\d` matches them.
- **Impact:** the filter is a stated safeguard against storing account numbers and SSNs. A user who pastes a number with a stray non-breaking space (common when copying from a PDF or a web page) got no refusal. Precondition: ordinary copy and paste. This is an accident-prevention control, not a defense against someone trying to evade it.
- **Fix:** `normalize_for_match` applies NFKC, drops zero-width and soft-hyphen characters, treats any whitespace, Unicode dash, or underscore as one separator, folds dot or slash grouping between digit groups of 3 or more, and removes a date only when it is a real calendar date (year 1900 to 2200). The SSN pattern accepts dots. Tests: `test_s_guard_bypasses_are_refused` (9 cases), `test_s_guard_keeps_allowing_ordinary_text`.
- **Left open on purpose (S15):** false positives and gaps remain. See the limits below.

### S5 (Medium, process): the working history holds an old example amount

- **Where:** three commits on `main` before `b16737e` contain a sample amount in the `--amount` help string (`cli.py:524` at those commits). `b16737e` replaced it with a neutral round number.
- **Why it matters:** this project must not carry any real figure, even one that is only a bare number. The tip is clean. The history is not.
- **Reproduced by search** (section 6). Nothing else was found: no names, payees, case numbers, or notes.
- **Fix:** none can be done safely in place without rewriting `main`. Before any publication, create a fresh single-commit history from the tip of this branch. A local branch named `publish-candidate` is prepared for that (an orphan branch, one commit, no parents). Re-run the search from section 6 against it before pushing anything.

### S6 (Low): a tiny YAML file could expand into a huge string

- **Where:** `core.py:261` (`safe_load`) then `core.py:318` (`str(b.get("notes") or "")`).
- **Scenario:** `safe_load` is safe from code execution, but it accepts anchors and aliases. A file of a few hundred bytes can alias a list into itself nine ways per level. `str()` on the result builds a very large string. Precondition: a malicious data file. Impact: local denial of service, memory exhaustion.
- **Reproduced at small scale:** a 354-byte file with five levels became a string of about 530,000 elements and loaded in 0.3 s. Each extra level multiplies the size by 9, so eight levels would need gigabytes. The extreme case was not run.
- **Fix:** text and number fields accept only plain scalars of the right type (`text_field`, `parse_money`), and files over 5 MiB are refused. Test: `test_s_yaml_alias_to_non_scalar_rejected`, `test_s_file_size_cap`.

### S7 (Low): terminal control sequences in names and notes

- **Where:** `core.py:271-320` accepted any string for `name` and `notes`, and every report prints them.
- **Reproduced:** a name containing an escape sequence was accepted by `add` and printed raw.
- **Impact:** a malicious data file can clear the screen or change the terminal title. **Fix:** control characters (including newlines, escape, and Unicode line separators) and bidirectional override characters are refused in `name`, `notes`, and payment notes. Test: `test_s_control_characters_rejected`.

### S8 (Low): the CSV formula guard turned negative numbers into text

- **Where:** `export.py:16-21`. A `days_left` of `-1` (an overdue item) was written as `'-1`.
- **Reproduced.** Impact: corrupted data in the upcoming-items export, not a leak. **Fix:** the guard applies to text only. Text starting with `=`, `+`, `-`, `@`, tab, or carriage return still gets a leading quote. Test: `test_s_csv_numbers_are_not_quoted_but_text_is`.

### S9 (Low): tracebacks on bad numbers, dates, and Ctrl-C

- **Where:** `core.py:47` (`quantize` on a huge amount), `cli.py:229` and `cli.py:404` (`timedelta` from `--days`), `date + timedelta` near the year 9999, and `input()` at `cli.py:84`.
- **Reproduced:** `--amount 1e30`, `--days 99999999999`, `--today 9999-12-31`, and Ctrl-C at the prompt each ended in a traceback. No data changed in any case.
- **Fix:** amounts are capped at 999,999,999.99, `--days` is limited to 0 to 36,500, and `main` turns `OverflowError`, `ValueError`, and `OSError` into `error: ...` with exit 1. Ctrl-C prints "Aborted. Nothing was changed." and exits 130. Tests: `test_s_bad_numbers_exit_cleanly`, `test_s_date_overflow_exits_cleanly`, `test_s_keyboard_interrupt_at_prompt_changes_nothing`.

### S10 (Low): booleans and text accepted by truthiness

- **Where:** `core.py:315-318`: `bool(b.get("autopay", False))` and `str(...)`.
- **Reproduced:** `autopay: "false"` loaded as true, `active: "no"` as true, and a list in `notes` was stringified. Impact: a bill the user thought was off or inactive stayed on, which changes every total. **Fix:** these fields must be real booleans or plain text, or the file is refused with the bill's name. Test: `test_s_booleans_must_be_booleans`.

### S11 (Low): permission visibility

- **Where:** `core.py:255-268` and `cli.py` (no mode check on load); `core.py:329-331`.
- **Issue:** nothing told the user when the data file was readable by other users, and parse errors printed the library's message, which for YAML can quote part of the file. **Reproduced** for the new export directory mode (see S2).
- **Fix:** a warning on stderr whenever a command reads a data file with group or other permissions. Parse errors now name the error type and line only. Test: `test_s_warns_when_file_is_readable_by_others`.

### S12 (Low): court-clerk reminder missing in `need`, `monthly`, and calendar events

- **Where:** `cli.py:154`, `195`, `247` printed it for `add` and `upcoming` only. The first self-audit said the line printed after any court/legal item.
- **Issue:** with `--no-notice`, `need` and `monthly` printed no court reminder, and the `.ics` never carried it. **Fix:** printed in every report that includes a court/legal item and in those calendar events. The docs now match. Test: `test_s_court_reminder_on_need_and_monthly_and_ics`.

### S13 (Low): `.gitignore` covered only some data file names

- **Issue:** a data file saved as, for example, `my-bills.yaml` was not ignored. **Fix:** `*bills*.json`, `*bills*.yaml`, `*bills*.yml`, `*.lock`, and `.bills-*` are ignored, with the two example files excepted. Test: `test_s_gitignore_covers_data_files_but_not_examples`.

### S14 (Low, open): a crash can leave a temp copy of the data

- **Where:** `core.py:336-345`. `mkstemp` makes `.bills-*` in the data directory (mode `0600`). A normal failure removes it. `SIGKILL` or power loss between the write and the rename leaves a full copy.
- **Not fixed:** the file is private (`0600`), the window is small, and a cleanup pass would have to delete files by pattern. Documented in SECURITY.md. **Workaround:** delete `.bills-*` in the data directory.

### S15 (Low, open): the filter has known gaps and false positives

- **Allowed:** a number of 7 digits or fewer, digits spelled as words, letter-and-digit codes, and groups of digits split by words (`1234 ending 5678`).
- **Refused though harmless:** a long reference or phone number, an amount with 8 or more digits before the decimal point, and a compact date such as `20261212`.
- **Why open:** tightening it further would refuse more honest text, and loosening it would miss more numbers. The error message says to keep the last 4 digits. The limit is stated in RESPONSIBLE_USE.md.

### S16 (Low, open): calendar re-import leaves old events

- **Where:** `export.py:121-122`. The UID is `<id>-<due date>`. If a due date changes, the old event has a different UID and stays in the calendar when a new file is imported. There is no `SEQUENCE`.
- **Not fixed:** the tool cannot see or edit the calendar. Documented. **Workaround:** delete the old calendar, or import into a fresh one.

### S17 (Info): dependencies and supply chain

- **Runtime dependencies:** none. PyYAML 6.x is optional, only read for `.yaml` and `.yml` files, and only through `safe_load` and `safe_dump`.
- **Build and test:** `hatchling` builds the package, `pytest` runs the tests.
- **Checked:** `pip-audit` against the installed versions (PyYAML 6.0.4, pytest 9.2.0, iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, Pygments 2.21.0) on Dec 3, 2026: no known vulnerabilities.
- **Open:** versions are lower-bounded, not pinned, and there is no hash-locked requirements file. That is normal for a small library. Anyone who wants reproducible installs should pin their own.

## 5. What was fixed and what is open

| Id | Severity | Status | Test |
|---|---|---|---|
| S1 | Medium | Fixed | `test_s_lost_update_during_confirmation_is_refused`, `test_s_concurrent_writers_do_not_lose_updates` |
| S2 | Medium | Fixed | `test_s_export_*` (4 tests) |
| S3 | Medium | Fixed | `test_s_id_must_be_a_slug` and 3 more |
| S4 | Medium | Fixed | `test_s_guard_bypasses_are_refused` (9 cases) |
| S5 | Medium | Mitigated: fresh-history branch prepared, nothing pushed | Search in section 6 |
| S6 | Low | Fixed | `test_s_yaml_alias_to_non_scalar_rejected`, `test_s_file_size_cap` |
| S7 | Low | Fixed | `test_s_control_characters_rejected`, `test_s_bidi_override_rejected` |
| S8 | Low | Fixed | `test_s_csv_numbers_are_not_quoted_but_text_is` |
| S9 | Low | Fixed | 3 tests |
| S10 | Low | Fixed | `test_s_booleans_must_be_booleans` |
| S11 | Low | Fixed | `test_s_warns_when_file_is_readable_by_others` |
| S12 | Low | Fixed | `test_s_court_reminder_on_need_and_monthly_and_ics` |
| S13 | Low | Fixed | `test_s_gitignore_covers_data_files_but_not_examples` |
| S14 | Low | Open, documented | none |
| S15 | Low | Open, by design | `tests/test_guards.py` |
| S16 | Low | Open, documented | none |
| S17 | Info | Open | none |

Also changed in the same pass, with tests in the state-machine report: payments must match a due date, `pay` refuses an overpayment and a paid-in-full date without `--overpay`, schedule changes keep history, and a symlinked data file keeps its link.

## 6. History check

The full history of the repository (every commit on every branch) was searched, case-insensitively, for a list of the owner's real figures, payee names, and case details. That list is deliberately not written down here or anywhere in the repository. The search covered file contents and the diff text of every commit.

- **Result at `b16737e`: not clean.** One of the figures appears as a sample amount in the `--amount` help string in three commits before `b16737e`. It does not appear at the tip. No name, payee, case number, or note appeared anywhere.
- **Result on `audit/2026-12`: tip clean.** The tip and the new commits contain none of the searched terms. History still contains the old help string. See S5.
- **Result on `publish-candidate`** (one commit, no parents): clean for every term. This is the branch to publish from.

The personal data file and its calendar export live in a private directory outside the repository, with mode `0600`. They were not read for this report beyond confirming that the tool still loads the file.

## 7. US compliance framing

This is an engineering description, not legal advice and not a certification.

- **Not advice.** Printed under every report and in `notice`: not financial, legal, tax, or debt-relief advice. The README, DISCLAIMER, and RESPONSIBLE_USE say the same.
- **No credit or debt features.** There is no credit-score, debt-settlement, or debt-relief feature and no claim about any. The tool does not compute interest, fees, grace periods, or legal deadlines.
- **Court-ordered payments.** The tool says to confirm them with the court clerk, after `add`, `upcoming`, `need`, `monthly`, and in calendar events for court/legal bills.
- **Data minimization.** No bank connection, no account or card or SSN field, no network, no telemetry. The tool holds only what the user types. A pattern filter refuses text that looks like an SSN or long account number.
- **Other people's data.** The tool is built for one person's own file. It has no sharing, accounts, or multi-user feature. RESPONSIBLE_USE.md rules out keeping someone else's data without their knowledge.
- **Not evidence.** The log is a plain editable file. It records when each entry was made but is not tamper-evident. The docs say not to present it as proof of payment.

## 8. Limitations of this audit

- A self-audit by the authors. Not independent.
- Linux only. The mode checks and the lock assume POSIX.
- No fuzzing. The scenarios were chosen by reading the code and running targeted cases.
- The extreme YAML expansion case and any behavior of a specific calendar app were not run.
- Python 3.13 and 3.10.22 were used. Other versions were not run.

To report a problem, see [SECURITY.md](../../SECURITY.md).
