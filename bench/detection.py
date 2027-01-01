"""Anomaly detection benchmarks on labelled public data, every engine a black box.

- BGL_2k (LogHub): per-line labels (first token "-" = normal); scored per line.
- HDFS 100k (loglizer HDFS_100k.log_structured.csv + anomaly_label.csv): per-block labels;
  a block is flagged when an engine flags any of its lines (or names it); scored on the blocks
  first seen after a 600 s warm-up, so engines that learn first and engines that do not are
  judged on the same blocks.

Labels are read only by the scorers here, never passed to an engine.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from bench.baselines.severity import flag_by_severity
from bench.metrics import line_prf, set_prf

HDFS_WARMUP_SEC = 600
_BLOCK = re.compile(r"blk_-?\d+")
_LEVEL = re.compile(r"\b(FATAL|SEVERE|ERROR|FAILURE|KILL|CRITICAL|ALERT|EMERG|PANIC|WARN(?:ING)?|INFO|DEBUG|TRACE)\b")


@dataclass
class LineDataset:
    name: str
    texts: list[str]
    truth: list[bool]


@dataclass
class BlockDataset:
    name: str
    log: Path  # raw lines, as an engine reads them
    lines: list[str]
    truth: dict[str, bool]
    universe: set[str] = field(default_factory=set)  # blocks first seen after the warm-up

    def anomalous(self) -> set[str]:
        return {b for b, a in self.truth.items() if a}

    def blocks_of(self, flags: Sequence[bool]) -> set[str]:
        out: set[str] = set()
        for line, f in zip(self.lines, flags, strict=True):
            if f:
                out.update(_BLOCK.findall(line))
        return out


def load_bgl_lines(path: str | Path) -> LineDataset:
    texts, truth = [], []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            tok, _, rest = line.partition(" ")
            texts.append(rest)
            truth.append(tok != "-")
    return LineDataset(name=Path(path).name, texts=texts, truth=truth)


def hdfs_structured_to_raw(structured_csv: str | Path, out: str | Path) -> int:
    """Rebuilds raw HDFS_v1 lines ("<Date> <Time> <Pid> <Level> <Component>: <Content>")."""
    n = 0
    with open(structured_csv, newline="", encoding="utf-8") as f, open(out, "w", encoding="utf-8", newline="\n") as o:
        for r in csv.DictReader(f):
            o.write(f"{r['Date']} {r['Time']} {r['Pid']} {r['Level']} {r['Component']}: {r['Content']}\n")
            n += 1
    return n


def load_hdfs(log: str | Path, labels: str | Path, warmup_sec: float = HDFS_WARMUP_SEC) -> BlockDataset:
    lines = Path(log).read_text(encoding="utf-8").splitlines()
    truth: dict[str, bool] = {}
    with open(labels, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            truth[row["BlockId"]] = row["Label"] == "Anomaly"

    def at(line: str) -> float:
        return dt.datetime.strptime(line[:13], "%y%m%d %H%M%S").replace(tzinfo=dt.UTC).timestamp()

    first: dict[str, float] = {}
    for line in lines:
        for b in _BLOCK.findall(line):
            first.setdefault(b, at(line))
    start = at(lines[0]) if lines else 0.0
    universe = {b for b, t in first.items() if t >= start + warmup_sec and b in truth}
    return BlockDataset(name=Path(log).name, log=Path(log), lines=lines, truth=truth, universe=universe)


# ---- engines: lines in, one flag per line out ----


def flags_severity(texts: Sequence[str]) -> list[bool]:
    """The severity-keyword rule: a severe level word or a failure keyword."""
    levels = [(m.group(1) if (m := _LEVEL.search(t)) else "") for t in texts]
    return flag_by_severity(levels, texts)


def flags_oss(texts: Sequence[str]) -> list[bool]:
    """OSS LogLens, unsupervised, default settings: its own parser, embeddings and detector."""
    from loglens.detection.benchmark import load_labeled
    from loglens.detection.detector import DetectorConfig, detect
    from loglens.detection.embeddings import EmbeddingEngine

    with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8") as tf:
        for t in texts:
            tf.write("0\t" + t.replace("\t", " ") + "\n")  # the label column is a placeholder
        path = tf.name
    try:
        entries, _ = load_labeled(path, "labeled")
    finally:
        os.unlink(path)
    if len(entries) != len(texts):
        raise RuntimeError(f"OSS loaded {len(entries)} of {len(texts)} lines")
    res = detect(list(entries), EmbeddingEngine().embed(list(entries)), DetectorConfig())
    return [bool(x) for x in res.flagged]


def flags_lensd_classify(texts: Sequence[str], binary: str = "lensd") -> list[bool]:
    """lensd's intelligence pack, per line: `lensd classify` (semantic failure, no context)."""
    text = "".join(t.replace("\r", " ").replace("\n", " ") + "\n" for t in texts)
    out = subprocess.run([binary, "classify", "-"], input=text, capture_output=True, text=True, check=True).stdout.split()
    if len(out) != len(texts):
        raise RuntimeError(f"lensd classify returned {len(out)} verdicts for {len(texts)} lines")
    return [v == "1" for v in out]


# ---- lensd's streaming pipeline on HDFS: blocks it names ----


def blocks_lensd_ai(ds: BlockDataset, binary: str = "lensd") -> set[str]:
    """`lensd ctoie run --format hdfs --ai`: blocks named by CTOIE's missing-operation evidence
    and by the intelligence pack (semantic failure, operation invariants), less the claims
    withdrawn by a late completion."""
    with tempfile.TemporaryDirectory() as d:
        raw, v1 = Path(d, "raw.jsonl"), Path(d, "v1.jsonl")
        subprocess.run([binary, "ctoie", "run", "--format", "hdfs", "--input", str(ds.log), "--warmup-sec", str(HDFS_WARMUP_SEC),
                        "--horizon", "0", "--quiet", "--judgment", os.devnull, "--ai", "--evidence", str(raw), "--evidence-v1", str(v1)],
                       capture_output=True, text=True, check=True)
        ctoie, ctoie_back, pack, pack_back = set(), set(), set(), set()  # each source withdraws only its own claims
        for line in raw.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            m = _BLOCK.search(e.get("key", ""))
            if m and e.get("kind") in ("missing_event", "missing_event_weak"):
                ctoie.add(m.group(0))
            elif m and e.get("kind") == "late_completion":
                ctoie_back.add(m.group(0))
        for line in v1.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            m = _BLOCK.search(e.get("key", ""))
            if not m or e["detector"]["pack"] != "intelligence":
                continue
            (pack_back if e["polarity"] == "recovery" else pack).add(m.group(0))
        return (ctoie - ctoie_back) | (pack - pack_back)


# ---- the benchmark ----

LineEngine = Callable[[Sequence[str]], list[bool]]


def run_detection(data: Path, engines: dict[str, LineEngine], lensd: str | None, hdfs_dir: Path | None) -> list[dict]:
    rows: list[dict] = []
    bgl = data / "BGL_2k.log"
    if bgl.exists():
        ds = load_bgl_lines(bgl)
        for name, fn in engines.items():
            p, r, f = line_prf(ds.truth, fn(ds.texts))
            rows.append({"dataset": "BGL_2k", "unit": "line", "engine": name, "precision": p, "recall": r, "f1": f,
                         "positives": sum(ds.truth), "n": len(ds.truth)})
    if hdfs_dir and (hdfs_dir / "HDFS_100k.log_structured.csv").exists() and (hdfs_dir / "anomaly_label.csv").exists():
        with tempfile.TemporaryDirectory() as d:
            log = Path(d, "HDFS_100k.log")
            hdfs_structured_to_raw(hdfs_dir / "HDFS_100k.log_structured.csv", log)
            ds = load_hdfs(log, hdfs_dir / "anomaly_label.csv")
            truth = ds.anomalous()
            preds = {name: ds.blocks_of(fn(ds.lines)) for name, fn in engines.items()}
            if lensd:
                preds["lensd --ai"] = blocks_lensd_ai(ds, lensd)
            for name, pred in preds.items():
                rows.append({"dataset": "HDFS_100k", "unit": "block", "engine": name, **set_prf(ds.universe, truth, pred),
                             "positives": len(truth & ds.universe), "n": len(ds.universe)})
    return rows
