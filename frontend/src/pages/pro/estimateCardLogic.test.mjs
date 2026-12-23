/* node src/pages/pro/estimateCardLogic.test.mjs  (from frontend/; needs python3)

   Runs the calculator card's field and band logic against the real survey
   and estimate of every offered job, both countries — the forms come from
   backend/services/estimator.py rather than from a fixture, so a job added to
   the catalogue is covered the day it ships. */
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'estimateCardLogic.js'), 'utf8');
const { cardFields, seedAnswers, optionSurcharges, bandReading, isLever } = await import(
  `data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);

const backend = join(here, '..', '..', '..', '..', 'backend');
const dump = execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E, estimate_breakdown as B
out = []
for j in E.jobs():
    s = E.survey(j["key"])
    form = s["form"]
    qq = next((q for q in form if q.get("is_quantity")), None)
    seed = {q["key"]: q["default"] for q in form
            if q is not qq and q.get("default") is not None}
    full = dict(seed)
    if qq is not None:
        full[qq["key"]] = qq["default"]
    for c in ("AT", "DE"):
        r = E.estimate(j["key"], full, country=c)
        r["breakdown"] = B.build(j["key"], full, r["answers_applied"], form, country=c)
        out.append({"key": j["key"], "country": c, "form": form, "est": r})
print(json.dumps(out))
`], { maxBuffer: 256 * 1024 * 1024 }).toString();
const cases = JSON.parse(dump);

let pass = 0, fail = 0;
const ok = (c, m) => { c ? pass++ : (fail++, console.log('  FAIL', m)); };

console.log(`\n── ${cases.length / 2} offered jobs × AT/DE ──`);
for (const { key, country, form, est } of cases) {
  const shown = new Set(cardFields(form).map((q) => q.key));
  const sent = seedAnswers(form);
  for (const q of form.filter(isLever)) {
    ok(shown.has(q.key), `${key}: ${q.key} is rendered on the card`);
    ok(q.key in sent, `${key}: ${q.key} is sent with the estimate`);
    const s = optionSurcharges(est, q.key);
    ok(s && (q.options || []).every(([v]) => s.has(String(v))),
       `${key} ${country}: every ${q.key} option has a price effect`);
  }
  const b = bandReading(est, est.lines_net);
  /* No untouched form may open "über dem Band" because a per-piece band was
     held against several pieces. A per-unit band can still be over on its own
     merits (fliesen.fugen_sanieren AT, a catalogue value) — that is the band's
     verdict, not the basis. */
  if (b && b.verdict === 'over') {
    ok(est.band_basis === 'per_unit', `${key} ${country}: untouched default is over a per-piece band (${b.value.toFixed(2)} vs ${b.band})`);
  }
}

console.log('\n── like with like ──');
const six = { market_band: [35, 95], band_basis: 'total', qty: 6 };
ok(bandReading(six, 362.78).verdict === 'in', 'six smoke detectors at 60,46 €/Stk sit in a 35–95 €/Stk band');
ok(bandReading(six, 362.78).perPiece, 'and the figure is labelled per piece');
ok(bandReading({ ...six, qty: 1 }, 80).perPiece === false, 'one piece of a total band is the position');
ok(bandReading({ market_band: [5, 12], band_basis: 'per_unit', qty: 32 }, 357.81).verdict === 'in',
   'per-m² bands still divide by the m²');
ok(bandReading({ market_band: [130, 320], band_basis: 'total', qty: 2 }, 700).verdict === 'over',
   'a real overrun is still reported');
ok(bandReading({ market_band: [1, 2], qty: 0 }, 10) === null, 'no quantity, no reading');

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
