# Phase 8 dependency review

Python 3.12 installed pins. Phase 7 had 64 audit rows, 41 unique package and advisory pairs. OSV severity was resolved by alias, using CVSS 3.1 base score 7.0 for CVE-2025-45768. These are advisory ratings, not a determination of reachability. Repeated aliases across sources can describe the same issue. The post-upgrade pip-audit returned zero known findings.

| Package | Before | Installed | Advisory | Severity | OSV source |
|---|---|---|---|---|---|
| black | 25.9.0 | 26.12.0 | PYSEC-2026-2121 | HIGH | [GHSA-3936-cmfr-pm3m](https://osv.dev/vulnerability/GHSA-3936-cmfr-pm3m) |
| black | 25.9.0 | 26.12.0 | PYSEC-2026-2120 | HIGH | [GHSA-v53h-f6m7-xcgm](https://osv.dev/vulnerability/GHSA-v53h-f6m7-xcgm) |
| black | 25.9.0 | 26.12.0 | CVE-2026-114134 | HIGH | [GHSA-cg8m-r9f2-5wm2](https://osv.dev/vulnerability/GHSA-cg8m-r9f2-5wm2) |
| cryptography | 46.0.5 | 51.0.1 | PYSEC-2026-35 | LOW | [GHSA-m959-cc7f-wv43](https://osv.dev/vulnerability/GHSA-m959-cc7f-wv43) |
| cryptography | 46.0.5 | 51.0.1 | PYSEC-2026-36 | MODERATE | [GHSA-p423-j2cm-9vmq](https://osv.dev/vulnerability/GHSA-p423-j2cm-9vmq) |
| cryptography | 46.0.5 | 51.0.1 | PYSEC-2026-3554 | MODERATE | [GHSA-m2h6-j472-rp4c](https://osv.dev/vulnerability/GHSA-m2h6-j472-rp4c) |
| cryptography | 46.0.5 | 51.0.1 | PYSEC-2026-3552 | HIGH | [GHSA-g6cj-pr64-35w5](https://osv.dev/vulnerability/GHSA-g6cj-pr64-35w5) |
| cryptography | 46.0.5 | 51.0.1 | PYSEC-2026-3553 | HIGH | [GHSA-jwv3-5hgf-82ww](https://osv.dev/vulnerability/GHSA-jwv3-5hgf-82ww) |
| cryptography | 46.0.5 | 51.0.1 | GHSA-537c-gmf6-5ccf | HIGH | [GHSA-537c-gmf6-5ccf](https://osv.dev/vulnerability/GHSA-537c-gmf6-5ccf) |
| mcp | 1.9.4 | 1.30.0 | PYSEC-2026-1618 | HIGH | [GHSA-j975-95f5-7wqh](https://osv.dev/vulnerability/GHSA-j975-95f5-7wqh) |
| mcp | 1.9.4 | 1.30.0 | PYSEC-2026-1617 | HIGH | [GHSA-9h52-p55h-vw2f](https://osv.dev/vulnerability/GHSA-9h52-p55h-vw2f) |
| mcp | 1.9.4 | 1.30.0 | PYSEC-2026-3482 | HIGH | [GHSA-jpw9-pfvf-9f58](https://osv.dev/vulnerability/GHSA-jpw9-pfvf-9f58) |
| mcp | 1.9.4 | 1.30.0 | PYSEC-2026-3483 | HIGH | [GHSA-vj7q-gjh5-988w](https://osv.dev/vulnerability/GHSA-vj7q-gjh5-988w) |
| mcp | 1.9.4 | 1.30.0 | CVE-2026-59951 | MODERATE | [GHSA-84m7-p3x7-pcfv](https://osv.dev/vulnerability/GHSA-84m7-p3x7-pcfv) |
| mcp | 1.9.4 | 1.30.0 | CVE-2026-116685 | MODERATE | [GHSA-5h93-6whr-6q8j](https://osv.dev/vulnerability/GHSA-5h93-6whr-6q8j) |
| mcp | 1.9.4 | 1.30.0 | CVE-2026-115563 | HIGH | [GHSA-qx49-fqc8-xw99](https://osv.dev/vulnerability/GHSA-qx49-fqc8-xw99) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-120 | HIGH | [GHSA-752w-5fwx-jx9f](https://osv.dev/vulnerability/GHSA-752w-5fwx-jx9f) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2025-183 | HIGH (7.0) | [CVE-2025-45768](https://osv.dev/vulnerability/CVE-2025-45768) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-179 | HIGH | [GHSA-xgmm-8j9v-c9wx](https://osv.dev/vulnerability/GHSA-xgmm-8j9v-c9wx) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-175 | MODERATE | [GHSA-993g-76c3-p5m4](https://osv.dev/vulnerability/GHSA-993g-76c3-p5m4) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-177 | LOW | [GHSA-fhv5-28vv-h8m8](https://osv.dev/vulnerability/GHSA-fhv5-28vv-h8m8) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-178 | MODERATE | [GHSA-w7vc-732c-9m39](https://osv.dev/vulnerability/GHSA-w7vc-732c-9m39) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-176 | MODERATE | [GHSA-jq35-7prp-9v3f](https://osv.dev/vulnerability/GHSA-jq35-7prp-9v3f) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4145 | CRITICAL | [GHSA-ffc3-869f-jxw9](https://osv.dev/vulnerability/GHSA-ffc3-869f-jxw9) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4149 | HIGH | [GHSA-p4g4-x82p-q773](https://osv.dev/vulnerability/GHSA-p4g4-x82p-q773) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4152 | MODERATE | [GHSA-w6j9-cwv2-h6wq](https://osv.dev/vulnerability/GHSA-w6j9-cwv2-h6wq) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4144 | HIGH | [GHSA-9v7f-9g4p-ffgj](https://osv.dev/vulnerability/GHSA-9v7f-9g4p-ffgj) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4148 | MODERATE | [GHSA-jwrc-g2q2-pq5p](https://osv.dev/vulnerability/GHSA-jwrc-g2q2-pq5p) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4140 | MODERATE | [GHSA-2gx3-rcp4-g85q](https://osv.dev/vulnerability/GHSA-2gx3-rcp4-g85q) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4141 | MODERATE | [GHSA-42vr-xj54-vc7v](https://osv.dev/vulnerability/GHSA-42vr-xj54-vc7v) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4147 | MODERATE | [GHSA-hxm8-2xgr-2p9m](https://osv.dev/vulnerability/GHSA-hxm8-2xgr-2p9m) |
| pyjwt | 2.10.1 | 2.15.1 | PYSEC-2026-4183 | MODERATE | [GHSA-x33g-cr3x-6449](https://osv.dev/vulnerability/GHSA-x33g-cr3x-6449) |
| pyjwt | 2.10.1 | 2.15.1 | GHSA-pxh4-856f-4h89 | HIGH | [GHSA-pxh4-856f-4h89](https://osv.dev/vulnerability/GHSA-pxh4-856f-4h89) |
| pytest | 8.3.5 | 9.2.0 | PYSEC-2026-1845 | MODERATE | [GHSA-6w46-j5rx-g56g](https://osv.dev/vulnerability/GHSA-6w46-j5rx-g56g) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-1941 | MODERATE | [GHSA-2c2j-9gv5-cj73](https://osv.dev/vulnerability/GHSA-2c2j-9gv5-cj73) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-1942 | HIGH | [GHSA-7f5h-v6xp-fcq8](https://osv.dev/vulnerability/GHSA-7f5h-v6xp-fcq8) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-161 | MODERATE | [GHSA-86qp-5c8j-p5mr](https://osv.dev/vulnerability/GHSA-86qp-5c8j-p5mr) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-2281 | HIGH | [GHSA-wqp7-x3pw-xc5r](https://osv.dev/vulnerability/GHSA-wqp7-x3pw-xc5r) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-2280 | MODERATE | [GHSA-x746-7m8f-x49c](https://osv.dev/vulnerability/GHSA-x746-7m8f-x49c) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-249 | HIGH | [GHSA-82w8-qh3p-5jfq](https://osv.dev/vulnerability/GHSA-82w8-qh3p-5jfq) |
| starlette | 0.46.2 | 1.11.2 | PYSEC-2026-248 | LOW | [GHSA-jp82-jpqv-5vv3](https://osv.dev/vulnerability/GHSA-jp82-jpqv-5vv3) |
