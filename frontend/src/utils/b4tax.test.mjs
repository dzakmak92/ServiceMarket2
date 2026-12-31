// node --test src/utils/b4tax.test.mjs — limit card, cash notice, register fields
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { kleinView } from './kleinLimit.js';
import { showCashNotice } from './cashNotice.js';
import { REGISTER_FIELDS, REGISTER_MAX, registerInputs, registerValues }
  from '../pages/pro/einstellungen/registerFields.js';

const at = (o) => ({ applies: true, limits_known: true, country: 'AT', limit_current: 55000,
  limit_previous: 55000, state: 'ok', next_year: 'ok', previous_over: false, ...o });
const de = (o) => at({ country: 'DE', limit_current: 100000, limit_previous: 25000, ...o });

test('no card without the flag, no comparison before 2025', () => {
  assert.equal(kleinView({ applies: false }), null);
  assert.equal(kleinView(null), null);
  assert.deepEqual(kleinView({ applies: true, limits_known: false }),
    { bars: [], warn: false, notes: ['b4t_old'] });
});

test('Austria: one limit, a sentence per state', () => {
  assert.deepEqual(kleinView(at()), { bars: [55000], warn: false, notes: ['b4t_at_ok'] });
  for (const [state, key] of [['near', 'b4t_at_near'], ['tolerance', 'b4t_at_tol'], ['over', 'b4t_at_over']]) {
    const v = kleinView(at({ state, next_year: state === 'near' ? 'near' : 'over' }));
    assert.equal(v.warn, true);
    assert.deepEqual(v.notes, [key]);
  }
  assert.equal(kleinView(at({ previous_over: true })).warn, true);
});

test('Germany: both limits, next year and the start-year rule', () => {
  const v = kleinView(de({ next_year: 'over' }));
  assert.deepEqual(v.bars, [25000, 100000]);
  assert.equal(v.warn, true);
  assert.deepEqual(v.notes, ['b4t_de_next_over', 'b4t_de_start']);
  assert.deepEqual(kleinView(de()).notes, ['b4t_de_ok', 'b4t_de_start']);
  assert.deepEqual(kleinView(de({ state: 'over', next_year: 'over' })).notes, ['b4t_de_over']);
});

test('cash-register notice: Austria, cash and card only', () => {
  assert.equal(showCashNotice('AT', 'cash'), true);
  assert.equal(showCashNotice('AT', 'card'), true);
  assert.equal(showCashNotice('AT', 'transfer'), false);
  assert.equal(showCashNotice('DE', 'cash'), false);
  assert.equal(showCashNotice(null, 'cash'), false);
});

test('register fields: directors only in Germany, blanks as empty text', () => {
  const keys = (c) => registerInputs(c).map(([k]) => k);
  assert.equal(keys('AT').includes('managing_directors'), false);
  assert.deepEqual([...keys('DE')].sort(), [...REGISTER_FIELDS].sort());
  assert.deepEqual(registerValues({ legal_form: 'e.U.', register_seat: null }), {
    legal_form: 'e.U.', register_seat: '', register_court: '', register_number: '', managing_directors: '' });
  assert.deepEqual(Object.keys(REGISTER_MAX).sort(), [...REGISTER_FIELDS].sort());
});

test('b4t_ texts: all four languages, same keys and placeholders, every used key exists', () => {
  const src = readFileSync(new URL('../translations/index.js', import.meta.url), 'utf8');
  const blocks = src.split('\n').filter((l) => l.startsWith('    b4t_title:'))
    .map((l) => JSON.parse(`{${l.trim().replace(/,$/, '').replace(/(^|", )(b4t_\w+):/g, '$1"$2":')}}`));
  assert.equal(blocks.length, 4);
  const vars = (s) => (s.match(/\{\w+\}/g) || []).sort();
  for (const b of blocks) {
    assert.deepEqual(Object.keys(b), Object.keys(blocks[0]));
    for (const k of Object.keys(b)) assert.deepEqual(vars(b[k]), vars(blocks[0][k]), k);
  }
  for (const [, label] of [...registerInputs('AT'), ...registerInputs('DE')]) assert.ok(blocks[0][label], label);
  // The old text named a limit that ended with 2024.
  assert.equal(/kleinunternehmer_help:.*35/.test(src), false);
});
