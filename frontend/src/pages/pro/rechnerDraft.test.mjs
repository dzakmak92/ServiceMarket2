/* node --test src/pages/pro/rechnerDraft.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { savedOf, draftOf, sameDraft, jobKeysPatch } from './rechnerDraft.js';

const stored = { headline: null, privacy_url: null, accent: null, job_keys: ['maler.innenanstrich'],
  contact_email: null, contact_phone: null };

test('an unchanged selection is not sent with other settings', () => {
  const saved = savedOf(stored);
  const draft = { ...draftOf(stored), headline: 'Schreiben Sie uns' };
  assert.equal(sameDraft(draft, saved), false);
  assert.deepEqual(jobKeysPatch(draft, saved), {});
});

test('a changed selection is sent', () => {
  const saved = savedOf(stored);
  assert.deepEqual(jobKeysPatch({ ...draftOf(stored), job_keys: [] }, saved), { job_keys: [] });
  assert.deepEqual(jobKeysPatch({ ...draftOf(stored), allJobs: true }, saved), { job_keys: [] });
  const more = { ...draftOf(stored), job_keys: ['maler.innenanstrich', 'maler.fassade'] };
  assert.deepEqual(jobKeysPatch(more, saved), { job_keys: ['maler.innenanstrich', 'maler.fassade'] });
});

test('the order of the ticked keys does not count as a change', () => {
  const two = { ...stored, job_keys: ['a', 'b'] };
  assert.deepEqual(jobKeysPatch({ ...draftOf(two), job_keys: ['b', 'a'] }, savedOf(two)), {});
});
