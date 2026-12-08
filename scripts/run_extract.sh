#!/usr/bin/env bash
set -euo pipefail

python3 - << 'PY'
import re
from pathlib import Path

raw = Path("data/raw_capture.log").read_text(encoding="utf-8", errors="replace")
section = raw.split("--- FULL_CSV ---")[-1]
pairs = [(int(t), v) for t, v in re.findall(r"\b(\d+),(\d+\.\d+)\b", section)]

dedup = []
last_t = -1
for t, v in pairs:
if t > last_t:
    dedup.append(f"{t},{v}")
    last_t = t

out = ["time_us,voltage_V"] + dedup
Path("data/rc_capture.csv").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"Wrote {len(dedup)} unique samples")
PY
