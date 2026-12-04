# Responsible use

This is **dagztagz-bills**, part of the public DagzTagz tool suite. It is community software, not an official xAI, SpaceXAI, or Grok product.

**Intended use:** organizing your own bills and deadlines on your own machine, and learning how a small local-first tool is built.

This file is a statement of intent. It does not change the repository license. It is not a field-of-use restriction, and it does not make the license non-OSI.

You remain free to use, copy, modify, and share this software under the repository's open-source license (Apache License 2.0, like vesper-bind, vesper-runtime, and dagztagz-hypothesis-engine; Dagz-Scaffold is MIT). The lists below describe intended use. They do not replace or narrow that license.

## What this software is for

- Seeing what is due, when, and what is overdue, in one place
- Logging payments you have made, including partial payments
- Getting calendar reminders on your phone from a local file
- Working out how much cash you need before your next payday
- Learning how the tool works, using the fictional files in `examples/`

## What is allowed

- Use with your own data, or with data of someone who has asked you to help and agreed
- Forks, changes, and redistribution under the Apache License 2.0
- Security research that follows SECURITY.md (private report, no live personal data in public issues)

## What is not allowed

- Keeping another person's financial data without their knowledge or permission
- Altering the payment log (including backdating entries or editing the `logged_at` field) to mislead a court, agency, landlord, lender, or anyone else, or presenting it as proof of payment
- Using it to run a collection, debt-settlement, credit-repair, or lending business, or to make claims about credit scores or debt relief
- Putting account numbers, card numbers, or Social Security numbers into the data file, or removing the filter that refuses them
- Opening a public issue or post that includes real bills, names, case numbers, or other personal details

## Limits you should know

- A prompt, a filter, or this file cannot fully prevent misuse or mistakes. That residual risk is real. Do not treat the tool as harmless or as correct by default.
- The filter for account numbers and SSNs is a best-effort pattern check. It misses plenty (see [docs/audits/2026-12-security-audit.md](docs/audits/2026-12-security-audit.md)).
- Technical friction here is soft: typed `YES` gates, a refusal to store sensitive numbers, no network code, and an entry timestamp on each payment. A person who edits the file or passes `--yes` gets past all of them.
- The data file is plain text. File permissions protect it from other users on the same machine, not from someone who has your device, your backups, or your account.
- It is an organizing tool. It is not financial, legal, tax, or debt-relief advice. Confirm court-ordered payments with the court clerk.

## Report misuse or a vulnerability

Prefer GitHub private vulnerability reporting (Security, then Advisories, then Report a vulnerability) on this repo once it is published. Details and the already published backup email are in SECURITY.md.
