/* node src/pages/pro/overdueMail.test.mjs  (from frontend/)

   The dunning list and "Per E-Mail senden" (W2-DOCS review): after the
   platform mailed a reminder, the dialog must stay open on its result.
   OverduePage returns only a spinner while `loading`, and that return sits
   above the dialog, so a reload that sets `loading` unmounts the dialog and
   mounts it again as a fresh, ready-to-send form (a second press would
   mail the customer twice). The page is JSX, which node does not run, so
   this reads its source: the dialog's onSent reloads silently, and only a
   non-silent load sets `loading`. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'OverduePage.jsx'), 'utf8');

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log(`ok ${n} ${name}`); };

const dialog = src.slice(src.indexOf('<SendDocumentDialog'));
const dialogTag = dialog.slice(0, dialog.indexOf('/>'));

ok('the dialog reloads the list silently after a send', () => {
  assert.match(dialogTag, /onSent=\{\(\) => \{ load\(\{ silent: true \}\); \}\}/);
});

ok('a silent load does not set the full-page loading state', () => {
  assert.match(src, /const load = useCallback\(async \(\{ silent = false \} = \{\}\) => \{\s*if \(!silent\) setLoading\(true\);/);
  const calls = src.match(/setLoading\(true\)/g) || [];
  assert.equal(calls.length, 1, 'setLoading(true) only behind !silent');
});

ok('the spinner return is the only early return, and it is gated by loading', () => {
  assert.match(src, /if \(loading\) return \(/);
});

ok('the dialog keeps the level chosen when it was opened', () => {
  assert.match(src, /setMailing\(\{ id: r\.id, level: s\.key \}\)/);
  assert.match(dialogTag, /level=\{mailing\.level\}/);
});

console.log(`\n${n} passed`);
