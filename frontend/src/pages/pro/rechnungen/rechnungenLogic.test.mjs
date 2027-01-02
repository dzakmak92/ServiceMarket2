/* node src/pages/pro/rechnungen/rechnungenLogic.test.mjs  (from frontend/) */
import assert from 'node:assert/strict';
import {
  listFilter, exportFilter, normalizeRow, snapshotName, snap, dayOf, daysBetween,
  rowState, dunningDots, pageSums, overdueSummary, draftSummary, historySteps,
  nextMove, flowSteps, outstandingOf, MAIN_TABS, MORE_TABS, PHONE_TABS,
  lineGap, termsOf, readList, writeList,
} from './rechnungenLogic.js';
import { stage, reminderText, reminderMailto } from './dunning.js';

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log('ok -', name); };
const T = new Date(2026, 11, 28, 10, 0);   // 28 Dec 2026, 10:00 local

ok('tab filters: the old six send what they always sent', () => {
  assert.deepEqual(listFilter('all'), {});
  assert.deepEqual(listFilter('issued'), { status: 'issued' });
  assert.deepEqual(listFilter('cancelled'), { status: 'cancelled' });
  assert.deepEqual(listFilter('storno'), { type: 'storno' });
  assert.deepEqual(listFilter('partial'), { payment_state: 'partial' });
  assert.deepEqual(listFilter('paid'), { payment_state: 'paid' });
});

ok('tab filters: the new ones', () => {
  assert.deepEqual(listFilter('unpaid'), { payment_state: 'open' });
  assert.deepEqual(listFilter('overdue'), { payment_state: 'overdue' });
  assert.deepEqual(listFilter('draft'), { status: 'draft' });
  for (const k of [...MAIN_TABS, ...MORE_TABS, ...PHONE_TABS]) assert.equal(typeof listFilter(k), 'object');
});

ok('the phone has every filter the desktop has', () => {
  for (const k of [...MAIN_TABS, ...MORE_TABS]) assert.ok(PHONE_TABS.includes(k), k);
});

ok('a line is only blank when nothing was typed; money without a text is a gap', () => {
  assert.equal(lineGap({ description: '', qty: 1, unit_price: null }), 'blank');
  assert.equal(lineGap({ description: '  ', qty: 1, unit_price: 0 }), 'blank');
  assert.equal(lineGap({ description: '', qty: 2, unit_price: 50 }), 'desc');
  assert.equal(lineGap({ description: '', qty: 1, unit_price: 50 }), 'desc');
  assert.equal(lineGap({ description: 'Farbe', qty: null, unit_price: 50 }), 'qty');
  assert.equal(lineGap({ description: 'Farbe', qty: 1, unit_price: null }), 'price');
  assert.equal(lineGap({ description: 'Gratis', qty: 1, unit_price: 0 }), null);
});

ok('payment days: 0 is at once, only an empty field is the default', () => {
  assert.equal(termsOf('0'), 0);
  assert.equal(termsOf(''), 14);
  assert.equal(termsOf(null, 30), 30);
  assert.equal(termsOf('500'), 180);
  assert.equal(termsOf('-3'), 0);
});

ok('the list state survives the address; defaults and strangers do not', () => {
  const st = { status: 'overdue', sort: 'due_date', order: 'asc', year: 2026, month: 12, q: 'Gruber & Co' };
  assert.deepEqual(readList(writeList('', st)), st);
  assert.equal(writeList('', readList('')), '');
  assert.equal(writeList('?new=7', readList('')), '?new=7');
  assert.equal(readList('?status=quatsch').status, 'all');
  assert.equal(readList('?month=5').month, null);
});

ok('export filter: as before for the old tabs, status for drafts', () => {
  assert.deepEqual(exportFilter('all'), {});
  assert.deepEqual(exportFilter('storno'), {});
  assert.deepEqual(exportFilter('issued'), { status: 'issued' });
  assert.deepEqual(exportFilter('cancelled'), { status: 'cancelled' });
  assert.deepEqual(exportFilter('unpaid'), { payment_status: 'open' });
  assert.deepEqual(exportFilter('paid'), { payment_status: 'paid' });
  assert.deepEqual(exportFilter('overdue'), { payment_status: 'overdue' });
  assert.deepEqual(exportFilter('draft'), { status: 'draft' });
});

ok('normalizeRow: Postgres names to the screen names; drafts by their lines', () => {
  const r = normalizeRow({ status: 'issued', gross_total: 980, net_total: 816.67, issue_date: '2026-12-27',
    payment_terms_days: 14, payment_state: 'unpaid', type: 'standard', customer_name: 'Fam. Gruber' });
  assert.equal(r.brutto_total, 980);
  assert.equal(r.netto_total, 816.67);
  assert.equal(r.invoice_date, '2026-12-27');
  assert.equal(r.payment_due_days, 14);
  assert.equal(r.payment_status, 'unpaid');
  assert.equal(r.is_storno, false);
  assert.equal(r.customer_snapshot.name, 'Fam. Gruber');
  const d = normalizeRow({ status: 'draft', gross_total: 0, draft_gross: 288, draft_net: 240, type: 'standard',
    customer_snapshot: '{"name":"KT"}' });
  assert.equal(d.brutto_total, 288);
  assert.equal(d.netto_total, 240);
  assert.equal(d.customer_snapshot.name, 'KT');
  assert.equal(normalizeRow({ type: 'storno' }).is_storno, true);
});

ok('snapshot helpers', () => {
  assert.equal(snapshotName({ customer_snapshot: '{"name":"A"}' }), 'A');
  assert.equal(snapshotName({ customer_snapshot: 'oops' }), '');
  assert.equal(snapshotName({}), '');
  assert.deepEqual(snap('{"a":1}'), { a: 1 });
  assert.deepEqual(snap(null), {});
  assert.deepEqual(snap({ b: 2 }), { b: 2 });
});

ok('days: calendar days, local', () => {
  assert.equal(dayOf('2026-12-11').getDate(), 11);
  assert.equal(daysBetween('2026-12-11', T), 17);
  assert.equal(daysBetween('2026-12-28', T), 0);
  assert.equal(daysBetween('2027-01-10', T), -13);
  assert.equal(daysBetween(null, T), null);
});

ok('rowState: every kind of row', () => {
  const base = { status: 'issued', type: 'standard', brutto_total: 1188, paid_total: 0, outstanding: 1188 };
  assert.equal(rowState({ ...base, status: 'draft' }, T).key, 'draft');
  assert.equal(rowState({ ...base, cancelled_by_storno_id: 'x' }, T).key, 'cancelled');
  assert.equal(rowState({ ...base, status: 'cancelled' }, T).key, 'cancelled');
  assert.equal(rowState({ ...base, type: 'storno', is_storno: true, brutto_total: -1188 }, T).key, 'storno');
  assert.equal(rowState({ ...base, paid_total: 1188, outstanding: 0 }, T).key, 'paid');
  const late = rowState({ ...base, due_date: '2026-12-11' }, T);
  assert.equal(late.key, 'overdue');
  assert.equal(late.late, 17);
  assert.equal(late.open, 1188);
  assert.equal(rowState({ ...base, due_date: '2027-01-10' }, T).key, 'sent');
  assert.equal(rowState({ ...base, due_date: '2026-12-28' }, T).key, 'sent');    // due today: not late yet
  assert.equal(rowState({ ...base, paid_total: 1000, outstanding: 188, due_date: '2027-01-05' }, T).key, 'partial');
  // Part-paid and past due: overdue wins, the open part stays on the row.
  const pl = rowState({ ...base, paid_total: 1000, outstanding: 188, due_date: '2026-12-01' }, T);
  assert.equal(pl.key, 'overdue');
  assert.equal(pl.open, 188);
});

ok('outstanding: the server figure, else gross − paid', () => {
  assert.equal(outstandingOf({ outstanding: 12 }), 12);
  assert.equal(outstandingOf({ brutto_total: 100, paid_total: 30 }), 70);
  assert.equal(outstandingOf({ brutto_total: 100, paid_total: 130 }), 0);
});

ok('dunning dots', () => {
  assert.deepEqual(dunningDots({}, {}), { sent: 0, due: false, stage: 0 });
  assert.deepEqual(dunningDots({}, { overdue: true }), { sent: 0, due: true, stage: 1 });
  assert.deepEqual(dunningDots({ last_reminder_level: 'reminder' }, { overdue: true, waiting: true }),
    { sent: 1, due: false, stage: 1 });
  assert.deepEqual(dunningDots({ last_reminder_level: 'first' }, { overdue: true }), { sent: 2, due: true, stage: 3 });
  assert.deepEqual(dunningDots({ last_reminder_level: 'second' }, { overdue: true }), { sent: 3, due: false, stage: 3 });
});

ok('page sums: no drafts; cancelled and credit notes owe nothing', () => {
  const rows = [
    { status: 'draft', brutto_total: 288 },
    { status: 'issued', type: 'standard', brutto_total: 2840, outstanding: 2840 },
    { status: 'issued', type: 'standard', brutto_total: 2290.4, paid_total: 1000, outstanding: 1290.4 },
    { status: 'issued', type: 'standard', brutto_total: 216, paid_total: 216, outstanding: 0 },
    { status: 'cancelled', type: 'standard', brutto_total: 100, outstanding: 100, cancelled_by_storno_id: 'x' },
    { status: 'issued', type: 'storno', is_storno: true, brutto_total: -100, outstanding: -100 },
  ];
  assert.deepEqual(pageSums(rows), { count: 5, gross: 5346.4, open: 4130.4 });
  assert.deepEqual(pageSums([]), { count: 0, gross: 0, open: 0 });
});

ok('overdue and draft summaries', () => {
  assert.deepEqual(overdueSummary([{ outstanding: 1188, days_overdue: 12 }, { outstanding: 10.1, days_overdue: 3 }]),
    { count: 2, sum: 1198.1, maxDays: 12 });
  assert.deepEqual(overdueSummary(null), { count: 0, sum: 0, maxDays: 0 });
  assert.deepEqual(draftSummary([{ draft_gross: 288 }, { draft_gross: 8947.2 }]), { count: 2, sum: 9235.2 });
});

ok('history: overdue invoice, nothing paid, no reminder yet', () => {
  const inv = { status: 'issued', type: 'standard', brutto_total: 1188, outstanding: 1188, issue_date: '2026-11-27', due_date: '2026-12-11' };
  const st = historySteps(inv, { today: T, overdueRow: { next_reminder_level: 'reminder', reminder_level_now: 'reminder' } });
  assert.deepEqual(st.map((s) => [s.key, s.state, s.title]), [
    ['issued', 'done', 'rsr_h_issued'],
    ['due', 'done', 'rsr_h_due'],
    ['next', 'late', 'overdue_stage_reminder'],
  ]);
});

ok('history: reminder sent, waiting for the next level', () => {
  const inv = { status: 'issued', type: 'standard', brutto_total: 1188, outstanding: 1188, issue_date: '2026-11-27',
    due_date: '2026-12-11', last_reminder_level: 'reminder' };
  const st = historySteps(inv, { today: T, reminders: [{ id: 'r1', level: 'reminder', sent_on: '2026-12-20' }],
    overdueRow: { next_reminder_level: 'first', reminder_level_now: 'reminder', next_reminder_from: '2026-12-27' } });
  assert.deepEqual(st.map((s) => [s.key, s.state]), [['issued', 'done'], ['due', 'done'], ['rem-r1', 'done'], ['next', 'next']]);
  assert.equal(st[3].title, 'overdue_stage_first');
  assert.equal(st[3].date, '2026-12-27');
});

ok('history: part paid before the due date, still waiting', () => {
  const inv = { status: 'issued', type: 'standard', brutto_total: 2290.4, paid_total: 1000, outstanding: 1290.4,
    issue_date: '2026-12-06', due_date: '2027-01-05' };
  const st = historySteps(inv, { today: T, payments: [{ id: 'p1', amount: 1000, paid_on: '2026-12-15' }] });
  assert.deepEqual(st.map((s) => [s.key, s.state, s.title]), [
    ['issued', 'done', 'rsr_h_issued'],
    ['pay-p1', 'done', 'rsr_h_paid_part'],
    ['wait', 'now', 'rsr_h_waiting'],
  ]);
  assert.equal(st[2].open, 1290.4);
});

ok('history: paid — the settling payment reads "Bezahlt", no extra step', () => {
  const inv = { status: 'issued', type: 'standard', brutto_total: 216, paid_total: 216, outstanding: 0,
    issue_date: '2026-12-01', due_date: '2026-12-15' };
  const st = historySteps(inv, { today: T, payments: [{ id: 'p', amount: 216, paid_on: '2026-12-14' }] });
  assert.deepEqual(st.map((s) => [s.key, s.title]), [['issued', 'rsr_h_issued'], ['pay-p', 'rsr_h_paid']]);
});

ok('history: paid late shows the due date in between', () => {
  const inv = { status: 'issued', type: 'standard', brutto_total: 216, paid_total: 216, outstanding: 0,
    issue_date: '2026-11-01', due_date: '2026-11-15' };
  const st = historySteps(inv, { today: T, payments: [{ id: 'p', amount: 216, paid_on: '2026-11-20' }] });
  assert.deepEqual(st.map((s) => s.key), ['issued', 'due', 'pay-p']);
});

ok('history: cancelled with a refund; draft', () => {
  const inv = { status: 'cancelled', type: 'standard', cancelled_by_storno_id: 'x', brutto_total: 100, paid_total: 0,
    issue_date: '2026-12-01', cancelled_at: '2026-12-10T10:00:00Z' };
  const st = historySteps(inv, { today: T, payments: [{ id: 'a', amount: 100, paid_on: '2026-12-02' }, { id: 'b', amount: -100, paid_on: '2026-12-12' }] });
  assert.deepEqual(st.map((s) => [s.key, s.title]), [['issued', 'rsr_h_issued'], ['pay-a', 'rsr_h_paid_part'], ['pay-b', 'rsr_h_refund'], ['cancelled', 'rsr_h_cancelled']]);
  assert.deepEqual(historySteps({ status: 'draft' }).map((s) => s.state), ['now', 'next']);
});

ok('next move', () => {
  const b = { status: 'issued', type: 'standard', brutto_total: 100, outstanding: 100 };
  assert.equal(nextMove({ ...b, status: 'draft' }).kind, 'draft');
  assert.equal(nextMove({ ...b, due_date: '2027-01-10' }, { today: T }).kind, 'await');
  assert.equal(nextMove({ ...b, due_date: '2026-12-01' }, { today: T }).kind, 'remind');
  assert.deepEqual(nextMove({ ...b, due_date: '2026-12-01' }, { today: T, overdueRow: { next_reminder_from: '2027-01-02' } }),
    { kind: 'remind_wait', from: '2027-01-02' });
  assert.equal(nextMove({ ...b, paid_total: 100, outstanding: 0 }, { today: T }).kind, 'paid');
  assert.equal(nextMove({ ...b, cancelled_by_storno_id: 'x', paid_total: 50 }).kind, 'refund');
  assert.equal(nextMove({ ...b, cancelled_by_storno_id: 'x' }).kind, 'cancelled');
  assert.equal(nextMove({ ...b, type: 'storno', brutto_total: -100 }).kind, 'storno');
  assert.equal(nextMove({ ...b, type: 'storno', brutto_total: -100, paid_total: -20 }).kind, 'storno_paid');
});

ok('flow bar: job, invoice, payment', () => {
  const inv = { status: 'issued', type: 'standard', job_id: 'j', job_number: 'A-1', brutto_total: 100, outstanding: 100,
    issue_date: '2026-11-27', due_date: '2026-12-11' };
  assert.deepEqual(flowSteps(inv, { today: T, job: { completed_at: '2026-11-26' } }).map((s) => [s.key, s.st]),
    [['job', 'done'], ['invoice', 'late'], ['pay', '']]);
  assert.deepEqual(flowSteps({ ...inv, job_id: null, paid_total: 100, outstanding: 0 }, { today: T }).map((s) => [s.key, s.st]),
    [['invoice', 'done'], ['pay', 'done']]);
  assert.deepEqual(flowSteps({ ...inv, cancelled_by_storno_id: 'x' }, { today: T }).map((s) => s.key), ['job', 'invoice']);
});

ok('dunning: stage and text, moved unchanged from the Überfällig page', () => {
  const r = { invoice_number: 'RG-1', customer_name: 'Fam. A', outstanding: 10, due_date: '2026-12-11',
    days_overdue: 17, next_reminder_level: 'first', reminder_level_now: 'first', share_token: 'tok',
    customer_email: 'a@b.c' };
  const s = stage(r);
  assert.equal(s.key, 'first');
  assert.equal(s.waiting, false);
  assert.equal(s.urgency, 'first');
  assert.equal(stage({ last_reminder_level: 'reminder', days_overdue: 3 }).key, 'first');
  assert.equal(stage({ days_overdue: 40 }).key, 'reminder');
  const t = (k) => ({ overdue_subject_first: '1. Mahnung', overdue_greeting: 'Hallo', overdue_body_first: 'RG {number} {amount} {due} {days}',
    overdue_bank: 'Konto', overdue_reference: 'Zweck', overdue_pay_link: 'Link', overdue_signoff: 'Gruß' }[k] || k);
  const txt = reminderText(r, { t, pro: { bank_iban: 'AT00', bank_account_holder: 'MT', business_name: 'Malerei' },
    fmtEur: (v) => `€${v}`, fmtDate: (d) => d, origin: 'https://x' });
  assert.equal(txt, '1. Mahnung: RG-1\n\nHallo Fam. A,\n\nRG RG-1 €10 2026-12-11 17\n\nKonto: AT00 (MT)\nZweck: RG-1\n\nLink: https://x/p/tok\n\nGruß\nMalerei');
  assert.ok(reminderMailto(r, { t, pro: null, fmtEur: String, fmtDate: String }).startsWith('mailto:a@b.c?subject=1.%20Mahnung%3A%20RG-1&body='));
});

console.log(`\n${n} passed`);
