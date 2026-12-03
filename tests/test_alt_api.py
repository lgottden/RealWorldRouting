import math
import random

import networkx as nx
import pytest
from fastapi.testclient import TestClient

from src.api import Location, RouteRequest, RoutingService, app, load_service


@pytest.fixture(scope='module')
def service():
    return load_service()


def query_for(service, start, goal, algorithms):
    def location(node):
        lon,lat = service.map_positions[node]
        return Location(lat=lat,lon=lon)
    return RouteRequest(start=location(start),goal=location(goal),algorithms=algorithms,include_search_steps=True)


def assert_route(service, start, goal, result, expected):
    assert result['distance_m'] == pytest.approx(expected,rel=1e-9,abs=1e-6)
    assert result['status'] == 'ok'
    path = result['route_node_ids']
    assert path[0] == start and path[-1] == goal
    assert sum(min(e['length'] for e in service.graph[u][v].values()) for u,v in zip(path,path[1:])) == pytest.approx(expected)
    assert len(result['search_steps']) == result['explored_count']
    assert all(0 <= index < len(result['explored']['coordinates']) for index in result['search_steps'])
    assert result['runtime_ms'] >= 0


def test_all_four_algorithms_over_http_with_replay(service):
    app.state.routing = service
    client = TestClient(app)
    health = client.get('/health').json()
    assert health['algorithms'] == ['dijkstra','a_star','bidirectional_dijkstra','alt']
    assert health['landmark_count'] == 2
    response = client.post('/route',json={
        'start':{'lat':39.1653,'lon':-86.5264},
        'goal':{'lat':39.17,'lon':-86.51},
        'algorithms':health['algorithms'], 'include_search_steps':True,
    })
    assert response.status_code == 200
    data = response.json()
    start,goal = data['start']['node_id'],data['goal']['node_id']
    expected = nx.shortest_path_length(service.graph,start,goal,weight='length')
    assert len(data['results']) == 4
    for result in data['results']:
        assert_route(service,start,goal,result,expected)
    assert client.post('/route',json={
        'start':{'lat':39.1653,'lon':-86.5264},
        'goal':{'lat':39.17,'lon':-86.51},
        'algorithms':['dijkstra','a_star','bidirectional_dijkstra','alt','alt'],
    }).status_code == 422


def test_alt_against_networkx_for_50_road_queries(service):
    rng = random.Random(4054)
    nodes = list(service.graph)
    for _ in range(50):
        start,goal = rng.sample(nodes,2)
        result = service.run(query_for(service,start,goal,['alt']))['results'][0]
        try:
            expected = nx.shortest_path_length(service.graph,start,goal,weight='length')
        except nx.NetworkXNoPath:
            assert result['status'] == 'no_route' and result['distance_m'] is None
            assert result['route_node_ids'] == []
        else:
            assert_route(service,start,goal,result,expected)


@pytest.mark.parametrize('goal',[0,2])
def test_alt_same_node_and_unreachable_goal(goal):
    graph = nx.MultiDiGraph(crs='EPSG:32616')
    for node in range(3):
        graph.add_node(node,x=500000+node*10,y=4335000)
    graph.add_edge(0,1,length=5)
    service = RoutingService(graph,landmarks={0:[5],1:[0],2:[math.inf]})
    result = service.run(query_for(service,0,goal,['alt']))['results'][0]
    if goal == 0:
        assert result['distance_m'] == 0 and result['route_node_ids'] == [0]
        assert result['search_steps'] == [0]
    else:
        assert result['status'] == 'no_route' and result['distance_m'] is None
        assert result['route_node_ids'] == []
        assert len(result['search_steps']) == result['explored_count']


def test_reject_missing_or_inconsistent_landmark_data():
    graph = nx.MultiDiGraph(crs='EPSG:32616')
    graph.add_node(0,x=500000,y=4335000)
    graph.add_node(1,x=500010,y=4335000)
    graph.add_edge(0,1,length=5)
    with pytest.raises(ValueError,match='cover every graph node'):
        RoutingService(graph,landmarks={0:[0]})
    with pytest.raises(ValueError,match='do not match'):
        RoutingService(graph,landmarks={0:[100],1:[0]})
