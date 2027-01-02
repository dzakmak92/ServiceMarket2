/* node --test src/components/pro/aiquote/aiQuoteLogic.test.mjs  (from frontend/) */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(read('./aiQuoteLogic.js')).toString('base64')}`);

const ai = (ok) => ({ reason: 'laut Text', qty: 24, ok });
const picked = {
  'maler.a#1': { checked: true, ai: ai(false) }, 'maler.a#2': { checked: true, ai: ai(true) },
  'maler.b#1': { checked: true }, 'maler.c#1': { checked: false, ai: ai(false) },
};

test('only ticked proposals nobody confirmed are open', () => {
  assert.deepEqual(m.aiOpen(picked).map(([k]) => k), ['maler.a#1']);
  assert.deepEqual(m.aiOpen(null), []);
});
test('an open proposal is sent with the flag the server refuses', () => {
  assert.deepEqual(m.aiFlag(picked['maler.a#1']), { ai_unconfirmed: true });
  assert.deepEqual(m.aiFlag(picked['maler.a#2']), {});
  assert.deepEqual(m.aiFlag(picked['maler.b#1']), {});
});
test('confirming touches that one position only', () => {
  const next = m.confirmAi(picked, 'maler.a#1');
  assert.equal(m.aiOpen(next).length, 0);
  assert.equal(next['maler.a#1'].ai.reason, 'laut Text');
  assert.equal(picked['maler.a#1'].ai.ok, false, 'the old state is not changed');
  assert.equal(next['maler.c#1'].ai.ok, false);
  assert.equal(m.confirmAi(picked, 'maler.b#1'), picked);
  assert.equal(m.confirmAi(picked, 'gone#1'), picked);
});
test('the new draft keeps job, customer and target, not the enquiry it came from', () => {
  const p = m.draftPath({ id: 'ai_1', trade: 'maler' }, 'job=7&from=anfrage&draft=old&into=9');
  assert.equal(p, '/estimate/maler?job=7&draft=ai_1&into=9');
  assert.equal(m.draftPath({ id: 'ai_1', trade: 'maler' }), '/estimate/maler?draft=ai_1');
});
test('what is missing before it can be sent', () => {
  assert.equal(m.formProblem(' kurz ', []), 'b5ai_too_short');
  assert.equal(m.formProblem('', [1]), null, 'a photo alone is enough');
  assert.equal(m.formProblem('Küche streichen', []), null);
  assert.equal(m.formProblem('x'.repeat(11), [], { max_text: 10 }), 'b5ai_too_long');
  assert.equal(m.formProblem('Küche streichen', [1, 2, 3, 4, 5]), 'b5ai_too_many_photos');
});
test('every way to a quote is locked while a proposal is open', () => {
  const cards = read('../../../pages/pro/EstimateCards.jsx');
  /* One lock for both buttons and for the saved list: `request.ready`. */
  assert.match(cards, /ready: [^\n]*!unconfirmed\.length/);
  assert.match(cards, /disabled=\{quoting \|\| !request\.ready\}/);
  assert.match(cards, /ready: request\.ready/);
  assert.match(cards, /\.\.\.aiFlag\(p\)/);
  assert.match(cards, /ai: v\.ai/, 'the mark survives a reload');
  assert.match(read('../../../pages/pro/kalk/KalkPrice.jsx'), /disabled=\{[^}]*!b\.ready[^}]*\}/);
  assert.match(read('../CalcDraftList.jsx'), /aiOpen\(d\.payload\?\.picked\)\.length/);
});
test('all words in all four languages, as one block at the end', () => {
  const src = read('../../../translations/index.js');
  const box = { module: { exports: null } };
  vm.runInNewContext(src.replace(/export default t;\s*$/, 'module.exports = t;'), box);
  const T = box.module.exports;
  const own = (l) => Object.keys(T[l]).filter((k) => k.startsWith('b5ai_'));
  const used = ['./AiQuoteButton.jsx', './AiQuotePanel.jsx', './aiQuoteLogic.js', '../CalcDraftList.jsx',
    '../../../pages/pro/EstimateCards.jsx', '../../../pages/pro/EstimatePage.jsx', '../../../pages/pro/kalk/KalkPrice.jsx']
    .flatMap((f) => [...read(f).matchAll(/'(b5ai_\w+)'/g)].map((x) => x[1]));
  assert.ok(used.length > 40);
  for (const l of ['de', 'en', 'tr', 'es']) {
    assert.deepEqual(own(l), own('de'), l);
    for (const k of used) assert.ok(T[l][k], `${l}.${k}`);
    for (const k of own(l)) {
      const marks = (s) => (s.match(/\{\w+\}/g) || []).sort();
      assert.deepEqual(marks(T[l][k]), marks(T.de[k]), `${l}.${k}`);
    }
    const all = Object.keys(T[l]);
    const at = own(l).map((k) => all.indexOf(k));
    assert.equal(at[at.length - 1] - at[0], at.length - 1, `${l}: one block`);
  }
});
