import L from 'leaflet';

export class SearchLayer extends L.Layer {
  constructor(coordinates, color) {
    super();
    this.coordinates = coordinates;
    this.color = color;
    this.indices = [];
    this.seen = new Set();
  }

  onAdd(map) {
    this.map = map;
    this.canvas = L.DomUtil.create('canvas', 'search-canvas');
    this.canvas.setAttribute('aria-hidden', 'true');
    map.getPane('search-exploration').appendChild(this.canvas);
    map.on('moveend resize viewreset zoomend', this.redraw, this);
    map.on('zoomstart', this.hide, this);
    this.redraw();
  }

  onRemove(map) {
    map.off('moveend resize viewreset zoomend', this.redraw, this);
    map.off('zoomstart', this.hide, this);
    this.canvas.remove();
    this.map = null;
  }

  hide() { this.canvas.style.opacity = '0'; }

  resetSteps(steps, to) {
    this.indices = [];
    this.seen.clear();
    this.redraw();
    this.addSteps(steps, 0, to);
  }

  addSteps(steps, from, to) {
    const added = [];
    for (let i = from; i < to; i++) {
      const index = steps[i];
      if (!this.seen.has(index)) {
        this.seen.add(index);
        this.indices.push(index);
        added.push(index);
      }
    }
    if (this.map) this.draw(added);
  }

  redraw() {
    if (!this.map) return;
    const size = this.map.getSize();
    const ratio = window.devicePixelRatio || 1;
    this.canvas.width = Math.max(1, Math.round(size.x * ratio));
    this.canvas.height = Math.max(1, Math.round(size.y * ratio));
    this.canvas.style.width = `${size.x}px`;
    this.canvas.style.height = `${size.y}px`;
    this.canvas.style.opacity = '1';
    L.DomUtil.setPosition(this.canvas, this.map.containerPointToLayerPoint([0, 0]));
    this.context = this.canvas.getContext('2d');
    this.context.setTransform(ratio, 0, 0, ratio, 0, 0);
    this.draw(this.indices);
  }

  draw(indices) {
    if (!indices.length) return;
    const context = this.context;
    const size = this.map.getSize();
    context.fillStyle = this.color;
    context.globalAlpha = 0.35;
    context.beginPath();
    for (const index of indices) {
      const [lon, lat] = this.coordinates[index];
      const point = this.map.latLngToContainerPoint([lat, lon]);
      if (point.x < -2 || point.y < -2 || point.x > size.x + 2 || point.y > size.y + 2) continue;
      context.moveTo(point.x + 2, point.y);
      context.arc(point.x, point.y, 2, 0, Math.PI * 2);
    }
    context.fill();
  }
}
