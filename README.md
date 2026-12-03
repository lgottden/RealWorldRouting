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

You can also search for a start or end address in the side panel. Submit a search, then
choose a match to place or move that marker. Search results are restricted to the outlined
Bloomington area; points selected by clicking or dragging obey the same boundary. Address
search uses the public [Photon demo service](https://github.com/komoot/photon#demo-server),
which permits reasonable project use but does not guarantee availability. The app only
searches when you submit a query, not on every keystroke. To use another Photon-compatible
geocoder, set `VITE_GEOCODER_URL` in `frontend/.env.local` before starting Vite.

The API loads `data/bloomington.graphml` once at startup, independently of the shell's
working directory. OSMnx is only needed to regenerate the dataset with `data/read_map.py`;
it is not needed to serve existing GraphML or run the algorithms.

### API contract

All four algorithms are available: `dijkstra`, `a_star`, `bidirectional_dijkstra`, and
`alt`. The API loads `data/landmark_distance.pkl` once at startup for ALT and validates
it against the road graph. Regenerate the landmark data if that graph changes. ALT uses
the same route, runtime, explored-node, and optional replay fields as the other algorithms.

- `GET /health`: graph node count and available algorithms.
- `POST /route`: coordinates and one or more algorithms.
- `GET /docs`: interactive request/response documentation.

Example request to `http://127.0.0.1:8000/route`:

```json
{
  "start": {"lat": 39.1653, "lon": -86.5264},
  "goal": {"lat": 39.1700, "lon": -86.5100},
  "algorithms": ["dijkstra", "a_star", "bidirectional_dijkstra", "alt"]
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

The tests check API responses, route correctness against NetworkX, coordinate conversion,
and edge cases such as unreachable destinations and identical start/end points.

### Project status and remaining work

- [x] Implement ALT and expose it through the API and frontend, using precomputed landmark distances.
- [x] Add start/end address search and keep searched, clicked, and dragged points within the outlined area.
- [x] Benchmark all four algorithms on the current Bloomington query set (500 short, 500 medium,
  and 500 long trips); results and charts are in `experiments/` and `report/figures/`.
- [ ] Record examined edges in each algorithm and add edge counts and visualization. The current
  interface records explored nodes only.
- [ ] Finish the remaining frontend presentation.
- [ ] Confirm the road graph's drivable-road filtering and suitability for the evaluation with
  the data/validation owner.
- [ ] Agree on the final evaluation dataset, then run and report the final benchmark campaign
  on that dataset. The current results cover Bloomington only.
