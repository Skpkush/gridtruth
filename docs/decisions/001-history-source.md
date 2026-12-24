# 001: Where the demand history comes from

**Status:** accepted, 24 December 2026

## Question

The plan was to load 2022 onward from EIA's six-month bulk files and use the
API only for daily pulls. Do the bulk files match what EIA publishes elsewhere?

## What we checked

Hourly demand for PJM, ERCOT (`ERCO`) and California ISO (`CISO`), 1 January
2022 to 22 December 2026, summed by local day and compared with EIA's published
daily totals. Bulk files dated 23 December 2026. "Bulk" below means the
adjusted column, which includes EIA's own corrections.

- Rows are complete: 1,817 days per operator, no duplicate hours, and exactly
  five 23-hour and five 25-hour days each.
- 5,289 of 5,449 operator-days (97.1%) match the daily total exactly.

The 160 that do not match:

| Cause | PJM | ERCO | CISO | Evidence |
|---|---|---|---|---|
| Daily total disagrees with both hourly sources, within 6 Nov to 31 Dec 2025 | 39 | 45 | 46 | Hourly API equals bulk on all of these days except ERCO 4 Dec 2025, where bulk is blank |
| Bulk demand blank next to a clock change | 4 | 0 | 6 | Hourly API has the values. It equals the daily total on the 5 days tested |
| Bulk differs, 23 Oct to 5 Nov 2024 | 0 | 14 | 0 | Hourly API equals the daily total on all 14 |
| Latest day not yet in bulk | 1 | 1 | 1 | Bulk demand is published later |
| Difference of 1 or 2 MWh | 0 | 3 | 0 | |

The first row suggests EIA revised the hourly values and did not refresh the
daily ones. That is our inference; EIA does not say so on the pages we read.

Bulk and API also differ where they overlap (19 November to 23 December 2026):
457 of 41,522 demand hours. The files were created about 14 hours apart, so
some of these are real revisions, but the two causes cannot be told apart.

## Decision

Load history from the hourly API, in the same format as the daily pulls. Keep
the bulk files as a cross-check and for EIA's imputed and adjusted values.

- Bulk files have blank days that the API does not.
- Starting the version history from one source and continuing it from another
  would record source differences as revisions.

## Consequences

- The history load needs several thousand API calls instead of ten downloads.
- The daily reconciliation test must exclude 6 November to 31 December 2025,
  or it will fail because of the published daily totals.
- History holds one version per hour. Revisions are tracked only from
  24 December 2026, when collection began.
- Bulk files gain columns over time, so they must be combined by column name.
