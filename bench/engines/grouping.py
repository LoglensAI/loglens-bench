"""Template grouping engines, each a black box: messages in, one group label per message out."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence


def group_drain3(messages: Sequence[str]) -> list[str]:
    from drain3 import TemplateMiner
    from drain3.template_miner_config import TemplateMinerConfig

    cfg = TemplateMinerConfig()
    cfg.profiling_enabled = False
    miner = TemplateMiner(config=cfg)
    return [str(miner.add_log_message(m)["cluster_id"]) for m in messages]


def group_loglens_oss(messages: Sequence[str]) -> list[str]:
    from loglens.detection.templates import template_key

    return [template_key(m) for m in messages]


def _run_lensd(args: list[str], messages: Sequence[str]) -> list[str]:
    """Runs `lensd <args...> FILE` on the messages, one per line; one output line per message."""
    import os
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False, encoding="utf-8") as tf:
        for m in messages:
            tf.write(m.replace("\r", " ").replace("\n", " ") + "\n")
        path = tf.name
    try:
        out = subprocess.run([*args[:2], path, *args[2:]], capture_output=True, text=True, check=True).stdout.splitlines()
    finally:
        os.unlink(path)
    if len(out) != len(messages):
        raise RuntimeError(f"{args[0]} returned {len(out)} lines for {len(messages)} messages")
    return out


def group_lensd(messages: Sequence[str], binary: str = "lensd") -> list[str]:
    """The premium grouper: `lensd group --ids` (batch, order-independent)."""
    return _run_lensd([binary, "group", "--ids"], messages)


def group_lensd_mask(messages: Sequence[str], binary: str = "lensd") -> list[str]:
    """lensd's streaming byte-scan masker (`lensd mask`), kept for comparison."""
    return _run_lensd([binary, "mask"], messages)
