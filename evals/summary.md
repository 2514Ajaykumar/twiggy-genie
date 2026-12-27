# Official intent evaluation

Groq openai/gpt-oss-20b with HTTP MCP and disposable PostgreSQL.

| Measure | Initial | Latest per intent |
|---|---:|---:|
| Passed / failed / blocked | 18 / 16 / 6 | 35 / 5 / 0 |
| Success | 45.0% | 87.5% |
| Quota blocks | 6 | 0 |
| Observed constraint violations | 0/40 | 0/40 |
| No premature order | 40/40 | 40/40 |
| Required checkout completed | 0/8 | 5/8 |
| Required clarification | 6/6 | 6/6 |
| Mean MCP calls | 1.85 | 2.25 |
| Mean model calls | 1.725 | 1.175 |
| Scenarios invoking model | 35 | 29 |
| Mean / P95 ms | 2309.8 / 4281 | 1889.4 / 3157 |
| Calls reporting usage | 57/69 | 47/47 |
| Reported input / output | 64666 / 3095 | 51670 / 2461 |
| Estimated USD | $0.012107 | $0.009670 |

All 40 count toward success. Latest retains earlier passes. Times sum chat and approval HTTP round trips, excluding account setup and backoff. P95 uses nearest rank. Missing usage contributes no estimated charge. [Groq pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b) uses $0.17 input and $0.36 output per million with no cache discount. Estimates cover reported tokens only. Do not sum overlapping snapshots.

| Intent | Status | Category | Evidence |
|---|---|---|---|
| 5 | failed | database | no eligible local inventory |
| 15 | failed | database | no eligible local inventory |
| 20 | failed | database | no eligible local inventory |
| 29 | failed | database | no eligible local inventory |
| 34 | failed | database | no eligible local inventory |
