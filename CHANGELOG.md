# Changelog

## Unreleased

- Added [CONTRIBUTING.md](CONTRIBUTING.md), a short guide for contributors, linked from the README Docs table. It says the DCO sign-off is required on every commit, and notes that cryptographically signed commits (GPG or SSH, shown as Verified on GitHub) are preferred but not required.
- Added a GitHub Actions check, `.github/workflows/dco.yml`, that fails a pull request if any of its commits is missing a DCO `Signed-off-by` line. It checks only the pull request's own commits and skips merge commits.
- Docs: added [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md), a step-by-step guide for people who have never used a terminal. The README links it at the top.
- README: removed the note that said the `git clone` line does not work until the repository is published. The install steps now install the program only; the test steps are separate and use `.[dev]`.
- README and docs: say plainly that native Windows is not supported yet (writes stop with `AttributeError` from `os.fchmod`, and `export` needs `os.O_NOFOLLOW`). Use WSL on Windows. No code change.
- SECURITY.md and RESPONSIBLE_USE.md: removed "once this repository is published" wording and added where to find the reporting button.
- `.gitignore`: also ignores backup copies such as `bills.json.bak` and `my-bills.json.1`.
- Added a GitHub Actions workflow that runs the tests on Python 3.10, 3.12, and 3.13.

## 0.2.0 - 2026-12-03

Fixes from the December 2026 security audit ([docs/audits/2026-12-security-audit.md](docs/audits/2026-12-security-audit.md)) and state-machine audit ([docs/audits/2026-12-state-machine-audit.md](docs/audits/2026-12-state-machine-audit.md)).

### Breaking

- A data file must now pass stricter validation on load. Existing files written by 0.1.0 still load, with these exceptions: a bill without `start` is refused (before, it was given today's date, so it moved every day); `autopay`, `active`, and `due_unconfirmed` must be real booleans (before, the text `"false"` counted as true); `name` and `notes` must be plain text with no control characters; `id` must be lowercase letters, digits, and hyphens; every payment's `for` date must be a due date of its bill.
- `pay` refuses an amount larger than what is owed, and refuses a due date that is already paid in full, unless you pass `--overpay`. Before, a `pay --for` on a paid date with no `--amount` wrote a $0.00 payment that made the whole file unloadable.
- `pay` refuses an inactive bill.
- `edit --amount` and `edit --due` on a bill that has payments (or earlier changes) now apply from `--effective DATE` (default today). Due dates before that date keep their old amount and rule. Before, the edit rewrote history.
- `remove` and `unpay` accept only an exact id or name.

### Security

- Sensitive-number filter: folds fullwidth digits, no-break and zero-width characters, Unicode dashes, underscore, and dot or slash grouping before matching. A date-shaped group is ignored only when it is a real date.
- `id` is validated, so a hand-edited file cannot inject lines into the `.ics` UID.
- Control characters and bidirectional override characters are refused in `name`, `notes`, and payment notes.
- Values that are not plain scalars (for example a YAML alias to a list) are refused, so a tiny file cannot expand into a huge string. Files over 5 MiB are refused.
- Writes are serialized with an exclusive lock on `<file>.lock`. A command that waits for `YES` re-checks the file before it writes and refuses if the file changed.
- Exports are created with `O_EXCL` and `O_NOFOLLOW`, so they never write through a symlink. `--force` replaces the file by renaming a private temp file over it. New directories are created `0700`.
- CSV: numbers are no longer turned into text by the formula guard.
- Amounts are capped at $999,999,999.99. Bad numbers, dates, and `--days` values exit 1 with a message, not a traceback. Ctrl-C at the prompt exits 130 and changes nothing.
- Parse errors name the line and the error type, not the text of the file.
- The data file directory is fsynced after the rename. A symlinked data file keeps its link.
- Warns on stderr when the data file is readable by other users.
- `.gitignore` covers `*bills*.json`, `*bills*.yaml`, `*.lock`, and temp files.

### State machine

- Schedule changes are explicit segments (`revisions`). Paused periods are explicit (`pauses`). Reactivating a bill no longer creates overdue history for the time it was inactive.
- Autopay items past their date show `AUTOPAY?` and are totaled separately from overdue items.
- Payments record `logged_at` (UTC). A backdated payment is flagged in the summary.
- A due-date computation that would need more than 2000 dates is an error, not a silent cut-off.
- `list` shows `done` for a paid one-time bill and `never due` for a bill with no due date. `check` warns about the latter.
- The court-clerk reminder also prints after `need`, after `monthly`, and in calendar events for court/legal bills.

## 0.1.0 - 2026-12-02

First local prototype. Not published to a package index.

- Commands: `init`, `add`, `list`, `upcoming`, `pay`, `unpay`, `history`, `monthly`, `need`, `export` (ics, csv), `edit`, `remove`, `check`, `notice`.
- Local-first: one JSON file (or YAML with optional PyYAML), mode `0600`. No network, no telemetry.
- `pay`, `unpay`, `edit`, and `remove` require a typed `YES` or `--yes`.
- Pattern filter refuses text that looks like an SSN or a long account, card, or routing number.
- Notice on every report, a `notice` command, and a court-clerk reminder for court/legal bills.
- Self-audit: [docs/audits/2026-12-self-audit.md](docs/audits/2026-12-self-audit.md).
