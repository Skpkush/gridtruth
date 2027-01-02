# 006: Comparing India with the US

**Status:** accepted, 2 January 2027

## Problem

Grid-India publishes how far its day-ahead forecast was off, but not the forecast. The US publishes
both, for each operator. The two cannot be compared hour by hour.

## Decision

- Compare one thing only: the size of the daily energy miss for the whole country.
- Use only days that both countries have, from 1 October 2023, when India's grid code began to require this report.
- Add up US operators before taking the error. Averaging them would count misses that cancel out
  nationally, and make the US look worse.
- Show the largest single US operators beside the totals, measured the same way. Adding up many
  separate forecasts makes the US total look better than any one of its forecasters.
- Show the US with known reporting faults put right, and give the published figure too.

## Reading the reports

| Report | Kept from it | Files |
|---|---|---|
| Daily demand forecast error (PDF) | Day-ahead and real-time error, for demand and for energy | 1,130 listed, all read. 1,128 different days |
| Daily power supply report (Excel) | Energy supplied, energy short, highest demand met | 1,186 listed, 1,184 read. 30 and 31 December 2024 return "not found" |
| Week-ahead demand forecast (PDF) | Nothing. It is a chart without a label on each value, the style changes over time, and the older files we tried are gone | 251 listed |

- Values are found by their position on the page, because the order of the text varies between years.
- The date printed inside a report is used, not its title on the list. Some titles are wrong: the eleven
  reports listed as 2 to 12 November 2023 hold different days from their titles.
- A report that cannot be read keeps its row, with the reason. Two dbt tests warn about unread reports and missing days.
- 32 reports picked at random across every year and layout were compared with the page by eye. 30 matched. Two had
  been refused, not misread, because the last digit of the year was stored apart. That is fixed, and both are now read.
- 12 days have no report: 19 and 23 July 2025, and 27 to 29 March, 29 and 30 July, 6 and 22 August, and 5 to 7 November 2026.

## Limits

- Grid-India marks its own work. Nobody outside can recalculate its error.
- The error has no plus or minus sign, so we cannot say whether India forecasts too high or too low.
- It is printed to one decimal place.
- "Energy met" leaves out power cuts. The shortage Grid-India reports is shown beside it.
- The wording changed from "Peak demand" to "Demand Met" on 14 January 2026. The note under it still describes an average error, and we use the energy figure, whose wording did not change.
- US days are each operator's own local day, so the national day is not one 24-hour window.
- On 2 January 2027 Grid-India's file list was not working, although the files were. The reports here
  come from the list as it was on 28 December 2026.
