import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import './style.css';

const map = L.map('map').setView([39.1653, -86.5264], 13);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
  attribution: '&copy; OpenStreetMap contributors',
}).addTo(map);

const api = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
const colors = { dijkstra: '#2563eb', a_star: '#be185d', bidirectional_dijkstra: '#047857' };
const labels = { dijkstra: 'Dijkstra', a_star: 'A*', bidirectional_dijkstra: 'Bidirectional Dijkstra' };
const points = L.layerGroup().addTo(map);
const routes = L.layerGroup().addTo(map);
const status = document.querySelector('#status');
const results = document.querySelector('#results');
const run = document.querySelector('#run');
let selected = [];
let pending = null;
let generation = 0;

function reset() {
  generation++;
  pending?.abort();
  pending = null;
  selected = [];
  points.clearLayers();
  routes.clearLayers();
  results.replaceChildren();
  run.disabled = true;
  status.textContent = 'Select a starting point.';
}

document.querySelector('#reset').addEventListener('click', reset);
map.on('click', ({ latlng }) => {
  if (pending) return;
  if (selected.length === 2) reset();
  selected.push({ lat: latlng.lat, lon: latlng.lng });
  L.circleMarker(latlng, { radius: 8, color: selected.length === 1 ? '#111827' : '#dc2626', fillOpacity: 1 })
    .addTo(points).bindTooltip(selected.length === 1 ? 'Start' : 'Destination');
  run.disabled = selected.length !== 2;
  status.textContent = selected.length === 1 ? 'Select a destination.' : 'Ready to find a route.';
});

run.addEventListener('click', async () => {
  const value = document.querySelector('#algorithm').value;
  const algorithms = value === 'all' ? Object.keys(colors) : [value];
  const requestGeneration = ++generation;
  pending = new AbortController();
  run.disabled = true;
  routes.clearLayers();
  results.replaceChildren();
  status.textContent = 'Finding routes…';
  try {
    const response = await fetch(`${api}/route`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: pending.signal,
      body: JSON.stringify({ start: selected[0], goal: selected[1], algorithms }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The API could not process these locations.');
    if (requestGeneration !== generation) return;
    const bounds = L.latLngBounds([]);
    for (const result of data.results) {
      const color = colors[result.algorithm];
      const summary = document.createElement('p');
      summary.style.borderLeft = `4px solid ${color}`;
      summary.style.paddingLeft = '8px';
      summary.textContent = result.status === 'ok'
        ? `${labels[result.algorithm]}: ${(result.distance_m / 1000).toFixed(2)} km · ${result.runtime_ms.toFixed(2)} ms · ${result.unique_explored_count} unique nodes (${result.explored_count} queue pops)`
        : `${labels[result.algorithm]}: No directed road route found.`;
      results.append(summary);
      L.geoJSON(result.explored, {
        pointToLayer: (_, latlng) => L.circleMarker(latlng, { radius: 2, color, weight: 0, fillOpacity: 0.25 }),
      }).addTo(routes);
      if (result.status === 'ok') {
        const line = L.geoJSON(result.route, { style: { color, weight: 4, opacity: 0.8 } }).addTo(routes);
        bounds.extend(line.getBounds());
      }
    }
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.15));
    status.textContent = `Done. Points snapped ${data.start.snap_distance_m.toFixed(0)} m and ${data.goal.snap_distance_m.toFixed(0)} m to roads. Click the map to begin another trip.`;
  } catch (error) {
    if (requestGeneration !== generation || error.name === 'AbortError') return;
    status.textContent = error instanceof TypeError ? `Cannot reach the routing API at ${api}. Start the Python server and try again.` : error.message;
  } finally {
    if (requestGeneration === generation) {
      pending = null;
      run.disabled = selected.length !== 2;
    }
  }
});
