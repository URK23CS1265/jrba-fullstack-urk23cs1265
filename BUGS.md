# Bugs fixed in the quote feature

Each fix is its own `Fix:` commit, together with the test that failed before it.
"How I found them": AI (Claude) pointed each one out; a failing test confirmed it before the fix.

| # | Ticket | Side | Cause in the code | Fix | Test that proves it |
|---|--------|------|-------------------|-----|---------------------|
| 1 | T1 – every quote says "Validation failed" | contract (client broke it) | `buildQuoteUrl` sent `start`, the contract says `start_hour` | Send `start_hour` | `buildQuoteUrl uses the contract's parameter names` |
| 2 | T2 – total shows ₹NaN | contract (client broke it) | `quoteSummary` read `total_amount`, the API returns `total` | Read `quote.total` | `quoteSummary shows the total from the API` |
| 3 | T3 – 6 PM charged the normal price | server | `is_peak` used `hour > PEAK_FROM` | `>=` | `test_6pm_is_peak` |
| 4 | T4 – nobody can book 9 PM | server | `check_slot` rejected a booking ending at exactly 22:00 (`>=`) | `>` | `test_9pm_slot_can_be_booked` |
| 5 | T5 – GST 67 instead of 68 | server | `int()` cut off the decimals | Integer half-up rounding | `test_gst_rounds_half_up` |
| 6 | T6 – yesterday's date after midnight | client | `todayISO` used the UTC date from `toISOString()` | Format the date in `Asia/Kolkata` | `todayISO gives the Indian date just after midnight` |
