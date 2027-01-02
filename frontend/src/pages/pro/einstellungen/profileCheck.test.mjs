import test from 'node:test';
import assert from 'node:assert/strict';
import { FIELD_AT, profileProblems, taxCountryNote } from './profileCheck.js';
import { followIban, isBicOk } from '../../../utils/ibanBicLookup.js';

test('only changed fields are checked, each with its own sentence', () => {
  assert.deepEqual(profileProblems({}), {});
  assert.deepEqual(profileProblems({
    business_name: ' ', business_address: '', years_experience: -3, vat_id: 'U123', bank_iban: 'AT00 1234 5678 9012 3456',
    bank_bic: 'ABC', website: 'no dot', review_url: 'http://x.at',
  }), {
    business_name: 'sf_err_name', business_address: 'sf_err_address', years_experience: 'sf_err_years', vat_id: 'w1s_vat_id_invalid',
    bank_iban: 'w1s_iban_invalid', bank_bic: 'set_bic_format', website: 'w2h_website_bad', review_url: 'b5jo_url_bad',
  });
  assert.deepEqual(profileProblems({ vat_id: 'ATU123' }), { vat_id: 'sf_err_vat_at' });
  assert.deepEqual(profileProblems({ vat_id: 'DE12345678' }), { vat_id: 'sf_err_vat_de' });
  assert.deepEqual(profileProblems({ vat_id: 'atu 12345678', bank_iban: '', bank_bic: 'bkauatww', years_experience: 0, website: '' }), {});
  for (const k of Object.keys(profileProblems({ business_name: '', bank_bic: 'X' }))) assert.ok(FIELD_AT[k]);
});

test('BIC and bank name change with the bank', () => {
  const saved = { bank_iban: 'AT48 3200 0000 1234 5864', bank_bic: 'RZOOAT2LXXX', bank_name: 'Raiffeisen Zentralbank' };
  const half = followIban(saved, 'AT61 1904', saved.bank_iban, saved);
  assert.equal(half.form.bank_bic, 'RZOOAT2LXXX');
  const at = followIban(half.form, 'AT61 1904 3002 3457 3201', half.of, saved);
  assert.deepEqual([at.form.bank_bic, at.form.bank_name], ['BKAUATWWXXX', 'Bank Austria']);
  const de = followIban(at.form, 'DE89 3704 0044 0532 0130 00', at.of, saved);
  assert.deepEqual([de.form.bank_bic, de.form.bank_name], ['COBADEFFXXX', 'Commerzbank']);
  // a bank the table does not know: empty, not the old one
  const fr = followIban(de.form, 'FR14 2004 1010 0505 0001 3M02 606', de.of, saved);
  assert.deepEqual([fr.form.bank_bic, fr.form.bank_name], ['', '']);
});

test('the same bank keeps what was typed, an empty field is filled', () => {
  const f = { bank_iban: '', bank_bic: '', bank_name: 'Meine Bank' };
  const r = followIban(f, 'AT61 1904 3002 3457 3201', '', {});
  assert.deepEqual([r.form.bank_bic, r.form.bank_name], ['BKAUATWWXXX', 'Meine Bank']);
  const again = followIban({ ...r.form, bank_bic: 'BKAUATWW' }, 'AT611904300234573201', r.of, {});
  assert.equal(again.form.bank_bic, 'BKAUATWW');
});

test('back to the saved bank takes the saved BIC', () => {
  const saved = { bank_iban: 'AT61 1904 3002 3457 3201', bank_bic: 'BKAUATWW', bank_name: 'Hausbank' };
  const de = followIban(saved, 'DE89370400440532013000', saved.bank_iban, saved);
  const r = followIban(de.form, saved.bank_iban, de.of, saved);
  assert.deepEqual([r.form.bank_bic, r.form.bank_name], ['BKAUATWW', 'Hausbank']);
});

test('the shape of a BIC', () => {
  for (const ok of ['', 'BKAUATWW', 'bkau atww xxx']) assert.ok(isBicOk(ok), ok);
  for (const bad of ['ABC', '12345678', 'BKAUATWWXX']) assert.ok(!isBicOk(bad), bad);
});

test('what the settings say about the tax country', () => {
  assert.deepEqual(taxCountryNote('AT', 'AT', 'AT'), { kind: 'now', country: 'AT' });
  assert.deepEqual(taxCountryNote('DE', 'AT', 'AT'), { kind: 'next', country: 'DE' });
  assert.deepEqual(taxCountryNote('DE', 'DE', 'AT'), { kind: 'fix', country: 'DE' });
  assert.deepEqual(taxCountryNote('CH', 'AT', 'DE'), { kind: 'other', country: 'DE' });
});
