# loglens-bench - the public LogLens scoreboard

- **Scope:** Reproducible accuracy benchmarks for LogLens. Dataset fetchers, baselines (Drain3, severity rule), scorers, published results, scoreboard rendering. Every engine is treated as a black box.
- **Not in scope:** Engine code.
- **Owner:** @ParasRajput810 (founder).
- **Consumes:** released engines under test (OSS LogLens via PyPI, Drain3, the `lensd` binary).
- **Produces:** `results/*.json`, `SCOREBOARD.md`, CI regression verdicts.

## Honesty rules (plan 12)
- Labels are used **only** for scoring, never for training or tuning.
- Hardware is disclosed with every number; `measured` vs `external` vs `target` is always explicit.
- One command reproduces the table. **We publish where we lose, not just where we win.**

## Quick start
```bash
python3 -m venv .venv && source .venv/bin/activate   # Debian/WSL: avoid externally-managed-environment
pip install loglensai                                # OSS engine column
pip install "setuptools<81" wheel && pip install drain3   # Drain3 column (Py 3.12+ needs the pin)
bash scripts/fetch_datasets.sh                       # LogHub-2k + loglizer HDFS 100k (sha256 checked)
python3 -m bench.run --lensd-bin /path/to/lensd --out results/latest.json --markdown
cat results/SCOREBOARD.md
```
Engines that are not installed (or a `lensd` that is not found) are skipped and shown as `-`,
never faked.

## What it measures
1. **Template grouping** on LogHub-2k (16 formats): GA (logpai) and FGA (Loghub-2.0), for OSS
   LogLens, Drain3, `lensd group` (batch grouper) and `lensd mask` (streaming masker).
2. **Anomaly detection** on labelled public data: BGL_2k per line and HDFS 100k per block (blocks
   first seen after a 600 s warm-up), for the severity rule, OSS LogLens (unsupervised, defaults),
   `lensd classify` and `lensd ctoie run --ai` (HDFS). Full BGL/HDFS/Thunderbird: lensd's
   `scripts/validation/real_world.sh`.

## Layout
```
bench/metrics.py            GA, FGA, P/R/F1, window-F1, block-F1, set P/R/F1 (pure stdlib, tested)
bench/datasets.py           LogHub-2k loader
bench/detection.py          BGL/HDFS loaders, HDFS rebuild, detection engines and scoring
bench/engines/grouping.py   drain3, loglens_oss, lensd group, lensd mask adapters
bench/baselines/severity.py severity-keyword rule
bench/scoreboard.py         Markdown + JSON renderer (measured rows only)
bench/run.py                one command to produce the scoreboard
results/                    committed results (JSON + SCOREBOARD.md + dated reports)
tests/                      metric, loader and renderer tests
```

## Latest report
`results/REPORT-2026-12-31.md` (grouping, BGL_2k, HDFS 100k; includes where lensd loses).
