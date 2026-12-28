/* node src/utils/invoiceState.test.mjs */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'invoiceState.js'), 'utf8');
const { billsJob, invoiceWordKey } = await import(
  `data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);

let pass = 0, fail = 0;
const ok = (c, m) => { c ? (pass++, console.log('  ok  ', m)) : (fail++, console.log('  FAIL', m)); };
const eq = (got, want, m) => ok(Object.is(got, want), `${m} (got ${got}, want ${want})`);

console.log('\n── which invoice bills the job ──');
eq(billsJob({ type: 'standard', status: 'issued' }), true, 'an issued standard invoice');
eq(billsJob({ type: 'schluss', status: 'issued' }), true, 'an issued Schlussrechnung');
eq(billsJob({ type: 'abschlag', status: 'issued' }), false, 'an Abschlag leaves the rest open');
eq(billsJob({ type: 'storno', status: 'issued' }), false, 'a Storno bills nothing');
eq(billsJob({ type: 'standard', status: 'draft' }), false, 'a draft is not a bill');
eq(billsJob({ type: 'standard', status: 'cancelled', cancelled_at: '2026-01-02' }), false, 'a cancelled invoice is not one');

console.log('\n── its state in words, not the enum ──');
eq(invoiceWordKey({ type: 'standard', status: 'issued', payment_state: 'paid' }), 'myinv_status_paid', 'paid says paid, not "issued"');
eq(invoiceWordKey({ type: 'standard', status: 'issued', payment_state: 'unpaid' }), 'myinv_status_unpaid', 'unpaid');
eq(invoiceWordKey({ type: 'standard', status: 'issued', payment_state: 'partial' }), 'myinv_status_partial', 'part paid');
eq(invoiceWordKey({ type: 'standard', status: 'issued', payment_state: 'overdue' }), 'myinv_status_overdue', 'overdue');
eq(invoiceWordKey({ type: 'standard', status: 'issued', payment_state: 'written_off' }), 'myinv_status_issued', 'anything else: issued');
eq(invoiceWordKey({ type: 'standard', status: 'cancelled', cancelled_at: 'x', payment_state: 'paid' }), 'myinv_status_cancelled', 'cancelled beats paid');
eq(invoiceWordKey({ type: 'storno', status: 'issued', payment_state: 'unpaid' }), 'myinv_status_storno', 'a Storno is a Storno');

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
