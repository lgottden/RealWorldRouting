import test from 'node:test';
import assert from 'node:assert/strict';
import { rankResults, ordinal } from './result-ranks.js';

test('rank uses numeric measured runtime; errors and unreachable results have no place', () => {
  const ranks = rankResults([
    {algorithm:'slow',runtime_ms:12,status:'ok'},
    {algorithm:'fast',runtime_ms:2,status:'ok'},
    {algorithm:'middle',runtime_ms:5,status:'ok'},
    {algorithm:'missing',runtime_ms:0,status:'no_route'},
    {algorithm:'pending',status:'Running…'},
  ]);
  assert.deepEqual([...ranks.entries()], [['fast',1],['middle',2],['slow',3]]);
});

test('identical runtimes share a place and ordinal labels work', () => {
  const ranks = rankResults([
    {algorithm:'a',runtime_ms:0,status:'ok'},
    {algorithm:'b',runtime_ms:0,status:'ok'},
    {algorithm:'c',runtime_ms:3,status:'ok'},
  ]);
  assert.equal(ranks.get('a'),1);
  assert.equal(ranks.get('b'),1);
  assert.equal(ranks.get('c'),3);
  assert.deepEqual([1,2,3,4,11,12,13,21].map(ordinal),['1st','2nd','3rd','4th','11th','12th','13th','21st']);
});
