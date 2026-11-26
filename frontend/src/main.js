import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import markerIcon2x from 'leaflet/dist/images/marker-icon-2x.png';
import markerIcon from 'leaflet/dist/images/marker-icon.png';
import markerShadow from 'leaflet/dist/images/marker-shadow.png';
import './style.css';

L.Icon.mergeOptions({
  iconRetinaURL: markerIcon2x,
  iconURL: markerIcon,
  iconShadow: markerShadow,
});

const map = L.map('map').setView([39.1653, -86.5264], 13);

L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
  attribution: '&copy; OpenStreetMap contributors',
}).addTo(map);

// markers
let startMarker = null;
let endMarker = null;

map.on('click',function (e){

  console.log(e.latlng.lat, e.latlng.lng );

  if (!startMarker){
    startMarker = L.marker(e.latlng, { draggable: true }).addTo(map);
  }else if(!endMarker) {
    endMarker =  L.marker(e.latlng, { draggable: true }).addTo(map);
  }
});

//reset button
const resetBtn = document.getElementById('reset');

resetBtn.addEventListener('click', function(){
    if (startMarker){
      startMarker.remove();
      startMarker = null;
    }
    if (endMarker){
      endMarker.remove();
      endMarker = null;
    }
});