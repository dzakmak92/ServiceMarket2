/* node src/pages/pro/kunden/kundenLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  nameOf, initials, firstLetter, taxOf, ago, figOf, BLANK, tabOf, inTab, tabCounts, byName,
  plzOptions, sums, headline, nextStep, fileTabOf, inFileTab, invoiceState, buildFile, byMonth,
  openPoints, yearBars,
} from './kundenLogic.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const t = (k, p) => (p ? `${k}:${JSON.stringify(p)}` : k);

ok('names, initials, letters', () => {
  assert.equal(nameOf({ name: 'Petra', company_name: 'Hausverwaltung Donaublick' }), 'Hausverwaltung Donaublick');
  assert.equal(nameOf({ name: ' Fam. Gruber ' }), 'Fam. Gruber');
  assert.equal(initials({ name: 'fam. gruber' }), 'FG');
  assert.equal(initials({}), '?');
  assert.equal(firstLetter({ name: 'Özdemir' }), '#');
  assert.equal(firstLetter({ name: 'aigner' }), 'A');
  assert.equal(firstLetter({ name: '' }), '#');
});

ok('tax ring: Bauleister, unchecked UID, plain', () => {
  assert.deepEqual(taxOf({ is_bauleister: true, vat_id_validated_at: '2026-01-01' }), { label: '§ 13b', warn: true });
  assert.deepEqual(taxOf({ is_bauleister: true }), { label: '§ 13b ?', warn: true });
  assert.deepEqual(taxOf({ type: 'business', vat_id: 'ATU1' }), { label: 'UID ?', warn: true });
  assert.deepEqual(taxOf({ type: 'business', vat_id: 'ATU1', vat_id_validated_at: 'x' }), { label: '20 %', warn: false });
  assert.deepEqual(taxOf({ type: 'private' }), { label: '20 %', warn: false });
});

ok('ago: never, today, days, months', () => {
  const now = new Date(2026, 11, 28).getTime();
  assert.equal(ago(null, t, now), 'contacts_never');
  assert.equal(ago(new Date(2026, 11, 28).toISOString(), t, now), 'contacts_today');
  assert.equal(ago(new Date(2026, 11, 18).toISOString(), t, now), 'contacts_days:{"n":10}');
  assert.equal(ago(new Date(2026, 5, 28).toISOString(), t, now), 'contacts_months:{"n":6}');
});

const A = { id: 'a', name: 'Aigner', created_at: '2026-03-01T10:00:00Z', postal_code: '4040' };
const B = { id: 'b', name: 'Berger', created_at: '2024-03-01T10:00:00Z', postal_code: '4020' };
const C = { id: 'c', company_name: 'Café Zentral', name: 'x', created_at: '2026-05-01T10:00:00Z', postal_code: '4040' };
const FIGS = {
  a: { ...BLANK, paid_year: 100, open: 50, open_n: 1, overdue: 50, overdue_n: 1 },
  b: { ...BLANK, running: 2000, running_n: 2, recurring_n: 1, paid_year: 900 },
};

ok('tabs: unknown falls back, membership, counts', () => {
  assert.equal(tabOf('nope'), 'all');
  assert.equal(tabOf('open'), 'open');
  assert.equal(figOf(FIGS, 'c'), BLANK);
  assert.ok(inTab('open', A, FIGS.a, 2026));
  assert.ok(!inTab('open', B, FIGS.b, 2026));
  assert.ok(inTab('running', B, FIGS.b, 2026));
  assert.ok(inTab('recurring', B, FIGS.b, 2026));
  assert.ok(inTab('new', C, BLANK, 2026));
  assert.ok(!inTab('new', B, FIGS.b, 2026));
  assert.deepEqual(tabCounts([A, B, C], FIGS, 2026), { all: 3, open: 1, running: 1, recurring: 1, new: 2 });
});

ok('sorting, postcodes, sums', () => {
  assert.deepEqual([C, B, A].sort(byName).map((c) => c.id), ['a', 'b', 'c']);
  assert.deepEqual(plzOptions([A, B, C, { id: 'd' }]), [['4040', 2], ['4020', 1]]);
  assert.deepEqual(sums([A, B, C], FIGS), { paid: 1000, open: 50, running: 2000 });
});

ok('headline over every customer', () => {
  const h = headline(FIGS, { total: 3, business: 1, private: 2, new_year: 2 });
  assert.deepEqual(h, { paid: 1000, paidN: 2, open: 50, openN: 1, overdueN: 1, running: 2000, runningN: 2,
    total: 3, business: 1, private: 2, newYear: 2 });
  assert.equal(headline(null, null).total, 0);
});

ok('next step: priority order', () => {
  const inv = { id: 'i', number: 'RG-1', due_date: '2026-12-01', overdue: false };
  const job = (status, mode = 'simple') => ({ id: 'j', status, mode, title: 'T' });
  const q = (status) => ({ id: 'q', status, number: 'AN-1' });
  assert.equal(nextStep(null), null);
  assert.equal(nextStep({ ...BLANK, invoice: { ...inv, overdue: true }, job: job('in_progress') }).kind, 'overdue');
  assert.equal(nextStep({ ...BLANK, invoice: inv, job: job('in_progress') }).kind, 'run');
  assert.equal(nextStep({ ...BLANK, job: job('in_progress', 'project') }).kind, 'run_project');
  assert.equal(nextStep({ ...BLANK, invoice: inv, job: job('completed') }).kind, 'done');
  assert.equal(nextStep({ ...BLANK, invoice: inv, job: job('scheduled') }).kind, 'invoice');
  assert.equal(nextStep({ ...BLANK, job: job('accepted'), quote: q('sent') }).kind, 'plan');
  assert.equal(nextStep({ ...BLANK, job: job('quoted'), quote: q('viewed') }).kind, 'quote');
  assert.equal(nextStep({ ...BLANK, job: job('quoted'), quote: q('draft') }).kind, 'quote_draft');
  assert.equal(nextStep({ ...BLANK, job: job('quoted') }).kind, 'calc');
  assert.equal(nextStep({ ...BLANK, job: job('lead'), recurring_n: 1 }).kind, 'lead');
  assert.deepEqual(nextStep({ ...BLANK, recurring_n: 2 }), { kind: 'recurring', tone: 'outline', item: null });
});

ok('invoice state', () => {
  assert.equal(invoiceState({ type: 'storno', status: 'issued' }).key, 'storno');
  assert.equal(invoiceState({ status: 'draft' }).key, 'draft');
  assert.equal(invoiceState({ status: 'issued', cancelled_at: 'x', payment_state: 'unpaid' }).key, 'cancelled');
  assert.equal(invoiceState({ status: 'issued', payment_state: 'paid' }).key, 'paid');
  assert.equal(invoiceState({ status: 'issued', payment_state: 'overdue' }).tone, 'bad');
  assert.equal(invoiceState({ status: 'issued', payment_state: 'partial' }).key, 'partial');
  assert.equal(invoiceState({ status: 'delivered', payment_state: 'unpaid' }).key, 'open');
});

const TODAY = new Date(2026, 11, 23, 10, 0);
const FILE = {
  jobs: [
    { id: 'l1', status: 'lead', mode: 'simple', title: 'Anfrage', created_at: '2026-12-01T09:00:00Z' },
    { id: 'j1', status: 'in_progress', mode: 'simple', title: 'Stiegenhaus', job_number: 'A-31',
      started_at: '2026-12-21T07:00:00Z', contract_amount: 3820.2 },
    { id: 'v1', status: 'completed', mode: 'recurring', title: 'W-01 Nov', recurring_contract_id: 'k',
      visit_date: '2026-11-10' },
    { id: 'v2', status: 'scheduled', mode: 'recurring', title: 'W-01 Jän', recurring_contract_id: 'k',
      visit_date: '2027-01-12' },
    { id: 'v3', status: 'scheduled', mode: 'recurring', title: 'W-01 Feb', recurring_contract_id: 'k',
      visit_date: '2027-02-09' },
  ],
  invoices: [
    { id: 'i1', invoice_number: 'RG-43', status: 'issued', type: 'standard', payment_state: 'partial',
      issue_date: '2026-12-06', due_date: '2027-01-05', gross_total: 2290.4, outstanding: 1290.4 },
    { id: 'i2', invoice_number: null, status: 'draft', type: 'standard', payment_state: 'unpaid',
      created_at: '2026-12-22T08:00:00Z', gross_total: 0, draft_gross: 216 },
  ],
  quotes: [{ id: 'q1', quote_number: 'AN-23', title: 'Stiegenhaus', status: 'accepted',
    decided_at: '2026-12-18T12:00:00Z', gross_total: 3962.64, viewed_count: 2 }],
  payments: [{ id: 'p1', invoice_number: 'RG-43', amount: 1000, paid_on: '2026-12-15', method: 'transfer' }],
  contracts: [{ id: 'k', title: 'Hausbetreuung', active: true, starts_on: '2026-01-10', cadence: 'monthly',
    price_per_visit: 180, next_visit: '2027-01-12' }],
};

ok('the file: every kind, newest first, only the next visit', () => {
  const ev = buildFile(FILE, TODAY);
  const ids = ev.map((e) => e.id);
  assert.deepEqual(ids, ['v-v2', 'i-i2', 'j-j1', 'q-q1', 'p-p1', 'i-i1', 'l-l1', 'v-v1', 'c-k']);
  const by = Object.fromEntries(ev.map((e) => [e.id, e]));
  assert.equal(by['l-l1'].kind, 'anf');
  assert.equal(by['l-l1'].href, '/anfragen/l1');
  assert.equal(by['j-j1'].kind, 'auf');
  assert.equal(by['j-j1'].hi, true);
  assert.equal(by['j-j1'].amount, 3820.2);
  assert.equal(by['i-i1'].kind, 'rgb');
  assert.equal(by['i-i1'].outstanding, 1290.4);
  assert.equal(by['i-i1'].href, '/my-invoices?q=RG-43');
  assert.equal(by['i-i2'].kind, 'rg');
  assert.equal(by['i-i2'].amount, 216);
  assert.equal(by['i-i2'].href, '/invoices/i2/edit');
  assert.equal(by['p-p1'].kind, 'pay');
  assert.equal(by['v-v2'].tag[1], 'next_visit');
  assert.ok(!ids.includes('v-v3'));
  assert.equal(by['c-k'].href, '/recurring');
});

ok('file tabs and month groups', () => {
  const ev = buildFile(FILE, TODAY);
  assert.equal(fileTabOf('x'), 'all');
  assert.deepEqual(ev.filter((e) => inFileTab('rg', e)).map((e) => e.id), ['i-i2', 'p-p1', 'i-i1']);
  assert.deepEqual(ev.filter((e) => inFileTab('war', e)).map((e) => e.id), ['v-v2', 'v-v1', 'c-k']);
  const g = byMonth(ev);
  assert.deepEqual(g.map((x) => [x.key, x.items.length]), [['2027-01', 1], ['2026-12', 6], ['2026-11', 1], ['2026-01', 1]]);
});

ok('open points: overdue first, then running, done, owed, planned, quotes, visits', () => {
  const pts = openPoints({
    jobs: [{ id: 'p', status: 'scheduled', mode: 'simple' }, { id: 'r', status: 'in_progress', mode: 'simple' },
      { id: 'd', status: 'completed', mode: 'simple' }, { id: 'x', status: 'closed', mode: 'simple' },
      { id: 'w', status: 'in_progress', mode: 'recurring' }],
    invoices: [
      { id: 'late', status: 'issued', type: 'standard', payment_state: 'overdue', outstanding: 5, due_date: '2020-01-01' },
      { id: 'soon', status: 'issued', type: 'standard', payment_state: 'unpaid', outstanding: 5, due_date: '2999-01-01' },
      { id: 'paid', status: 'issued', type: 'standard', payment_state: 'paid', outstanding: 0 },
    ],
    quotes: [{ id: 'q', status: 'viewed' }, { id: 'qd', status: 'draft' }],
    contracts: [{ id: 'k', active: true, next_visit: '2027-01-12' }, { id: 'k2', active: false, next_visit: 'x' }],
  }, 10);
  assert.deepEqual(pts.map((p) => p.id), ['i-late', 'j-r', 'j-d', 'i-soon', 'j-p', 'q-q', 'c-k']);
  assert.equal(pts[0].kind, 'overdue');
  assert.equal(openPoints({ jobs: [{ id: 'r', status: 'in_progress' }, { id: 's', status: 'completed' }] }, 1).length, 1);
});

ok('year bars: last four years, gaps filled', () => {
  assert.deepEqual(yearBars([{ year: 2024, paid: 3420 }, { year: 2026, paid: 7712 }], 2026),
    [{ year: 2024, paid: 3420 }, { year: 2025, paid: 0 }, { year: 2026, paid: 7712 }]);
  assert.deepEqual(yearBars([{ year: 2019, paid: 1 }, { year: 2026, paid: 2 }], 2026).map((y) => y.year),
    [2023, 2024, 2025, 2026]);
  assert.deepEqual(yearBars([], 2026), [{ year: 2026, paid: 0 }]);
});

console.log(`\n${n} passed`);
