import math
import random

import networkx as nx
import pytest
from fastapi.testclient import TestClient
from src.api import ALGORITHMS, Location, RoutingService, app, load_service


@pytest.fixture(scope='module')
def service():
    return load_service()


@pytest.fixture
def client(service):
    # Inject the already-loaded graph; the lifespan loading path is tested separately.
    app.state.routing = service
    return TestClient(app)


def payload(algorithms=None):
    return {
        'start': {'lat': 39.1653, 'lon': -86.5264},
        'goal': {'lat': 39.170, 'lon': -86.51},
        'algorithms': algorithms or list(ALGORITHMS),
    }


def test_real_route_contract(client, service):
    response = client.post('/route', json=payload())
    assert response.status_code == 200
    data = response.json()
    expected = nx.shortest_path_length(service.graph, data['start']['node_id'], data['goal']['node_id'], weight='length')
    for result in data['results']:
        assert result['status'] == 'ok'
        assert result['distance_m'] == pytest.approx(expected)
        route = result['route_node_ids']
        assert route[0] == data['start']['node_id']
        assert route[-1] == data['goal']['node_id']
        assert sum(min(e['length'] for e in service.graph[u][v].values()) for u,v in zip(route,route[1:])) == pytest.approx(expected)
        assert result['route']['type'] == 'LineString'
        for lon,lat in result['route']['coordinates']:
            assert -87 < lon < -86 and 38 < lat < 40
        assert result['unique_explored_count'] == len(result['explored']['coordinates'])
        assert result['runtime_ms'] >= 0


def test_invalid_requests(client):
    for change in [ {'algorithms': ['unsupported']}, {'algorithms': []}, {'start': {'lat': 100, 'lon': 0}} ]:
        assert client.post('/route', json=payload() | change).status_code == 422
    assert client.post('/route', json=payload() | {'start': {'lat': 0, 'lon': 0}}).status_code == 422


def test_same_point(client):
    query = payload()
    query['goal'] = query['start']
    data = client.post('/route', json=query).json()
    for result in data['results']:
        assert result['status'] == 'ok'
        assert result['distance_m'] == 0
        assert len(result['route_node_ids']) == 1
        assert len(result['route']['coordinates']) == 2


@pytest.mark.parametrize('algorithm', ALGORITHMS.values())
def test_disconnected_and_zero_node(algorithm):
    graph = nx.MultiDiGraph()
    graph.add_node(0,x=0,y=0)
    graph.add_node(1,x=1,y=0)
    graph.add_node(2,x=2,y=0)
    graph.add_edge(1,0,length=1)
    distance,route,*_ = algorithm(graph,1,0)
    assert distance == 1 and route == [1,0]
    distance,route,*_ = algorithm(graph,0,2)
    assert math.isinf(distance) and route == []


def test_algorithm_distances_against_networkx(service):
    rng = random.Random(405)
    nodes = list(service.graph)
    for _ in range(20):
        start,goal = rng.sample(nodes,2)
        try:
            expected = nx.shortest_path_length(service.graph,start,goal,weight='length')
        except nx.NetworkXNoPath:
            expected = math.inf
        for name,algorithm in ALGORITHMS.items():
            distance,route,*_ = algorithm(service.graph,start,goal)
            assert distance == pytest.approx(expected), (name,start,goal)
            if route:
                assert route[0] == start and route[-1] == goal
                total = sum(min(e['length'] for e in service.graph[u][v].values()) for u,v in zip(route,route[1:]))
                assert total == pytest.approx(distance)


def test_health_and_cors(client):
    assert client.get('/health').json()['status'] == 'ok'
    response = client.options('/route', headers={
        'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': 'POST',
        'Access-Control-Request-Headers': 'content-type',
    })
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5173'
