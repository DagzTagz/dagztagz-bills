# Implicit state machines audit, December 2026: dagztagz-bills

An audit of the Python code in dagztagz-bills for lifecycles and protocols that are encoded **implicitly** (booleans, sentinel values, file contents, write ordering, "today" read at the wrong moment) and should be explicit state machines. It follows the November 24 brief and report format used for the DagzTagz suite.

- **Audited commit:** `b16737e` (tag `audit-base`), version 0.1.0, about 1,200 lines of Python in `src/`.
- **Fixed in:** branch `audit/2026-12`, version 0.2.0.
- **Companion report:** [2026-12-security-audit.md](2026-12-security-audit.md).
- **Citations** are `path:Lstart-Lend` at `b16737e`. **Reproduced** means the finding was confirmed by running the code at that commit with fictional data (a rent bill of 1,000.00 due on the 1st, from the example file). Nothing was pushed or published.

## 1. Summary (ranked)

**Counts: 1 High, 6 Medium, 8 Low (15 findings). 14 fixed, 1 open, plus one documented limit under F11.**

| # | Priority | Implicit machine | Evidenced risk |
|---|---|---|---|
| F1 | **High** | Period state: open, partial, settled | `pay` on a due date that is already paid in full, with no `--amount`, writes a $0.00 payment. The loader refuses zero amounts, so **the whole data file stops loading**. **Reproduced** |
| F2 | Med | Bill schedule is one mutable `amount`, `due`, `start` | `edit --amount` re-prices periods that were already settled, which makes them overdue again. `edit --due` moves the schedule under existing payments. **Reproduced** |
| F3 | Med | Payment to period binding (a date string) | A payment can point at a date that is not a due date of the bill. It is then ignored by every total and report, and the period it was meant for shows unpaid. **Reproduced** |
| F4 | Med | Confirmation gate: proposed, confirmed, committed | The write after `YES` used the copy read before the prompt, so a change made meanwhile was lost. **Reproduced** |
| F5 | Med | Bill lifecycle: active, inactive | `edit --active` after a time inactive makes every due date of that time overdue. **Reproduced** |
| F6 | Med | Overpayment | A payment above what is owed is recorded and then forgotten. The next period still shows unpaid. **Reproduced** |
| F7 | Med | Autopay bill after its date | An autopay bill whose date has passed is shown as `OVERDUE` and counted as overdue, though the bank most likely took it. **Reproduced** |
| F8 | Low | Occurrence enumeration | A silent cut-off at 2,000 due dates would make the overdue list wrong with no message. |
| F9 | Low | `start` default | A bill with no `start` got today's date on every load, so its schedule moved each day. |
| F10 | Low | Terminal states of a bill | A finished one-time bill, or a bill whose only date is before its start, looked the same as a live bill, or vanished. |
| F11 | Low | Data file and export file lifecycle | `init` checked and wrote without a lock. An export was written in place. The directory was not fsynced. |
| F12 | Low | Aborted confirmation | Ctrl-C at the prompt ended in a traceback instead of an abort. |
| F13 | Low | Bill lookup before a delete | `remove` and `unpay` resolved a partial name, so a short word could pick the wrong bill. |
| F14 | Low | Payment date vs entry date | A backdated payment could not be told from a timely one. |
| F15 | Low (open) | Calendar export | Export is stateless, so a changed due date leaves the old event in the calendar. |

F15 is left open. One limit under F11 (a temp file left by a crash) is also left open. Both are described below.

Severity rubric (same as the November report). **High:** a reproduced violation of a documented safety or trust invariant. **Med:** a reproduced or directly evidenced incorrect result on a realistic path. **Low:** an impossible state is representable, or logic is duplicated, but no wrong result was seen today.

## 2. Method

1. Read every function in `src/`. Listed each state-bearing value: `active`, `autopay`, `due_unconfirmed`, `payments[].for`, `start`, `due`, the data file, the lock, the export file, and the confirmation prompt.
2. For each, wrote down the states and transitions the code implies, and checked who is allowed to move between them.
3. Kept a finding only when the code showed a concrete risk: a representable impossible state, a missing guard, a transition that rewrites history, or a non-atomic multi-step change.
4. Ran every High and Medium claim at `b16737e` (commands below).
5. Fixed each High and Medium, and the cheap Low items, with a test that fails at `b16737e` and passes on the fix. 49 of the 57 new tests fail on `b16737e` (one of them, the Ctrl-C test, aborts the test run itself).

## 3. Findings

### F1 (High): `pay` can write a payment that makes the file unloadable

**Implicit machine.** A due date (a "period") is in one of three states, derived from its payments: *open* (nothing paid), *partial*, or *settled*. The code computes this in two places: `Occurrence.settled` (`core.py:136-137`) and the default amount in `cmd_pay` (`cli.py:269`: `parse_money(args.amount) if args.amount else occ.remaining`). Nothing stops a payment from being applied to a settled period.

**Evidence.** `pay --for DUE_DATE` accepts any open or settled date (`cli.py:258-262`). On a settled date, `occ.remaining` is `0.00`, so the amount defaults to zero. `cmd_pay` then appends `{"amount": "0.00", ...}` (`cli.py:288-292`). `parse_money` rejects values at or below zero (`core.py:45-46`), so the next load fails.

**Reproduced:**

```
dagztagz-bills --file F pay rent --amount 1000 --yes
dagztagz-bills --file F pay rent --for 2026-12-01 --yes     # exit 0, "Recorded $0.00"
dagztagz-bills --file F list
error: Rent: payment amount: must be greater than zero
```

After that, every command fails until the file is repaired by hand. The data is not lost, but the tool is unusable and the error does not say which line to fix.

**Proposed model, and what 0.2.0 does.**

```
period states:   OPEN -> PARTIAL -> SETTLED -> CREDITED
guards on pay:   amount > 0
                 amount <= remaining           (else needs --overpay)
                 state != SETTLED              (else needs --overpay and an explicit --amount)
                 bill is ACTIVE
transitions:     OPEN    --pay(a < amount)-->  PARTIAL
                 OPEN    --pay(a = amount)-->  SETTLED
                 PARTIAL --pay(a = rest)--->   SETTLED
                 SETTLED --pay(a, --overpay)-> CREDITED     (credit stays on this date)
                 any     --unpay (last payment)--> recomputed from the remaining payments
```

`pay` now refuses a settled date and an amount above what is owed unless `--overpay` is given, and `--overpay` needs an explicit `--amount`. The loader also refuses a payment that points at a non-due date (F3), so a bad file is rejected with the bill's name instead of failing later. Tests: `test_f_pay_on_settled_period_refused_and_file_stays_loadable`, `test_f_overpayment_needs_explicit_flag`.

### F2 (Med): editing the amount or the due day rewrites history

**Implicit machine.** A bill's schedule is the pair (`amount`, `due`) plus `start`. All three are single mutable fields (`cli.py:432-444`, `bill.update(changes)` at `cli.py:454`). Every period, past and future, is computed from the *current* values (`core.py:194-197`), so the schedule has no memory of what applied when.

**Reproduced, amount:** pay the rent 1,000.00 in full, then `edit rent --amount 1100 --yes`. The December period, which was settled, now shows `OVERDUE $100.00 of $1,100.00`.

**Reproduced, due day:** pay the December rent due on the 1st, then `edit rent --due monthly:15 --yes`. The payment still says it is for Dec 1, but Dec 1 is no longer a due date. The new Dec 15 period shows the full amount unpaid, and the history still lists the payment. Following the output, the user would pay December twice.

**Why it is a state-machine problem.** The schedule has at least two states per period, *in the past* (fixed) and *in the future* (changeable). The code has one state.

**Proposed model, and what 0.2.0 does.**

```
bill.schedule = [segment_0, segment_1, ..., current]      # each: [from, until) + amount + rule
segment k covers due dates d with from_k <= d < until_k    # until_current = infinity
edit amount|due:
    no payments and no revisions -> correct the current segment in place (typo fix)
    otherwise -> close the current segment at --effective (default: today), open a new one
    guard: effective > current.from
edit start:
    guard: new start <= earliest payment date, and < first segment boundary
```

In the file, the closed segments are `revisions` and the open one is the bill's own `amount` and `due`. A period always keeps the amount and rule of its segment, so a settled period stays settled. Due dates before the effective date keep their old rule and their payments. Tests: `test_f_amount_edit_does_not_rewrite_settled_history`, `test_f_amount_edit_effective_date`, `test_f_due_edit_keeps_payments_attached`, `test_f_start_cannot_hide_a_payment`.

### F3 (Med): a payment can be bound to a date that is not a period

**Implicit machine.** `payments[].for` is a free date string. `paid_for` (`core.py:185-191`) sums payments whose `for` equals a due date, and silently ignores all others. `normalize` validated only that `for` parses as a date (`core.py:295-299`).

**Evidence.** After the due-day edit in F2, the old payment was kept in the file and shown by `history`, but counted toward nothing. A hand edit could do the same.

**Reproduced** as part of F2.

**Proposed model, and what 0.2.0 does.** A payment must reference an existing period: its `for` must be a due date of one of the bill's schedule segments. The loader now checks this (`is_due_date`) and refuses the file with `payment applied to DATE, which is not a due date of this bill`. The tool fails closed instead of hiding money. Test: `test_f_orphan_payment_rejected_on_load`.

### F4 (Med): the confirmation gate has no compare-and-swap

**Implicit machine.** The `YES` gate is a protocol with states *proposed* (summary shown), *confirmed* (typed `YES` or `--yes`), and *committed* (written). The code (`cli.py:75-90`, then `save` at `cli.py:292`, `312`, `454-455`, `471`) moves from *confirmed* to *committed* by writing the copy loaded *before* the prompt. Nothing checks that the file is still the one that was summarized.

**Reproduced:** hold the `pay` prompt open, `add` a bill from another process, answer `YES`. The added bill is gone. See also S1 in the security report.

**Proposed model, and what 0.2.0 does.**

```
PROPOSED --YES or --yes------------> CONFIRMED
PROPOSED --anything else, EOF-------> ABORTED   (exit 1, nothing written)
PROPOSED --Ctrl-C-------------------> ABORTED   (exit 130, nothing written)
CONFIRMED --lock, digest equal-----> COMMITTED  (write, fsync, rename)
CONFIRMED --lock, digest differs---> STALE      (exit 1, "the data file changed ...")
```

Each gated command keeps a sha256 of the bytes it read. After the prompt it takes the exclusive file lock and compares. The lock is not held during the prompt, so a forgotten prompt cannot block other commands. Tests: `test_s_lost_update_during_confirmation_is_refused`, `test_s_concurrent_writers_do_not_lose_updates`, `test_s_keyboard_interrupt_at_prompt_changes_nothing`.

### F5 (Med): reactivating a bill invents overdue history

**Implicit machine.** A bill is *active* or *inactive*. The state is one boolean (`core.py:316`, `cli.py:441-444`) with no record of when it changed. Reports skip inactive bills, but when the bill is made active again, every due date from its `start` onward is computed, so the whole inactive stretch appears as overdue.

**Reproduced:** a monthly bill added with `start` in December, inactive until March. After `edit --active` on Mar 2, three months showed `OVERDUE 25 to 87 days`.

**Proposed model, and what 0.2.0 does.**

```
ACTIVE   --edit --no-active (today)-------> INACTIVE(since = today)
INACTIVE --edit --active (today)----------> ACTIVE    pauses += [since, today)
INACTIVE --remove-------------------------> REMOVED   (terminal; payments deleted with it)
ACTIVE   --remove-------------------------> REMOVED
derived:  PAUSED(d)   = d in a pause and no payment logged for d   -> skipped
          DONE        = one-time bill, its date settled
          NEVER_DUE   = no due date on or after start
```

A bill added with `--inactive` gets `inactive_since = start`, so everything before it is switched on is skipped. Pauses are in the file (`pauses`, `inactive_since`) and the loader checks them. A paid date inside a pause still counts. Tests: `test_f_reactivation_does_not_invent_overdue_history`, `test_f_deactivate_then_reactivate_records_pause`, `test_f_pay_on_inactive_bill_refused`.

### F6 (Med): an overpayment disappears

**Implicit machine.** A period has an unmodelled fourth state, *credited* (paid more than owed). `Occurrence.remaining` clamps at zero (`core.py:132-133`), `cmd_pay` printed a warning only (`cli.py:280-285`), and the extra amount was applied to nothing.

**Reproduced:** `pay rent --amount 2000 --yes` against a 1,000.00 period. The next month still showed 1,000.00 unpaid, and the user believed two months were covered.

**Proposed model, and what 0.2.0 does.** See F1: the amount above what is owed is refused unless `--overpay` is given, the summary names it a credit on that one due date, and the message points to `--for DATE` for paying a later period. The tool does not carry credit forward. That is a deliberate limit, because carrying it would change which period a payment belongs to without the user saying so. Test: `test_f_overpayment_needs_explicit_flag`.

### F7 (Med): an autopay bill after its date has no state

**Implicit machine.** `autopay` is a boolean annotation. It changes nothing in the period state: an autopay period stays *open* until the user logs a payment. After its date, `days_label` printed `OVERDUE` (`cli.py:96`) and `upcoming` counted it in the overdue total. The real state is *probably paid by the bank, not confirmed*, which the code cannot know.

**Reproduced:** with the example file on Dec 12, the autopay loan due Dec 10 was listed `OVERDUE 2d` and added to the overdue total.

**Proposed model, and what 0.2.0 does.**

```
period (autopay) after its date, nothing logged: AUTOPAY_UNCONFIRMED
    --pay (user saw it post)--> SETTLED
    stays listed, labelled AUTOPAY? Nd past, and totaled apart from overdue
```

The label is `AUTOPAY? Nd past`, the total line is "Autopay items past their date, not confirmed paid", and `need` still includes the amount, because cash may still be needed. The tool never marks anything paid by itself. Test: `test_f_autopay_past_date_is_not_called_overdue`.

### F8 (Low): silent truncation at 2,000 due dates

`due_dates` stopped at `MAX_OCCURRENCES` without a message (`core.py:174-182`). A bill with a very old `start` would get a partial list, so overdue totals were wrong with no sign. Now it is an error: "too many due dates ... Check the start date." Test: `test_f_silent_truncation_is_an_error`.

### F9 (Low): `start` defaulted to the day of loading

A bill without `start` got `date.today()` at every load (`core.py:313`). Its tracking window moved forward each day. `start` is now required. A file written by 0.1.0 always has it. Test: `test_f_start_is_required_on_load`.

### F10 (Low): terminal and dead states looked live

A one-time bill that was paid stayed in the list as a normal bill. A one-time bill dated before its `start` produced no due dates and never showed anywhere. `list` now shows `done` and `never due`, `add` warns about the second, and `check` reports it. Tests: `test_f_list_marks_finished_one_time_bills`, `test_f_check_warns_about_bills_that_are_never_due`.

### F11 (Low): data and export file lifecycles

**Data file:** `absent -> init -> valid`, `valid -> (write) -> valid`, `invalid -> refuse`. `init` checked `exists()` and wrote with no lock (`cli.py:161-165`), so two `init` calls could race. The write was atomic (temp file and rename) but did not fsync the directory (`core.py:336-345`). Now `init` runs under the lock, and the directory is fsynced after the rename.

**Export file:** `absent -> create`, `present -> refuse unless --force`. The create was `O_TRUNC` in place (`cli.py:137`). See S2 in the security report. Now `O_EXCL | O_NOFOLLOW`, or temp file plus rename under `--force`.

**Open limit:** a crash between the temp write and the rename leaves a `.bills-*` temp file with a copy of the data (mode `0600`). It is documented in SECURITY.md. Tests: `test_s_export_is_atomic_on_force`, `test_s_symlinked_data_file_keeps_its_link`, `test_file_mode_and_check`.

### F12 (Low): an aborted confirmation was not a state

`input()` raising `KeyboardInterrupt` was not handled (`cli.py:84`, `cli.py:598-606`), so the user saw a traceback. No data changed, but "aborted" was not a clean outcome. Now exit 130 and "Aborted. Nothing was changed." Test: `test_s_keyboard_interrupt_at_prompt_changes_nothing`.

### F13 (Low): partial-name lookup before a delete

`find_bill` fell back to a substring match (`core.py:366-378`). For `remove` and `unpay`, a short word could resolve to a bill the user did not mean. The summary shows the resolved bill, which limited the harm, but a delete should not guess. `remove` and `unpay` now take an exact id or name only. Test: `test_f_deletes_need_an_exact_name`.

### F14 (Low): payment date and entry date were the same thing

A payment recorded only the date the user said it was paid. A backdated entry looked like a timely one. Each payment now also records `logged_at`, the UTC time it was entered, and the summary flags a payment dated more than 31 days back. This is a plain field and an editor can change it. It is friction for honest bookkeeping, not tamper evidence. Tests: `test_f_payments_record_when_they_were_logged`, `test_f_backdated_payment_is_flagged`.

### F15 (Low, open): export is stateless

The `.ics` file holds only the unpaid due dates from today onward. The UID is `<id>-<due date>`. If a due date changes (an `edit` with an effective date, for example), the old event has a different UID and stays in the calendar when a new file is imported. The tool cannot see the calendar. Making it track what it exported would add state that can drift from the real calendar, so it is left open and documented. **Workaround:** import into a fresh calendar, or delete the old one.

## 4. What was checked and is correct

These were examined as candidate state machines and rejected, with the check that supports it.

| Candidate | Result |
|---|---|
| Month-end days 29, 30, 31 | Correct. A monthly bill clamps to the last day of each month (`core.py:65-66`). Tested for Jan 31, Feb 28, Mar 31, Apr 30 (`test_monthly_clamps_to_month_end`). |
| Leap day | Correct. A yearly Feb 29 bill is Feb 28 in other years and Feb 29 in leap years (`test_yearly_leap_day_clamps`). |
| Year wrap and short months | Correct. `add_months` uses a month index (`core.py:69-71`), tested across Dec to Jan. |
| `start` after a one-time date | Correct, and now visible (F10). |
| One-time vs monthly vs yearly | One tagged mapping (`type`) validated by `validate_rule` (`core.py:99-109`). Not a loose set of flags. |
| `due_unconfirmed` | A display annotation only. No behavior depends on it except a `?` mark and the calendar text. Not a state machine. |
| `Occurrence.settled` and `remaining` | Derived values with no stored state. Fine. |
| `--today` | A testing hook, read once per command through `today_of`. Not a state. |
| Exact text `YES` | A single comparison after `strip()`. Correct. |

## 5. Test counts

| | Tests | Passing on the fix |
|---|---|---|
| Before this audit (`b16737e`) | 46 | 46 |
| New regression tests | 57 | 57 |
| After (`audit/2026-12`) | 103 | 103 on Python 3.13 and 3.10.22 |

Run against `b16737e` with the new test files copied in, 49 of the 57 new tests fail (one of them aborts the run, so it was deselected to count the rest: 48 failed, 54 passed, 1 deselected). The 8 new tests that pass at `b16737e` are controls that check ordinary text is still allowed and similar.

## 6. Limitations

- A self-audit by the authors. Not independent.
- The state models are documented here and in [data-format.md](../data-format.md). The code does not yet use an explicit enum type for period state. The states are derived from payments and segments in one place (`core.occurrences`). Introducing a `PeriodState` enum is a reasonable follow-up.
- Linux only, Python 3.13 and 3.10.22.
- Calendar behavior (F15) depends on the app.

To report a problem, see [SECURITY.md](../../SECURITY.md).
