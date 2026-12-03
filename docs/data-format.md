# Data file format, `dagztagz-bills/v1`

One file, JSON by default. A file ending in `.yaml` or `.yml` is read and written as YAML when PyYAML is installed. Unknown top-level fields are dropped when the tool next saves.

Top level:

| Field | Type | Notes |
|-------|------|-------|
| `schema` | string | `dagztagz-bills/v1`. Optional on read. Always written. |
| `bills` | list | Zero or more bills. |

Bill:

| Field | Type | Notes |
|-------|------|-------|
| `id` | string | Lowercase slug made from the name. Unique. Optional on read. |
| `name` | string | Required. Checked by the sensitive-number filter. |
| `amount` | string or number | Required. Greater than zero. Stored as a string with two decimals. |
| `due` | mapping | Required. One of the three forms below. |
| `start` | `YYYY-MM-DD` | First date tracked. No due date before it is shown or counted. Default when missing: the day the file is loaded. |
| `category` | string | `housing`, `loan`, `tax`, `insurance`, `court/legal`, `utility`, or `other`. Default `other`. |
| `autopay` | bool | Default false. |
| `active` | bool | Default true. Inactive bills are left out of `upcoming`, `need`, `monthly`, and `export`. |
| `due_unconfirmed` | bool | Default false. Shows `?` next to the date. |
| `notes` | string | Free text. Checked by the sensitive-number filter. |
| `payments` | list | Payment log. |

Due rules:

- `{type: monthly, day: 15}`: every month. A day past the end of a short month moves to its last day.
- `{type: once, date: 2027-01-01}`: one date.
- `{type: yearly, month: 12, day: 12}`: every year. Feb 29 becomes Feb 28 in other years.

Payment:

| Field | Type | Notes |
|-------|------|-------|
| `date` | `YYYY-MM-DD` | Day paid. |
| `amount` | string or number | Greater than zero. Partial payments are fine. |
| `for` | `YYYY-MM-DD` | The due date this payment applies to. Must be a real due date of the bill. |
| `note` | string | Optional. Checked by the sensitive-number filter. |

A due date is settled when the payments with that `for` date add up to at least the bill amount.

Do not store account numbers, card numbers, routing numbers, SSNs, or court case numbers here.
