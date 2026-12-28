/* node src/utils/decimalInputs.test.mjs

   The job screens must read a German decimal. Number("450,50") is NaN, and
   `Number(x) || 0` turned a Nachtrag of 450,50 into € 0,00; `|| 1` turned a
   quantity of 2,5 into 1; type="number" turned "1,5" hours into 15. This
   scans the job and project screens for those shapes, so the next field
   added there cannot quietly bring them back. */
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const pro = join(here, '..', 'pages', 'pro');
const files = [
  ...readdirSync(join(pro, 'pm')).filter((f) => f.endsWith('.jsx')).map((f) => join(pro, 'pm', f)),
  join(pro, 'PMProjectDetailPage.jsx'),
  join(pro, 'JobChain.jsx'),
];

let pass = 0, fail = 0;
const ok = (c, m) => { c ? (pass++, console.log('  ok  ', m)) : (fail++, console.log('  FAIL', m)); };

for (const f of files) {
  const src = readFileSync(f, 'utf8');
  const name = f.slice(pro.length + 1);
  ok(!/<input\b[^>]*type="number"/.test(src), `${name}: no <input type="number"> (Chromium drops the comma)`);
  /* Number() on a form's own state — what a text field typed into. A
     NumberField's own `value=` prop is exempt: what it holds is already a
     number, and Number() there only turns '' into the field's empty state. */
  const bad = src.split('\n').filter((l) => !l.includes('<NumberField'))
    .flatMap((l) => l.match(/(Number|parseFloat|parseInt)\(\s*(draft|note|co|form|value)\b[.\w]*\s*\)/g) || []);
  ok(bad.length === 0, `${name}: no Number()/parseFloat() on typed text${bad.length ? ` — ${bad.join(', ')}` : ''}`);
  /* A raw decimal text field is fine only where parseDecimal does the reading. */
  if (/<input[^>]*inputMode="decimal"/.test(src)) {
    ok(/parseDecimal/.test(src), `${name}: its inputMode="decimal" fields are read with parseDecimal`);
  }
}

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
