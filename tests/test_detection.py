from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.detection import (
    flags_severity,
    hdfs_structured_to_raw,
    load_bgl_lines,
    load_hdfs,
)
from bench.scoreboard import render_markdown


def test_bgl_labels_come_off_the_text(tmp_path):
    p = tmp_path / "BGL_2k.log"
    p.write_text("- 1117838570 a RAS KERNEL INFO ok\nKERNDTLB 1117838571 b RAS KERNEL FATAL bad\n\n", encoding="utf-8")
    ds = load_bgl_lines(p)
    assert ds.truth == [False, True]
    assert ds.texts[1].startswith("1117838571") and "KERNDTLB" not in ds.texts[1]


def test_hdfs_rebuild_and_warmup_universe(tmp_path):
    csv = tmp_path / "s.csv"
    csv.write_text(
        "LineId,Date,Time,Pid,Level,Component,Content,EventId,EventTemplate\n"
        "1,081109,203518,1,INFO,dfs.A,Receiving block blk_1 src,E1,x\n"
        "2,081109,204518,2,WARN,dfs.B,Exception for blk_2,E2,y\n"
        "3,081109,204519,2,INFO,dfs.B,done blk_1,E3,z\n",
        encoding="utf-8",
    )
    log = tmp_path / "h.log"
    assert hdfs_structured_to_raw(csv, log) == 3
    assert log.read_text(encoding="utf-8").splitlines()[1] == "081109 204518 2 WARN dfs.B: Exception for blk_2"
    labels = tmp_path / "anomaly_label.csv"
    labels.write_text("BlockId,Label\nblk_1,Normal\nblk_2,Anomaly\n", encoding="utf-8")
    ds = load_hdfs(log, labels, warmup_sec=600)
    assert ds.universe == {"blk_2"}  # blk_1 was first seen inside the warm-up
    assert ds.blocks_of([False, True, False]) == {"blk_2"}


def test_severity_rule_reads_levels_from_text():
    assert flags_severity(["2026 web INFO served", "2026 db ERROR x", "connection refused"]) == [False, True, True]


def test_scoreboard_renders_measured_rows_only():
    md = render_markdown({
        "hardware": {"measured_utc": "now", "os": "linux", "python": "3.12", "logical_cores": 2},
        "grouping": [{"system": "HDFS", "gt_templates": 14, "oss": 0.5, "oss_fga": 0.4, "lensd": 1.0, "lensd_fga": 1.0}],
        "detection": [{"dataset": "BGL_2k", "unit": "line", "engine": "x", "precision": 1.0, "recall": 0.5, "f1": 2 / 3, "positives": 2, "n": 9}],
    })
    assert "| HDFS | 14 | 0.500 | 1.000 |" in md and "Drain3" not in md and "| BGL_2k (2/9 positive) | line | x |" in md
