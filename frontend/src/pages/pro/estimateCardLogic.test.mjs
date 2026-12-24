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
        printedCents, priceKey, priceStatus, answersCurrent, stableKey,
        retargetPerUnit, fmtField, needsCheck, sourceRows, fmtAsOf,
        marketRows, asOfLabel, regionNote,
        foldText, searchJobs,
        optionalOffers, credit35a, CAP_35A,
        marketBand,
        jobOfInst, instNo, instId, instancesOf, nextInst, normalizePicked, tradesOf,
        cleanLabel, aufmassTotals, defaultBasis, edgeOverrides, thresholdFor,
        roundTo } = await import(
  `data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);

const backend = join(here, '..', '..', '..', '..', 'backend');
const dump = execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E, estimate_breakdown as B, catalogue_ui as U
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
        # The /api/estimate/jobs row the card is drawn from (eng-16).
        row = {"confidence": E.confidence_for(j, c), "sources": U.card_sources(j, c),
               "declared": j["confidence"]}
        out.append({"key": j["key"], "country": c, "form": form, "est": r, "row": row})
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

console.log('\n── Richtwert and Quellen (eng-16) ──');
const rank = { low: 0, medium: 1, high: 2 };
let lows = 0;
for (const { key, country, row, est } of cases) {
  const rows = sourceRows(row);
  ok(rows.length === row.sources.length, `${key} ${country}: every source is listed`);
  ok(rows.every((r) => r.host && !r.host.startsWith('http') && r.url.startsWith('https://')),
     `${key} ${country}: every source has a site name and an https link`);
  ok(rows.every((r) => !r.figure || r.asOf), `${key} ${country}: a figure always carries its date`);
  const firstBare = rows.findIndex((r) => !r.figure);
  ok(firstBare < 0 || rows.slice(firstBare).every((r) => !r.figure),
     `${key} ${country}: pages without a figure come last`);
  ok(rank[row.confidence] <= rank[row.declared], `${key} ${country}: country confidence never above the declared one`);
  ok(est.job.confidence === row.confidence, `${key} ${country}: the estimate carries the same confidence as the row`);
  const ownFigures = new Set(row.sources.filter((s) => s.figure && (s.country === country || s.country === 'AT+DE')).map((s) => s.url));
  if (!ownFigures.size) ok(needsCheck(row), `${key} ${country}: no ${country} figure, so the card says Richtwert`);
  if (needsCheck(row)) lows++;
}
ok(lows > 0, `some offered jobs are marked Richtwert (${lows} job/country pairs)`);
ok(needsCheck({ confidence: 'low' }) && !needsCheck({ confidence: 'medium' }) && !needsCheck(undefined),
   'only low is a Richtwert');
ok(fmtAsOf('2026-06-08') === '08.06.2026' && fmtAsOf('2026-09') === '09/2026'
   && fmtAsOf('2027') === '2027' && fmtAsOf('') === '' && fmtAsOf('Juni') === '',
   'dates print as 08.06.2026, 09/2026, 2027');
ok(sourceRows({ sources: [{ url: 'https://www.daibau.at/x', figure: '5-8', as_of: '2026' }] })[0].host === 'daibau.at',
   'the site name drops www.');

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

console.log('\n── a price belongs to the inputs it was computed for (ph-01, acc-01) ──');
const posA = { answers: { flaeche_m2: '40', zustand: 'neubau' }, qtyOverrides: {}, rateEdits: {} };
const posB = { answers: { zustand: 'neubau', flaeche_m2: '40' }, qtyOverrides: {}, rateEdits: {} };
ok(priceKey(posA, null, 'de') === priceKey(posB, null, 'de'), 'the key does not depend on the order answers were given in');
ok(priceKey(posA, null, 'de') !== priceKey({ ...posA, answers: { ...posA.answers, flaeche_m2: '4' } }, null, 'de'),
   'a different quantity is a different key');
ok(priceKey(posA, null, 'de') !== priceKey(posA, 55, 'de'), 'so is a different hourly rate');
ok(priceKey(posA, null, 'de') !== priceKey(posA, null, 'en'), 'and a different language');
ok(priceKey(posA, null, 'de') === priceKey({ ...posA, discount: '10', excluded: ['x'] }, null, 'de'),
   'the Nachlass and unticked lines are applied on the card and need no new estimate');
ok(stableKey({ b: 1, a: [2, { d: 3, c: undefined }] }) === stableKey({ a: [2, { d: 3 }], b: 1 }),
   'stableKey ignores key order and undefined');
const keyA = priceKey(posA, null, 'de');
const form = [{ key: 'flaeche_m2', is_quantity: true }];
ok(priceStatus({ ...posA, form, est: { lines: [] }, estKey: keyA }, keyA, true) === 'fresh',
   'an estimate for these inputs is fresh');
ok(priceStatus({ ...posA, form, est: { lines: [] }, estKey: 'other' }, keyA, true) === 'pending',
   'an estimate for other inputs is pending, not the price (the race: 40 on screen, 4 priced)');
ok(priceStatus({ ...posA, form, est: { lines: [] }, estKey: 'other', errKey: keyA }, keyA, true) === 'error',
   'a failed request for these inputs is "nicht aktuell" (offline)');
ok(priceStatus({ ...posA, form, est: { lines: [] }, estKey: keyA, errKey: keyA }, keyA, true) === 'fresh',
   'a fresh figure wins over an old failure for the same inputs');
ok(priceStatus({ ...posA, form, errKey: 'older' }, keyA, true) === 'pending',
   'a failure for earlier inputs does not mark the new request failed');
ok(priceStatus({ answers: {} }, keyA, true) === 'pending', 'a form still loading is pending');
ok(priceStatus({ answers: {}, formError: true }, keyA, true) === 'error', 'a form that failed to load is an error');
ok(priceStatus({ ...posA, form }, keyA, false) === 'noqty', 'no quantity, nothing to price');
ok(answersCurrent(keyA, keyA) && !answersCurrent(priceKey({ ...posA, answers: { flaeche_m2: '4' } }, null, 'de'), keyA),
   'an answer is applied only while its inputs are still the ones on screen');

console.log('\n── a typed €/unit holds when the quantity changes (ph-02) ──');
const pair = JSON.parse(execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E
job = "maler.innenanstrich"
qk = next(q["key"] for q in E.survey(job)["form"] if q.get("is_quantity"))
print(json.dumps([E.estimate(job, {qk: n}, country="AT") for n in (40, 55)]))
`]).toString());
const [at40, at55] = pair;
const target = 8.5;
const typed = perUnitEdits(positionLines(at40, []).lines.filter((ln) => ln.line_role !== ROLE.minCallout), 40, target);
// What the server answers for 55 m² with the 40 m² line prices (rate_overrides are applied as typed).
const apply = (est, ed) => ({ ...est, lines: est.lines.map((ln) => (ln.rate_key in ed ? { ...ln, unit_price: ed[ln.rate_key] } : ln)) });
const moved = apply(at55, typed);
const drift = positionLines(moved, []).workNet / 55;
ok(Math.abs(drift - target) > 0.01, `without retargeting 55 m² reads ${drift.toFixed(2)} €/m², not the 8,50 typed`);
const again = retargetPerUnit(moved, [], target, typed);
ok(again && Object.keys(again).length > 0, 'retargetPerUnit brings new line prices');
const fixed = apply(at55, { ...typed, ...again });
const per = positionLines(fixed, []).workNet / 55;
ok(Math.abs(per - target) < 0.02, `and 55 m² comes back to ${per.toFixed(2)} €/m²`);
ok(retargetPerUnit(fixed, [], target, { ...typed, ...again }) === null, 'a second pass has nothing to do, so the loop ends');
ok(retargetPerUnit(at40, [], 0, {}) === null && retargetPerUnit(null, [], 8.5, {}) === null, 'no target, no edits');
ok(fmtField(102.73) === '102,73' && fmtField(8.5) === '8,50' && fmtField('') === '',
   'the field shows a German decimal comma (102,73 next to a quantity of 122,2)');

console.log('\n── Ihr Satz vs. Markt, region factor (rates-06/15) ──');
const mkt = JSON.parse(execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E
print(json.dumps({"wien": E.market_rates("AT", "AT-9"), "none": E.market_rates("AT"),
                  "de": E.market_rates("DE", "DE-8"),
                  "garten": [{"trade": j["trade"], "rate_trade": E.rate_trade(j)} for j in E.jobs(trade="garten")],
                  "est9": E.estimate("elektrik.steckdose", {"qty": 3}, country="AT", region="AT-9"),
                  "est0": E.estimate("elektrik.steckdose", {"qty": 3}, country="AT")}))
`], { encoding: 'utf8' }));
const wienEl = marketRows(mkt.wien, [{ trade: 'elektrik' }])[0];
ok(wienEl.lo === 76 && wienEl.hi === 129 && wienEl.factor === 1.12 && wienEl.sourced
   && /werkflow/.test(wienEl.source), `Wien Elektrik 76–129 €/h from werkflow (${wienEl.lo}–${wienEl.hi})`);
const natEl = marketRows(mkt.none, [{ trade: 'elektrik' }])[0];
ok(natEl.lo === 68 && natEl.hi === 115 && natEl.factor === 1, 'without a region the national band');
const fl = marketRows(mkt.none, [{ trade: 'fliesen' }])[0];
ok(!fl.sourced && fl.source === null && fl.asOf === null, 'an unsourced rate names no source');
const g = marketRows(mkt.none, mkt.garten).map((r) => r.cls);
ok(g.includes('garten_pflege') && g.includes('galabau') && new Set(g).size === g.length,
   `Garten shows its rate classes once each (${g.join(', ')})`);
ok(marketRows(mkt.de, [{ trade: 'maler' }])[0].factor === 1, 'DE regions carry no factor');
ok(asOfLabel('2026-11') === '11/2026' && asOfLabel('2026') === '2026' && asOfLabel(null) === null,
   'Stand reads month/year or year');
ok(regionNote(mkt.est9)?.factor === 1.12 && regionNote(mkt.est0) === null,
   'the region note shows only a factor other than 1');
ok(mkt.est9.lines_net > mkt.est0.lines_net, 'Wien prices above the national rate');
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
console.log('\n── Wave D: optional positions stay out of the price ──');
const withOpt = cases.filter((c) => (c.est.optional_lines || []).length);
ok(withOpt.length >= 6, `jobs offering an optional position, both countries (${withOpt.length})`);
withOpt.forEach((c) => {
  const offers = optionalOffers(c.est, []);
  ok(offers.length && offers.every((o) => !o.on && o.is_optional && o.is_selected === false),
     `${c.key} ${c.country}: optional positions open unticked`);
  const base = positionLines(c.est, []).net;
  const merged = mergeQuote([{ est: c.est, excluded: [] }]).total;
  ok(Math.abs(base - merged) < 0.01 && Math.abs(positionLines(c.est, []).workNet
       - c.est.lines_net_before_minimum) < 0.01,
     `${c.key} ${c.country}: the card total does not include them`);
  const on = optionalOffers(c.est, [offers[0].rate_key]);
  ok(on[0].on && on[0].net > 0, `${c.key} ${c.country}: ticking one marks it, with its price`);
});

console.log('\n── Wave D: § 35a ──');
const lab = { kind: 'labor', qty: 10, unit_price: 50, waste_factor: 0 };
const mat = { kind: 'material', qty: 1, unit_price: 400, waste_factor: 0 };
const c1 = credit35a([{ lines: [lab, mat], pct: 0, rate: 19 }]);
ok(Math.abs(c1.labour - 595) < 0.001 && Math.abs(c1.credit - 119) < 0.001,
   `20 % of labour incl. 19 % USt, material out (${c1.credit})`);
const c2 = credit35a([{ lines: [lab], pct: 10, rate: 19 }]);
ok(Math.abs(c2.credit - 107.1) < 0.001, `after a 10 % Nachlass (${c2.credit})`);
const big = credit35a([{ lines: [{ ...lab, qty: 1000 }], pct: 0, rate: 19 }]);
ok(big.credit === CAP_35A, 'capped at 1.200 €');
console.log('\n── market values from the price index ──');
const cell = { p25: 10, median: 12, p75: 14, n: 7, unit: 'm2', region: '11' };
const mb = marketBand({ unit: 'm²', uplift: 1.2 }, cell);
ok(mb && mb.lo === 12 && mb.mid === 14.4 && mb.hi === 16.8 && mb.n === 7,
   'the base band is put back on the line\'s uplift');
ok(marketBand({ unit: 'm2' }, { ...cell, n: 4 }) === null, 'fewer than five quotes: nothing shown');
ok(marketBand({ unit: 'Stk' }, cell) === null, 'another unit: nothing shown');
ok(marketBand({ unit: 'm2' }, undefined) === null, 'no cell: nothing shown');

/* ── Wave E P01: instances, cross-trade, Aufmaß ── */
console.log('\n── Wave E P01: instances of one template ──');
ok(jobOfInst('maler.innenanstrich#2') === 'maler.innenanstrich' && instNo('maler.decke#3') === 3
   && instNo('maler.decke') === 1, 'an instance id names its template and its number');
const pk = { 'maler.decke#1': {}, 'maler.decke#3': {}, 'fliesen.mosaik#1': {} };
ok(instancesOf(pk, 'maler.decke').join() === 'maler.decke#1,maler.decke#3'
   && nextInst(pk, 'maler.decke') === 'maler.decke#4' && nextInst({}, 'x.y') === 'x.y#1',
   'instances in order, the next one after the highest');
const old = normalizePicked({ 'maler.decke': { checked: true }, 'boden.laminat#2': {} });
ok(Object.keys(old).sort().join() === 'boden.laminat#2,maler.decke#1' && old['maler.decke#1'].checked,
   'a draft from before instances opens as instance 1');
ok(cleanLabel('  Bad \n OG  ') === 'Bad OG' && cleanLabel('x'.repeat(80)).length === 60,
   'a label is one line of at most 60 characters');
ok(tradesOf(['maler.decke#1', 'fenster.tausch#1', 'maler.decke#2'],
            new Map([['maler.decke', { trade: 'maler' }], ['fenster.tausch', { trade: 'fenster' }]]))
     .join() === 'maler,fenster', 'the trades on the bar, each once');

/* Two rooms of maler.innenanstrich AT (40 m² über 3,20 m + Farbwechsel,
   35 m² standard), and Fenster + Fliegengitter: the card's merge is the
   quote's (estimate_merge.py with labels, as multi_position_quote runs it). */
const wsCases = JSON.parse(execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import estimator as E, estimate_merge as M
CASES = [
  [("maler.innenanstrich", {"wandflaeche": 40, "raumhoehe": "ueber_3_20", "farbwechsel": True}, "Wohnen"),
   ("maler.innenanstrich", {"wandflaeche": 35}, "Kinderzimmer")],
  [("fenster.tausch", {}, None), ("montage.fliegengitter", {}, None)],
  [("boden.laminat", {"qty": 60}, None)],
]
out = []
for specs in CASES:
    ests, parts = [], []
    for key, answers, label in specs:
        r = E.estimate(key, answers, country="AT")
        ests.append({"est": r, "excluded": []})
        lines = [dict(ln) for ln in r["lines"]]
        if label:  # as estimate_routes.apply_position_text
            for ln in lines:
                ln["description"] = f"{label}: {ln['description']}"
        parts.append({"result": r, "lines": lines, "excluded": []})
    lines, rep = M.quote_lines(parts)
    out.append({"parts": ests, "net": E.printed_net(lines), "setup_cut": rep["setup_cut"],
                "setups": sum(1 for ln in lines if ln.get("line_role") == "setup" and not ln.get("setup_merged")),
                "trades": len({(p["result"]["job"].get("rate_trade") or p["result"]["job"]["trade"]) for p in parts}),
                "single": E.printed_net(ests[0]["est"]["lines"]) if len(specs) == 1 else None})
print(json.dumps(out))
`], { maxBuffer: 64 * 1024 * 1024 }).toString());
const [rooms, fenster, single] = wsCases;
const mr = mergeQuote(rooms.parts);
ok(Math.abs(mr.total - rooms.net) < 0.001 && Math.abs(mr.setupCut - rooms.setup_cut) < 0.01,
   `two rooms of Innenanstrich: card ${mr.total.toFixed(2)} = quote ${rooms.net.toFixed(2)}, one setup`);
ok(rooms.setups === 1, 'the second room keeps a quarter of the setup, not a whole one');
const mf = mergeQuote(fenster.parts);
ok(Math.abs(mf.total - fenster.net) < 0.001 && fenster.setups === fenster.trades,
   `Fenster + Fliegengitter: card ${mf.total.toFixed(2)} = quote ${fenster.net.toFixed(2)}, one setup per trade`);
ok(Math.abs(mergeQuote(single.parts).total - single.single) < 0.001,
   'a single position is priced exactly as before');

console.log('\n── Wave E P01: Aufmaß ──');
const three = { basis: 'boden', rows: [1, 2, 3].map((i) => ({ name: `Zimmer ${i}`, area: 20 })) };
const t3 = aufmassTotals(three, 'boden');
ok(t3.qty === 60 && t3.edge === 53.7, `three 20 m² rooms: 60 m², Sockelleisten 53.7 lfm (${t3.edge}), not 31.0`);
const lamOps = [{ key: 'leisten', qty_from: 'sqrt:4', rate_key: 'boden.laminat.leisten' },
                { key: 'verlegen', qty_from: '', rate_key: 'boden.laminat.verlegen' }];
const eo = edgeOverrides(lamOps, t3.edge);
ok(eo['boden.laminat.leisten'] === 53.7 && eo['boden.laminat.leisten.material'] === 53.7
   && !('boden.laminat.verlegen' in eo), 'the edge sets the sqrt:4 positions, labour and material, only');
ok(Object.keys(edgeOverrides(lamOps, 0)).length === 0, 'no edge, no override');
ok(thresholdFor('maler') === 2.5 && thresholdFor('fliesen') === 0.1 && thresholdFor('boden') === 0,
   'deduction thresholds: Maler 2,5 m², Fliesen 0,1 m², otherwise every opening');
ok(defaultBasis({ key: 'maler.innenanstrich', trade: 'maler', unit: 'm2' }, 'Wandfläche') === 'wand'
   && defaultBasis({ key: 'maler.decke', trade: 'maler', unit: 'm2' }) === 'decke'
   && defaultBasis({ key: 'boden.laminat', trade: 'boden', unit: 'm2' }) === 'boden'
   && defaultBasis({ key: 'fliesen.sockelleisten', trade: 'fliesen', unit: 'lfm' }) === 'umfang'
   && defaultBasis({ key: 'fliesen.verlegen_wand', trade: 'fliesen', unit: 'm2' }) === 'wand',
   'a first guess at the measure for wall, ceiling, floor and length jobs');
ok(roundTo(0.125, 2) === 0.13 && roundTo(53.65, 1) === 53.7, 'half up');

const AUF = [
  [{ basis: 'wand', rows: [{ name: 'Wohnen', l: 5, b: 4, h: 2.6, openings: [
    { kind: 'tuer', b: 0.9, h: 2.1, n: 1 }, { kind: 'fenster', b: 1.8, h: 1.5, n: 2 }] }] }, 'maler'],
  [{ basis: 'wand', rows: [{ name: 'Bad', l: '2,4', b: '1,8', h: 2.5, openings: [
    { kind: 'tuer', b: 0.8, h: 2, n: 1 }, { kind: 'sonstige', b: 0.3, h: 0.3, n: 2 }] }] }, 'fliesen'],
  [{ basis: 'umfang', rows: [{ area: 20 }, { l: 3.33, b: 4.17 }, { l: 'x', b: 3 }] }, 'boden'],
  [{ basis: 'decke', threshold: 3, rows: [{ l: 5, b: 4, h: 2.6, openings: [{ b: 2, h: 2, n: 1 }] }] }, 'maler'],
  [three, 'boden'],
];
const pyAuf = JSON.parse(execFileSync('python3', ['-c', `
import json, sys
sys.path.insert(0, ${JSON.stringify(backend)})
from services import aufmass as A
cases = json.loads(sys.stdin.read())
print(json.dumps([A.totals(a, t) for a, t in cases]))
`], { input: JSON.stringify(AUF) }).toString());
AUF.forEach(([a, tr], i) => {
  const js = aufmassTotals(a, tr);
  const py = pyAuf[i];
  const keys = ['qty', 'floor', 'perimeter', 'edge', 'wall_gross', 'deducted', 'wall_net', 'threshold'];
  ok(keys.every((k) => js[k] === py[k]) && js.unit === py.unit,
     `Aufmaß ${i + 1} (${a.basis}, ${tr}): card and Aufmaßblatt agree (${js.qty} ${js.unit})`);
});

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
