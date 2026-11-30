import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import './style.css';

// Explicit icons avoid Leaflet's automatic image-path detection in bundled builds.
const markerStyle = L.icon({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  tooltipAnchor: [16, -28],
  shadowSize: [41, 41],
});

// all route algo and colors subject to change
const ALGORITHMS = [
  { id: 'dijkstra', label: 'Dijkstra', color: '#e41a1c', available: true},
  { id: 'bidirectional', label: 'Bidirectional Dijkstra', color:'#377eb8', available: true},
  { id: 'astar', label: 'A*', color: '#4daf4a',available: true},
  { id: 'alt', label: 'ALT', color: '#984ea3', available: false},
];

const API_URL = (import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')).trim().replace(/\/+$/, '');
const API_IDS = { dijkstra: 'dijkstra', bidirectional: 'bidirectional_dijkstra', astar: 'a_star' };
let activeRequest = null;
let requestGeneration = 0;
const results = {};
const layers = {};

let appState = 'select';
let startMarker = null;
let endMarker = null;


const map = L.map('map').setView([39.1653, -86.5264], 13);

L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
  attribution: '&copy; OpenStreetMap contributors',
}).addTo(map);

//refrences

const selectSection = document.getElementById('state-select');
const selectPrompt = document.getElementById('select-prompt');
const chooseSection = document.getElementById('state-choose');
const resultsSection = document.getElementById('state-results');
const algoList = document.getElementById('algo-list');
const resultsBody = document.getElementById('results-body');
const runBtn = document.getElementById('run-btn');
const backBtn = document.getElementById('back-btn');
const resetBtn = document.getElementById('reset');
const apiStatus = document.getElementById('api-status');

ALGORITHMS.forEach((algo) => {

  const row = document.createElement('label');
  row.className = 'algo-option';

  const checkbox = document.createElement('input');
  checkbox.type = 'checkbox';
  checkbox.value = algo.id;
  checkbox.dataset.algoId = algo.id;
  checkbox.disabled = !algo.available;
  checkbox.addEventListener('change', updateRunButton);

  const swatch = document.createElement('span');
  swatch.className = 'color-swatch';
  swatch.style.backgroundColor = algo.color;

  const text = document.createElement('span');
  text.textContent = algo.label;

  row.append(checkbox, swatch, text);

  if(!algo.available){
    const badge = document.createElement('span');
    badge.className = 'coming-soon';
    badge.textContent = '(coming soon)';
    row.appendChild(badge);
  }
  algoList.appendChild(row)
});


function getSelectedAlgoIds(){
  return Array.from(document.querySelectorAll('#algo-list input:checked')).map(
    (el) => el.value
  );
}

function updateSelectPrompt(){
  if(!selectPrompt)return;
  if(!startMarker){
    selectPrompt.textContent = 'Click the map to place the start point please.';

  }else if (!endMarker){
    selectPrompt.textContent = 'Now click the end point please.';
  }
}

function updateRunButton(){
  const hasTwoPoints = Boolean(startMarker && endMarker);
  const hasSelection = getSelectedAlgoIds().length > 0;
  runBtn.disabled = Boolean(activeRequest) || !(hasTwoPoints && hasSelection);
}

function showState(){
  selectSection.style.display = appState === 'select' ? 'block' : 'none';
  chooseSection.style.display = appState === 'choose' ? 'block' : 'none';
  resultsSection.style.display = appState === 'results' ? 'block' :'none';
  updateSelectPrompt();
  updateRunButton();
}

function clearLayers(){
  Object.keys(layers).forEach((id) => {

    if (layers[id]){
      map.removeLayer(layers[id]);
    }
      delete layers[id];
  });
}

function cancelRequest() {
  requestGeneration++;
  activeRequest?.abort();
  activeRequest = null;
  apiStatus.textContent = '';
}

function clearResults(){
  Object.keys(results).forEach((id) => {
    delete results[id];
  });
  resultsBody.innerHTML = '';
}

function handleMarkerDragEnd() {
  cancelRequest();
  clearLayers();
  clearResults();
  if (startMarker && endMarker){
    appState = 'choose';
    showState();
  }
}

function renderResultsTable(){
  resultsBody.innerHTML = '';

  ALGORITHMS.forEach((algo) => {
    if(!results[algo.id]) return;

    const tr = document.createElement('tr');

    const nameTd = document.createElement('td');
    nameTd.textContent = algo.label;

    const statusTd = document.createElement('td');
    const result = results[algo.id];
    statusTd.textContent = result.status === 'ok'
      ? `${(result.distance_m / 1000).toFixed(3)} km · ${result.runtime_ms.toFixed(2)} ms · ${result.unique_explored_count} unique nodes (${result.explored_count} recorded visits)`
      : result.status === 'no_route' ? 'No directed road route found' : result.status || 'Pending data';

    tr.append(nameTd, statusTd);
    resultsBody.appendChild(tr);

  });
}



map.on('click',function (e){

  console.log(e.latlng.lat, e.latlng.lng );

  if (!startMarker){

    startMarker = L.marker(e.latlng, { draggable: true, icon: markerStyle })
    .addTo(map)
    .bindTooltip('Start');
    startMarker.on('dragend',handleMarkerDragEnd);
    updateSelectPrompt();

  }else if(!endMarker) {
    endMarker =  L.marker(e.latlng, { draggable: true, icon: markerStyle })
    .addTo(map)
    .bindTooltip('End');
    endMarker.on('dragend',handleMarkerDragEnd)
    appState = 'choose';
    showState();
  }
  updateRunButton();
});

// Connect Run, Back, and Reset
runBtn.addEventListener('click', async function () {
  if (!startMarker || !endMarker || activeRequest) return;
  const selectedIds = getSelectedAlgoIds();
  if (!selectedIds.length) return;
  if (!API_URL) {
    apiStatus.textContent = 'Routing is not connected yet. Deploy the Python API, set VITE_API_URL in Vercel, and redeploy the frontend.';
    return;
  }
  const generation = ++requestGeneration;
  activeRequest = new AbortController();
  const start = startMarker.getLatLng();
  const goal = endMarker.getLatLng();
  clearLayers();
  clearResults();
  selectedIds.forEach((id) => { results[id] = { status: 'Running…' }; });
  appState = 'results';
  apiStatus.textContent = 'Finding routes…';
  renderResultsTable();
  showState();
  try {
    const response = await fetch(`${API_URL}/route`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: activeRequest.signal,
      body: JSON.stringify({
        start: { lat: start.lat, lon: start.lng },
        goal: { lat: goal.lat, lon: goal.lng },
        algorithms: selectedIds.map((id) => API_IDS[id]),
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The API could not process these locations.');
    if (generation !== requestGeneration) return;
    const bounds = L.latLngBounds([]);
    for (const result of data.results) {
      const id = selectedIds.find((id) => API_IDS[id] === result.algorithm);
      const algo = ALGORITHMS.find((algo) => algo.id === id);
      results[id] = result;
      const group = L.layerGroup().addTo(map);
      layers[id] = group;
      L.geoJSON(result.explored, {
        pointToLayer: (_, latlng) => L.circleMarker(latlng, {
          radius: 2, color: algo.color, weight: 0, fillOpacity: 0.25,
        }),
      }).addTo(group);
      if (result.status === 'ok') {
        const line = L.geoJSON(result.route, {
          style: { color: algo.color, weight: 4, opacity: 0.8 },
        }).addTo(group);
        bounds.extend(line.getBounds());
      }
    }
    renderResultsTable();
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.15));
    apiStatus.textContent = `Done. Points snapped ${data.start.snap_distance_m.toFixed(0)} m and ${data.goal.snap_distance_m.toFixed(0)} m to roads.`;
  } catch (error) {
    if (generation !== requestGeneration || error.name === 'AbortError') return;
    selectedIds.forEach((id) => { results[id] = { status: 'Error' }; });
    renderResultsTable();
    apiStatus.textContent = error instanceof TypeError
      ? import.meta.env.DEV
        ? `Cannot reach the routing API at ${API_URL}. Start the Python server and try again.`
        : `Cannot reach the hosted routing API at ${API_URL}. Check the backend deployment and its allowed frontend origins.`
      : error.message;
  } finally {
    if (generation === requestGeneration) {
      activeRequest = null;
      updateRunButton();
    }
  }
});

backBtn.addEventListener('click', function () {
  cancelRequest();
  clearLayers();
  clearResults();
  appState = 'choose';
  showState();
});

resetBtn.addEventListener('click', function () {
  cancelRequest();

  if (startMarker) {
    startMarker.remove();
    startMarker = null;

  }
  if (endMarker) {
    endMarker.remove();
    endMarker = null;
  }
  clearLayers();
  clearResults();
  document
    .querySelectorAll('#algo-list input[type="checkbox"]')
    .forEach((cb) => {
      cb.checked = false;
    });

  appState = 'select';
  showState();
});

// starting state
showState();
