# Real-World Routing on Road Networks

A comparison of Dijkstra, bidirectional Dijkstra, A* with straight-line distance, and ALT (A* with precomputed landmark distances) on real OpenStreetMap road networks to show how modern routing algorithms shrink the search space and enable millisecond‑fast navigation.

## Team Members

**Xander Minch**  
IU Email: aledminc@iu.edu  
GitHub Username: `aledminc`  
Role: Project Manager & General Engineer

**Lucas Gottdenker**  
IU Email: lgottden@iu.edu  
GitHub Username: `lgottden`  
Role: Data/Validation Engineer

**Andrew Buswell**  
IU Email: abuswell@iu.edu  
GitHub Username: `abuswell`  
Role: Back-End Developer

**Jonathan Vidal**  
IU Email: jwvidal@iu.edu  
GitHub Username: `jwvidal`  
Role: Front-End Developer

**Alan Dockemeyer**  
IU Email: aldock@iu.edu  
GitHub Username: `aldock`  
Role: Integration Engineer

## Project Structure

```
real-world-routing/
├── README.md          # title, description, team, how to run
├── src/               # your algorithm implementations
├── data/              # small datasets, or scripts to download large ones
├── tests/             # correctness tests (compare against brute force)
├── experiments/       # benchmark scripts and raw results
├── references/        # papers and additional resources
└── report/            # proposal, final report, figures, meeting log
```

## How to Run

Use Python 3.11+ and Node.js 22.12+ (or 20.19+) for the current Vite version.

From the repository root, start the API:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn src.api:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, start the map:

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open http://127.0.0.1:5173. Click the map once for the start, once for the destination,
select one or more algorithms, and click **Run**. The map shows the
road route and explored nodes; the panel reports distance, algorithm runtime, unique
nodes, and recorded visits. Click **Reset** to clear the trip; drag either marker to change an endpoint.

The API loads `data/bloomington.graphml` once at startup, independently of the shell's
working directory. OSMnx is only needed to regenerate the dataset with `data/read_map.py`;
it is not needed to serve existing GraphML or run the algorithms.

### API contract

- `GET /health`: graph node count and available algorithms.
- `POST /route`: coordinates and one or more algorithms.
- `GET /docs`: interactive request/response documentation.

Example request to `http://127.0.0.1:8000/route`:

```json
{
  "start": {"lat": 39.1653, "lon": -86.5264},
  "goal": {"lat": 39.1700, "lon": -86.5100},
  "algorithms": ["dijkstra", "a_star", "bidirectional_dijkstra"]
}
```

The response includes snapped start/goal node IDs and coordinates, snap offsets in meters,
and a `results` array. Each result contains `algorithm`, `status`, `distance_m`,
`runtime_ms`, `explored_count`, `unique_explored_count`, `route_node_ids`, a GeoJSON
`route` LineString, and an `explored` MultiPoint. GeoJSON uses **[longitude, latitude]**;
request locations use named `lat` and `lon` fields. Road geometry follows the shortest
parallel edge, including its intermediate shape points. Same-node trips have distance zero.
Unreachable destinations return `status: "no_route"`, `distance_m: null`, and an empty
route. Malformed requests, unsupported algorithms, and points more than 2 km from the
network return HTTP 422.

`runtime_ms` is the algorithm's reported runtime and excludes graph loading, snapping,
serialization, and network transfer. `explored_count` is the algorithm's recorded visit count, which can include duplicates.
A* skips stale queue entries before recording visits; the other algorithms may record
them. `unique_explored_count` deduplicates the recorded nodes.
These counts should not be described as settled vertices without further instrumentation.

For a different API address, set `VITE_API_URL` in `frontend/.env.local` before running
Vite. The API allows frontend origins `http://localhost:5173` and
`http://127.0.0.1:5173`. Other frontend ports require updating the CORS configuration.

### Validation

```bash
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
cd frontend
npm run build
```

The tests cover real-map API responses, coordinate conversion, route length/edge validity,
invalid inputs, no-route and same-node cases, CORS, and a deterministic sample of 20
road-network queries compared with NetworkX.

The additional correctness suite (`tests/test_integration_correctness.py`) checks an A* overestimate
regression, all 49 ordered start/goal pairs on each of 10 generated seven-node directed
multigraphs, 100 additional deterministic real-road queries, and the safe heuristic bound
on every road edge. It checks distances using NetworkX Bellman-Ford on the small graphs and NetworkX
Dijkstra on the road network, plus route endpoints, directed edges, and sums of minimum
parallel-edge lengths. Equal-cost
routes may use different nodes, so tests compare optimal distance rather than identical paths.

Run only the correctness suite with:

```bash
python -m pytest tests/test_integration_correctness.py -v
```

A* retains the upstream conservative `0.995` geometric estimate and applies an additional
graph-derived scale: the minimum of `1` and `edge_length / estimated_edge_distance`
across all nonzero-distance edges, with a
small downward rounding margin. This guarantees the edge bound used by the triangle
inequality to establish consistency, assuming finite coordinates and nonnegative lengths.
The API computes this factor once at startup. Recompute it if the graph changes.
`GET /health` reports the factor as `astar_heuristic_scale`. This preprocessing is excluded
from the reported A* query time.

These checks provide evidence and test the heuristic condition; they do not prove every
part of the application bug-free or certify the map's real-world accuracy. The full
experiment dataset and correctness campaign remain separate team work.

### Remaining project work

- ALT has not yet been implemented and is not advertised by the API.
- The algorithm interface currently returns explored nodes, but not examined edges;
  edge visualization and edge counts need backend instrumentation.
- Address search/geocoding and the full frontend presentation remain to be added.
- The existing dataset is consumed as provided. Its drivable-road filtering and
  suitability for the evaluation should be confirmed by the data/validation owner.
- The complete algorithm suite still needs the full evaluation dataset and benchmark campaign.
