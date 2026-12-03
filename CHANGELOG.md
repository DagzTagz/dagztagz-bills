# Changelog

## 0.1.0 - 2026-12-02

First local prototype. Not published to a package index.

- Commands: `init`, `add`, `list`, `upcoming`, `pay`, `unpay`, `history`, `monthly`, `need`, `export` (ics, csv), `edit`, `remove`, `check`, `notice`.
- Local-first: one JSON file (or YAML with optional PyYAML), mode `0600`. No network, no telemetry.
- `pay`, `unpay`, `edit`, and `remove` require a typed `YES` or `--yes`.
- Pattern filter refuses text that looks like an SSN or a long account, card, or routing number.
- Notice on every report, a `notice` command, and a court-clerk reminder for court/legal bills.
- Self-audit: [docs/audits/2026-12-self-audit.md](docs/audits/2026-12-self-audit.md).
