import test from 'node:test';
import assert from 'node:assert/strict';
import { readDraft, stepProblems, writeDraft } from './onboardingCheck.js';

const full = {
  form: { company_name: 'Muster GmbH', address: 'Hauptstr. 1', postal_code: '1070', city: 'Wien', contact_person: 'A B', phone: '', website: '' },
  country: 'AT', trades: ['painting'], klein: false, tax: { vat_id: '', tax_number: '', bank_iban: '' },
};
const keys = (step, over = {}) => Object.fromEntries(Object.entries(stepProblems(step, { ...full, ...over })).map(([k, v]) => [k, v[0]]));

test('a complete form has nothing open', () => {
  for (const i of [0, 1, 2, 3, 4]) assert.deepEqual(keys(i), {});
});

test('every missing field is named, not only the first', () => {
  const form = { ...full.form, company_name: ' ', address: 'x', postal_code: '', contact_person: '' };
  assert.deepEqual(keys(3, { form, klein: null }), {
    company_name: 'sf_err_fill', address: 'sf_err_short', postal_code: 'sf_err_fill', contact_person: 'sf_err_fill',
    is_kleinunternehmer: 'sf_err_klein',
  });
  assert.deepEqual(keys(1, { form: { ...full.form, city: '' } }), { city: 'onboarding_pick_city' });
  assert.deepEqual(keys(2, { trades: [] }), { trades: 'onboarding_pick_trade' });
});

test('the postcode follows the country', () => {
  const at = (postal_code, country) => keys(3, { country, form: { ...full.form, postal_code } });
  assert.deepEqual(at('80331', 'DE'), {});
  assert.deepEqual(at('80331', 'AT'), { postal_code: 'sf_err_plz' });
  assert.deepEqual(at('1070', 'DE'), { postal_code: 'sf_err_plz' });
  assert.deepEqual(at('10a0', 'AT'), { postal_code: 'sf_err_plz' });
});

test('tax fields are checked as the server does', () => {
  assert.deepEqual(keys(3, { tax: { vat_id: 'ATU1', tax_number: '', bank_iban: 'AT12' } }),
    { vat_id: 'sf_err_vat_at', bank_iban: 'w1s_iban_invalid' });
});

test("an invite's entry has to be confirmed", () => {
  assert.deepEqual(keys(3, { handled: (k) => k !== 'address' }), { address: 'w2h_prefill_open' });
});

test('the draft is kept per account and a broken one is ignored', () => {
  const m = new Map();
  const store = { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), removeItem: (k) => m.delete(k) };
  writeDraft(7, { step: 2 }, store);
  assert.deepEqual(readDraft(7, store), { step: 2 });
  assert.equal(readDraft(8, store), null);
  m.set('sm_onboarding_7', '{broken');
  assert.equal(readDraft(7, store), null);
  writeDraft(7, null, store);
  assert.equal(m.size, 0);
  assert.equal(readDraft(7, { getItem() { throw new Error('blocked'); } }), null);
});
