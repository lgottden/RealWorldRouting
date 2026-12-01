import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import './style.css';

L.Icon.Default.mergeOptions({
  iconRetinaURL: markerIcon2x,
  iconURL: markerIcon,
  iconShadow: markerShadow,
});

// all route algo and colors subject to change 
const ALGORITHMS = [
  { id: 'dijkstra', label: 'Dijkstra', color: '#e41a1c', available: true},
  { id: 'bidirectional', label: 'Bidirectiona Dijstra', color:'#377eb8', available: true},
  { id: 'astar', label: 'A*', color: '#4daf4a',available: true},
  { id: 'alt', label: 'ALT', color: '#984ea3', available: false},
];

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

const mapResizeObserver = new ResizeObserver(() => {
  map.invalidateSize( { pan: false});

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
  runBtn.disabled = !(hasTwoPoints && hasSelection);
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

function clearResults(){
  Object.keys(results).forEach((id) => {
    delete results[id];
  });
  resultsBody.innerHTML = '';
}

function handleMarkerDragEnd() {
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
    statusTd.textContent = results[algo.id].status ||'Pending data';

    tr.append(nameTd, statusTd);
    resultsBody.appendChild(tr);
    
  });
}



map.on('click',function (e){

  console.log(e.latlng.lat, e.latlng.lng );

  if (!startMarker){

    startMarker = L.marker(e.latlng, { draggable: true })
    .addTo(map)
    .bindTooltip('Start');
    startMarker.on('dragend',handleMarkerDragEnd);
    updateSelectPrompt();

  }else if(!endMarker) {
    endMarker =  L.marker(e.latlng, { draggable: true })
    .addTo(map)
    .bindTooltip('End');
    endMarker.on('dragend',handleMarkerDragEnd)
    appState = 'choose';
    showState();
  }
  updateRunButton();
});

// Connect Run, Back, and Reset
runBtn.addEventListener('click', function () {

  const selectedIds = getSelectedAlgoIds();

  console.log('Selected algorithms:', selectedIds);

  selectedIds.forEach((id) => {
    results[id] = { status: 'Selected' };
  });

  renderResultsTable();
  appState = 'results';
  showState();
});

backBtn.addEventListener('click', function () {
  clearLayers();
  clearResults();
  appState = 'choose';
  showState();
});

resetBtn.addEventListener('click', function () {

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