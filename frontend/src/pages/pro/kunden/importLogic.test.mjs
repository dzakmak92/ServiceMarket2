/* node src/pages/pro/kunden/importLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  MAX_BYTES, FIELD_ORDER, setColumn, hasName, fileProblem, attentionRows, rowActionsFor, willWrite, REASON_KEY,
  weakMatchNote,
} from './importLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

ok('one column per field', () => {
  const m = ['name', 'email', null];
  assert.deepEqual(setColumn(m, 2, 'email'), ['name', null, 'email']);
  assert.deepEqual(setColumn(m, 0, ''), [null, 'email', null]);
  assert.deepEqual(setColumn(m, 1, 'phone'), ['name', 'phone', null]);
  assert.deepEqual(m, ['name', 'email', null], 'the old mapping is not changed');
});

ok('a mapping needs someone to name', () => {
  assert.equal(hasName([null, 'email']), false);
  assert.equal(hasName(['last_name', 'email']), true);
  assert.equal(hasName(['company_name']), true);
  assert.equal(hasName([]), false);
});

ok('files refused before upload', () => {
  assert.equal(fileProblem(null), 'w3d_imp_err_nofile');
  assert.equal(fileProblem({ size: 0 }), 'w3d_imp_err_empty');
  assert.equal(fileProblem({ size: MAX_BYTES + 1 }), 'w3d_imp_err_size');
  assert.equal(fileProblem({ size: MAX_BYTES }), '');
});

ok('rows to look at: refused, duplicates, chosen', () => {
  const rows = [
    { row: 4, action: 'create' },
    { row: 3, action: 'skip', match: { id: 'x' } },
    { row: 2, action: 'invalid', errors: ['x'] },
    { row: 5, action: 'skip', file_duplicate_of: 2 },
    { row: 6, action: 'create' },
  ];
  assert.deepEqual(attentionRows(rows).map((r) => r.row), [2, 3, 5]);
  assert.deepEqual(attentionRows(rows, { 6: 'create' }).map((r) => r.row), [2, 3, 5, 6]);
  assert.deepEqual(attentionRows(null), []);
});

ok('every choice is sent, even the default and rows outside the listed ones', () => {
  // The preview lists at most 1,000 rows; row 2502 was chosen earlier.
  assert.deepEqual(rowActionsFor({ 2: 'create', 3: 'skip', 2502: 'create' }),
    { 2: 'create', 3: 'skip', 2502: 'create' });
  assert.deepEqual(rowActionsFor({}), {});
  assert.deepEqual(rowActionsFor({ 2: '' }), {});
  assert.deepEqual(rowActionsFor(null), {});
});

ok('a weak match says why it waits for a choice', () => {
  assert.equal(weakMatchNote({ match: { name: 'X' }, needs_choice: false }), null);
  assert.equal(weakMatchNote({ needs_choice: true }), null);
  assert.deepEqual(
    weakMatchNote({ match: { name: 'Hausverwaltung Müller GmbH' }, needs_choice: true, name_differs: true,
      identity_conflicts: ['name'] }),
    { key: 'w3d_imp_weak_name', name: 'Hausverwaltung Müller GmbH', fields: [] });
  assert.deepEqual(
    weakMatchNote({ match: { name: 'Maria Huber', company_name: null }, needs_choice: true, name_differs: false,
      identity_conflicts: ['email'] }),
    { key: 'w3d_imp_weak_fields', name: 'Maria Huber', fields: ['email'] });
});

ok('what the import writes', () => {
  assert.equal(willWrite({ create: 2, merge: 1, skip: 4 }), 3);
  assert.equal(willWrite(null), 0);
});

ok('every field and reason has a key', () => {
  assert.equal(new Set(FIELD_ORDER).size, FIELD_ORDER.length);
  assert.ok(FIELD_ORDER.includes('name'));
  assert.deepEqual(Object.keys(REASON_KEY).sort(), ['email', 'name_postcode', 'phone']);
});

console.log(`${n} passed`);
