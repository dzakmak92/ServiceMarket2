import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

/* Every text the catalogue screens ask for is there in all four languages, and
   every reason the reader can report has words. */
const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const src = read('../translations/index.js');
const starts = ['en', 'de', 'tr', 'es'].map((l) => [l, src.search(new RegExp(`^  ${l}: \\{$`, 'm'))])
  .sort((a, b) => a[1] - b[1]);
const keys = Object.fromEntries(starts.map(([l, at], i) => [l,
  new Map([...src.slice(at, starts[i + 1]?.[1]).matchAll(/^ {4}(b5da_\w+): '((?:[^'\\]|\\.)*)',$/gm)].map((m) => [m[1], m[2]]))]));

test('the same keys and placeholders in every language', () => {
  assert.ok(keys.de.size > 100);
  for (const l of ['en', 'tr', 'es']) {
    assert.deepEqual([...keys[l].keys()], [...keys.de.keys()], l);
    for (const [k, v] of keys.de) {
      const holes = (s) => [...new Set(s.match(/\{\w+\}/g) || [])].sort().join();
      assert.equal(holes(keys[l].get(k)), holes(v), `${l} ${k}`);
      assert.ok(keys[l].get(k).trim(), `${l} ${k}`);
    }
  }
});

test('every key the screens use exists', () => {
  const dir = new URL('../pages/pro/kataloge/', import.meta.url);
  const files = [...readdirSync(dir).map((f) => `../pages/pro/kataloge/${f}`), '../pages/pro/EstimateCards.jsx',
    '../pages/pro/QuoteEditorPage.jsx', '../pages/pro/angebote/EditorDesk.jsx', '../pages/pro/pm/MaterialsStep.jsx',
    '../pages/pro/PMProjectDetailPage.jsx', '../pages/pro/ToolsPage.jsx', '../pages/pro/ProSettingsPage.jsx',
    '../pages/pro/einstellungen/SettingsNav.jsx'];
  const used = files.flatMap((f) => [...read(f).matchAll(/'(b5da_\w+)'/g)].map((m) => m[1]));
  assert.ok(used.length > 80);
  assert.deepEqual(used.filter((k) => !keys.de.has(k)), []);
});

test('every reason and error has a text', () => {
  const panel = read('../pages/pro/kataloge/ImportPanel.jsx');
  const set = (name) => [...panel.match(new RegExp(`${name} = new Set\\(\\[([^\\]]*)`))[1].matchAll(/'(\w+)'/g)].map((m) => m[1]);
  const reasons = set('KNOWN'), errors = set('FILE_ERRORS');
  for (const r of reasons) assert.ok(keys.de.has(`b5da_r_${r}`), r);
  for (const e of errors) assert.ok(keys.de.has(`b5da_err_${e}`), e);
  const code = read('./datanorm.js') + read('./csv.js') + read('./read.js');
  const thrown = [...code.matchAll(/new ReadError\('(\w+)'/g)].map((m) => m[1]);
  assert.ok(thrown.length > 3);
  assert.deepEqual(thrown.filter((e) => !errors.includes(e)), []);
  const reported = [...code.matchAll(/(?:note|skip|report|count|miss)\([^;\n]*?'([a-z]\w+)'/g)].map((m) => m[1]);
  assert.ok(reported.length > 5, reported.join());
  assert.deepEqual(reported.filter((r) => !reasons.includes(r)), []);
});
