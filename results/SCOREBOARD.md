# LogLens Bench - Scoreboard

_Measured 2026-12-31 19:09:41Z on Linux-6.18.44-fc-v5796-x86_64-with-glibc2.39, Python 3.13.18, 2 logical cores._

Every number below was produced by `python -m bench.run` on the machine above. We publish where we lose.

## 1. Template grouping accuracy, GA (LogHub-2k)

| System | GT templates | OSS LogLens | Drain3 | lensd group | lensd mask |
|---|---:|---:|---:|---:|---:|
| Android | 166 | 0.678 | 0.605 | 0.834 | 0.787 |
| Apache | 6 | 1.000 | 1.000 | 1.000 | 1.000 |
| BGL | 120 | 0.836 | 0.969 | 0.988 | 0.476 |
| HDFS | 14 | 0.866 | 0.998 | 1.000 | 0.958 |
| HPC | 46 | 0.932 | 0.741 | 0.919 | 0.899 |
| Hadoop | 114 | 0.957 | 0.954 | 0.955 | 0.454 |
| HealthApp | 75 | 0.992 | 0.576 | 0.878 | 0.618 |
| Linux | 118 | 0.189 | 0.684 | 0.926 | 0.188 |
| Mac | 341 | 0.836 | 0.715 | 0.940 | 0.705 |
| OpenSSH | 27 | 0.336 | 0.718 | 0.998 | 0.168 |
| OpenStack | 43 | 0.491 | 0.309 | 0.938 | 0.516 |
| Proxifier | 8 | 0.001 | 0.025 | 0.526 | 0.029 |
| Spark | 36 | 0.737 | 0.922 | 0.922 | 0.727 |
| Thunderbird | 149 | 0.660 | 0.955 | 0.689 | 0.230 |
| Windows | 50 | 0.990 | 0.571 | 0.995 | 0.405 |
| Zookeeper | 50 | 0.849 | 0.967 | 0.970 | 0.973 |
| **Average** | | **0.709** | **0.732** | **0.905** | **0.571** |

## 2. Template grouping, FGA (LogHub-2k)

| System | GT templates | OSS LogLens | Drain3 | lensd group | lensd mask |
|---|---:|---:|---:|---:|---:|
| Android | 166 | 0.747 | 0.709 | 0.849 | 0.708 |
| Apache | 6 | 1.000 | 1.000 | 1.000 | 1.000 |
| BGL | 120 | 0.827 | 0.844 | 0.945 | 0.217 |
| HDFS | 14 | 0.774 | 0.839 | 1.000 | 0.220 |
| HPC | 46 | 0.808 | 0.648 | 0.804 | 0.260 |
| Hadoop | 114 | 0.923 | 0.841 | 0.840 | 0.419 |
| HealthApp | 75 | 0.974 | 0.339 | 0.366 | 0.163 |
| Linux | 118 | 0.822 | 0.917 | 0.866 | 0.864 |
| Mac | 341 | 0.894 | 0.804 | 0.896 | 0.577 |
| OpenSSH | 27 | 0.167 | 0.760 | 0.946 | 0.145 |
| OpenStack | 43 | 0.941 | 0.417 | 0.905 | 0.734 |
| Proxifier | 8 | 0.005 | 0.286 | 0.583 | 0.019 |
| Spark | 36 | 0.838 | 0.870 | 0.783 | 0.150 |
| Thunderbird | 149 | 0.787 | 0.773 | 0.878 | 0.579 |
| Windows | 50 | 0.811 | 0.842 | 0.891 | 0.084 |
| Zookeeper | 50 | 0.897 | 0.854 | 0.837 | 0.868 |
| **Average** | | **0.764** | **0.734** | **0.837** | **0.438** |

## 3. Anomaly detection (labelled public data)

| Dataset | Unit | Engine | Precision | Recall | F1 |
|---|---|---|---:|---:|---:|
| BGL_2k (143/2000 positive) | line | severity rule | 0.294 | 1.000 | 0.454 |
| BGL_2k (143/2000 positive) | line | OSS LogLens | 0.481 | 1.000 | 0.650 |
| BGL_2k (143/2000 positive) | line | lensd classify | 0.283 | 1.000 | 0.441 |
| HDFS_100k (110/2165 positive) | block | severity rule | 1.000 | 0.209 | 0.346 |
| HDFS_100k (110/2165 positive) | block | OSS LogLens | 0.875 | 0.636 | 0.737 |
| HDFS_100k (110/2165 positive) | block | lensd classify | 1.000 | 0.209 | 0.346 |
| HDFS_100k (110/2165 positive) | block | lensd --ai | 0.956 | 0.591 | 0.730 |

## Notes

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

## Reproduce

```bash
bash scripts/fetch_datasets.sh      # LogHub-2k + loglizer HDFS 100k (sha256 checked)
python -m bench.run --lensd-bin /path/to/lensd --out results/latest.json --markdown
```
