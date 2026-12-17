# dagztagz-bills

**New here, or never used a terminal? Start with the [Getting started guide](docs/GETTING_STARTED.md).** It walks you through every step, with where to click and what you will see.

A local-first command-line tracker for bills and deadlines. No network, no telemetry, YES-gated changes.

Unofficial DagzTagz command-line program. Not an xAI, SpaceXAI, or Grok product. It does not call Grok, does not call any network, and does not train a model.

**Status:** v0.2.0, local prototype. Apache-2.0. Python 3.10 or newer. Linux and macOS (on Windows, use WSL).

## Organizing tool, not advice

dagztagz-bills is an organizing tool. It is **not** financial, legal, tax, or debt-relief advice. It makes no claim about credit scores, debt settlement, or debt relief, and it is not a credit counseling or collection service. Amounts and dates are what you type in. It does not check them with anyone, and it does not move money.

**Court-ordered payments:** confirm the amount, due date, and how to pay with the court clerk.

## Authorized use

This project is for organizing **your own** bills and deadlines, or those of someone who has asked for your help. It is not for keeping other people's financial data without their permission, or for changing a payment log to mislead anyone. See [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md).

## What this is

A small CLI that keeps a list of bills in one file on your machine and answers four questions: what is due, what is overdue, how much cash do I need before payday, and what did I already pay.

- **Local only.** One JSON file (or YAML with optional PyYAML). No bank connection, no network call, no telemetry, no account.
- **No sensitive numbers.** There is no field for an account number, card number, or SSN. Text that looks like one is refused (a pattern check, not a guarantee; see the audit).
- **Safety gate.** `pay`, `unpay`, `edit`, and `remove` print a summary and wait for a typed `YES`, or `--yes`. If the data file changes while you wait, the command refuses and changes nothing.
- **Reminders.** Export a `.ics` file and import it into your phone's calendar.

## Install

Needs Python 3.10 or newer. On Linux, `python3 -m venv` also needs the `python3-venv` package.

```bash
git clone https://github.com/DagzTagz/dagztagz-bills.git
cd dagztagz-bills
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
dagztagz-bills --help
```

> Keep the `.` at the end and run it from the project's top folder. See [Getting Started, Step 4](docs/GETTING_STARTED.md#step-4-install-the-tool) for why.

Or download the ZIP from the green **Code** button on the GitHub page. Step-by-step instructions for both are in the [Getting started guide](docs/GETTING_STARTED.md).

The program itself uses only the Python standard library. Install PyYAML (`pip install -e ".[yaml]"`) only if you want a `.yaml` data file.

### Run the tests

```bash
pip install -e ".[dev]"
python -m pytest -q
```

The `[dev]` extra installs pytest and PyYAML. The tests use `examples/` and temporary directories, and they do not use the network. What good looks like: pytest prints a line that ends in `passed`. If `dagztagz-bills` is not found, the virtual environment is not active.

### Windows

Native Windows is not supported yet. `init` and other writes stop with `AttributeError` (`os.fchmod`), and `export` needs `os.O_NOFOLLOW`, which Windows does not have. Use WSL (see the [Getting started guide](docs/GETTING_STARTED.md#windows-set-up-wsl-first)).

## 🎬 Video walkthrough (teaser)

This beginner teaser shows how to set up VirtualBox so you can run dagztagz-bills in an Ubuntu virtual machine, and more parts are coming. For the written steps, see the [Getting started guide](docs/GETTING_STARTED.md).

https://github.com/user-attachments/assets/8769aa28-6698-4c7c-ba4c-e2f225e7bbad

### 🖥️ VM settings we use

These are the settings of our Ubuntu VM, the one used for the teaser above. You do not need the exact same numbers. They are here so you can see what we used.

| Setting | What we use |
|---------|-------------|
| Program that runs the VM | VirtualBox (on Windows) |
| Operating system inside the VM | Ubuntu 24.04.5 LTS (64-bit) |
| Memory (RAM) | 8192 MB (8 GB) |
| Processors | 6 CPUs |
| Acceleration | Nested Paging, PAE/NX, KVM paravirtualization |
| Display | 128 MB video memory, VBoxSVGA graphics controller |
| Storage | SATA virtual disk (`.vdi`), about 50 GB, with disk encryption turned on (the IDE optical drive is empty after install) |
| Audio | ICH AC97 |
| Network | NAT, with an Intel PRO/1000 MT Desktop adapter |
| USB | OHCI/EHCI, 0 filters |
| Shared folders | None |
| Remote desktop and recording | Turned off |

## Where your data lives

Your data file, in order of precedence:

1. `--file PATH`
2. `$DAGZTAGZ_BILLS_FILE`
3. `~/.local/share/dagztagz-bills/bills.json` (or under `$XDG_DATA_HOME`)

It is created with mode `0600`, next to a `<file>.lock` file used to serialize writers. A warning prints on stderr if the file is readable by other users.

**Never commit or upload your data file, or `.ics` and `.csv` exports, to GitHub or any public place.** Keep real bills outside this repository. This repo's `.gitignore` skips files named like `bills.json` or `my-bills.yaml`, plus `private/`, `data/`, `*.ics`, `*.csv`, and backup copies ending in `.bak`. The only data files tracked here are in `examples/`, and they are fictional.

## Quick start

```bash
dagztagz-bills init
dagztagz-bills add --name Rent --amount 1000 --due monthly:1 --category housing
dagztagz-bills add --name "Student loan" --amount 150 --due monthly:10 --category loan --autopay
dagztagz-bills add --name "Car insurance" --amount 480 --due yearly:03-20 --category insurance
dagztagz-bills upcoming --days 45
dagztagz-bills pay rent
dagztagz-bills need --payday 2027-01-15
dagztagz-bills export --format ics --out reminders.ics
```

To try it on fictional data first, without touching your own file:

```bash
dagztagz-bills --file examples/bills.example.json --today 2026-12-02 upcoming --days 45
```

## Commands

| Command | What it does |
|---------|--------------|
| `init` | Create an empty data file. Never overwrites. |
| `add` | Add a bill: `--name`, `--amount`, `--due`, and optional `--category`, `--autopay`, `--start`, `--notes`, `--unconfirmed`, `--inactive`. |
| `list [--all]` | List bills. `--all` includes inactive ones. |
| `upcoming [--days N]` | Overdue items first, then everything due in the next N days (default 30, boundary day included). Shows days left, the amount still owed, and autopay. |
| `pay BILL` | Log a payment. Default amount: what is left on the oldest unpaid due date. Options: `--amount`, `--date`, `--for DUE_DATE`, `--note`. Refuses more than is owed, and a due date already paid in full, unless you add `--overpay`. Refuses an inactive bill. Asks for `YES`. |
| `unpay BILL` | Delete the last logged payment of a bill. Exact id or name only. Asks for `YES`. |
| `history [BILL]` | The payment log. |
| `monthly [--month YYYY-MM]` | Scheduled, paid, and remaining for one month (default: this month). |
| `need --payday DATE` | Cash needed from today until your next payday, split into autopay and by-hand. Bills due on payday are left out unless you pass `--include-payday`. Overdue items are included. |
| `export --format ics --out PATH` | A calendar file of unpaid due dates from today, `--days` ahead (default 365). |
| `export --format csv --what bills\|payments\|upcoming --out PATH` | A spreadsheet file. |
| `edit BILL` | Change `--amount`, `--due`, `--effective DATE`, `--category`, `--notes`, `--start`, `--autopay/--no-autopay`, `--active/--no-active`, `--confirmed` or `--unconfirmed`. Asks for `YES`. |
| `remove BILL` | Delete a bill and its payment log. Exact id or name only. Asks for `YES`. |
| `check` | Validate the file and warn if other users can read it. |
| `notice` | Print the full notice. |

`BILL` is the bill's id or its name. `--file`, `--today YYYY-MM-DD`, and `--no-notice` work with every command. `export` with `--out -` writes to the terminal. `export` does not overwrite a file unless you pass `--force`.

### Due rules

- `monthly:15`: the 15th of every month. Day 31 becomes the last day of a short month.
- `once:2027-01-01`: one date.
- `yearly:12-12`: every December 12.

A bill with `--start 2027-01-01` has no due dates before that day. Without `--start`, tracking begins on the day you add the bill, so the tool does not invent overdue history.

### Partial payments

`pay --amount 400` on a $1,000 bill leaves $600 owed on that due date, shown as `$600.00 of $1,000.00`. The next `pay` goes to the same due date until it is covered.

### Changing an amount or a due day

If a bill has no payments yet, `edit --amount` or `edit --due` corrects the schedule from its start date. If it has payments, the change applies from `--effective DATE` (default today) and earlier due dates keep their old amount, rule, and payments. `--effective` must be after the date the current schedule began. Example: the rent goes up on 2027-02-01.

```bash
dagztagz-bills edit rent --amount 1100 --effective 2027-02-01
```

### Pausing a bill

`edit BILL --no-active` takes a bill out of every report. `edit BILL --active` brings it back and skips the due dates that fell in between, unless a payment was logged for one. Moving `--start` earlier adds due dates (they show as overdue if unpaid). Moving it later than a logged payment is refused.

### Autopay

The tool cannot see your bank. After an autopay bill's date passes with no payment logged, it shows as `AUTOPAY?` and is totaled apart from overdue items. Log the payment with `pay` once you see it posted.

### Unconfirmed due dates

If you do not know the due day, add the bill with `--unconfirmed`. Its dates show with a `?`, and the calendar event says "date not confirmed". After you check, run `edit BILL --confirmed`.

## What it does not do

- It does not connect to a bank, card, lender, court, or agency.
- It does not send reminders itself. Your calendar app does, from the `.ics` file you import.
- It does not give financial, legal, tax, credit, or debt-relief advice or claims.
- It does not compute interest, fees, grace periods, or legal deadlines.
- It does not store account numbers, card numbers, SSNs, or case numbers, and it refuses text that looks like one.
- It is not tamper-evident. The payment log records when each entry was made, but you can edit the file by hand. It is not proof of payment.
- It does not run on native Windows yet (use WSL).

## Docs

| You want to… | Read |
|--------------|------|
| Get started from zero, step by step | [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) |
| See every file field and rule | [docs/data-format.md](docs/data-format.md) |
| Read the security audit (threats, findings, fixes, open items) | [docs/audits/2026-12-security-audit.md](docs/audits/2026-12-security-audit.md) |
| Read the state-machine audit (lifecycles made explicit) | [docs/audits/2026-12-state-machine-audit.md](docs/audits/2026-12-state-machine-audit.md) |
| See the first, smaller self-audit | [docs/audits/2026-12-self-audit.md](docs/audits/2026-12-self-audit.md) |
| See the local-only rules and how to report a problem | [SECURITY.md](SECURITY.md) |
| Read intended use | [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md) and [DISCLAIMER.md](DISCLAIMER.md) |
| Help improve the project | [CONTRIBUTING.md](CONTRIBUTING.md) |
| See what changed | [CHANGELOG.md](CHANGELOG.md) |

## Related projects

dagztagz-bills does not import these repositories.

- [Dagz-Scaffold](https://github.com/DagzTagz/Dagz-Scaffold)
- [vesper-bind](https://github.com/DagzTagz/vesper-bind)
- [vesper-runtime](https://github.com/DagzTagz/vesper-runtime)
- [dagztagz-hypothesis-engine](https://github.com/DagzTagz/dagztagz-hypothesis-engine)

## Contact

Questions and private reports: dagztagz369@proton.me. See [SECURITY.md](SECURITY.md).

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
