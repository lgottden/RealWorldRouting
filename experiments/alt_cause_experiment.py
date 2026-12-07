"""Standalone ALT diagnosis; does not change the production routing code.

Run from the repository root with:
    .venv/Scripts/python.exe experiments/alt_cause_experiment.py

All raw measurements, landmark tables, metadata, and figure copies are retained
under data/alt_cause_experiment/. Presentation copies go to report/figures/.
"""

import csv
import json
import math
import pickle
import random
import sys
import time
from heapq import heappop, heappush
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.a_star import distance, heuristic_scale  # noqa: E402
from src.alt import landmark_distance  # noqa: E402

OUT = ROOT / "data" / "alt_cause_experiment"
FIGURES = ROOT / "report" / "figures"
FIXED = (180589169, 1012314540)
SEED = 20261207
REPEATS = 3
BUCKETS = ("short", "medium", "long")
LABELS = ("Short (< 2 km)", "Medium (2-6 km)", "Long (≥ 6 km)")
CONFIGS = ("A*", "ALT fixed 2", "ALT spread 2", "ALT spread 4", "ALT spread 8", "A* + ALT 2")
PALETTE = {
    "A*": "#55A868",                  # Original A* color.
    "ALT fixed 2": "#8172B3",         # Original ALT color.
    "ALT spread 2": "#9E90BF",
    "ALT spread 4": "#6F61A0",
    "ALT spread 8": "#53447F",
    "A* + ALT 2": "#4C72B0",         # Original comparison blue.
}


def spread_landmarks(graph):
    """Deterministic farthest-point placement inside the largest SCC."""
    component = max(nx.strongly_connected_components(graph), key=len)
    nodes = sorted(component)
    xy = {u: (float(graph.nodes[u]["x"]), float(graph.nodes[u]["y"])) for u in nodes}
    cx = sum(x for x, _ in xy.values()) / len(nodes)
    cy = sum(y for _, y in xy.values()) / len(nodes)
    chosen = [max(nodes, key=lambda u: ((xy[u][0] - cx) ** 2 + (xy[u][1] - cy) ** 2, -u))]
    nearest = {u: math.dist(xy[u], xy[chosen[0]]) ** 2 for u in nodes}
    while len(chosen) < 8:
        next_node = max(nodes, key=lambda u: (nearest[u], -u))
        chosen.append(next_node)
        x, y = xy[next_node]
        for u in nodes:
            nearest[u] = min(nearest[u], (xy[u][0] - x) ** 2 + (xy[u][1] - y) ** 2)
    return tuple(chosen)


def build_tables(graph, selected):
    """D_G(u,L) = D_reverse(G)(L,u), including infinity for unreachable u."""
    reverse = graph.reverse(copy=False)
    columns = {}
    for landmark in selected:
        start = time.perf_counter()
        columns[landmark] = nx.single_source_dijkstra_path_length(reverse, landmark, weight="length")
        print(f"Landmark {landmark}: {len(columns[landmark])} reachable; {time.perf_counter()-start:.2f}s", flush=True)
    return columns


def table_for(graph, columns, chosen):
    return {u: tuple(columns[landmark].get(u, math.inf) for landmark in chosen) for u in graph}


def verify_existing(graph, columns, saved):
    if set(saved) != set(graph):
        raise AssertionError("Saved landmark table does not cover this graph")
    max_error = 0.0
    for u in graph:
        for index, landmark in enumerate(FIXED):
            a = columns[landmark].get(u, math.inf)
            b = saved[u][index]
            if math.isinf(a) and math.isinf(b):
                continue
            if not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6):
                raise AssertionError(f"Landmark table mismatch: {u}, {landmark}, {a}, {b}")
            max_error = max(max_error, abs(a - b))
    print(f"Validated all {len(graph)*len(FIXED):,} saved entries; max error {max_error:.3g} m", flush=True)
    return max_error


def common_search(graph, start, goal, heuristic):
    """One A*-style loop for every arm; timer matches the production query boundary."""
    g = {start: 0.0}
    f = {start: heuristic(start, goal)}
    parent = {}
    heap = [(0.0, start)]  # Matches both production A* and ALT initial heap keys.
    visits = 0
    stale = 0
    scanned_edges = 0
    heuristic_calls = 1
    begin = time.perf_counter_ns()
    while heap:
        priority, u = heappop(heap)
        if priority > f[u]:
            stale += 1
            continue
        visits += 1
        if u == goal:
            break
        for v in graph.neighbors(u):
            edges = graph.get_edge_data(u, v).values()
            weight = math.inf
            for edge in edges:
                scanned_edges += 1
                weight = min(weight, edge["length"])
            proposed = g[u] + weight
            if proposed < g.get(v, math.inf):
                g[v] = proposed
                parent[v] = u
                heuristic_calls += 1
                f[v] = proposed + heuristic(v, goal)
                heappush(heap, (f[v], v))
    path = []
    if goal in parent:
        path = [goal]
        while path[0] != start:
            path.insert(0, parent[path[0]])  # Same reconstruction cost in every arm.
    elapsed_ms = (time.perf_counter_ns() - begin) / 1e6
    return g.get(goal, math.inf), path, visits, stale, scanned_edges, heuristic_calls, elapsed_ms


def plot_comparison(summary, median_col, p95_col, ylabel, title, filename, fmt="%.1f"):
    sns.set_style("whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=False)
    for ax, column, subtitle in ((axes[0], median_col, f"Median {title}"),
                                 (axes[1], p95_col, f"95th-Percentile {title}")):
        sns.barplot(data=summary, x="bucket", y=column, hue="configuration",
                    order=BUCKETS, hue_order=CONFIGS, palette=PALETTE, ax=ax)
        ax.set_title(subtitle, fontsize=12, fontweight="bold")
        ax.set_xlabel("Trip Distance Category", fontsize=10)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.set_xticks(range(len(LABELS)))
        ax.set_xticklabels(LABELS)
        ax.legend(title="Heuristic", frameon=True, fontsize=8,
                  loc="lower right" if "heuristic_ratio" in column else "upper left")
        for container in ax.containers:
            ax.bar_label(container, fmt=fmt, fontsize=6, padding=2, rotation=0)
    plt.tight_layout()
    for destination in (OUT / filename, FIGURES / filename):
        fig.savefig(destination, dpi=300)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data" / "bloomington.pkl").open("rb") as stream:
        graph = pickle.load(stream)
    with (ROOT / "data" / "landmark_distance.pkl").open("rb") as stream:
        saved = pickle.load(stream)
    with (ROOT / "tests" / "test_queries.json").open() as stream:
        buckets = json.load(stream)
    spread = spread_landmarks(graph)
    selected = tuple(dict.fromkeys(FIXED + spread))
    build_start = time.perf_counter()
    columns = build_tables(graph, selected)
    prep_seconds = time.perf_counter() - build_start
    max_error = verify_existing(graph, columns, saved)
    with (OUT / "landmark_columns.pkl").open("wb") as stream:
        pickle.dump({"landmarks": selected, "distances": columns}, stream)
    tables = {"ALT fixed 2": saved}
    for count in (2, 4, 8):
        tables[f"ALT spread {count}"] = table_for(graph, columns, spread[:count])
    scale = heuristic_scale(graph)

    def euclid(u, t):
        return scale * distance(graph.nodes[u], graph.nodes[t])

    def alt_for(table):
        return lambda u, t: 0.995 * landmark_distance(table[u], table[t])

    fixed_alt = alt_for(tables["ALT fixed 2"])
    heuristics = {
        "A*": euclid,
        "ALT fixed 2": fixed_alt,
        "ALT spread 2": alt_for(tables["ALT spread 2"]),
        "ALT spread 4": alt_for(tables["ALT spread 4"]),
        "ALT spread 8": alt_for(tables["ALT spread 8"]),
        "A* + ALT 2": lambda u, t: max(euclid(u, t), fixed_alt(u, t)),
    }
    queries = [(bucket, i, u, t, expected)
               for bucket in BUCKETS for i, (u, t, expected) in enumerate(buckets[bucket])]
    metadata = {
        "purpose": "Isolate heuristic strength, landmark count/placement, and per-query overhead in ALT.",
        "standalone_script": "experiments/alt_cause_experiment.py",
        "production_source_modified": False,
        "graph": "data/bloomington.pkl", "queries": "tests/test_queries.json",
        "seed": SEED, "repeats": REPEATS, "queries_per_repeat": len(queries),
        "fixed_landmarks": FIXED, "spread_landmarks_in_order": spread,
        "spread_method": "Euclidean farthest-point selection restricted to the largest SCC",
        "landmark_preprocessing": "Dijkstra from each landmark on the reversed directed graph",
        "saved_table_max_error_m": max_error, "preprocessing_seconds": prep_seconds,
        "astar_scale": scale,
        "runtime_scope": "perf_counter_ns around shared search loop and route reconstruction; excludes setup, graph loading, preprocessing, and output writing",
        "visit_count": "nonstale queue removals (same definition for every arm)",
        "heuristic_strength": "h(start,goal) / NetworkX reference shortest distance for that query",
        "platform": sys.platform, "python": sys.version,
    }
    (OUT / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    fields = ("repeat", "bucket", "query_id", "start", "goal", "configuration", "reference_distance_m",
              "distance_m", "start_heuristic_ratio", "visits", "stale_pops", "scanned_edges",
              "heuristic_calls", "runtime_ms")
    rng = random.Random(SEED)
    rows = []
    begin = time.perf_counter()
    with (OUT / "raw_results.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for repeat in range(REPEATS):
            order = list(queries)
            rng.shuffle(order)
            for index, (bucket, query_id, u, t, expected) in enumerate(order, 1):
                configs = list(CONFIGS)
                rng.shuffle(configs)
                for name in configs:
                    heuristic = heuristics[name]
                    ratio = heuristic(u, t) / expected
                    result = common_search(graph, u, t, heuristic)
                    dist, path, visits, stale, scanned, calls, elapsed = result
                    if not math.isclose(dist, expected, rel_tol=1e-9, abs_tol=1e-6):
                        raise AssertionError(f"Distance mismatch: {name}, {u}->{t}, {dist} != {expected}")
                    if repeat == 0:
                        path_length = sum(min(e["length"] for e in graph[a][b].values())
                                          for a, b in zip(path, path[1:]))
                        if path[0] != u or path[-1] != t or not math.isclose(path_length, dist, abs_tol=1e-6):
                            raise AssertionError(f"Invalid route: {name}, {u}->{t}")
                    record = dict(zip(fields, (repeat, bucket, query_id, u, t, name, expected, dist,
                                               ratio, visits, stale, scanned, calls, elapsed)))
                    writer.writerow(record)
                    rows.append(record)
                if index % 250 == 0:
                    stream.flush()
                    print(f"Repeat {repeat+1}/{REPEATS}: {index}/{len(order)} trips; elapsed {time.perf_counter()-begin:.1f}s", flush=True)
    frame = pd.DataFrame(rows)
    summary = (frame.groupby(["bucket", "configuration"], sort=False)
               .agg(median_time_ms=("runtime_ms", "median"),
                    p95_time_ms=("runtime_ms", lambda s: s.quantile(0.95)),
                    median_visits=("visits", "median"),
                    p95_visits=("visits", lambda s: s.quantile(0.95)),
                    median_heuristic_ratio=("start_heuristic_ratio", "median"),
                    p95_heuristic_ratio=("start_heuristic_ratio", lambda s: s.quantile(0.95)))
               .reset_index())
    summary.to_csv(OUT / "summary_results.csv", index=False)
    plot_all(summary)
    metadata["completed_query_runs"] = len(frame)
    metadata["query_campaign_seconds"] = time.perf_counter() - begin
    metadata["networkx_version"] = nx.__version__
    metadata["pandas_version"] = pd.__version__
    metadata["seaborn_version"] = sns.__version__
    metadata["matplotlib_version"] = matplotlib.__version__
    (OUT / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(summary.to_string(index=False), flush=True)
    print(f"Complete: {len(frame)} runs in {time.perf_counter()-begin:.1f}s", flush=True)


def plot_all(summary):
    plot_comparison(summary, "median_time_ms", "p95_time_ms", "Execution Time (ms)",
                    "Algorithm Execution Time", "alt_runtime_comparison.png")
    plot_comparison(summary, "median_visits", "p95_visits", "Recorded Visits",
                    "Recorded Visits", "alt_visits_comparison.png", fmt="%.0f")
    plot_comparison(summary, "median_heuristic_ratio", "p95_heuristic_ratio",
                    "Heuristic / Shortest Distance", "Heuristic Strength at Start",
                    "alt_heuristic_strength_comparison.png", fmt="%.2f")
if __name__ == "__main__":
    if "--plots-only" in sys.argv:
        plot_all(pd.read_csv(OUT / "summary_results.csv"))
    else:
        main()
