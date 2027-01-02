/* node --test src/utils/moneyFigures.test.mjs */
import test from 'node:test';
import assert from 'node:assert/strict';
import { billedOn, jobPipeline } from './moneyFigures.js';
import { jobWorth } from './jobWorth.js';

test('an approved Nachtrag is part of what a job is worth', () => {
  const job = { id: 'a', status: 'in_progress', contract_amount: 857.7, changes_gross: 333.48, order_value: 1191.18 };
  assert.equal(jobWorth(job), 1191.18);
  const p = jobPipeline([job], []);
  assert.equal(p.amountOf(job).toFixed(2), '1191.18');
  assert.equal(p.amounts.running.toFixed(2), '1191.18');
});

test('a job from a server without order_value falls back to the contract', () => {
  assert.equal(jobWorth({ contract_amount: '100' }), 100);
  assert.equal(jobWorth({}), 0);
});

test('billed and unpaid: no drafts, a cancelled invoice and its Storno net to zero', () => {
  const inv = [
    { job_id: 'a', status: 'issued', type: 'standard', gross_total: 120, outstanding: 20 },
    { job_id: 'a', status: 'draft', type: 'standard', gross_total: 999, outstanding: 999 },
    { job_id: 'a', status: 'issued', type: 'standard', gross_total: 50, outstanding: 50, cancelled_at: '2027-01-01' },
    { job_id: 'a', status: 'issued', type: 'storno', gross_total: -50, outstanding: -50 },
    { job_id: 'b', status: 'issued', type: 'standard', gross_total: 70, outstanding: 70 },
  ];
  assert.deepEqual(billedOn([{ id: 'a' }], inv), { gross: 120, open: 20, n: 3 });
  assert.deepEqual(billedOn([{ id: 'a' }], null), { gross: 0, open: 0, n: 0 });
});
