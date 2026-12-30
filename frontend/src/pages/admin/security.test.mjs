/* node src/pages/admin/security.test.mjs
   security.js is ESM without "type": "module"; imported as a data: URL like
   the other *.test.mjs files. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'security.js'), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);
const sections = await import(`data:text/javascript;base64,${Buffer.from(readFileSync(join(here, 'sections.js'), 'utf8')).toString('base64')}`);

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log(`ok ${n} ${name}`); };
const err = (status, detail) => ({ response: { status, data: { detail } } });

ok('two-factor refusals are recognised, other errors are not', () => {
  assert.equal(m.mfaRefusal(err(403, { code: 'mfa_step_up', message: 'x' })), 'mfa_step_up');
  assert.equal(m.mfaRefusal(err(403, { code: 'mfa_setup_required', message: 'Zwei-Faktor einrichten' })), 'mfa_setup_required');
  assert.equal(m.mfaRefusal(err(403, 'Admin access required')), null);
  assert.equal(m.mfaRefusal(err(402, { code: 'mfa_step_up' })), null);
  assert.equal(m.mfaRefusal(null), null);
});

ok('the admin page gate', () => {
  assert.equal(m.adminGate(null), null);
  assert.equal(m.adminGate({ available: false, required: true }), null, 'tenants never see it');
  assert.equal(m.adminGate({ available: true, required: true, enabled: false }), 'setup');
  assert.equal(m.adminGate({ available: true, required: false, enabled: false }), null, 'optional');
  assert.equal(m.adminGate({ available: true, enabled: true, session_verified: false }), 'step_up');
  assert.equal(m.adminGate({ available: true, required: true, enabled: true, session_verified: true }), null);
});

ok('codes as typed', () => {
  assert.equal(m.cleanTotp('123 456'), '123456');
  assert.equal(m.cleanTotp('12-34-567'), '123456');
  assert.equal(m.cleanLoginCode('123 456'), '123456');
  assert.equal(m.cleanLoginCode('abcde-fghjk'), 'ABCDE-FGHJK');
  assert.ok(m.codeReady('123456'));
  assert.ok(m.codeReady('ABCDE-FGHJK'));
  assert.ok(!m.codeReady('12345'));
  assert.ok(!m.codeReady('1234567890'), 'ten digits are no recovery code');
});

ok('recovery codes file', () => {
  const txt = m.recoveryText(['AAAAA-BBBBB', 'CCCCC-DDDDD'], '30.12.2026');
  assert.ok(txt.includes('AAAAA-BBBBB\nCCCCC-DDDDD'));
  assert.ok(txt.includes('Erstellt: 30.12.2026'));
  assert.ok(!m.recoveryText(['X']).includes('Erstellt'));
});

ok('audit filters to query parameters', () => {
  assert.deepEqual(m.auditParams({ actor: ' u1 ', action: '', from: '2026-12-01', to: '1.12.2026' }),
    { actor: 'u1', from: '2026-12-01' });
  assert.deepEqual(m.auditParams({}, 100), { offset: 100 });
  assert.equal(m.auditQuery({ action: 'prospect', target_id: 'a b' }), '?action=prospect&target_id=a%20b');
  assert.equal(m.auditQuery({}), '');
});

ok('action families', () => {
  assert.deepEqual(m.actionFamilies([{ action: 'prospect.update' }, 'prospect.create', 'campaign.start', 'post /api/x']),
    ['campaign', 'prospect']);
  assert.deepEqual(m.actionFamilies(null), []);
});

ok('details line', () => {
  const line = m.detailsLine({ ids: { cid: 'c1' }, body: { status: 'won', trades: ['maler'], _sent: ['notes'] }, note: { copied_from: 't1' } });
  assert.equal(line, 'cid=c1 · status=won · trades=maler · copied_from=t1 · + notes');
  assert.equal(m.detailsLine({ recovery_codes_left: 9 }), 'recovery_codes_left=9');
  assert.equal(m.detailsLine(null), '');
});

ok('a bulk change shows its first ids and the count', () => {
  const ids = ['a1', 'a2', 'a3', 'a4'];
  assert.equal(m.detailsLine({ body: { ids: { count: 250 }, status: 'do_not_contact', _undeclared: 1 },
    target_ids: ids, target_ids_count: 250 }), 'ids={"count":250} · status=do_not_contact · → a1, a2, a3 … (250)');
  assert.equal(m.detailsLine({ target_ids: ['b1', 'b2'] }), '→ b1, b2');
  assert.equal(m.detailsLine({ details_dropped: true }), 'details_dropped=true');
});

ok('a failed status load is an error, not "no two-factor"', () => {
  assert.equal(m.adminGate({ error: true }), 'error');
  assert.equal(m.mfaUnavailableKey({ available: false, is_admin: true, server_ready: false }), 'w3a_not_ready');
  assert.equal(m.mfaUnavailableKey({ available: false, is_admin: false, server_ready: false }), 'w3a_unavailable');
  assert.equal(m.mfaUnavailableKey({ available: false }), 'w3a_unavailable');
});

ok('long digit input is not cut (pasted recovery codes)', () => {
  assert.equal(m.cleanLoginCode('1234567'), '1234567');
  assert.equal(m.cleanLoginCode('12345-67'), '12345-67');
  assert.equal(m.cleanLoginCode('12345-67ABC'), '12345-67ABC');
  assert.equal(m.cleanLoginCode('12 34 56'), '123456');
  assert.ok(!m.codeReady('1234567'));
});

ok('audit time in Vienna', () => {
  assert.equal(m.auditTime('2026-07-01T10:05:00Z'), '01.07.2026, 12:05');
  assert.equal(m.auditTime(''), '');
  assert.equal(m.auditTime('nope'), '');
});

ok('Sicherheit and Protokoll are admin sections', () => {
  assert.equal(sections.sectionFromTab('security'), 'security');
  assert.equal(sections.sectionFromTab('protokoll'), 'protokoll');
});

console.log(`\n${n} passed`);
