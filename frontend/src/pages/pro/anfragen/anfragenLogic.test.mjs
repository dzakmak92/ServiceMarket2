/* node src/pages/pro/anfragen/anfragenLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  sourceBadge, ageOf, groupLeads, priceState, canPrefill, matchKeys, addressLine,
  telHref, mailHref, anfDraftId, anfrageDraft, grossRange, filterOf, receivedAt,
  appendPage, hasMore, reloadSize, PAGE, MAX_PAGE, marksSeen, AUTO_OPENED,
} from './anfragenLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const D = (y, m, d, h = 0, mi = 0) => new Date(y, m - 1, d, h, mi);

ok('source badges: calculator, every jobs.source, unknown', () => {
  assert.deepEqual(sourceBadge({ source: 'web', via_calculator: true }), { key: 'anf_src_calc', tone: 'info' });
  assert.deepEqual(sourceBadge({ source: 'web', via_calculator: false }), { key: 'source_web', tone: 'info' });
  // The widget's plain contact form (migration 095): "Kontaktformular", no price.
  assert.deepEqual(sourceBadge({ source: 'web', via_calculator: false, via_contact_form: true }),
    { key: 'w1c_src_contact', tone: 'info' });
  assert.deepEqual(sourceBadge({ source: 'phone' }), { key: 'source_phone', tone: 'muted' });
  assert.deepEqual(sourceBadge({ source: 'myhammer' }), { key: 'source_myhammer', tone: 'warn' });
  for (const s of ['email', 'whatsapp', 'referral', 'walk_in', 'repeat', 'manual']) {
    assert.equal(sourceBadge({ source: s }).key, `source_${s}`);
  }
  assert.equal(sourceBadge({ source: 'carrier pigeon' }).key, 'source_manual');
  assert.equal(sourceBadge(null).key, 'source_manual');
});

ok('the filter in the address falls back to open', () => {
  assert.equal(filterOf('new'), 'new');
  assert.equal(filterOf('declined'), 'declined');
  assert.equal(filterOf('spam'), 'spam');
  assert.equal(filterOf('everything'), 'open');
  assert.equal(filterOf(null), 'open');
});

ok('received at: captured, else created', () => {
  assert.equal(receivedAt({ lead_captured_at: 'a', created_at: 'b' }), 'a');
  assert.equal(receivedAt({ created_at: 'b' }), 'b');
  assert.equal(receivedAt({}), null);
});

ok('age: now, minutes, hours, yesterday, days, date', () => {
  const now = D(2026, 12, 28, 14, 30);
  assert.deepEqual(ageOf(new Date(2026, 11, 28, 14, 29, 40).toISOString(), now), { k: 'now', n: 0 });
  assert.deepEqual(ageOf(D(2026, 12, 28, 14, 5).toISOString(), now), { k: 'min', n: 25 });
  assert.deepEqual(ageOf(D(2026, 12, 28, 8, 0).toISOString(), now), { k: 'h', n: 6 });
  assert.deepEqual(ageOf(D(2026, 12, 27, 23, 50).toISOString(), now), { k: 'yesterday', n: 1 });
  assert.deepEqual(ageOf(D(2026, 12, 24, 9, 0).toISOString(), now), { k: 'd', n: 4 });
  const old = ageOf(D(2026, 11, 2).toISOString(), now);
  assert.equal(old.k, 'date');
  assert.equal(old.date.getMonth(), 10);
  assert.equal(ageOf(null, now), null);
  assert.equal(ageOf('not a date', now), null);
});

ok('age: early morning today is hours, not yesterday', () => {
  const now = D(2026, 12, 28, 0, 40);
  assert.deepEqual(ageOf(D(2026, 12, 27, 23, 10).toISOString(), now), { k: 'yesterday', n: 1 });
  assert.deepEqual(ageOf(D(2026, 12, 28, 0, 5).toISOString(), now), { k: 'min', n: 35 });
});

ok('groups: today, yesterday, this week, older; newest first; empty left out', () => {
  const now = D(2026, 12, 28, 14, 0);
  const L = (id, at) => ({ id, lead_captured_at: at && at.toISOString(), created_at: D(2020, 1, 1).toISOString() });
  const g = groupLeads([
    L('a', D(2026, 12, 28, 9)), L('b', D(2026, 12, 28, 13)), L('c', D(2026, 12, 27, 18)),
    L('d', D(2026, 12, 23, 8)), L('e', D(2026, 12, 21, 8)), L('f', D(2026, 11, 1)),
  ], now);
  assert.deepEqual(g.map((x) => x.key), ['today', 'yesterday', 'week', 'older']);
  assert.deepEqual(g[0].rows.map((x) => x.id), ['b', 'a']);
  assert.deepEqual(g[2].rows.map((x) => x.id), ['d']);
  assert.deepEqual(g[3].rows.map((x) => x.id), ['e', 'f']);
  assert.deepEqual(groupLeads([], now), []);
  const only = groupLeads([{ id: 'x', created_at: D(2026, 12, 28, 1).toISOString() }], now);
  assert.deepEqual(only.map((x) => x.key), ['today']);
  assert.deepEqual(groupLeads([{ id: 'nodate' }], now).map((x) => x.key), ['older']);
});

ok('price box: shown, unknown, site visit, none', () => {
  const s = priceState({ shown: { low_gross: 840, high_gross: 1550, iat: 1798000000 }, recomputed: { low_gross: 840, high_gross: 1550 } });
  assert.equal(s.kind, 'shown');
  assert.equal(s.low, 840);
  assert.equal(s.at.getTime(), 1798000000 * 1000);
  const u = priceState({ shown: null, recomputed: { low_gross: 900, high_gross: 1600 }, price_available: true });
  assert.deepEqual([u.kind, u.low, u.high], ['unknown', 900, 1600]);
  assert.equal(priceState({ shown: null, recomputed: null, price_available: false }).kind, 'visit');
  assert.equal(priceState({ job_key: 'maler.x', answers: { a: 1 } }).kind, 'none');
  assert.equal(priceState(null).kind, 'none');
  assert.equal(s.rough, false);
});

ok('price box: a job priced only after a site visit reads as a rough guide', () => {
  const r = priceState({ shown: { low_gross: 4500, high_gross: 8800 }, site_visit_required: true });
  assert.deepEqual([r.kind, r.rough], ['shown', true]);
  const u = priceState({ shown: null, recomputed: { low_gross: 4500, high_gross: 8800 }, site_visit_required: true });
  assert.deepEqual([u.kind, u.rough], ['unknown', true]);
  assert.equal(priceState({ price_available: false, site_visit_required: true }).kind, 'visit');
});

ok('prefill only with a job and at least one answer', () => {
  assert.equal(canPrefill({ job_key: 'maler.innenanstrich', answers: { wandflaeche: 80 } }), true);
  assert.equal(canPrefill({ job_key: 'maler.innenanstrich', answers: {} }), false);
  assert.equal(canPrefill({ job_key: '', answers: { a: 1 } }), false);
  assert.equal(canPrefill({ job_key: 'x', answers: [1] }), false);
  assert.equal(canPrefill(null), false);
});

ok('merge match words', () => {
  assert.deepEqual(matchKeys(['email']), ['anf_match_email']);
  assert.deepEqual(matchKeys(['phone', 'name', 'zip']), ['anf_match_phone', 'anf_match_name']);
  assert.deepEqual(matchKeys(null), []);
});

ok('address, tel: and mailto: links', () => {
  assert.equal(addressLine({ street: 'Gasse 1', zip: '1100', city: 'Wien' }), 'Gasse 1, 1100 Wien');
  assert.equal(addressLine({ city: 'Wien' }), 'Wien');
  assert.equal(addressLine(null), '');
  assert.equal(telHref('+43 660 / 123 45-67'), 'tel:+436601234567');
  assert.equal(telHref('0660 1234567'), 'tel:06601234567');
  assert.equal(telHref('+43+1'), 'tel:+431');
  assert.equal(telHref('-'), '');
  assert.equal(mailHref(' anna@example.com '), 'mailto:anna@example.com');
  assert.equal(mailHref('anna@example'), '');
  assert.equal(mailHref('a b@example.com'), '');
});

ok('the draft Kalkulieren opens: one position, the answers, the job', () => {
  const jobId = '0b2f6c1e-1111-4222-8333-944445555666';
  const d = anfrageDraft({
    jobId, jobNumber: 'A-2026-0012', trade: 'maler', tradeLabel: 'Maler',
    estimate: { job_key: 'maler.innenanstrich', answers: { wandflaeche: 80, untergrund: 'raufaser', leer: null } },
  });
  assert.equal(d.id, anfDraftId(jobId));
  assert.match(d.id, /^[A-Za-z0-9_-]{1,64}$/);
  assert.equal(d.kind, 'estimate');
  assert.equal(d.trade, 'maler');
  assert.equal(d.jobId, jobId);
  assert.deepEqual(Object.keys(d.payload.picked), ['maler.innenanstrich#1']);
  assert.deepEqual(d.payload.picked['maler.innenanstrich#1'],
    { checked: true, open: true, answers: { wandflaeche: 80, untergrund: 'raufaser' } });
  assert.equal(d.payload.customer, null);
  assert.equal(anfrageDraft({ jobId, trade: 'maler', estimate: { job_key: 'x', answers: {} } }), null);
  assert.equal(anfrageDraft({ jobId, trade: '', estimate: { job_key: 'x', answers: { a: 1 } } }), null);
});

ok('draft ids are per job and safe for the drafts API', () => {
  assert.equal(anfDraftId('ab-12'), 'anf_ab-12');
  assert.notEqual(anfDraftId('a'), anfDraftId('b'));
  assert.equal(anfDraftId('a/b?c'), 'anf_abc');
  assert.ok(anfDraftId('x'.repeat(200)).length <= 64);
});

ok('gross range: the website calculator rounding', () => {
  // 700–1291 net at 20 %: 840 down to 840, 1549.2 up to 1550
  assert.deepEqual(grossRange([700, 1291], 20), { low: 840, high: 1550 });
  assert.deepEqual(grossRange([701.5, 1290.01], 20), { low: 840, high: 1550 });
  // a single figure gets ±15 %: 1000 → 850–1150 net → 1020–1380 gross
  assert.deepEqual(grossRange([1000, 1000], 20), { low: 1020, high: 1380 });
  // Kleinunternehmer: no VAT
  assert.deepEqual(grossRange([100, 205], 0), { low: 100, high: 210 });
  // a near-single figure is banded too: 10.2 → 8.67–11.73 → 0–20
  assert.deepEqual(grossRange([10, 10.4], 0), { low: 0, high: 20 });
  assert.equal(grossRange([0, 0], 20), null);
  assert.equal(grossRange(null, 20), null);
  assert.equal(grossRange(['x', 5], 20), null);
});

ok('paging: appended once, "more" while short of the total, reload keeps what was on hand', () => {
  const a = [{ id: '1' }, { id: '2' }];
  assert.deepEqual(appendPage(a, [{ id: '2' }, { id: '3' }]).map((l) => l.id), ['1', '2', '3']);
  assert.deepEqual(appendPage([], [{ id: 'x' }, { id: 'x' }]).map((l) => l.id), ['x']);
  assert.deepEqual(appendPage(null, null), []);
  assert.equal(hasMore(a, 3), true);
  assert.equal(hasMore(a, 2), false);
  assert.equal(hasMore([], undefined), false);
  assert.equal(reloadSize(0), PAGE);
  assert.equal(reloadSize(120), 120);
  assert.equal(reloadSize(900), MAX_PAGE);
});

ok('only an explicit open marks a lead seen, not the row a desk opens by itself', () => {
  assert.equal(marksSeen({ is_new: true }, null), true);                  // click, deep link, notification
  assert.equal(marksSeen({ is_new: true }, { [AUTO_OPENED]: true }), false);
  assert.equal(marksSeen({ is_new: true }, { other: 1 }), true);
  assert.equal(marksSeen({ is_new: false }, null), false);
  assert.equal(marksSeen(null, null), false);
});

console.log(`${n} passed`);
