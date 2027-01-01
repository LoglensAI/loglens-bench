"""One command for the scoreboard: grouping on LogHub-2k and detection on labelled public data.

Engines that are not installed are skipped (shown as "-"), never faked.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.datasets import discover_systems, load_loghub2k
from bench.detection import (
    flags_lensd_classify,
    flags_oss,
    flags_severity,
    run_detection,
)
from bench.metrics import f1_grouping_accuracy, grouping_accuracy
from bench.scoreboard import hardware, write_report

Grouper = Callable[[list[str]], list[str]]


def _usable(fn: Callable, probe) -> bool:
    """True when an optional engine runs on a probe input (not installed: ImportError/OSError)."""
    try:
        fn(probe)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        print(f"  skipped: {getattr(fn, '__name__', fn)} ({exc.__class__.__name__}: {exc})", file=sys.stderr)
        return False
    return True


def groupers(lensd: str | None) -> dict[str, Grouper]:
    from bench.engines import grouping as g

    cands: dict[str, Grouper] = {"oss": g.group_loglens_oss, "drain3": g.group_drain3}
    if lensd:
        cands["lensd"] = lambda m: g.group_lensd(m, binary=lensd)
        cands["lensd_mask"] = lambda m: g.group_lensd_mask(m, binary=lensd)
    return {k: fn for k, fn in cands.items() if _usable(fn, ["probe 1", "probe 2"])}


def line_engines(lensd: str | None) -> dict[str, Callable]:
    cands: dict[str, Callable] = {"severity rule": flags_severity, "OSS LogLens": flags_oss}
    if lensd:
        cands["lensd classify"] = lambda t: flags_lensd_classify(t, binary=lensd)
    probe = [f"2026-01-01 00:00:0{i} INFO probe {i}" for i in range(5)]
    return {k: fn for k, fn in cands.items() if _usable(fn, probe)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Produce the LogLens Bench scoreboard.")
    ap.add_argument("--data", default="data/loghub2k", help="dir with *_2k.log_structured.csv")
    ap.add_argument("--hdfs", default="data/hdfs", help="dir with HDFS_100k.log_structured.csv + anomaly_label.csv")
    ap.add_argument("--out", default="results/latest.json", help="results JSON path")
    ap.add_argument("--markdown", action="store_true", help="also write SCOREBOARD.md next to --out")
    ap.add_argument("--lensd-bin", default="lensd", help="lensd binary name/path (default: lensd)")
    ap.add_argument("--no-detection", action="store_true", help="grouping only")
    args = ap.parse_args(argv)

    systems = discover_systems(args.data)
    if not systems:
        print(f"no LogHub-2k structured CSVs under {args.data!r}; run scripts/fetch_datasets.sh", file=sys.stderr)
        return 2
    lensd = shutil.which(args.lensd_bin)
    engines = groupers(lensd)
    print("grouping engines:", ", ".join(engines) or "none")

    rows = []
    for csv in systems:
        ds = load_loghub2k(csv)
        row: dict = {"system": ds.system, "gt_templates": len(set(ds.event_ids))}
        for name, fn in engines.items():
            pred = fn(ds.contents)
            row[name] = round(grouping_accuracy(ds.event_ids, pred), 4)
            row[name + "_fga"] = round(f1_grouping_accuracy(ds.event_ids, pred), 4)
        rows.append(row)
        print(f"  {ds.system:<12} " + " ".join(f"{k}={row[k]}" for k in engines))

    detection = []
    if not args.no_detection:
        le = line_engines(lensd)
        print("detection engines:", ", ".join(le) + (", lensd --ai" if lensd else ""))
        hdfs = Path(args.hdfs)
        detection = run_detection(Path(args.data), le, lensd, hdfs if hdfs.exists() else None)
        for r in detection:
            print(f"  {r['dataset']:<10} {r['engine']:<15} P {r['precision']:.3f} R {r['recall']:.3f} F1 {r['f1']:.3f}")

    report = {
        "schema": "loglens.bench.scoreboard.v2",
        "hardware": hardware(),
        "lensd": lensd or None,
        "grouping_engines": list(engines),
        "grouping": rows,
        "detection": detection,
    }
    md_path = str(Path(args.out).with_name("SCOREBOARD.md")) if args.markdown else None
    write_report(report, args.out, md_path)
    print(f"\nwrote {args.out}" + (f" and {md_path}" if md_path else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
