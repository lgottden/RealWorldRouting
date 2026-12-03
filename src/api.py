"""Run from the repository root: python -m uvicorn src.api:app --reload."""
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from typing import Literal
import math
import pickle

import networkx as nx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pyproj import CRS, Transformer
from shapely import wkt

from .dijkstra import Dijkstra
from .a_star import A_Star, heuristic_scale
from .bidirectional_dijkstra import Bidi_Dijkstra
from .alt import ALT


ALGORITHMS = {
    "dijkstra": Dijkstra,
    "a_star": A_Star,
    "bidirectional_dijkstra": Bidi_Dijkstra,
}
DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "bloomington.graphml"
LANDMARK_PATH = DATA_PATH.with_name("landmark_distance.pkl")


def run_alt(graph, start, goal, *, landmarks):

    return ALT(graph, start, goal, landmarks)[:5]


def validate_landmarks(graph, landmarks):
    if not isinstance(landmarks, dict) or set(graph) - landmarks.keys():
        raise ValueError("ALT landmark data must cover every graph node.")
    widths = {len(landmarks[node]) for node in graph}
    if len(widths) != 1 or not widths or next(iter(widths)) < 1:
        raise ValueError("ALT landmark vectors must have the same nonzero length.")
    for node in graph:
        for value in landmarks[node]:
            if math.isnan(value) or value < 0:
                raise ValueError("ALT landmark distances must be nonnegative numbers or infinity.")

    for u, v, edge in graph.edges(data=True):
        for d_u, d_v in zip(landmarks[u], landmarks[v]):
            if math.isfinite(d_v) and (
                not math.isfinite(d_u) or 0.995 * (d_u - d_v) > edge["length"] + 1e-6
            ):
                raise ValueError("ALT landmark distances do not match the road graph.")
    return next(iter(widths))


class Location(BaseModel):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)


class RouteRequest(BaseModel):
    start: Location
    goal: Location
    include_search_steps: bool = False
    algorithms: list[Literal["dijkstra", "a_star", "bidirectional_dijkstra", "alt"]] = Field(
        default_factory=lambda: ["dijkstra"], min_length=1, max_length=4
    )


class RoutingService:
    def __init__(self, graph, landmarks=None):
        self.graph = graph

        self.astar_scale = heuristic_scale(graph)
        self.algorithms = dict(ALGORITHMS)
        self.algorithms["a_star"] = partial(A_Star, scale=self.astar_scale)
        self.landmark_count = 0
        if landmarks is not None:
            self.landmark_count = validate_landmarks(graph, landmarks)
            self.algorithms["alt"] = partial(run_alt, landmarks=landmarks)
        crs = CRS.from_user_input(graph.graph["crs"])
        if not crs.is_projected or any(a.unit_name != "metre" for a in crs.axis_info):
            raise ValueError("The algorithms require a graph projected in metres.")
        self.to_map = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        self.to_graph = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
        self.nodes = list(graph.nodes)
        self.positions = [(float(graph.nodes[n]["x"]), float(graph.nodes[n]["y"])) for n in self.nodes]
        self.map_positions = dict(zip(self.nodes, [self.to_map.transform(x,y) for x,y in self.positions]))

    def nearest(self, location):
        x,y = self.to_graph.transform(location.lon, location.lat)
        index = min(range(len(self.nodes)), key=lambda i: (self.positions[i][0]-x)**2 + (self.positions[i][1]-y)**2)
        offset = math.hypot(self.positions[index][0]-x, self.positions[index][1]-y)
        if not math.isfinite(offset) or offset > 2000:
            raise HTTPException(422, "Select locations within 2 km of the Bloomington road network.")
        node = self.nodes[index]
        lon,lat = self.map_positions[node]
        return node, {"node_id": node, "lat": lat, "lon": lon, "snap_distance_m": offset}

    def route_geometry(self, route):
        coordinates = []
        for u,v in zip(route,route[1:]):
            edge = min(self.graph[u][v].values(), key=lambda e: e["length"])
            geometry = edge.get("geometry")
            points = list(wkt.loads(geometry).coords) if geometry else [
                (self.graph.nodes[u]["x"],self.graph.nodes[u]["y"]),
                (self.graph.nodes[v]["x"],self.graph.nodes[v]["y"]),
            ]
            origin = self.graph.nodes[u]
            if math.dist(points[-1], (origin["x"], origin["y"])) < math.dist(points[0], (origin["x"], origin["y"])):
                points.reverse()
            converted = [list(self.to_map.transform(x,y)) for x,y in points]
            coordinates.extend(converted if not coordinates else converted[1:])
        if len(route) == 1:
            coordinates = [list(self.map_positions[route[0]])] * 2
        return {"type": "LineString", "coordinates": coordinates}

    def run(self, query):
        start, start_info = self.nearest(query.start)
        goal, goal_info = self.nearest(query.goal)
        if any(name not in self.algorithms for name in query.algorithms):
            raise HTTPException(422, "The requested algorithm is not loaded for this graph.")
        results = []
        for name in dict.fromkeys(query.algorithms):
            distance, route, count, explored, elapsed = self.algorithms[name](self.graph, start, goal)
            reachable = math.isfinite(distance)
            unique_nodes = list(dict.fromkeys(explored))
            result = {
                "algorithm": name, "status": "ok" if reachable else "no_route",
                "distance_m": distance if reachable else None,
                "runtime_ms": elapsed * 1000,
                "explored_count": count,
                "unique_explored_count": len(set(explored)),
                "route_node_ids": route,
                "route": self.route_geometry(route),
                "explored": {"type": "MultiPoint", "coordinates": [list(self.map_positions[n]) for n in unique_nodes]},
            }
            if query.include_search_steps:

                indices = {node: index for index, node in enumerate(unique_nodes)}
                result["search_steps"] = [indices[node] for node in explored]
            results.append(result)
        return {"start": start_info, "goal": goal_info, "results": results}


def load_service(path=DATA_PATH, landmark_path=LANDMARK_PATH):

    graph = nx.read_graphml(path, node_type=int, force_multigraph=True)
    for _,data in graph.nodes(data=True):
        data["x"],data["y"] = float(data["x"]),float(data["y"])
    for _,_,data in graph.edges(data=True):
        data["length"] = float(data["length"])
        if not math.isfinite(data["length"]) or data["length"] < 0:
            raise ValueError("Road lengths must be finite and nonnegative.")
    landmarks = None
    if landmark_path is not None:

        with Path(landmark_path).open("rb") as stream:
            landmarks = pickle.load(stream)
    return RoutingService(graph, landmarks=landmarks)


@asynccontextmanager
async def lifespan(app):
    app.state.routing = load_service()
    yield


app = FastAPI(title="Bloomington Routing API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "https://real-world-routing.vercel.app",
    ],
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
)


@app.get("/health")
def health(request: Request):
    service = request.app.state.routing
    return {"status": "ok", "nodes": len(service.graph), "algorithms": list(service.algorithms), "astar_heuristic_scale": service.astar_scale, "landmark_count": service.landmark_count}


@app.post("/route")
def route(query: RouteRequest, request: Request):
    return request.app.state.routing.run(query)
