# CMMS intake — what to send, what you get

This is a fixed-scope audit for a maintenance export. It is not a cleanup service and it does not write to your CMMS.

## Fit

- One row = one removal/install pair, or one maintenance event.
- One CSV/XLSX file, 9 columns, 100–5,000 rows is the comfortable range.
- Works from a CMMS/EAM export; no API access or database credentials needed.
- If the export has no TSN/CSN, send dates only. The audit will flag missing performance fields but still run.

## Send, anonymized

Required:

- asset or engine ID
- part / module
- removal date
- install date

Useful:

- TSN and CSN at removal and install
- a short note field, if it contains no names or personal data

Before sending:

1. Replace asset/engine IDs with a consistent pseudonym such as `B-6001`, `B-6002`. Keep the same ID for the same asset across rows.
2. Remove names, emails, phone numbers, employee IDs, customer names and free-text notes that contain people.
3. If dates are sensitive, shift every date by the same number of days. Intervals and order are preserved; the audit does not need the real calendar date.
4. Send the export file only, not screenshots or a PDF of the CMMS screen.

If you are unsure whether a column is personal data, leave it out. The audit only needs the fields above.

## Three steps

1. You send one file and one sentence: what decision you are trying to make (for example, “is this export safe to use for removal-interval analysis?”).
2. I run the audit locally. The file is not uploaded to a third-party service.
3. You get a one-page PDF, `issues.csv`, and a 20-minute walkthrough. I delete the source file after 30 days unless you ask me to keep it.

Turnaround is normally one business day for up to 5,000 rows.

## What you get

- Trust score before and after the mapping decision, 0–100.
- Usable rows for interval math.
- Issue counts: reversed dates, TSN/CSN inversions, duplicates, overlapping intervals, missing key/performance fields.
- One passing row and one counter-example, so the result is inspectable.
- A statement of what the audit cannot prove.

## What it does not do

- No writeback or automatic row edits.
- No airworthiness, maintenance-release or regulatory sign-off.
- No sensor-based remaining-life prediction.
- No PII handling. Remove personal data before sending.

## Copy-paste request

> Hi Hongxin — I have a CMMS export I would like audited. It has one row per removal/install event, with asset ID, part, removal date, install date, TSN and CSN. The file is anonymized: asset IDs are pseudonymized, names and contact fields are removed, and dates are shifted by a constant offset. I want to know whether the export is usable for removal-interval analysis and what the main data-quality issues are. Attached is the CSV.

## What happens next

The first output is a triage, not a sales deck: a trust score, usable-row count, the top issue types, and one row-level example. If the export is a fit, the next step is a short call to decide whether a fuller audit is useful. If it is not a fit, I will say so and stop.
