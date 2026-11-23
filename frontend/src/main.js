import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import './style.css';

const map = L.map('map').setView([39.1653, -86.5264], 13);

L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
  attribution: '&copy; OpenStreetMap contributors',
}).addTo(map);
