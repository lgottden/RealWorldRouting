import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import './style.css';
import { SearchReplay } from './replay.js';
import { SearchLayer } from './search-layer.js';
import { rankResults, ordinal } from './result-ranks.js';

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

const ALGORITHMS = [
  { id: 'dijkstra', label: 'Dijkstra', color: '#e41a1c', available: true},
  { id: 'bidirectional', label: 'Bidirectional Dijkstra', color:'#377eb8', available: true},
  { id: 'astar', label: 'A*', color: '#4daf4a',available: true},
  { id: 'alt', label: 'ALT', color: '#984ea3', available: true},
];

const API_URL = (import.meta.env.VITE_API_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')).trim().replace(/\/+$/, '');
const GEOCODER_URL = (import.meta.env.VITE_GEOCODER_URL || 'https://photon.komoot.io/api').trim();
const API_IDS = { dijkstra: 'dijkstra', bidirectional: 'bidirectional_dijkstra', astar: 'a_star', alt: 'alt' };
let activeRequest = null;
let requestGeneration = 0;
const results = {};
const layers = {};
const hiddenAlgorithms = new Set();

let appState = 'select';
let startMarker = null;
let endMarker = null;
let lastRouteData = null;
let playback = null;
let replayTracks = {};
let lastTableRefresh = 0;


// Bounds from data/bloomington.osm; selection is limited to this area.
const selectionBounds = L.latLngBounds([39.121, -86.591], [39.221, -86.470]);
const map = L.map('map').setView([39.1653, -86.5264], 13);
map.createPane('search-exploration').style.zIndex = '350';
map.getPane('search-exploration').style.pointerEvents = 'none';

L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
  attribution: '&copy; OpenStreetMap contributors',
}).addTo(map);

const rectangleRing = (bounds) => [
  [bounds.getSouth(), bounds.getWest()],
  [bounds.getSouth(), bounds.getEast()],
  [bounds.getNorth(), bounds.getEast()],
  [bounds.getNorth(), bounds.getWest()],
];

L.polygon([rectangleRing(selectionBounds.pad(3)), rectangleRing(selectionBounds)], {
  stroke: false,
  fillColor: '#374151',
  fillOpacity: 0.4,
  fillRule: 'evenodd',
  interactive: false,
}).addTo(map);
L.rectangle(selectionBounds, {
  color: '#2563eb',
  weight: 3,
  fill: false,
  interactive: false,
}).addTo(map);

map.fitBounds(selectionBounds.pad(0.1));
map.setMaxBounds(selectionBounds.pad(0.35));

function updateMinimumZoom() {
  map.setMinZoom(map.getBoundsZoom(selectionBounds.pad(0.2)));
}
updateMinimumZoom();

const mapResizeObserver = new ResizeObserver(() => {
  map.invalidateSize( { pan: false});
  updateMinimumZoom();
});

mapResizeObserver.observe(document.getElementById('map'));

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
const performanceChart = document.getElementById('performance-chart');
const runtimeBtn = document.getElementById('runtime-btn');
const nodesBtn = document.getElementById('nodes-btn');
let selectedMetric = 'runtime';
const addressSearches = Object.fromEntries(['start', 'end'].map((kind) => {
  const form = document.getElementById(`${kind}-address-form`);
  return [kind, {
    kind,
    form,
    input: document.getElementById(`${kind}-address`),
    results: document.getElementById(`${kind}-address-results`),
    status: document.getElementById(`${kind}-address-status`),
    button: form.querySelector('button[type="submit"]'),
    controller: null,
  }];
}));
const replaySpeed = document.getElementById('replay-speed');
const replayBtn = document.getElementById('replay-btn');
const pauseBtn = document.getElementById('pause-btn');
const skipBtn = document.getElementById('skip-btn');
const replayProgress = document.getElementById('replay-progress');
const playbackOverlay = document.getElementById('map-playback');
const speedToggle = document.getElementById('speed-toggle');
const speedMenu = document.getElementById('speed-menu');
const rewindBtn = document.getElementById('rewind-btn');
const forwardBtn = document.getElementById('forward-btn');
const replayPosition = document.getElementById('replay-position');
const replayPercent = document.getElementById('replay-percent');
L.DomEvent.disableClickPropagation(playbackOverlay);
L.DomEvent.disableScrollPropagation(playbackOverlay);
L.DomEvent.on(playbackOverlay, 'keydown', L.DomEvent.stopPropagation);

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


document.getElementById('select-all-algos').addEventListener('click', () => {
  algoList.querySelectorAll('input:not(:disabled)').forEach((checkbox) => { checkbox.checked = true; });
  updateRunButton();
});
document.getElementById('clear-algos').addEventListener('click', () => {
  algoList.querySelectorAll('input').forEach((checkbox) => { checkbox.checked = false; });
  updateRunButton();
});

function setAlgorithmVisible(id, visible) {
  if (visible) hiddenAlgorithms.delete(id);
  else hiddenAlgorithms.add(id);
  const layer = layers[id];
  if (layer) {
    if (visible && !map.hasLayer(layer)) layer.addTo(map);
    else if (!visible && map.hasLayer(layer)) map.removeLayer(layer);
  }
}

function toggleAlgorithmVisibility(id) {
  setAlgorithmVisible(id, hiddenAlgorithms.has(id));
  renderResultsTable();
}

document.getElementById('show-all-results').addEventListener('click', () => {
  Object.keys(results).forEach((id) => setAlgorithmVisible(id, true));
  renderResultsTable();
});
document.getElementById('hide-all-results').addEventListener('click', () => {
  Object.keys(results).forEach((id) => setAlgorithmVisible(id, false));
  renderResultsTable();
});

function getSelectedAlgoIds(){
  return Array.from(document.querySelectorAll('#algo-list input:checked')).map(
    (el) => el.value
  );
}

function updateSelectPrompt(){
  if(!selectPrompt)return;
  if(!startMarker){
    selectPrompt.textContent = 'Click inside the outlined area to place the start point.';

  }else if (!endMarker){
    selectPrompt.textContent = 'Now click inside the outlined area to place the end point.';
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
  stopPlayback();
  requestGeneration++;
  activeRequest?.abort();
  activeRequest = null;
  apiStatus.textContent = '';
}

function clearResults(){
  hiddenAlgorithms.clear();
  lastRouteData = null;
  replayTracks = {};
  replayBtn.disabled = true;
  pauseBtn.disabled = true;
  skipBtn.disabled = true;
  rewindBtn.disabled = true;
  forwardBtn.disabled = true;
  replayPosition.disabled = true;
  replayPosition.value = '0';
  replayPercent.textContent = '0%';
  replayProgress.textContent = 'Choose a trip to replay its search.';
  Object.keys(results).forEach((id) => {
    delete results[id];
  });
  resultsBody.innerHTML = '';
  renderPerformanceChart();
}

function clearAddressSearch(search) {
  search.controller?.abort();
  search.controller = null;
  search.button.disabled = false;
  search.results.replaceChildren();
  search.results.hidden = true;
  search.status.textContent = '';
}

function setPoint(kind, latlng, label) {
  if (!selectionBounds.contains(latlng)) return;
  const search = addressSearches[kind];
  clearAddressSearch(search);
  cancelRequest();
  clearLayers();
  clearResults();

  let marker = kind === 'start' ? startMarker : endMarker;
  if (marker) marker.setLatLng(latlng);
  else {
    marker = L.marker(latlng, { draggable: true, icon: markerStyle })
      .addTo(map)
      .bindTooltip(kind === 'start' ? 'Start' : 'End');
    marker.on('dragend', handleMarkerDragEnd);
    if (kind === 'start') startMarker = marker;
    else endMarker = marker;
  }
  search.input.value = label || `${latlng.lat.toFixed(5)}, ${latlng.lng.toFixed(5)}`;
  appState = startMarker && endMarker ? 'choose' : 'select';
  showState();
}

function handleMarkerDragEnd(event) {
  const marker = event.target;
  const { lat, lng } = marker.getLatLng();
  setPoint(marker === startMarker ? 'start' : 'end', L.latLng(
    Math.max(selectionBounds.getSouth(), Math.min(lat, selectionBounds.getNorth())),
    Math.max(selectionBounds.getWest(), Math.min(lng, selectionBounds.getEast())),
  ));
}

function renderResultsTable(){
  const focusedAlgorithm = document.activeElement?.matches('.result-visibility')
    ? document.activeElement.dataset.algorithmId : null;
  const ranks = rankResults(Object.values(results));
  resultsBody.innerHTML = '';

  ALGORITHMS.forEach((algo) => {
    if(!results[algo.id]) return;

    const tr = document.createElement('tr');
    const canToggle = Boolean(layers[algo.id]);
    tr.className = `result-row${hiddenAlgorithms.has(algo.id) ? ' result-hidden' : ''}`;
    if (canToggle) {
      tr.addEventListener('click', (event) => {
        if (!event.target.closest('label, input, button, a')) toggleAlgorithmVisibility(algo.id);
      });
    }

    const nameTd = document.createElement('td');
    const identity = document.createElement('label');
    identity.className = 'result-identity';
    const visibility = document.createElement('input');
    visibility.type = 'checkbox';
    visibility.className = 'result-visibility';
    visibility.dataset.algorithmId = algo.id;
    visibility.checked = !hiddenAlgorithms.has(algo.id);
    visibility.disabled = !canToggle;
    visibility.setAttribute('aria-label', `Show ${algo.label} on map`);
    visibility.addEventListener('change', () => {
      setAlgorithmVisible(algo.id, visibility.checked);
      renderResultsTable();
    });
    const swatch = document.createElement('span');
    swatch.className = 'color-swatch';
    swatch.style.backgroundColor = algo.color;
    swatch.setAttribute('aria-hidden', 'true');
    const label = document.createElement('span');
    label.textContent = algo.label;
    identity.append(visibility, swatch, label);
    nameTd.appendChild(identity);

    const statusTd = document.createElement('td');
    const result = results[algo.id];
    statusTd.textContent = result.status === 'ok'
      ? `${(result.distance_m / 1609.344).toFixed(3)} mi · ${result.runtime_ms.toFixed(2)} ms · ${result.unique_explored_count} unique nodes (${result.explored_count} recorded visits)`
      : result.status === 'no_route' ? 'No directed road route found' : result.status || 'Pending data';

    const track = replayTracks[algo.id];
    if (result.status === 'ok' || result.status === 'no_route') {
      const badge = document.createElement('span');
      const complete = !track || playback?.cursors[algo.id] === track.steps.length;
      const rank = ranks.get(result.algorithm);
      badge.className = `completion-badge ${complete && rank ? `rank-${Math.min(rank, 3)}` : 'rank-neutral'}`;
      badge.textContent = complete
        ? rank ? `${ordinal(rank)} · Completed` : 'Completed · No route'
        : 'Searching · replay';
      nameTd.appendChild(badge);
    }
    if (track) {
      const detail = document.createElement('div');
      detail.className = 'replay-note';
      const cursor = playback?.cursors[algo.id] || 0;
      detail.textContent = `Replay: ${cursor.toLocaleString()} / ${track.steps.length.toLocaleString()} ${track.exact ? 'recorded visits' : 'first visits'} · ${track.search.seen.size.toLocaleString()} unique nodes shown`;
      statusTd.appendChild(detail);
    }
    tr.append(nameTd, statusTd);
    resultsBody.appendChild(tr);

  });
  if (focusedAlgorithm) {
    resultsBody.querySelector(`input[data-algorithm-id="${focusedAlgorithm}"]`)?.focus({ preventScroll: true });
  }
}

function renderPerformanceChart() {
  performanceChart.innerHTML = '';

  const metric = selectedMetric === 'runtime'
    ? 'runtime_ms'
    :'unique_explored_count';
  
  const completed = ALGORITHMS.filter((algo) =>
    results[algo.id]?.status === 'ok' &&
    Number.isFinite(results[algo.id][metric])
  );

runtimeBtn.disabled = completed.length === 0;
nodesBtn.disabled = completed.length === 0;

if (!completed.length) return ;

const maxValue = Math.max(
    ...completed.map((algo) => results[algo.id][metric])
  );

  completed.forEach((algo) => {
    const value = results[algo.id][metric];
    const width = maxValue > 0 ? (value / maxValue) * 100 : 0;

    const formattedValue = selectedMetric === 'runtime'
      ? `${value.toFixed(2)} ms`
      : value.toLocaleString();

    const row = document.createElement('div');
    row.className = 'chart-row';

    row.innerHTML = `
      <div class="chart-label">
        <span>${algo.label}</span>
        <span class="chart-value">${formattedValue}</span>
      </div>

      <div class="chart-track">
        <div class="chart-fill"
          style="width: ${width}%; background-color: ${algo.color}">
        </div>
      </div>
    `;

    performanceChart.appendChild(row);
  });
}



function addressLabel(properties) {
  const street = [properties.housenumber, properties.street].filter(Boolean).join(' ');
  return [...new Set([properties.name, street, properties.city, properties.state].filter(Boolean))].join(', ');
}

async function searchAddress(search) {
  clearAddressSearch(search);
  const query = search.input.value.trim();
  if (!query) return;

  const controller = new AbortController();
  search.controller = controller;
  search.button.disabled = true;
  search.status.textContent = 'Searching addresses…';

  try {
    const url = new URL(GEOCODER_URL);
    url.searchParams.set('q', query);
    url.searchParams.set('bbox', selectionBounds.toBBoxString());
    url.searchParams.set('limit', '5');
    const response = await fetch(url, { signal: controller.signal });
    if (!response.ok) throw new Error('Address search is temporarily unavailable.');
    const data = await response.json();
    if (!Array.isArray(data.features)) throw new Error('Address search returned an unexpected response.');
    if (search.controller !== controller) return;

    const matches = data.features.flatMap((feature) => {
      const [lon, lat] = feature.geometry?.coordinates || [];
      if (!Number.isFinite(lat) || !Number.isFinite(lon) || !selectionBounds.contains([lat, lon])) return [];
      return [{ lat, lon, label: addressLabel(feature.properties || {}) || 'Unnamed location' }];
    });
    if (!matches.length) {
      search.status.textContent = 'No matches inside the outlined area. Try a fuller Bloomington address.';
      return;
    }
    search.status.textContent = `Choose a ${search.kind} location from the matches below.`;
    for (const match of matches) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = match.label;
      button.addEventListener('click', () => {
        setPoint(search.kind, L.latLng(match.lat, match.lon), match.label);
        map.panTo([match.lat, match.lon]);
        search.status.textContent = `${search.kind === 'start' ? 'Start' : 'End'} location selected.`;
      });
      item.appendChild(button);
      search.results.appendChild(item);
    }
    search.results.hidden = false;
  } catch (error) {
    if (search.controller !== controller || error.name === 'AbortError') return;
    search.status.textContent = error.message || 'Address search failed. Try again.';
  } finally {
    if (search.controller === controller) {
      search.controller = null;
      search.button.disabled = false;
    }
  }
}

for (const search of Object.values(addressSearches)) {
  search.form.addEventListener('submit', (event) => {
    event.preventDefault();
    searchAddress(search);
  });
  search.input.addEventListener('input', () => clearAddressSearch(search));
}

map.on('click', (event) => {
  if (!selectionBounds.contains(event.latlng)) return;
  if (!startMarker) setPoint('start', event.latlng);
  else if (!endMarker) setPoint('end', event.latlng);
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
        include_search_steps: true,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The API could not process these locations.');
    if (generation !== requestGeneration) return;
    lastRouteData = data;
    for (const result of data.results) {
      const id = selectedIds.find((id) => API_IDS[id] === result.algorithm);
      results[id] = result;
    }
    const bounds = L.latLngBounds([start, goal]);
    for (const result of data.results) {
      for (const [lon, lat] of result.route.coordinates) bounds.extend([lat, lon]);
    }
    if (bounds.isValid()) map.fitBounds(bounds.pad(0.15), { maxZoom: 17 });
    apiStatus.textContent = `Calculated. Points snapped ${data.start.snap_distance_m.toFixed(0)} m and ${data.goal.snap_distance_m.toFixed(0)} m to roads.`;
    renderPerformanceChart();
    startReplay();
  } catch (error) {
    if (generation !== requestGeneration || error.name === 'AbortError') return;
    selectedIds.forEach((id) => { results[id] = { status: 'Error' }; });
    stopPlayback();
    clearLayers();
    renderResultsTable();
    renderPerformanceChart();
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

function stopPlayback() {
  playback?.cancel();
  playback = null;
  replayTracks = {};
  pauseBtn.disabled = true;
  skipBtn.disabled = true;
  rewindBtn.disabled = true;
  forwardBtn.disabled = true;
  replayPosition.disabled = true;
  replayPosition.value = '0';
  replayPercent.textContent = '0%';
  replayProgress.textContent = 'Choose a trip to replay its search.';
}

function startReplay() {
  if (!lastRouteData) return;
  stopPlayback();
  clearLayers();
  const lengths = {};
  for (const result of lastRouteData.results) {
    const id = Object.keys(API_IDS).find((key) => API_IDS[key] === result.algorithm);
    const algo = ALGORITHMS.find((entry) => entry.id === id);
    const group = L.layerGroup();
    if (!hiddenAlgorithms.has(id)) group.addTo(map);
    layers[id] = group;
    const search = new SearchLayer(result.explored.coordinates, algo.color).addTo(group);
    // Older deployed APIs still support replay of first visits in search order.
    const exact = Array.isArray(result.search_steps);
    const steps = exact ? result.search_steps : result.explored.coordinates.map((_, index) => index);
    replayTracks[id] = { result, group, search, steps, exact, routeShown: false, color: algo.color };
    lengths[id] = steps.length;
  }
  lastTableRefresh = 0;
  playback = new SearchReplay({
    lengths,
    durationMs: Number(replaySpeed.value),
    onAdvance(id, from, to) {
      const track = replayTracks[id];
      if (to < from) track.search.resetSteps(track.steps, to);
      else track.search.addSteps(track.steps, from, to);
    },
    onUpdate(timeline) {
      for (const [id, track] of Object.entries(replayTracks)) {
        if (timeline.cursors[id] < track.steps.length && track.routeShown) {
          if (track.routeLayer) track.group.removeLayer(track.routeLayer);
          track.routeLayer = null;
          track.routeShown = false;
        }
        if (timeline.cursors[id] === track.steps.length && !track.routeShown) {
          track.routeShown = true;
          if (track.result.status === 'ok') {
            track.routeLayer = L.geoJSON(track.result.route, { style: { color: track.color, weight: 4, opacity: 0.9 } }).addTo(track.group);
          }
        }
      }
      const active = timeline.state === 'running' || timeline.state === 'paused';
      replayBtn.disabled = false;
      pauseBtn.disabled = false;
      pauseBtn.textContent = timeline.state === 'running' ? 'Pause' : timeline.state === 'paused' ? 'Resume' : 'Play';
      skipBtn.disabled = !active;
      rewindBtn.disabled = timeline.progress <= 0;
      forwardBtn.disabled = timeline.progress >= 1;
      replayPosition.disabled = false;
      replayPosition.value = String(Math.round(timeline.progress * 100));
      replayPercent.textContent = `${Math.round(timeline.progress * 100)}%`;
      replayProgress.textContent = timeline.state === 'complete'
        ? Number(replaySpeed.value) === 0 ? 'Instant results · runtime ranks shown' : 'Replay complete · runtime ranks shown'
        : timeline.state === 'paused' ? 'Replay paused' : 'Playing recorded search';
      if (performance.now() - lastTableRefresh >= 100 || timeline.state !== 'running') {
        renderResultsTable();
        lastTableRefresh = performance.now();
      }
    },
  });
  playback.play();
}

function updateSpeedLabel() {
  const labels = { 0: 'Instant', 2000: 'Fast', 8000: 'Slow', 20000: 'Very slow' };
  speedToggle.textContent = `Speed: ${labels[replaySpeed.value]}`;
}

function positionSpeedMenu() {
  const available = playbackOverlay.getBoundingClientRect().top - map.getContainer().getBoundingClientRect().top - 16;
  speedMenu.style.bottom = available >= 90 ? 'calc(100% + 8px)' : '8px';
  speedMenu.style.maxHeight = `${Math.max(90, available >= 90 ? available : playbackOverlay.clientHeight - 16)}px`;
}

map.on('resize', () => {
  if (!speedMenu.hidden) positionSpeedMenu();
});

function showSpeedMenu(open) {
  speedMenu.hidden = !open;
  if (open) positionSpeedMenu();
  speedToggle.setAttribute('aria-expanded', String(open));
}

function replayAgain() {
  if (replaySpeed.value === '0') replaySpeed.value = '8000';
  updateSpeedLabel();
  startReplay();
}

function ensureSlowedPlayback() {
  if (replaySpeed.value === '0') {
    replaySpeed.value = '8000';
    playback?.setDuration(8000);
    updateSpeedLabel();
  }
}

replayBtn.addEventListener('click', replayAgain);
pauseBtn.addEventListener('click', () => {
  if (playback?.state === 'paused') playback.play();
  else if (playback?.state === 'running') playback.pause();
  else if (lastRouteData) replayAgain();
});
skipBtn.addEventListener('click', () => playback?.finish());
rewindBtn.addEventListener('click', () => {
  ensureSlowedPlayback();
  playback?.seekBy(-0.1);
});
forwardBtn.addEventListener('click', () => {
  ensureSlowedPlayback();
  playback?.seekBy(0.1);
});
replayPosition.addEventListener('input', () => {
  ensureSlowedPlayback();
  playback?.seekFraction(Number(replayPosition.value) / 100);
});
speedToggle.addEventListener('click', () => showSpeedMenu(speedMenu.hidden));
playbackOverlay.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    showSpeedMenu(false);
    speedToggle.focus();
  }
});
document.addEventListener('click', (event) => {
  if (!playbackOverlay.contains(event.target)) showSpeedMenu(false);
});
replaySpeed.addEventListener('change', () => {
  updateSpeedLabel();
  showSpeedMenu(false);
  if (!lastRouteData) return;
  if (playback && ['running', 'paused'].includes(playback.state)) {
    playback.setDuration(Number(replaySpeed.value));
  } else startReplay();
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
  for (const search of Object.values(addressSearches)) {
    clearAddressSearch(search);
    search.input.value = '';
  }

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
runtimeBtn.addEventListener('click',() =>{
  selectedMetric = 'runtime';

  runtimeBtn.classList.add('active');
  nodesBtn.classList.remove('active');

  renderPerformanceChart();
});

nodesBtn.addEventListener('click',() =>{
  selectedMetric = 'nodes';

  nodesBtn.classList.add('active');
  runtimeBtn.classList.remove('active');

  renderPerformanceChart();
});

showState();
