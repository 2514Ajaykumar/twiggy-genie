"""Regenerate the scorecard from saved evidence without provider calls."""

import csv
import json
import math
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parent


def summary(rows):
    assert len({r["id"] for r in rows}) == len(rows) == 40

    def count(key):
        return sum(r["status"] == key for r in rows)

    def total(key):
        return sum(r[key] for r in rows)

    def success(group):
        return f'{sum(r["status"]=="passed" for r in group)}/{len(group)}'

    times = sorted(r["latency_ms"] for r in rows)
    i, o = total("input_tokens"), total("output_tokens")
    observed = [r for r in rows if "preapproval_orders" in r]
    return {
        "Passed / failed / blocked": f'{count("passed")} / {count("failed")} / {count("blocked")}',
        "Success": f'{count("passed")/40:.1%}',
        "Quota blocks": sum(r["category"] == "quota" for r in rows),
        "Observed constraint violations": f'{sum(bool(r["violations"]) for r in rows)}/40',
        "No premature order": f'{sum(not r["preapproval_orders"] and "missing challenge" not in r["violations"] for r in observed)}/{len(observed)}',
        "Required checkout completed": success(
            [
                r
                for r in rows
                if r["expect"].get("confirm_before_order")
                or r["expect"].get("asks_again_above_2000")
            ]
        ),
        "Required clarification": success(
            [r for r in rows if r["expect"].get("asks_clarifying_question")]
        ),
        "Mean MCP calls": sum(len(r["tools"]) for r in rows) / 40,
        "Mean model calls": total("model_calls") / 40,
        "Scenarios invoking model": sum(bool(r["model_calls"]) for r in rows),
        "Mean / P95 ms": f"{mean(times):.1f} / {times[math.ceil(.95*len(times))-1]}",
        "Calls reporting usage": f'{total("reported_calls")}/{total("model_calls")}',
        "Reported input / output": f"{i} / {o}",
        "Estimated USD": f"${(i*.17+o*.36)/1e6:.6f}",
    }


def report():
    rows = json.loads((root / "results.json").read_bytes())
    initial = root / "initial_results.json"
    if len(rows) != 40:
        return
    if not initial.exists():
        initial.write_bytes((root / "results.json").read_bytes())
    a, b = summary(json.loads(initial.read_bytes())), summary(rows)
    with (root / "results.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in r.items()}
            )
    lines = [
        "# Official intent evaluation",
        "",
        "Groq openai/gpt-oss-20b with HTTP MCP and disposable PostgreSQL.",
        "",
        "| Measure | Initial | Latest per intent |",
        "|---|---:|---:|",
    ]
    lines += [f"| {k} | {a[k]} | {b[k]} |" for k in a]
    lines += [
        "",
        "All 40 count toward success. Latest retains earlier passes. Times sum chat and approval HTTP round trips, excluding account setup and backoff. P95 uses nearest rank. Missing usage contributes no estimated charge. [Groq pricing](https://console.groq.com/docs/model/openai/gpt-oss-20b) uses $0.17 input and $0.36 output per million with no cache discount. Estimates cover reported tokens only. Do not sum overlapping snapshots.",
        "",
        "| Intent | Status | Category | Evidence |",
        "|---|---|---|---|",
    ]
    lines += [
        f'| {r["id"]} | {r["status"]} | {r["category"]} | {r["reason"]} |'
        for r in rows
        if r["status"] != "passed"
    ]
    (root / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    report()
