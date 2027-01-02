import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

/* The same script on a device in Vienna with the plain Date, and on devices
   elsewhere with the business clock installed: the answers must agree. */
const script = `
import { deviceDiffers, installZone } from ${JSON.stringify(new URL('./businessTime.js', import.meta.url).href)};
const differs = deviceDiffers();
if (differs) installZone(globalThis);
const out = [];
const say = (d) => out.push([d.getTime(), d.getFullYear(), d.getMonth(), d.getDate(), d.getDay(), d.getHours(), d.getMinutes(),
  d.getTimezoneOffset(), d.toLocaleTimeString('de-AT', { hour: '2-digit', minute: '2-digit' }), d.toLocaleDateString('de-AT'), d.toLocaleString('de-AT'),
  d.toDateString(), d.toTimeString().slice(0, 17), new Intl.DateTimeFormat('de-AT', { weekday: 'long', hour: 'numeric' }).format(d)].join('|'));
for (const v of ['2027-01-02T14:00:00Z', '2027-07-01T22:30:00+00:00', '2027-01-02', '2027-01-02T15:00', '2027-03-28T02:30', '2027-10-31T02:30:15',
  '2027-10-31T01:30:00Z', 'January 5, 2027 10:00', 1798900000000]) say(new Date(v));
say(new Date(2027, 2, 28, 2, 30)); say(new Date(2027, 9, 31)); say(new Date(2027, 0, 1, 23, 59, 59, 999)); say(new Date(2027, 12));
const d = new Date('2027-03-27T12:00:00Z'); d.setDate(d.getDate() + 1); say(d); d.setHours(0, 0, 0, 0); say(d);
d.setMonth(9, 31); say(d); d.setHours(24); say(d); d.setFullYear(2028, 1, 29); say(d); d.setMinutes(75); say(d);
const copy = new Date(d); say(copy);
out.push(copy instanceof Date, new Date('x').getTime(), String(new Date(NaN)), Date.UTC(2027, 0, 1), Date.parse('2027-01-02T15:00'), typeof Date(), typeof Date.now(),
  new Date(2027, 0, 5).toISOString(), JSON.stringify(new Date(2027, 0, 5)), Intl.DateTimeFormat().resolvedOptions().timeZone,
  new Date('2027-01-02T14:00:00Z').toLocaleTimeString('de-AT', { timeZone: 'UTC' }), class X extends Date {}.name, new Date(2027,0,5).constructor === Date);
console.log(JSON.stringify({ differs, out }));`;

const on = (TZ) => JSON.parse(execFileSync(process.execPath, ['--input-type=module', '--no-warnings', '-e', script],
  { env: { ...process.env, TZ }, cwd: fileURLToPath(new URL('.', import.meta.url)) }).toString());
const vienna = on('Europe/Vienna');

test('a phone in the business zone keeps the plain Date', () => {
  assert.equal(vienna.differs, false);
  assert.equal(on('Europe/Berlin').differs, false);
});
for (const tz of ['Europe/London', 'America/New_York', 'Asia/Tokyo', 'UTC', 'Asia/Kolkata']) {
  test(`a phone on ${tz} shows the same days and times`, () => {
    const there = on(tz);
    assert.equal(there.differs, true);
    assert.deepEqual(there.out, vienna.out);
  });
}
