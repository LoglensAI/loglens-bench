"""Renders the scoreboard (JSON + Markdown) from measured rows only."""

from __future__ import annotations

import json
import os
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

GROUPING_COLUMNS = [("oss", "OSS LogLens"), ("drain3", "Drain3"), ("lensd", "lensd group"), ("lensd_mask", "lensd mask")]


def hardware() -> dict[str, Any]:
    return {
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu": platform.processor() or platform.machine(),
        "logical_cores": os.cpu_count(),
        "measured_utc": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%SZ"),
    }


def _cell(v: Any) -> str:
    return f"{v:.3f}" if isinstance(v, (int, float)) else "-"


def _avg(rows: list[dict[str, Any]], key: str) -> float | None:
    vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
    return sum(vals) / len(vals) if vals else None


def grouping_table(rows: list[dict[str, Any]], suffix: str = "") -> str:
    cols = [(k, label) for k, label in GROUPING_COLUMNS if any(k + suffix in r for r in rows)]
    out = ["| System | GT templates | " + " | ".join(label for _, label in cols) + " |",
           "|---|---:|" + "---:|" * len(cols)]
    for r in rows:
        out.append(f"| {r['system']} | {r.get('gt_templates', '-')} | " + " | ".join(_cell(r.get(k + suffix)) for k, _ in cols) + " |")
    out.append("| **Average** | | " + " | ".join(f"**{_cell(_avg(rows, k + suffix))}**" for k, _ in cols) + " |")
    return "\n".join(out)


def detection_table(rows: list[dict[str, Any]]) -> str:
    out = ["| Dataset | Unit | Engine | Precision | Recall | F1 |", "|---|---|---|---:|---:|---:|"]
    for r in rows:
        out.append(f"| {r['dataset']} ({r['positives']}/{r['n']} positive) | {r['unit']} | {r['engine']} | "
                   f"{_cell(r['precision'])} | {_cell(r['recall'])} | {_cell(r['f1'])} |")
    return "\n".join(out)


NOTES = """\
- **Grouping** (LogHub-2k, 16 formats): GA is the logpai definition (a message counts only if
  its predicted group equals its true group exactly); FGA is the Loghub-2.0 F1 over groups.
  `lensd group` is the batch grouper (`lensd group --ids`); its one setting (split at most 3
  values per position) was chosen on LogHub-2k, so these are development numbers.
  `lensd mask` is the older streaming masker, kept for comparison.
- **BGL_2k** is 2,000 lines sampled across months, scored per line: no stream context exists,
  so `lensd classify` (the semantic detector alone, one verdict per line) is all of lensd that
  applies. It was analysed on this file, so it is not a held-out result.
- **HDFS_100k** (loglizer subset, 26 minutes) is scored per block on the blocks first seen after
  a 600 s warm-up. `lensd --ai` is the streaming pipeline (`lensd ctoie run --format hdfs --ai`):
  CTOIE missing operations, semantic failures and operation invariants, less the claims a late
  completion withdrew. The invariant detector was developed on this subset, so it is a
  development result; full HDFS on the owner's machine is the test. About 30 anomalous blocks
  look normal within this subset (their anomaly is later in the full log).
- Full BGL, HDFS and Thunderbird are not in this table: run lensd's
  `scripts/validation/real_world.sh` on them.
"""


def render_markdown(report: dict[str, Any]) -> str:
    hw = report["hardware"]
    md = [
        "# LogLens Bench - Scoreboard",
        "",
        f"_Measured {hw['measured_utc']} on {hw['os']}, Python {hw['python']}, {hw.get('logical_cores', '?')} logical cores._",
        "",
        "Every number below was produced by `python -m bench.run` on the machine above. We publish where we lose.",
        "",
        "## 1. Template grouping accuracy, GA (LogHub-2k)",
        "",
        grouping_table(report["grouping"]),
        "",
        "## 2. Template grouping, FGA (LogHub-2k)",
        "",
        grouping_table(report["grouping"], "_fga"),
        "",
    ]
    if report.get("detection"):
        md += ["## 3. Anomaly detection (labelled public data)", "", detection_table(report["detection"]), ""]
    md += ["## Notes", "", NOTES, "## Reproduce", "", "```bash",
           "bash scripts/fetch_datasets.sh      # LogHub-2k + loglizer HDFS 100k (sha256 checked)",
           "python -m bench.run --lensd-bin /path/to/lensd --out results/latest.json --markdown", "```", ""]
    return "\n".join(md)


def write_report(report: dict[str, Any], json_path: str | Path, md_path: str | Path | None = None) -> None:
    Path(json_path).parent.mkdir(parents=True, exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    if md_path:
        Path(md_path).write_text(render_markdown(report), encoding="utf-8")
