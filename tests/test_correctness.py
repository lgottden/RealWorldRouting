import sys
import json
import pytest
import pickle
import math
import networkx as nx
from pathlib import Path

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

from src.a_star import A_Star
from src.bidirectional_dijkstra import Bidi_Dijkstra
from src.dijkstra import Dijkstra
from src.alt import ALT

@pytest.fixture(scope="module")
def graph():
    with open(f"{root}/data/bloomington.pkl", "rb") as f:
        return pickle.load(f)

@pytest.fixture(scope="module")
def landmarks():
    with open(f"{root}/data/landmark_distance.pkl", "rb") as f:
        return pickle.load(f)

@pytest.fixture(scope="module")
def algorithms(landmarks):
    def run_alt(g, start, goal):
        return ALT(g, start, goal, landmarks)[:5]

    run_alt.__name__ = "ALT"
    return [Dijkstra, Bidi_Dijkstra, A_Star, run_alt]

def load_pairs(per_bucket=20):
    with open(f"{root}/tests/test_queries.json", "r") as f:
        data = json.load(f)

    pairs = []
    for bucket in ["short", "medium", "long"]:
        for u, v, _ in data[bucket][:per_bucket]:
            pairs.append((u, v))

    return pairs

SAMPLE_PAIRS = load_pairs(per_bucket=20)

@pytest.mark.parametrize("start,goal", SAMPLE_PAIRS)
def test_shortest_path_accuracy(graph, algorithms, start, goal):
    expected_dist = nx.shortest_path_length(graph, start, goal, weight="length")
    
    for algo in algorithms:
        dist, route, num_explored, order, elapsed = algo(graph, start, goal)

        assert math.isclose(dist, expected_dist, rel_tol=1e-6), (
            f"{algo.__name__} returned {dist}, expected {expected_dist}"
        )

        assert route[0] == start
        assert route[-1] == goal

        assert num_explored == len(order)
        assert num_explored >= len(route)
        assert elapsed >= 0.0

        reconstructed_dist = 0.0
        for u, v in zip(route[:-1], route[1:]):
            assert graph.has_edge(u, v), f"Invalid edge ({u}, {v}) in {algo.__name__} route"
            min_edge_len = min(edge["length"] for edge in graph.get_edge_data(u, v).values())
            reconstructed_dist += min_edge_len

        assert math.isclose(reconstructed_dist, dist, rel_tol=1e-6)

@pytest.mark.parametrize("start,goal", SAMPLE_PAIRS[-10:])
def test_cross_algorithm_consistency(graph, landmarks, start, goal):
    d_dist, _, d_explored, _, _ = Dijkstra(graph, start, goal)
    b_dist, _, b_explored, _, _ = Bidi_Dijkstra(graph, start, goal)
    a_dist, _, a_explored, _, _ = A_Star(graph, start, goal)
    alt_dist, _, alt_explored, _, _ = ALT(graph, start, goal, landmarks)[:5]

    assert math.isclose(d_dist, b_dist, rel_tol=1e-6)
    assert math.isclose(d_dist, a_dist, rel_tol=1e-6)
    assert math.isclose(d_dist, alt_dist, rel_tol=1e-6)

    assert a_explored <= d_explored, f"A* ({a_explored}) explored more nodes than Dijkstra ({d_explored})"
    assert b_explored <= d_explored, f"Bidi ({b_explored}) explored more nodes than Dijkstra ({d_explored})"
    assert alt_explored <= d_explored, f"ALT ({alt_explored}) explored more nodes than Dijkstra ({d_explored})"

def test_same_start_and_goal(graph, algorithms):
    node = SAMPLE_PAIRS[0][0]
    for algo in algorithms:
        dist, route, num_explored, order, elapsed = algo(graph, node, node)

        assert dist == 0
        assert num_explored >= 1
        assert elapsed >= 0.0

def test_invalid_nodes_raise_value_error(graph, algorithms):
    valid_node = SAMPLE_PAIRS[0][0]
    fake_node = -999999999

    for algo in algorithms:
        with pytest.raises(ValueError):
            algo(graph, fake_node, valid_node)

        with pytest.raises(ValueError):
            algo(graph, valid_node, fake_node)

def test_unreachable_goal(graph, algorithms):
    sccs = list(nx.strongly_connected_components(graph))
    if len(sccs) < 2:
        pytest.skip("Graph is fully strongly connected, no unreachable pairs exist.")

    largest_scc = max(sccs, key=len)
    other_scc = next(c for c in sccs if c != largest_scc)

    u = next(iter(largest_scc))
    v = next(iter(other_scc))

    if nx.has_path(graph, u, v):
        u, v = v, u
    if nx.has_path(graph, u, v):
        pytest.skip("Could not isolate an unreachable pair.")

    for algo in algorithms:
        dist, route, num_explored, order, elapsed = algo(graph, u, v)
        assert math.isinf(dist)
        assert route == []
