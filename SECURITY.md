# Security

dagztagz-bills is a local program. It is not an xAI, SpaceXAI, or Grok product. It does not call Grok and does not train a model.

## Local only

The program reads one data file you choose and writes it back on the same machine. It does not open a socket, send telemetry, or call an API. It does not shell out to any other program. The standard library only is used for the core. PyYAML is optional and only read when your data file ends in `.yaml` or `.yml`. A test (`test_no_network_imports`) fails if the source imports `socket`, `urllib`, `http`, `requests`, `subprocess`, `smtplib`, or `ftplib`. That test is a tripwire, not a proof.

## What it stores

Per bill: a name, an amount, a due rule, a category, an autopay flag, notes, and a payment log (date, amount, which due date it applies to, a note). Nothing else. It has no field for an account number, a card number, a routing number, an SSN, a login, or a case number. Free-text fields are checked by a pattern filter (see the audit for what it does and does not catch).

## Modes and writes

- The data file is written to a temp file in the same directory with mode `0600`, fsynced, then moved over the old file. If the write fails, the temp file is removed.
- A directory is set to `0700` only when this program creates it. An existing directory is never changed.
- Exported `.ics` and `.csv` files are created with mode `0600`. An existing output file is not overwritten without `--force`.
- `dagztagz-bills check` warns when the data file is readable by other users.

## Safety gates

`pay`, `unpay`, `edit`, and `remove` print a summary and wait for the exact text `YES`. Anything else, including end of input, changes nothing and exits 1. `--yes` skips the prompt. The gate stops slips. It does not stop a person or script that passes `--yes`.

## Threat model and known limits

The short version is in [docs/audits/2026-12-self-audit.md](docs/audits/2026-12-self-audit.md). In scope: wrong totals, wrong dates, accidental deletion, accidental storage of sensitive numbers, spreadsheet formula injection in CSV, and data leaving the machine by this program. Out of scope: anyone who can already read your files, your backups, a synced folder, or your phone's calendar.

## How to report a vulnerability or misuse

### Preferred: GitHub private vulnerability reporting

Once this repository is published: Security, then Advisories, then Report a vulnerability. Do not open a public issue that contains real bills, personal details, or a working proof of a flaw.

### Alternative: private email already used by the sister repos

If you cannot use GitHub Advisories, email **dagztagz369@proton.me** with the subject `[SECURITY] dagztagz-bills` or `[MISUSE] dagztagz-bills`. That address is already published in the policies of the sister repos.
