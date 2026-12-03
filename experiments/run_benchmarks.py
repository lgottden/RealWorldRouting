import os
import sys
import json
import pickle
import pandas as pd
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

from src.dijkstra import Dijkstra
from src.bidirectional_dijkstra import Bidi_Dijkstra
from src.a_star import A_Star
from src.alt import ALT

def main():
    with open(f"{root}/data/bloomington.pkl", "rb") as f:
        graph = pickle.load(f)

    landmark_path = f"{root}/data/landmark_distance.pkl"
    with open(landmark_path, "rb") as f:
        landmarks = pickle.load(f)

    storage_mb = os.path.getsize(landmark_path) / (1024 * 1024)
    print(f"ALT Landmark Storage Size: {storage_mb:.2f} MB")
        
    with open(f"{root}/tests/test_queries.json", "r") as f:
        queries = json.load(f)

    algorithms = {
        "Dijkstra": Dijkstra,
        "Bidirectional Dijkstra": Bidi_Dijkstra,
        "A*": A_Star,
        "ALT": lambda g, u, v: ALT(g, u, v, landmarks)[:5],
    }

    sample_u, sample_v, _ = queries["short"][0]
    for algo_fn in algorithms.values():
        algo_fn(graph, sample_u, sample_v)

    records = []
    total_queries = sum(len(pairs) for pairs in queries.values())
    print(f"Starting benchmark across {total_queries} queries and {len(algorithms)} algorithms...")

    for bucket in ["short", "medium", "long"]:
        pairs = queries[bucket]
        print(f"Running {bucket} trips ({len(pairs)} pairs)...")
        
        for query_id, (u, v, expected_dist) in enumerate(pairs):
            for algo_name, algo_fn in algorithms.items():
                dist, route, num_explored, order, elapsed_sec = algo_fn(graph, u, v)
                
                records.append({
                    "bucket": bucket,
                    "query_id": query_id,
                    "start": u,
                    "goal": v,
                    "algorithm": algo_name,
                    "route_distance_m": dist,
                    "vertices_expanded": num_explored,
                    "execution_time_ms": elapsed_sec * 1000.0
                })

    df = pd.DataFrame(records)

    summary = (
        df.groupby(["bucket", "algorithm"], sort=False)
        .agg(
            median_time_ms=("execution_time_ms", "median"),
            p95_time_ms=("execution_time_ms", lambda x: x.quantile(0.95)),
            median_vertices=("vertices_expanded", "median"),
            p95_vertices=("vertices_expanded", lambda x: x.quantile(0.95)),
            median_dist_m=("route_distance_m", "median")
        )
        .reset_index()
    )

    df.to_csv(f"{root}/experiments/raw_benchmark_results.csv", index=False)
    summary.to_csv(f"{root}/experiments/summary_benchmark_results.csv", index=False)
    
    print("\n=== BENCHMARK SUMMARY (Median & 95th Percentile) ===")
    print(summary.to_string(index=False))

if __name__ == "__main__":
    main()
