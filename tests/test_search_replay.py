import networkx as nx
from src.api import Location, RouteRequest, RoutingService


def test_search_steps_preserve_repeated_visits_and_coordinate_order():
    graph = nx.MultiDiGraph(crs='EPSG:32616')
    for node in range(4):
        graph.add_node(node, x=500000 + node * 100, y=4335000)
    for u,v,length in [(0,1,10), (0,2,1), (2,1,1), (1,3,100)]:
        graph.add_edge(u,v,length=length)
    service = RoutingService(graph)
    def location(node):
        lon,lat = service.map_positions[node]
        return Location(lat=lat,lon=lon)
    query = RouteRequest(start=location(0),goal=location(3),algorithms=['dijkstra'],include_search_steps=True)
    result = service.run(query)['results'][0]
    points = result['explored']['coordinates']
    assert result['search_steps'] == [0,1,2,2,3]
    assert len(result['search_steps']) == result['explored_count']
    assert [points[index] for index in result['search_steps']] == [list(service.map_positions[n]) for n in [0,2,1,1,3]]
    assert result['unique_explored_count'] == 4
    query.include_search_steps = False
    without_replay = service.run(query)['results'][0]
    assert 'search_steps' not in without_replay
    for field in ['route','distance_m','explored','explored_count']:
        assert without_replay[field] == result[field]
