/* node --test src/pages/admin/errorsView.test.mjs */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'errorsView.js'), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);
const sections = await import(`data:text/javascript;base64,${Buffer.from(
  readFileSync(join(here, 'sections.js'), 'utf8')).toString('base64')}`);

test('the errors section opens from ?tab=errors', () => {
  assert.ok(sections.SECTIONS.includes('errors'));
  assert.equal(sections.sectionFromTab('errors'), 'errors');
});

test('actions follow the state', () => {
  assert.deepEqual(m.actionsFor({ state: 'open' }), ['resolve', 'mute']);
  assert.deepEqual(m.actionsFor({ state: 'resolved' }), ['reopen', 'mute']);
  assert.deepEqual(m.actionsFor({ state: 'muted' }), ['unmute']);
  assert.deepEqual(m.actionsFor(null), ['resolve', 'mute']);
});

test('state tones', () => {
  assert.equal(m.stateTone('open'), 'bad');
  assert.equal(m.stateTone('resolved'), 'ok');
  assert.equal(m.stateTone('muted'), 'muted');
  assert.equal(m.stateTone('x'), 'neutral');
});

test('dates in Vienna time', () => {
  assert.equal(m.fmtSeen('2026-12-30T13:02:00Z'), '30.12.2026, 14:02');
  assert.equal(m.fmtSeen('2026-07-01T22:30:00Z'), '02.07.2026, 00:30');
  assert.equal(m.fmtSeen(null), '');
  assert.equal(m.fmtSeen('nonsense'), '');
});

test('counts with a thousands dot', () => {
  assert.equal(m.fmtCount(1234567), '1.234.567');
  assert.equal(m.fmtCount(7), '7');
  assert.equal(m.fmtCount(null), '0');
});

test('list parameters', () => {
  assert.deepEqual(m.listParams({ state: 'muted', source: 'frontend', page: 3, perPage: 25 }),
    { state: 'muted', source: 'frontend', limit: 25, offset: 50 });
  assert.deepEqual(m.listParams({ state: 'bogus' }), { state: 'open', limit: 25, offset: 0 });
});

test('delete every group in a view: the same filter as the list', () => {
  assert.deepEqual(m.bulkDeleteBody({ state: 'muted', source: 'frontend' }), { state: 'muted', source: 'frontend' });
  assert.deepEqual(m.bulkDeleteBody({ state: 'all', source: 'all' }), { state: 'all' });
  assert.deepEqual(m.bulkDeleteBody({ state: 'nope' }), { state: 'open' });
});
