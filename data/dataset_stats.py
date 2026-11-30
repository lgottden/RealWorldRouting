import pickle
import json
import os
import datetime
import networkx as nx
from pathlib import Path

root = Path(__file__).resolve().parent.parent

with open(f"{root}/data/bloomington.pkl", "rb") as f:
    G = pickle.load(f)

with open(f"{root}/tests/test_queries.json", "r") as f:
    Q = json.load(f)

largest_scc = max(nx.strongly_connected_components(G), key=len)
file_date = datetime.datetime.fromtimestamp(os.path.getmtime(f"{root}/data/bloomington.pkl")).strftime("%Y-%m-%d")

lines = [
    "# Bloomington Road Network & Query Dataset Metadata",
    f"- **Extraction / File Date:** {G.graph.get('created_date', file_date)}",
    f"- **Coordinate Reference System (CRS):** {G.graph.get('crs')}",
    f"- **Total Vertices (|V|):** {G.number_of_nodes():,}",
    f"- **Total Directed Edges (|E|):** {G.number_of_edges():,}",
    f"- **Largest Strongly Connected Component:** {len(largest_scc):,} vertices ({len(largest_scc)/G.number_of_nodes():.1%})",
    "",
    "## Reproducible Query Set Breakdown",
]

for bucket, pairs in Q.items():
    dists = [x[2] for x in pairs]
    lines.append(
        f"- **{bucket.capitalize()} Trips:** {len(pairs)} pairs (range: {min(dists):.1f} m - {max(dists):.1f} m)"
    )

report_text = "\n".join(lines)
print(report_text)

out_path = root / "report" / "dataset_stats.md"
out_path.write_text(report_text)
