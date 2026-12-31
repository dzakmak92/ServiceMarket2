/* Data-safety rules that live in the browser: per-account drafts (cx-03),
   the offline queue's owner and auth handling (crm-03) and the settings
   form's changed-fields diff (cx-01). */
import { scopedKey, setScopeUser, onAccountChange } from '../utils/userScope';
import { listDrafts, saveDraft } from '../utils/calcDrafts';
import { changedFields } from '../utils/changedFields';
import { belongsTo, isPermanent, isAuthWait } from '../offline/queue';

beforeEach(() => {
  localStorage.clear();
  setScopeUser(null);
});

test('drafts are per account and invisible without one', () => {
  setScopeUser('A');
  saveDraft({ id: 'd1', kind: 'estimate', trade: 'fliesen', title: 'Fliesen', net: 732 });
  expect(listDrafts().map((d) => d.id)).toEqual(['d1']);
  expect(localStorage.getItem('sm_calc_drafts_v1')).toBeNull();
  expect(localStorage.getItem('sm_calc_drafts_v1:A')).not.toBeNull();

  setScopeUser(null);
  expect(listDrafts()).toEqual([]);
  saveDraft({ id: 'ghost', title: 'x' });   // nobody signed in: not stored
  setScopeUser('B');
  expect(listDrafts()).toEqual([]);

  setScopeUser('A');
  expect(listDrafts().map((d) => d.id)).toEqual(['d1']);
});

test('old global drafts go to a restored session, never to a fresh sign-in', () => {
  const legacy = JSON.stringify([{ id: 'old', updatedAt: new Date().toISOString() }]);
  localStorage.setItem('sm_calc_drafts_v1', legacy);
  localStorage.setItem('folierung_settings_v1', '{"priceBasis":"net"}');
  setScopeUser(null, { restored: true });          // logged-out load: kept for now
  expect(localStorage.getItem('sm_calc_drafts_v1')).toBe(legacy);

  setScopeUser('B');                                // a fresh sign-in
  expect(localStorage.getItem('sm_calc_drafts_v1')).toBeNull();
  expect(listDrafts()).toEqual([]);
  // the price list (no customer data) is kept for the account that signed in
  expect(localStorage.getItem('folierung_settings_v1:B')).toBe('{"priceBasis":"net"}');

  setScopeUser(null);
  localStorage.setItem('sm_calc_drafts_v1', legacy);
  setScopeUser('A', { restored: true });            // the browser's own pro
  expect(listDrafts().map((d) => d.id)).toEqual(['old']);
  expect(localStorage.getItem('sm_calc_drafts_v1')).toBeNull();
});

test('scoped keys and account-change callbacks', () => {
  expect(scopedKey('x')).toBeNull();
  const seen = [];
  const off = onAccountChange((id) => seen.push(id));
  setScopeUser('A'); setScopeUser('A'); setScopeUser('B'); setScopeUser(null);
  off();
  expect(seen).toEqual(['A', 'B', null]);
  setScopeUser('A');
  expect(scopedKey('x')).toBe('x:A');
});

test('settings send only what changed', () => {
  const base = { business_name: 'Probe Bau', vat_id: 'DE1', service_categories: ['a'], business_country: 'DE' };
  expect(changedFields(base, { ...base })).toEqual({});
  expect(changedFields(base, { ...base, vat_id: '' })).toEqual({ vat_id: '' });
  expect(changedFields(base, { ...base, service_categories: ['a', 'b'] }))
    .toEqual({ service_categories: ['a', 'b'] });
});

test('queued writes wait for their own account', () => {
  expect(belongsTo({ user_id: 'A' }, 'A')).toBe(true);
  expect(belongsTo({ user_id: 'A' }, 'B')).toBe(false);
  expect(belongsTo({ user_id: 'A' }, null)).toBe(false);
  expect(belongsTo({}, 'B')).toBe(true);   // written before entries had an owner
  // 401, or another account's: keep and wait; other 4xx: refused for good
  expect(isAuthWait(401) && isAuthWait(403, 'other_account')).toBe(true);
  expect(isPermanent(401) || isPermanent(403, 'other_account')).toBe(false);
  expect(isPermanent(403)).toBe(true);
  expect(isPermanent(422) && isPermanent(404)).toBe(true);
  expect(isPermanent(408) || isPermanent(429) || isPermanent(500)).toBe(false);
});
