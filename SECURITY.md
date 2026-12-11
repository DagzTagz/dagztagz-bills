# Security

dagztagz-bills is a local program. It is not an xAI, SpaceXAI, or Grok product. It does not call Grok and does not train a model.

## Local only

The program reads one data file you choose and writes it back on the same machine. It does not open a socket, send telemetry, or call an API. It does not shell out to any other program. The standard library only is used for the core. PyYAML is optional and only read when your data file ends in `.yaml` or `.yml`. A test (`test_no_network_imports`) fails if the source imports `socket`, `urllib`, `http`, `requests`, `subprocess`, `smtplib`, or `ftplib`. That test is a tripwire, not a proof.

## What it stores

Per bill: a name, an amount, a due rule, a category, an autopay flag, notes, and a payment log (date, amount, which due date it applies to, a note). Nothing else. It has no field for an account number, a card number, a routing number, an SSN, a login, or a case number. Free-text fields are checked by a pattern filter (see the audit for what it does and does not catch).

## Modes and writes

- The data file is written to a temp file in the same directory with mode `0600`, fsynced, then moved over the old file, and the directory is fsynced. If the write fails, the temp file is removed. A crash can leave a `.bills-*` temp file. It is `0600` and holds a copy of your data, so delete it.
- A symlinked data file is followed on read and write, and the link is kept. This is deliberate, so a link into an encrypted volume stays valid.
- A directory is set to `0700` only when this program creates it. An existing directory is never changed.
- Writers take an exclusive lock on `<file>.lock` (mode `0600`, POSIX only). The lock is not held while the tool waits for `YES`. Instead the command compares the file with what it read and refuses if it changed.
- Exported `.ics` and `.csv` files are created with mode `0600`, with `O_EXCL` and `O_NOFOLLOW`, so an existing file or a symlink at the path is never written through. `--force` renames a private temp file over the path, which replaces a symlink and never follows it.
- The tool prints a warning on stderr when the data file is readable by other users. `dagztagz-bills check` reports it too.
- Files over 5 MiB are refused. Only scalar text is accepted in text fields, so a YAML alias cannot expand into a large string.

## Safety gates

`pay`, `unpay`, `edit`, and `remove` print a summary and wait for the exact text `YES`. Anything else, including end of input, changes nothing and exits 1. Ctrl-C at the prompt exits 130 and changes nothing. `--yes` skips the prompt. The gate stops slips. It does not stop a person or script that passes `--yes`. `remove` and `unpay` accept only an exact id or name.

## Audits, threat model, and known limits

- [docs/audits/2026-12-security-audit.md](docs/audits/2026-12-security-audit.md): dual-use assessment, threat scenarios, findings, fixes, and what is left open.
- [docs/audits/2026-12-state-machine-audit.md](docs/audits/2026-12-state-machine-audit.md): implicit lifecycles and the explicit models that replaced them.

In scope: wrong totals, wrong dates, accidental deletion, accidental storage of sensitive numbers, spreadsheet formula injection in CSV, calendar injection, lost updates, and data leaving the machine by this program. Out of scope: anyone who can already read your files, your backups, a synced folder, or your phone's calendar.

## How to report a vulnerability or misuse

### Preferred: GitHub private vulnerability reporting

On this repository's GitHub page: click the **Security** tab (top row, next to Issues and Pull requests), then **Advisories** in the left sidebar, then **Report a vulnerability**. If you do not see that button, private reporting may not be turned on yet; use the email below. Do not open a public issue that contains real bills, personal details, or a working proof of a flaw.

### Alternative: private email

If you cannot use GitHub Advisories, email **dagztagz369@proton.me** with the subject `[SECURITY] dagztagz-bills` or `[MISUSE] dagztagz-bills`. That address is already published in the policies of the sister repos.
