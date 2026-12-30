# Status: done

- **Tests, from a clean copy:** `20 passed in 6.65s`
- **Demo:** `uv run commitwise demo` (22 seconds, offline, same page from a clean copy)
- Run on 2026-12-31.

| Criterion | Evidence |
|---|---|
| 1. The money is right | `test_saving_matches_a_direct_simulation`, `test_used_share_matches_hour_by_hour_sum` |
| 2. Risk changes the size | `test_risk_of_a_shutdown_lowers_the_careful_size`, `test_dead_service_gets_no_commitment` |
| 3. Planned change | `test_planned_change_hits_the_right_days_and_share`, `test_planned_move_lowers_the_size` |
| 4. Kept apart, no looking ahead | `test_plan_does_not_depend_on_the_future`, `test_sets_are_apart_and_library_is_scaled` |
| 5. Baselines | 1,109 subscriptions: average saving 33.2% against 33.1% (not a clear win); worst 5 in 100 -8.0% against -10.3%; "lowest hour" does better there, -7.5% |
| 6. Odds | five groups in the demo; 80 in 100 range held 78% |
| 7. Page | no requests, no overflow at 1200, 390 and 320 px; its sums match Python for 4 examples and 2 lengths (checked by hand in a browser, not in the test suite) |

## Known gaps

- A one year commitment cannot be checked with 30 days of data.
- The average saving does not clearly beat the usual advice.
- One pool of capacity and one price at a time.
