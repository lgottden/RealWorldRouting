import json
import pickle
import random
import networkx as nx
from pathlib import Path

root = Path(__file__).resolve().parent.parent

with open(f"{root}/data/bloomington.pkl", "rb") as f:
    graph = pickle.load(f)

largest_scc = max(nx.strongly_connected_components(graph), key=len)
nodes = sorted(list(largest_scc))

random.seed(1234)
queries = {"short": [], "medium": [], "long": []}
target_per_bucket = 500

while any(len(v) < target_per_bucket for v in queries.values()):
    u, v = random.sample(nodes, 2)
    dist = nx.shortest_path_length(graph, u, v, weight="length")
    
    if dist < 2000 and len(queries["short"]) < target_per_bucket:
        queries["short"].append((u, v, dist))
    elif 2000 <= dist < 6000 and len(queries["medium"]) < target_per_bucket:
        queries["medium"].append((u, v, dist))
    elif dist >= 6000 and len(queries["long"]) < target_per_bucket:
        queries["long"].append((u, v, dist))

with open(f"{root}/tests/test_queries.json", "w") as f:
    json.dump(queries, f, indent=2)
