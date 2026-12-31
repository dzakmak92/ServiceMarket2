/* node --test src/utils/staff.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import {
  addDays, afterSignIn, areaOf, assignmentTimes, crewOf, dayCrew, homeFor, hoursByPerson, hoursLabel,
  intervalOf, isBusinessOwner, isOfficeWork, matchesPerson, mayOpen, momentOf, mondayOf, onDay, placeOf,
} from './staff.js';

const owner = { role: 'tradesperson' };
const boss = { role: 'tradesperson', is_admin: true };
const admin = { role: 'admin' };
const office = { role: 'staff', staff: { role: 'office' } };
const worker = { role: 'staff', staff: { role: 'worker' } };

test('an employee without a known role gets the smaller area', () => {
  assert.equal(areaOf({ role: 'staff' }), 'worker');
  assert.equal(areaOf({ role: 'staff', staff: { role: 'chef' } }), 'worker');
  assert.equal(areaOf(null), null);
});

test('a route without roles is closed to employees and open to the others', () => {
  assert.equal(mayOpen(owner), true);
  assert.equal(mayOpen(admin), true);
  assert.equal(mayOpen(office), false);
  assert.equal(mayOpen(worker), false);
  assert.equal(mayOpen(null), false);
});

test('roles decide, and an employee is never an admin', () => {
  assert.equal(mayOpen(office, ['tradesperson']), false);
  assert.equal(mayOpen(office, ['tradesperson', 'office']), true);
  assert.equal(mayOpen(worker, ['tradesperson', 'office']), false);
  assert.equal(mayOpen(boss, ['admin']), true);
  assert.equal(mayOpen(owner, ['admin']), false);
  assert.equal(mayOpen({ ...office, is_admin: true }, ['admin']), false);
});

/* Reads the routes in App.js: what each area reaches is written out here, so
   a new page for an employee is a decision and not an accident. */
test('App.js opens exactly these pages to employees', () => {
  const src = readFileSync(new URL('../App.js', import.meta.url), 'utf8');
  const lists = Object.fromEntries([...src.matchAll(/const (\w+) = \[([^\]]*)\];/g)]
    .map((m) => [m[1], [...m[2].matchAll(/"([^"]+)"/g)].map((x) => x[1])]));
  const open = { office: [], worker: [] };
  let guarded = 0;
  let around = null;            // the guard of a route without a path, for those inside it
  for (const chunk of src.split(/<Route\b/).slice(1)) {
    const path = /path="([^"]+)"/.exec(chunk)?.[1];
    if (!path && chunk.includes('<ProtectedRoute')) { around = chunk; continue; }
    const inside = around;
    if (chunk.includes('</Route>')) around = null;
    if (!inside && !chunk.includes('<ProtectedRoute')) continue;
    guarded += 1;
    const r = /<ProtectedRoute roles=\{(?:(\w+)|\[([^\]]*)\])\}/.exec(chunk.includes('<ProtectedRoute') ? chunk : inside);
    const roles = r ? (r[1] ? lists[r[1]] : r[2].split(',').map((x) => x.trim().replace(/"/g, ''))) : undefined;
    assert.ok(!r || roles, `roles of ${path}`);
    if (mayOpen(office, roles)) open.office.push(path);
    if (mayOpen(worker, roles)) open.worker.push(path);
  }
  assert.ok(guarded > 30, `${guarded} guarded routes read`);
  assert.deepEqual(open.worker.sort(), ['/', '/mein-konto', '/meine-arbeit', '/meine-arbeit/:jobId', '/meine-arbeit/zeiten']);
  assert.deepEqual(open.office.sort(), ['/', '/anfragen', '/anfragen/:id', '/auftraege', '/customers',
    '/customers/:customerId', '/estimate', '/estimate/:trade', '/invoice-from-project/:id',
    '/invoices/:invoiceId/edit', '/jobs/:jobId/invoice', '/leads/new', '/mein-konto', '/meine-arbeit',
    '/meine-arbeit/:jobId', '/meine-arbeit/zeiten', '/my-invoices', '/overdue', '/projects', '/projects/:id', '/quotes',
    '/quotes/:quoteId', '/recurring', '/schedule']);
});

test('screens the office works on link to plan and settings only for the owner', () => {
  // Pages and parts only the business itself (or an admin) can see.
  const owners = ['AnfragenRechnerPage', 'CatalogsPage', 'PlanPage', 'ProSettingsPage', 'TaxToolkitPage', 'AdminPage', 'AppSidebar',
    'PaywallDialog', 'NotificationBell', 'ReviewRequestCard', 'ReviewRequestDialog', 'JobPeople', 'OwnerLink'];
  const root = new URL('../', import.meta.url);
  const found = readdirSync(root, { recursive: true }).filter((f) => f.endsWith('.jsx') && !f.includes('einstellungen')
    && !owners.some((o) => f.endsWith(`${o}.jsx`))
    && /<Link\s+to=[{"'`]+\/(billing|settings)/.test(readFileSync(new URL(f, root), 'utf8')));
  assert.deepEqual(found, []);
});

test('who counts as office work and as the business', () => {
  assert.deepEqual([owner, office, worker, admin].map(isOfficeWork), [true, true, false, false]);
  assert.deepEqual([owner, office, worker].map(isBusinessOwner), [true, false, false]);
});

test('a worker starts at the own work and only returns to own pages', () => {
  assert.equal(homeFor(worker), '/meine-arbeit');
  assert.equal(homeFor(office), '/');
  assert.equal(afterSignIn(worker, '/projects/1'), '/meine-arbeit');
  assert.equal(afterSignIn(worker, '/meine-arbeitX'), '/meine-arbeit');
  assert.equal(afterSignIn(worker, '/meine-arbeit/7?x=1'), '/meine-arbeit/7?x=1');
  assert.equal(afterSignIn(owner, '/projects/1'), '/projects/1');
  assert.equal(afterSignIn(owner, null), '/');
});

test('days and weeks, also over a clock change', () => {
  assert.equal(mondayOf('2027-03-28'), '2027-03-22');
  assert.equal(mondayOf('2027-03-22'), '2027-03-22');
  assert.equal(addDays('2027-03-27', 2), '2027-03-29');
  assert.equal(addDays('2026-12-31', 1), '2027-01-01');
  assert.equal(momentOf('2027-01-05', ''), null);
});

test('a worked interval may run over midnight', () => {
  assert.equal(intervalOf('2027-01-05', '08:00', '12:30').seconds, 16200);
  const n = intervalOf('2027-01-05', '22:00', '02:00');
  assert.equal(n.overnight, true);
  assert.equal(n.seconds, 14400);
  assert.equal(intervalOf('2027-01-05', '08:00', '08:00'), null);
  assert.equal(intervalOf('2027-01-05', '08:00', ''), null);
});

test('the assignment sends a day or a time, never half of one', () => {
  assert.deepEqual(assignmentTimes('', '', ''), { body: {} });
  assert.deepEqual(assignmentTimes('2027-01-05', '', ''), { body: { day: '2027-01-05' } });
  assert.equal(assignmentTimes('', '08:00', '').error, 'b5st_err_day');
  assert.equal(assignmentTimes('2027-01-05', '', '10:00').error, 'b5st_err_from');
  assert.equal(assignmentTimes('2027-01-05', '10:00', '09:00').error, 'b5st_err_order');
  const { body } = assignmentTimes('2027-01-05', '08:00', '10:00');
  assert.equal(body.day, undefined);
  assert.equal(new Date(body.ends_at) - new Date(body.starts_at), 7200000);
});

const at = (d, h) => momentOf(d, h).toISOString();
const A = [
  { job_id: 'j1', staff_id: 'a', staff_name: 'Anna', scheduled_start: at('2027-01-05', '08:00'), scheduled_end: at('2027-01-07', '00:00') },
  { job_id: 'j1', staff_id: 'b', staff_name: 'Bert', on_day: '2027-01-06', scheduled_start: at('2027-01-05', '08:00') },
  { job_id: 'j1', staff_id: 'c', staff_name: 'Cem', task_id: 't', task_day: '2027-01-08' },
  { job_id: 'j2', staff_id: 'a', staff_name: 'Anna', starts_at: at('2027-01-06', '07:00'), ends_at: at('2027-01-06', '09:00') },
];

test('an assignment is on its own time, its day, its phase or the appointment', () => {
  const days = (a) => ['2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08'].filter((d) => onDay(a, d));
  // The end is midnight: the 7th is not a day of work.
  assert.deepEqual(days(A[0]), ['2027-01-05', '2027-01-06']);
  assert.deepEqual(days(A[1]), ['2027-01-06']);
  assert.deepEqual(days(A[2]), ['2027-01-08']);
  assert.deepEqual(days(A[3]), ['2027-01-06']);
  assert.deepEqual(days({ job_id: 'x' }), []);
});

test('the crew of a job on a day, and the filter by person', () => {
  assert.deepEqual(crewOf(A, 'j1', '2027-01-06').map((p) => p.name), ['Anna', 'Bert']);
  assert.deepEqual(crewOf([...A, A[0]], 'j1', '2027-01-05').map((p) => p.name), ['Anna']);
  assert.equal(matchesPerson({ id: 'j1' }, A, 'b', '2027-01-05'), false);
  assert.equal(matchesPerson({ id: 'j1' }, A, 'b', '2027-01-06'), true);
  assert.equal(matchesPerson({ id: 'j9' }, A, 'none', '2027-01-06'), true);
  assert.equal(matchesPerson({ id: 'j1' }, A, 'none', '2027-01-06'), false);
  assert.equal(matchesPerson({ id: 'j9' }, A, '', '2027-01-06'), true);
});

test('the list of a day is in the order of the day', () => {
  assert.deepEqual(dayCrew(A, '2027-01-06', '').map((a) => [a.staff_name, a.job_id]),
    [['Anna', 'j1'], ['Anna', 'j2'], ['Bert', 'j1']]);
  assert.equal(dayCrew(A, '2027-01-06', 'b').length, 1);
});

test('hours', () => {
  assert.equal(hoursLabel(27059), '7:30');
  assert.equal(hoursLabel(0), '0:00');
  const rows = hoursByPerson([
    { seconds: 3600, stopped_at: 'x' }, { staff_id: 'a', staff_name: 'Anna', seconds: 7200, stopped_at: 'x' },
    { staff_id: 'a', staff_name: 'Anna', seconds: null, stopped_at: null, id: 'run' },
  ], 'Chef');
  assert.deepEqual(rows.map((r) => [r.name, r.seconds, r.running?.id || null]), [['Anna', 7200, 'run'], ['Chef', 3600, null]]);
});

test("an employee's job has an address and a route", async () => {
  const { jobAddress, routeHref } = await import('./maps.js');
  const place = placeOf({ address: 'Musterweg 1', postal_code: '1010', city: 'Wien', lat: null, lng: null });
  assert.equal(jobAddress(place), 'Musterweg 1, 1010 Wien');
  assert.ok(routeHref(place).includes('Musterweg'));
  assert.equal(routeHref(placeOf({})), null);
});
