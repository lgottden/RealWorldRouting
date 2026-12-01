import test from 'node:test';
import assert from 'node:assert/strict';
import { SearchReplay } from './replay.js';

function harness(durationMs = 1000) {
  let time = 0;
  let sequence = 0;
  const callbacks = new Map();
  const visits = { first: [], second: [] };
  let updates = 0;
  const replay = new SearchReplay({
    lengths: { first: 10, second: 4 }, durationMs,
    now: () => time,
    requestFrame(callback) { const id = ++sequence; callbacks.set(id, callback); return id; },
    cancelFrame(id) { callbacks.delete(id); },
    onAdvance(id, from, to) { for (let i = from; i < to; i++) visits[id].push(i); },
    onUpdate() { updates++; },
  });
  return { replay, visits, callbacks, get updates() { return updates; },
    tick(delta) { time += delta; const batch = [...callbacks.values()]; callbacks.clear(); batch.forEach((callback) => callback(time)); } };
}

test('instant is complete without scheduling animation frames', () => {
  const h = harness(0);
  h.replay.play();
  assert.equal(h.replay.state, 'complete');
  assert.equal(h.callbacks.size, 0);
  assert.deepEqual(h.visits.first, Array.from({ length: 10 }, (_, i) => i));
  assert.deepEqual(h.visits.second, [0, 1, 2, 3]);
});

test('all algorithms advance at the same step rate and preserve every visit', () => {
  const h = harness();
  h.replay.play();
  h.tick(200);
  assert.deepEqual(h.replay.cursors, { first: 2, second: 2 });
  h.tick(300);
  assert.deepEqual(h.replay.cursors, { first: 5, second: 4 });
  h.tick(500);
  assert.equal(h.replay.state, 'complete');
  assert.deepEqual(h.visits.first, Array.from({ length: 10 }, (_, i) => i));
  assert.deepEqual(h.visits.second, [0, 1, 2, 3]);
});

test('pause excludes paused time and resume continues without duplicate steps', () => {
  const h = harness();
  h.replay.play(); h.tick(200); h.replay.pause(); h.tick(20000);
  assert.equal(h.replay.cursors.first, 2);
  h.replay.play(); h.tick(300);
  assert.equal(h.replay.cursors.first, 5);
  assert.deepEqual(h.visits.first, [0, 1, 2, 3, 4]);
});

test('speed changes preserve progress; instant or skip completes immediately', () => {
  const h = harness();
  h.replay.play(); h.tick(200); h.replay.setDuration(2000); h.tick(400);
  assert.equal(h.replay.cursors.first, 4);
  h.replay.setDuration(0);
  assert.equal(h.replay.state, 'complete');
  assert.equal(h.replay.cursors.first, 10);
  const skipped = harness();
  skipped.replay.play(); skipped.tick(200); skipped.replay.finish();
  assert.equal(skipped.replay.state, 'complete');
  assert.equal(skipped.replay.cursors.first, 10);
});

test('cancel stops callbacks and cannot resume or finish an obsolete trip', () => {
  const h = harness();
  h.replay.play(); h.tick(200); h.replay.cancel();
  const updates = h.updates;
  h.tick(10000); h.replay.play(); h.replay.finish();
  assert.equal(h.replay.cursors.first, 2);
  assert.equal(h.updates, updates);
  assert.equal(h.callbacks.size, 0);
});

test('seek backward from completed playback rewinds every track and pauses', () => {
  const h = harness();
  h.replay.play(); h.tick(1000);
  h.replay.seekFraction(0.2);
  assert.equal(h.replay.state, 'paused');
  assert.deepEqual(h.replay.cursors, { first: 2, second: 2 });
  assert.equal(h.callbacks.size, 0);
  h.replay.play(); h.tick(100);
  assert.equal(h.replay.cursors.first, 3);
});

test('skip stays within bounds and preserves running or paused state', () => {
  const h = harness();
  h.replay.play(); h.tick(500); h.replay.seekBy(-0.1);
  assert.equal(h.replay.cursors.first, 4);
  assert.equal(h.replay.state, 'running');
  h.tick(100);
  assert.equal(h.replay.cursors.first, 5);
  h.replay.pause(); h.replay.seekBy(-2);
  assert.equal(h.replay.progress, 0);
  assert.equal(h.replay.state, 'paused');
  h.replay.seekBy(2);
  assert.equal(h.replay.progress, 1);
  assert.equal(h.replay.state, 'complete');
});

test('instant completion can change to slower playback and rewind', () => {
  const h = harness(0);
  h.replay.play();
  h.replay.setDuration(8000);
  h.replay.seekBy(-0.1);
  assert.equal(h.replay.cursors.first, 9);
  assert.equal(h.replay.state, 'paused');
  h.replay.cancel(); h.replay.seekFraction(0);
  assert.equal(h.replay.cursors.first, 9);
});
