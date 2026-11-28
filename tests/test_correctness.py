"""Independent distance/route checks, including a regression for unsafe A*."""
import itertools
import math
import random

import networkx as nx
import pytest

from src.api import ALGORITHMS, load_service


def expected_distance(graph, start, goal, method="bellman-ford"):
    try:
        return nx.shortest_path_length(graph, start, goal, weight="length", method=method)
    except nx.NetworkXNoPath:
        return math.inf


def check_route(graph, start, goal, algorithm, expected=None):
    if expected is None:
        expected = expected_distance(graph, start, goal)
    actual, path, count, explored, elapsed = algorithm(graph, start, goal)
    assert actual == pytest.approx(expected, rel=1e-9, abs=1e-7), (algorithm.__name__, start, goal, actual, expected)
    assert count == len(explored)
    assert elapsed >= 0 and all(node in graph for node in explored)
    if math.isinf(expected):
        assert path == []
    else:
        assert path[0] == start and path[-1] == goal
        assert all(graph.has_edge(u,v) for u,v in zip(path,path[1:]))
        length = sum(min(edge["length"] for edge in graph[u][v].values()) for u,v in zip(path,path[1:]))
        assert length == pytest.approx(actual, rel=1e-9, abs=1e-7)


@pytest.mark.parametrize("algorithm", ALGORITHMS.values(), ids=ALGORITHMS.keys())
def test_heuristic_overestimate_regression(algorithm):
    # A valid two-edge route costs 2. An unsafe geometric heuristic returns 10.
    graph = nx.MultiDiGraph()
    graph.add_node(0, x=0, y=0)
    graph.add_node(1, x=100, y=0)
    graph.add_node(2, x=1, y=0)
    graph.add_edge(0,2,length=10)
    graph.add_edge(0,1,length=1)
    graph.add_edge(1,2,length=1)
    check_route(graph,0,2,algorithm)


@pytest.mark.parametrize("seed", range(10))
def test_all_pairs_small_directed_graphs(seed):
    rng = random.Random(seed)
    graph = nx.MultiDiGraph()
    for node in range(7):
        graph.add_node(node,x=rng.uniform(-100,100),y=rng.uniform(-100,100))
    for u,v in itertools.permutations(graph,2):
        if rng.random() < 0.22:
            graph.add_edge(u,v,length=rng.randint(0,20))
            if rng.random() < 0.3:
                graph.add_edge(u,v,length=rng.randint(0,20))
    for start,goal in itertools.product(graph, repeat=2):
        for algorithm in ALGORITHMS.values():
            check_route(graph,start,goal,algorithm)


@pytest.fixture(scope="module")
def service():
    return load_service()


def test_road_heuristic_bound_for_every_edge(service):
    # Sufficient for consistency for every target, using the triangle inequality.
    from src.a_star import heuristic_scale, distance
    scale = heuristic_scale(service.graph)
    assert scale == service.astar_scale
    assert 0 <= scale <= 1
    for u,v,edge in service.graph.edges(data=True):
        assert scale * distance(service.graph.nodes[u],service.graph.nodes[v]) <= edge["length"] + 1e-8


def test_100_real_road_queries(service):
    rng = random.Random(2026)
    nodes = list(service.graph)
    for _ in range(100):
        start,goal = rng.sample(nodes,2)
        expected = expected_distance(service.graph, start, goal, method="dijkstra")
        for algorithm in ALGORITHMS.values():
            check_route(service.graph,start,goal,algorithm,expected=expected)
