"""Add up the machines in Azure's 2019 table: cores in use, by hour, for each subscription.

Hashed ids are replaced by numbers. Usage: uv run python scripts/prepare.py data/vmtable.csv.gz
"""
import gzip
import sys

import numpy as np

from commitwise.evaluate import eligible

HOURS = 720
CORES = {">24": 32}         # the table gives only "more than 24" for the largest machines
number, first = {}, []
diff = np.zeros((8000, HOURS + 2), dtype=np.float64)        # change of the running total, so each machine costs four additions
machines = 0
with gzip.open(sys.argv[1], "rt") as f:
    for line in f:
        v = line.rstrip("\n").split(",")
        i = number.setdefault(v[1], len(number))
        cores = CORES.get(v[9]) or float(v[9])
        a, b = float(v[3]) / 3600, min((float(v[4]) + 300) / 3600, HOURS)      # a machine is seen until the end of its last 5 minutes
        machines += 1
        # Integral of the time in use up to each hour is linear inside an hour, so split the ends.
        for t, s in ((a, cores), (b, -cores)):
            h = int(t)
            part = t - h
            diff[i, h] += s * (1 - part)
            diff[i, h + 1] += s * part
use = np.cumsum(diff[:len(number)], axis=1)[:, :HOURS]
print(machines, "machines", len(number), "subscriptions", round(use.sum() / 1e6, 1), "million core hours")

# Keep the subscriptions that the measurements use, in tenths of a core. Hour to hour changes pack much smaller.
tenths = np.rint(use[eligible(use)] * 10).astype(np.int32)
np.savez_compressed("src/commitwise/bundled/usage.npz", change=np.diff(tenths, axis=1, prepend=0))
print(len(tenths), "kept")
