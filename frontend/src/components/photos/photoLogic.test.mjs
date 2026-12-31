/* node --test src/components/photos/photoLogic.test.mjs */
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  byPhase, phaseForStatus, uploadKind, neighbour, enqueue, nextUp, patchUp, dropUp, retryUp, percent, isPhoto,
} from './photoLogic.js';

const P = [
  { id: 'c', kind: 'photo_after', created_at: '2026-12-03' },
  { id: 'b', kind: 'photo_before', created_at: '2026-12-02' },
  { id: 'a', kind: 'photo_before', created_at: '2026-12-01' },
  { id: 'r', kind: 'receipt', created_at: '2026-12-01' },
  { id: 'd', kind: 'photo', created_at: '2026-12-02' },
];
const img = (name) => ({ name, type: 'image/jpeg' });

test('photos are grouped before, during, after, oldest first; a receipt is no photo', () => {
  assert.deepEqual(byPhase(P).map((g) => g.photos.map((p) => p.id)), [['a', 'b'], ['d'], ['c']]);
  assert.equal(isPhoto(P[3]), false);
});

test('the phase follows the job status and maps to the upload kind', () => {
  assert.equal(phaseForStatus('scheduled'), 'photo_before');
  assert.equal(phaseForStatus('in_progress'), 'photo');
  assert.equal(phaseForStatus('closed'), 'photo_after');
  assert.deepEqual(['photo_before', 'photo', 'photo_after'].map(uploadKind), ['photo_before', 'job_photo', 'photo_after']);
});

test('the large view steps across the phases and ends at both ends', () => {
  assert.equal(neighbour(P, 'b', 1).id, 'd');
  assert.equal(neighbour(P, 'c', 1), null);
  assert.equal(neighbour(P, 'a', -1), null);
});

test('one file is sent at a time, a failed one is retried alone', () => {
  let { queue, refused } = enqueue([], [img('1.jpg'), img('2.jpg'), { name: 'v.mp4', type: 'video/mp4' }], 'photo');
  assert.equal(queue.length, 2);
  assert.equal(refused, 1);
  const first = nextUp(queue);
  queue = patchUp(queue, first.key, { status: 'sending' });
  assert.equal(nextUp(queue), null, 'nothing else starts while one is being sent');
  queue = patchUp(queue, first.key, { status: 'failed', error: 'x' });
  const second = nextUp(queue);
  assert.notEqual(second.key, first.key, 'a failed file does not block the next');
  queue = dropUp(queue, second.key);
  assert.equal(nextUp(queue), null, 'and is not sent again by itself');
  queue = retryUp(queue, first.key);
  assert.equal(nextUp(queue).key, first.key);
  assert.equal(nextUp(queue).error, '');
});

test('a phone photo without a type is accepted by its ending', () => {
  assert.equal(enqueue([], [{ name: 'IMG_1.HEIC', type: '' }], 'photo').queue.length, 1);
});

test('percent stays between 0 and 100', () => {
  assert.equal(percent({ loaded: 50, total: 200 }), 25);
  assert.equal(percent({ loaded: 5 }), 0);
  assert.equal(percent({ loaded: 300, total: 200 }), 100);
});
