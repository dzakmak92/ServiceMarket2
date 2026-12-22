// node utils/phone.test.mjs — same cases as backend/tests/test_customers_portal.py
import assert from 'node:assert/strict';
import { e164Digits, waLink } from './phone.js';

const cases = [
  ['0151 2345678', 'DE', '491512345678'],
  ['0664 1112233', 'AT', '436641112233'],
  ['+49 151 2345678', 'AT', '491512345678'],
  ['0049 151 2345678', 'AT', '491512345678'],
  ['(0)664/111 22 33', 'AT', '436641112233'],
  ['+43 (0) 664 111 22 33', 'DE', '436641112233'],
  ['+49 (0)151 2345678', 'AT', '491512345678'],
  ['06 1234 5678', 'IT', '390612345678'],
  ['612 345 678', 'ES', '34612345678'],
  ['4366412345678', 'AT', '4366412345678'],
  ['123', 'AT', null],
  ['', 'AT', null],
];
for (const [raw, c, want] of cases) assert.equal(e164Digits(raw, c), want, `${raw} ${c}`);
assert.equal(waLink('0151 2345678', 'DE', 'Hallo'), 'https://wa.me/491512345678?text=Hallo');
assert.equal(waLink('', 'DE', 'a b'), 'https://wa.me/?text=a%20b');
console.log('phone ok');
