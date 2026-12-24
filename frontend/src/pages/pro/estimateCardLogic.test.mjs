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
const { cardFields, seedAnswers, optionSurcharges, bandReading, isLever,
        positionLines, mergeQuote, perUnitEdits, shareQty, lineNet, ROLE,
        printedCents, foldText, searchJobs } = await import(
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
  /* On the work, as the card reads it: without the Mindesteinsatz top-up,
     which is a per-visit floor and not a price per piece (Wave B, E6). */
  const b = bandReading(est, positionLines(est, []).workNet);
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

/* ── Wave B: one visit, charged once ──
   The same positions through backend/services/estimate_merge.py and through
   mergeQuote here must come to the same net: the card's total is a promise
   about the quote. Run against a copy of the catalogue with the Wave B fields
   added (the data branch ships them separately). */
const merged = JSON.parse(execFileSync('python3', ['-c', `
import copy, json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E, estimate_merge as M
cat = copy.deepcopy(E.catalogue())
# Every Wave B field out first, then this test's own, so the figures below do
# not depend on the catalogue's values.
for k in ("notdienst_factors", "min_callout_net", "container_fee"):
    cat.pop(k, None)
for j in cat["jobs"]:
    j.pop("rate_trade", None)
    j["operations"] = [o for o in j["operations"] if o.get("fee_net") is None]
    for o in j["operations"]:
        o.pop("uplift_exempt", None); o.pop("disposal", None)
job = lambda k: next(j for j in cat["jobs"] if j["key"] == k)
cat["notdienst_factors"] = {"AT": {"abend": [1.5, 1.9], "nacht_sonntag": [1.9, 2.3]}}
cat["min_callout_net"] = {"AT": {"elektrik": [300, 300], "maler": [150, 200]}, "DE": {"elektrik": [67, 101]}}
cat["container_fee"] = {"DE": {"skip_7_10m3": {"per_container": 148.36, "per_day": 2.21}}}
for k in ("fliesen.entfernen_dickbett", "fliesen.entfernen_duennbett"):
    job(k)["operations"][0]["disposal"] = {"type": "bauschutt", "container": "skip_7_10m3"}
for k in ("sanitaer.rohrbruch", "elektrik.stoerungssuche"):
    job(k)["operations"].append({"key": "notdienst_anfahrt", "label_de": "Notdienst-Anfahrt",
        "unit": "psch", "kind": "travel", "tier_min": "basic", "hours_per_unit": [0, 0],
        "material_per_unit": [0, 0], "debris_kg_per_unit": [0, 0], "waste_factor": 0,
        "note_keys": [], "uplift_exempt": True, "fee_net": {"AT": [70, 100]}, "only_if": "notdienst"})
E.catalogue = lambda: cat
E.rate_key_index.cache_clear()
CASES = [
    ("AT", [("maler.innenanstrich", {"qty": 40}, []), ("maler.decke", {"qty": 15}, []),
            ("fliesen.silikonfugen", {"qty": 4}, [])]),
    ("AT", [("elektrik.rauchmelder", {"qty": 1}, []), ("elektrik.schalter_tauschen", {"qty": 1}, [])]),
    ("AT", [("elektrik.rauchmelder", {"qty": 1}, ["elektrik.mindesteinsatz"]),
            ("elektrik.schalter_tauschen", {"qty": 1}, [])]),
    ("AT", [("elektrik.rauchmelder", {"qty": 1}, []), ("maler.decke", {"qty": 3}, []),
            ("elektrik.schalter_tauschen", {"qty": 2}, []), ("maler.innenanstrich", {"qty": 8}, [])]),
    ("DE", [("fliesen.entfernen_dickbett", {"qty": 20}, []),
            ("fliesen.entfernen_duennbett", {"qty": 25}, [])]),
    ("AT", [("sanitaer.rohrbruch", {"zeit": "nacht_sonntag"}, []),
            ("elektrik.stoerungssuche", {"zeit": "abend"}, [])]),
    ("AT", [("sanitaer.notdienst_anfahrt", {"zeit": "abend"}, []),
            ("sanitaer.rohrreinigung_wc", {"zeit": "abend"}, [])]),
]
out = []
for country, specs in CASES:
    ests, parts = [], []
    for key, answers, excluded in specs:
        r = E.estimate(key, answers, country=country)
        ests.append({"est": r, "excluded": excluded})
        parts.append({"result": r, "lines": [dict(ln) for ln in r["lines"] if ln["rate_key"] not in set(excluded)],
                      "excluded": excluded})
    lines, report = M.quote_lines(parts)
    out.append({"parts": ests, "net": E.printed_net(lines), "report": report,
                "cents": [E.printed_cents(ln) for p in ests for ln in p["est"]["lines"]],
                "specs": [s[0] for s in specs]})
print(json.dumps(out))
`], { maxBuffer: 64 * 1024 * 1024 }).toString());

console.log('\n── the card total is the quote total (estimate_merge.py) ──');
for (const m of merged) {
  const js = mergeQuote(m.parts);
  ok(m.parts.flatMap((p) => p.est.lines).every((ln, i) => printedCents(ln) === m.cents[i]),
     `${m.specs.join(' + ')}: every line prints to the same cent`);
  ok(Math.abs(js.total - m.net) < 0.001,
     `${m.specs.join(' + ')}: card ${js.total.toFixed(2)} = quote ${m.net.toFixed(2)}`);
  ok(Math.abs(js.setupCut - m.report.setup_cut) < 0.01, `${m.specs.join(' + ')}: same setup cut`);
  ok(js.extras.length === m.report.min_callout.length, `${m.specs.join(' + ')}: same Mindesteinsatz count`);
}
const two = merged[1];
const mq = mergeQuote(two.parts);
ok(mq.extras.length === 1 && Math.abs(mq.total - 300) < 0.01,
   'two small Elektrik positions: one Mindesteinsatz, total = the 300,00 floor');
const maler = mergeQuote(merged[0].parts);
ok(maler.setupCut > 0 && maler.positions[1].lines.some((ln) => ln.setup_merged),
   'Maler walls + ceiling: the second setup is a quarter');

console.log('\n── one position on the card ──');
const tiny = merged[1].parts[0].est;      // one Rauchmelder, AT, floor 300
const pl = positionLines(tiny, []);
ok(Math.abs(pl.net - 300) < 0.01 && pl.topUp > 0, `the Mindesteinsatz tops one Rauchmelder up to 300 (${pl.net})`);
ok(Math.abs(pl.workNet - tiny.lines_net_before_minimum) < 0.01, 'workNet is the work without the top-up');
const dropOne = tiny.lines.find((ln) => ln.line_role !== ROLE.minCallout && ln.line_role !== ROLE.setup);
const pl2 = positionLines(tiny, [dropOne.rate_key]);
ok(Math.abs(pl2.net - 300) < 0.01 && pl2.topUp > pl.topUp, 'unticking a position grows the top-up, the net stays at the minimum');
const pl3 = positionLines(tiny, ['elektrik.mindesteinsatz']);
ok(Math.abs(pl3.net - pl3.workNet) < 0.001 && pl3.display.some((ln) => ln.line_role === ROLE.minCallout),
   'unticking the Mindesteinsatz takes it out and keeps it on screen to put back');
ok(bandReading(tiny, pl.workNet).verdict === bandReading(tiny, tiny.lines_net_before_minimum).verdict,
   'the band reads the work, not the floor');

console.log('\n── €/unit leaves the Stundensatz alone ──');
const wall = merged[0].parts[0].est;      // Innenanstrich 40 m²
const edits = perUnitEdits(wall.lines, 40, 8.5);
const setupLine = wall.lines.find((ln) => ln.line_role === ROLE.setup);
ok(edits && !(setupLine.rate_key in edits), 'the setup line is not repriced');
const after = wall.lines.reduce((n, ln) => n + lineNet({ ...ln, unit_price: edits[ln.rate_key] ?? ln.unit_price }), 0);
ok(Math.abs(after - 8.5 * 40) < 0.5, `and the positions come to 8,50 €/m² (${(after / 40).toFixed(2)})`);
ok(shareQty(1.75) === 0.438 && shareQty(1.5) === 0.375, 'a quarter of the hours, half up on thousandths');

console.log('\n── the picker finds the customer\'s words (Wave D) ──');
/* The rows /api/estimate/jobs sends, for both countries: label in the
   country's word, aliases own-country first. Built by the same helpers. */
const rowsDump = JSON.parse(execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E, catalogue_i18n as I, catalogue_ui as U
out = {}
for c in ("AT", "DE"):
    out[c] = [{"key": j["key"], "trade": j["trade"],
               "label_de": E.label_for(j, c),
               "label": I.translate(E.label_for(j, c), "en"),
               "aliases": U.job_aliases(j, c)} for j in E.jobs()]
print(json.dumps(out))
`], { maxBuffer: 64 * 1024 * 1024 }).toString());
const top = (c, q) => searchJobs(rowsDump[c], q).map((j) => j.key);
for (const [c, q, key] of [
  ['AT', 'wasserhahn tropft', 'sanitaer.armatur'],
  ['AT', 'Wasserhahn', 'sanitaer.armatur'],
  ['DE', 'E-Check', 'elektrik.e_befund'],
  ['AT', 'e-befund', 'elektrik.e_befund'],
  ['AT', 'sicherungskasten', 'elektrik.verteiler'],
  ['AT', 'boiler', 'sanitaer.boiler'],
  ['DE', 'boiler', 'sanitaer.boiler'],
  ['AT', 'abfluss verstopft', 'sanitaer.rohrreinigung_waschbecken'],
  ['AT', 'rollbalken', 'fenster.rolladen'],
  ['DE', 'rollbalken', 'fenster.rolladen'],
]) {
  const hits = top(c, q);
  ok(hits.includes(key), `${c} "${q}" finds ${key} (${hits.slice(0, 4).join(', ')})`);
}
const ranked = searchJobs([
  { key: 'x.alias', label: 'Armatur tauschen', aliases: ['Boiler tropft'] },
  { key: 'x.inside', label: 'Altes Boiler-Rohr', aliases: [] },
  { key: 'x.start', label: 'Boiler tauschen', aliases: [] },
], 'boiler').map((j) => j.key);
ok(ranked.join() === 'x.start,x.inside,x.alias',
   `label start, then label, then alias only (${ranked.join()})`);
ok(top('AT', 'Wasserhahn tropft').join() === top('AT', 'wasserhahn  TROPFT').join(),
   'case and spaces do not matter');
ok(foldText('Küche') === foldText('Kueche') && foldText('Kueche') === foldText('kuche'),
   'Küche, Kueche and kuche fold to one word');
ok(foldText('Fußbodenheizung') === foldText('fussbodenheizung'), 'ß folds to ss');
const kueche = top('AT', 'kuche');
ok(kueche.length > 0 && kueche.join() === top('AT', 'Küche').join(), `"kuche" finds what "Küche" finds (${kueche.length})`);
ok(top('AT', 'fussbodenheizung').join() === top('AT', 'Fußbodenheizung').join(),
   '"fussbodenheizung" finds what "Fußbodenheizung" finds');
ok(top('AT', '').length === 0 && top('AT', '   ').length === 0, 'an empty query finds nothing');
ok(top('AT', 'zzzqqq').length === 0, 'nonsense finds nothing');
ok(searchJobs([{ key: 'a.b', label: 'Café', aliases: [] }], 'cafe').length === 1, 'accents fold away');

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
