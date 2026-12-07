"""Standalone heuristic evaluation microbenchmark for the ALT diagnosis.

Run after alt_cause_experiment.py. Writes results only to data/alt_cause_experiment/.
Production source files are imported read-only.
"""

import csv
import json
import pickle
import random
import statistics
import time

from alt_cause_experiment import CONFIGS, FIXED, OUT, ROOT, SEED, distance, heuristic_scale
from alt_cause_experiment import landmark_distance, table_for


def main():
    with (ROOT / "data" / "bloomington.pkl").open("rb") as stream:
        graph = pickle.load(stream)
    with (ROOT / "data" / "landmark_distance.pkl").open("rb") as stream:
        fixed_table = pickle.load(stream)
    with (OUT / "landmark_columns.pkl").open("rb") as stream:
        columns = pickle.load(stream)["distances"]
    metadata = json.loads((OUT / "metadata.json").read_text(encoding="utf-8"))
    spread = metadata["spread_landmarks_in_order"]
    with (ROOT / "tests" / "test_queries.json").open() as stream:
        buckets = json.load(stream)
    pairs = [(u, t) for trips in buckets.values() for u, t, _ in trips]
    scale = heuristic_scale(graph)

    def euclid(u, t):
        return scale * distance(graph.nodes[u], graph.nodes[t])

    def alt_for(table):
        return lambda u, t: 0.995 * landmark_distance(table[u], table[t])

    fixed = alt_for(fixed_table)
    heuristics = {
        "A*": euclid,
        "ALT fixed 2": fixed,
        "ALT spread 2": alt_for(table_for(graph, columns, spread[:2])),
        "ALT spread 4": alt_for(table_for(graph, columns, spread[:4])),
        "ALT spread 8": alt_for(table_for(graph, columns, spread[:8])),
        "A* + ALT 2": lambda u, t: max(euclid(u, t), fixed(u, t)),
    }
    rng = random.Random(SEED + 1)
    records = []
    for repeat in range(50):
        order = list(CONFIGS)
        rng.shuffle(order)
        for name in order:
            start = time.perf_counter_ns()
            checksum = sum(heuristics[name](u, t) for u, t in pairs)
            elapsed = time.perf_counter_ns() - start
            records.append((repeat, name, len(pairs), elapsed / len(pairs), checksum))
    with (OUT / "heuristic_eval_raw.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("repeat", "configuration", "calls", "ns_per_call", "checksum"))
        writer.writerows(records)
    with (OUT / "heuristic_eval_summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("configuration", "median_ns_per_call", "p95_ns_per_call"))
        for name in CONFIGS:
            values = sorted(r[3] for r in records if r[1] == name)
            result = (name, statistics.median(values), values[47])
            writer.writerow(result)
            print(name, "median ns/call", round(result[1]), "p95", round(result[2]))


if __name__ == "__main__":
    main()
