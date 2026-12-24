# 002: Raw tables are append-only

**Status:** accepted, 24 December 2026

## Context

EIA changes hourly values after publishing them and does not publish the old ones.
Measuring those changes is one of the three aims of this project.

## Decision

Every load adds rows, each with its load time and source file. Nothing is updated or
deleted, and the tables have `delta.appendOnly` switched on, so Databricks refuses it.
`int_demand_versions` turns the repeated loads into one row per distinct value.

## Why not overwrite

- An overwritten value is gone. It cannot be downloaded again.
- Any model can be rebuilt from raw, including after a mistake in the version logic.
- What was known at any past load can be reproduced.

## Consequences

- The full pull repeats 35 days of data every day, about 560,000 rows. Most of it is
  unchanged. Compression keeps this near 1.3 MB a day.
- The incremental model must rebuild the whole history of each hour it touches. A new
  value changes the end date of the version before it. Two tests check this on every
  build: the chain has no gaps, and the current value equals the latest load.
- Corrections more than 35 days after the hour are not seen.
- Hours loaded as history have no known first value. Revision rates count only hours
  first captured within 48 hours of ending (`is_revision_tracked`), so they start on
  22 December 2026.
