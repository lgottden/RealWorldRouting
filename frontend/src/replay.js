export class SearchReplay {
  constructor({ lengths, durationMs, onAdvance, onUpdate,
    now = () => performance.now(),
    requestFrame = (callback) => requestAnimationFrame(callback),
    cancelFrame = (id) => cancelAnimationFrame(id) }) {
    this.lengths = lengths;
    this.cursors = Object.fromEntries(Object.keys(lengths).map((id) => [id, 0]));
    this.maximum = Math.max(0, ...Object.values(lengths));
    this.durationMs = Math.max(0, durationMs);
    this.elapsed = 0;
    this.state = 'idle';
    this.frame = null;
    this.onAdvance = onAdvance;
    this.onUpdate = onUpdate;
    this.now = now;
    this.requestFrame = requestFrame;
    this.cancelFrame = cancelFrame;
  }

  play() {
    if (['running', 'complete', 'cancelled'].includes(this.state)) return;
    if (!this.durationMs || !this.maximum) return this.finish();
    this.state = 'running';
    this.lastTime = this.now();
    this.onUpdate(this);
    this.schedule();
  }

  schedule() {
    this.frame = this.requestFrame((time) => {
      this.frame = null;
      if (this.state !== 'running') return;
      this.elapsed += Math.max(0, time - this.lastTime);
      this.lastTime = time;
      const fraction = Math.min(1, this.elapsed / this.durationMs);
      if (fraction === 1) this.state = 'complete';
      this.advance(fraction === 1 ? this.maximum : Math.floor(this.maximum * fraction));
      this.onUpdate(this);
      if (this.state === 'running') this.schedule();
    });
  }

  advance(position) {
    for (const [id, length] of Object.entries(this.lengths)) {
      const from = this.cursors[id];
      const to = Math.min(length, position);
      this.cursors[id] = to;
      if (to !== from) this.onAdvance(id, from, to);
    }
  }

  stopFrame() {
    if (this.frame !== null) this.cancelFrame(this.frame);
    this.frame = null;
  }

  pause() {
    if (this.state !== 'running') return;
    this.stopFrame();
    this.state = 'paused';
    this.onUpdate(this);
  }

  finish() {
    if (this.state === 'cancelled') return;
    this.stopFrame();
    this.state = 'complete';
    this.elapsed = this.durationMs;
    this.advance(this.maximum);
    this.onUpdate(this);
  }

  get progress() {
    return this.maximum ? Math.max(0, ...Object.values(this.cursors)) / this.maximum : 1;
  }

  seekFraction(fraction) {
    if (this.state === 'cancelled') return;
    const running = this.state === 'running';
    this.stopFrame();
    fraction = Math.max(0, Math.min(1, fraction));
    this.elapsed = fraction * this.durationMs;
    this.lastTime = this.now();
    this.state = fraction === 1 ? 'complete' : running ? 'running' : 'paused';
    this.advance(Math.floor(this.maximum * fraction));
    this.onUpdate(this);
    if (this.state === 'running') this.schedule();
  }

  seekBy(fraction) {
    this.seekFraction(this.progress + fraction);
  }

  setDuration(durationMs) {
    const fraction = this.progress;
    this.durationMs = Math.max(0, durationMs);
    this.elapsed = fraction * this.durationMs;
    if (!this.durationMs && this.state !== 'cancelled') this.finish();
  }

  cancel() {
    this.stopFrame();
    this.state = 'cancelled';
  }
}
