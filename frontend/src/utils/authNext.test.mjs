/* node src/utils/authNext.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import { safeNext, nextFrom } from './authNext.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };

ok('an app path is kept, with its query and hash', () => {
  assert.equal(safeNext('/anfragen/0b9c-12'), '/anfragen/0b9c-12');
  assert.equal(safeNext('/estimate?job=1&from=anfrage'), '/estimate?job=1&from=anfrage');
  assert.equal(safeNext('/projects/1#tab'), '/projects/1#tab');
});

ok('anything that leaves the app is refused', () => {
  assert.equal(safeNext('https://evil.example/'), null);
  assert.equal(safeNext('//evil.example/x'), null);
  assert.equal(safeNext('/\\evil.example'), null);
  assert.equal(safeNext('/a\\b'), null);
  assert.equal(safeNext('javascript:alert(1)'), null);
  assert.equal(safeNext('anfragen'), null);
  assert.equal(safeNext(''), null);
  assert.equal(safeNext(null), null);
  assert.equal(safeNext({}), null);
  assert.equal(safeNext('/x\nSet-Cookie'), null);
  assert.equal(safeNext(`/${'a'.repeat(600)}`), null);
});

ok('the sign-in and onboarding pages are not a destination', () => {
  assert.equal(safeNext('/auth'), null);
  assert.equal(safeNext('/auth?next=/x'), null);
  assert.equal(safeNext('/onboarding'), null);
  assert.equal(safeNext('/authors'), '/authors');
});

ok('router state wins over ?next=, both are checked', () => {
  const state = { from: { pathname: '/anfragen/abc', search: '?x=1', hash: '' } };
  assert.equal(nextFrom(state, '?next=/quotes'), '/anfragen/abc?x=1');
  assert.equal(nextFrom(null, '?next=%2Fanfragen%2Fabc'), '/anfragen/abc');
  assert.equal(nextFrom({ from: { pathname: '//evil' } }, '?next=/quotes'), '/quotes');
  assert.equal(nextFrom(undefined, '?next=https://evil.example'), null);
  assert.equal(nextFrom(undefined, ''), null);
});

console.log(`${n} passed`);
