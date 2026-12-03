# Data file format, `dagztagz-bills/v1`

One file, JSON by default. A file ending in `.yaml` or `.yml` is read and written as YAML (`safe_load` only) when PyYAML is installed. Unknown fields are dropped when the tool next saves. A file larger than 5 MiB is refused.

The loader is strict and fails closed: one invalid field refuses the whole file, and the error names the bill. Nothing is repaired silently.

Top level:

| Field | Type | Notes |
|-------|------|-------|
| `schema` | string | `dagztagz-bills/v1`. Optional on read. Always written. |
| `bills` | list | Zero or more bills. |

Bill:

| Field | Type | Notes |
|-------|------|-------|
| `id` | string | Lowercase letters, digits, and hyphens, 1 to 64 characters. Unique. Made from the name if missing. |
| `name` | text | Required, up to 100 characters. |
| `amount` | string or number | Required. Greater than zero and at most 999,999,999.99. Stored as a string with two decimals. This is the amount of the current schedule. |
| `due` | mapping | Required. One of the three forms below. This is the rule of the current schedule. |
| `start` | `YYYY-MM-DD` | Required. First date tracked. No due date before it is shown or counted. |
| `category` | string | `housing`, `loan`, `tax`, `insurance`, `court/legal`, `utility`, or `other`. Default `other`. |
| `autopay` | bool | Default false. Must be a real boolean, not the text `"false"`. |
| `active` | bool | Default true. Inactive bills are left out of `upcoming`, `need`, `monthly`, and `export`. |
| `inactive_since` | `YYYY-MM-DD` | Only when `active` is false. Default: `start`. |
| `due_unconfirmed` | bool | Default false. Shows `?` next to the date. |
| `notes` | text | Up to 500 characters. |
| `revisions` | list | Earlier schedule segments. See below. Default empty. |
| `pauses` | list | Periods when the bill was inactive. See below. Default empty. |
| `payments` | list | Payment log. |

Text fields (`name`, `notes`, payment `note`) must be plain strings with no control characters (newlines, escape, and similar) and no bidirectional override characters. They go through the sensitive-number filter.

Due rules:

- `{type: monthly, day: 15}`: every month. A day past the end of a short month moves to its last day.
- `{type: once, date: 2027-01-01}`: one date.
- `{type: yearly, month: 12, day: 12}`: every year. Feb 29 becomes Feb 28 in other years.

Revisions (`edit --amount` or `edit --due` on a bill that has payments):

| Field | Type | Notes |
|-------|------|-------|
| `from` | `YYYY-MM-DD` | First date the segment applies to. The first revision starts at the bill's `start`. |
| `until` | `YYYY-MM-DD` | The segment ends the day before this date. The next segment, and finally the current schedule, starts here. No gaps. |
| `amount`, `due` | | The amount and rule that applied in that segment. |

A due date is the one produced by the segment that covers it. Changing the amount or the rule never moves or re-prices an earlier due date.

Pauses (`edit --no-active`, then `edit --active`):

| Field | Type | Notes |
|-------|------|-------|
| `from` | `YYYY-MM-DD` | The day the bill was made inactive. |
| `until` | `YYYY-MM-DD` | The day it was made active again. Due dates in `[from, until)` are skipped, unless a payment was logged for them. |

Payment:

| Field | Type | Notes |
|-------|------|-------|
| `date` | `YYYY-MM-DD` | Day paid. Never in the future when logged with `pay`. |
| `amount` | string or number | Greater than zero. Partial payments are fine. |
| `for` | `YYYY-MM-DD` | The due date this payment applies to. Must be a due date of the bill, or the file is refused. |
| `note` | text | Optional, up to 200 characters. |
| `logged_at` | UTC timestamp | Optional on read, like `2026-12-02T15:04:05Z`. `pay` sets it to the time you entered the payment. It is a plain field. Anyone who edits the file can change it. |

A due date is settled when the payments with that `for` date add up to at least the amount of its segment. A payment above that is an overpayment: it needs `--overpay`, and it is a credit on that due date only.

Do not store account numbers, card numbers, routing numbers, SSNs, or court case numbers here.
