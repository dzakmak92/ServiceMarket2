/* The website widget (public/widget/anfragen.js) in contact, both and
   calculator mode, run in jsdom with /api/site-open answered in memory.
   Run: node --test src/pages/pro/anfragen/widgetContact.test.mjs */
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { webcrypto } from 'node:crypto';

const require = createRequire(import.meta.url);
let JSDOM = null;
try { ({ JSDOM } = require('jsdom')); } catch { JSDOM = null; }
const SRC = readFileSync(new URL('../../../../public/widget/anfragen.js', import.meta.url), 'utf8');
const KEY = 'K'.repeat(24);
const skip = JSDOM ? false : 'jsdom is not installed';

const JOB = { key: 'maler.innenanstrich', label: 'Innenanstrich', trade: 'maler', group: 'Maler' };

const config = (mode, jobs = []) => ({
  business: { name: 'Schlüssel Sofort', phone: '+43 1 234', email: null }, headline: null,
  accent: null, privacy_url: 'https://kunde.test/ds', turnstile_site_key: null, jobs, available: true,
  unavailable_reason: null, consent_text: 'Ich bin einverstanden … in der Datenschutzerklärung.',
  consent_version: 'v1', currency: 'EUR', country: 'AT', preview: false, mode,
  contact_form: mode !== 'calculator', message_max: 2000,
});

const answer = (status, body) => ({
  ok: status >= 200 && status < 300, status, headers: { get: () => null },
  text: () => Promise.resolve(JSON.stringify(body)),
});

/* `routes(url, opts)` returns a response, a promise of one, or throws to
   stand for a lost connection. `cache` pre-fills the widget's localStorage. */
async function mount(routes, cache) {
  const dom = new JSDOM(
    `<!doctype html><div id="h" data-sm-rechner="${KEY}" data-api="https://api.test"></div>`,
    { runScripts: 'outside-only', url: 'https://kunde.test/' });
  const w = dom.window;
  if (cache) w.localStorage.setItem(`sm-rechner:${KEY}`, JSON.stringify(cache));
  const calls = [];
  w.fetch = (url, opts = {}) => {
    calls.push({ url, opts });
    try { return Promise.resolve(routes(url, opts)); } catch (e) { return Promise.reject(e); }
  };
  if (!w.crypto || !w.crypto.getRandomValues) Object.defineProperty(w, 'crypto', { value: webcrypto });
  w.eval(SRC);
  // The widget mounts on DOMContentLoaded (its listener runs before this one).
  if (w.document.readyState === 'loading') {
    await new Promise((r) => w.document.addEventListener('DOMContentLoaded', () => r()));
  }
  return { w, calls, root: w.document.getElementById('h').shadowRoot };
}

test('a written number is read as the server reads it', () => {
  const body = /function parseNum\(s\) \{[\s\S]*?\n  \}/.exec(SRC)[0];
  const parseNum = new Function(`${body}; return parseNum;`)();
  for (const [v, want] of [['1.250', 1250], ['1.250.000', 1250000], ['1.250,5', 1250.5], ['1,5', 1.5],
    ['1.5', 1.5], ['12.50', 12.5], ['1250', 1250]]) {
    assert.equal(parseNum(v), want, v);
  }
  assert.ok(Number.isNaN(parseNum('abc')));
});

const tick = (ms = 30) => new Promise((r) => setTimeout(r, ms));
const text = (root) => root.textContent;
const footer = (root) => root.querySelector('.ft').textContent;

function fill(w, root, values) {
  Object.entries(values).forEach(([id, v]) => {
    const e = root.getElementById(id);
    e.value = v;
    e.dispatchEvent(new w.Event('input'));
  });
  const cb = root.getElementById('c-consent');
  if (!cb.checked) { cb.checked = true; cb.dispatchEvent(new w.Event('change')); }
}

const submit = (w, root) => root.querySelector('form').dispatchEvent(new w.Event('submit', { cancelable: true }));
const button = (root, label) => [...root.querySelectorAll('button')].find((b) => b.textContent.includes(label));
const bodyOf = (call) => JSON.parse(call.opts.body);

test('first visit in contact mode: no price promise while /config loads', { skip }, async () => {
  let release;
  const late = new Promise((r) => { release = r; });
  const { root, w } = await mount((url) => (url.includes('/config') ? late.then(() => answer(200, config('contact'))) : answer(404, {})));
  await tick();
  const t = text(root);
  assert.ok(!/Preis|Rechner|Was kostet/.test(t), `loading text speaks of prices: ${t}`);
  assert.equal(footer(root), 'ServiceMarket');
  release();
  await tick();
  assert.ok(text(root).includes('Schreiben Sie uns'));
  assert.equal(footer(root), 'Kontaktformular · ServiceMarket');
  assert.equal(JSON.parse(w.localStorage.getItem(`sm-rechner:${KEY}`)).mode, 'contact');
});

test('next visit: the remembered mode is used for the first paint', { skip }, async () => {
  const never = new Promise(() => {});
  const { root } = await mount((url) => (url.includes('/config') ? never : answer(404, {})), { mode: 'contact' });
  await tick();
  assert.ok(text(root).includes('Schreiben Sie uns'));
  assert.ok(!/Preis|Rechner/.test(text(root)));
  assert.equal(footer(root), 'Kontaktformular · ServiceMarket');
  const calc = await mount((url) => (url.includes('/config') ? never : answer(404, {})), { mode: 'calculator' });
  await tick();
  assert.ok(text(calc.root).includes('Was kostet Ihr Vorhaben?'));
  assert.equal(footer(calc.root), 'Preisrechner · ServiceMarket');
});

test('/config refused and the mode unknown: neutral wording', { skip }, async () => {
  const { root } = await mount(() => answer(404, { code: 'not_found' }));
  await tick();
  const t = text(root);
  assert.ok(t.includes('Das Formular ist derzeit nicht verfügbar.'), t);
  assert.ok(!/Preis|Rechner/.test(t), t);
  assert.equal(footer(root), 'ServiceMarket');
  // Remembered as contact-only: the contact form's words.
  const known = await mount(() => answer(404, { code: 'not_found' }), { mode: 'contact' });
  await tick();
  assert.ok(text(known.root).includes('Das Kontaktformular ist derzeit nicht verfügbar.'));
  assert.ok(!/Preis|Rechner/.test(text(known.root)));
});

test('contact mode: the plain form sends only its fields', { skip }, async () => {
  const { w, root, calls } = await mount((url) => {
    if (url.includes('/config')) return answer(200, config('contact'));
    if (url.includes('/contact')) return answer(200, { ok: true, reference: 'A-ABCDEF' });
    return answer(404, {});
  });
  await tick();
  assert.ok(root.querySelector('#c-message') && !root.querySelector('.steps'));
  submit(w, root);
  await tick();
  assert.ok(root.querySelector('#c-message-err') && root.querySelector('#c-name-err'));
  fill(w, root, { 'c-name': 'Anna Muster', 'c-email': 'anna@example.com', 'c-zip': '4020', 'c-message': 'Schloss klemmt.' });
  submit(w, root);
  await tick(40);
  const post = calls.find((c) => c.url.includes('/contact'));
  const b = bodyOf(post);
  assert.equal(b.message, 'Schloss klemmt.');
  assert.equal(b.zip, '4020');
  assert.ok(!('job_key' in b) && b.submission_id && b.consent === true);
  assert.ok(text(root).includes('A-ABCDEF') && !text(root).includes('Preis'));
});

test('both mode: the contact form and the calculator never share a submission id', { skip }, async () => {
  let contactUp = false;
  const { w, root, calls } = await mount((url) => {
    if (url.includes('/config')) return answer(200, config('both', [JOB]));
    if (url.includes('/contact')) {
      if (!contactUp) throw new TypeError('Failed to fetch'); // the answer is lost
      return answer(200, { ok: true, reference: 'A-KONTAK' });
    }
    if (url.includes('/jobs/')) return answer(200, { job: JOB, questions: [], photo_hints: [] });
    if (url.includes('/estimate')) {
      return answer(200, { price_available: true, low_gross: 100, high_gross: 200, currency: 'EUR', estimate_ref: 'ref-1' });
    }
    if (url.includes('/inquiry')) return answer(200, { ok: true, reference: 'A-RECHNE' });
    return answer(404, {});
  });
  await tick();
  root.querySelector('[data-fk="to-cform"]').click();
  await tick();
  fill(w, root, { 'c-name': 'Anna Muster', 'c-email': 'anna@example.com', 'c-message': 'Bitte um Rückruf.' });
  submit(w, root);
  await tick(60);
  const contactCalls = calls.filter((c) => c.url.includes('/contact'));
  assert.equal(contactCalls.length, 1);
  const contactId = bodyOf(contactCalls[0]).submission_id;

  // The visitor goes back and sends a calculator enquiry instead.
  button(root, 'Zurück').click();
  await tick();
  root.querySelector(`[data-fk="job-${JOB.key}"]`).click();
  await tick(60);
  root.querySelector('[data-fk="to-contact"]').click();
  await tick();
  fill(w, root, { 'c-name': 'Anna Muster', 'c-email': 'anna@example.com' });
  submit(w, root);
  await tick(60);
  const inquiry = calls.find((c) => c.url.includes('/inquiry'));
  assert.ok(inquiry, 'the calculator enquiry was sent');
  assert.notEqual(bodyOf(inquiry).submission_id, contactId);
  assert.ok(text(root).includes('A-RECHNE'));
});

test('a resend after a lost answer keeps the same id', { skip }, async () => {
  let up = false;
  const { w, root, calls } = await mount((url) => {
    if (url.includes('/config')) return answer(200, config('contact'));
    if (url.includes('/contact')) {
      if (!up) throw new TypeError('Failed to fetch');
      return answer(200, { ok: true, reference: 'A-ABCDEF' });
    }
    return answer(404, {});
  });
  await tick();
  fill(w, root, { 'c-name': 'Anna Muster', 'c-email': 'anna@example.com', 'c-message': 'Hallo' });
  submit(w, root);
  await tick(60);
  up = true;
  submit(w, root);
  await tick(60);
  const ids = calls.filter((c) => c.url.includes('/contact')).map((c) => bodyOf(c).submission_id);
  assert.equal(ids.length, 2);
  assert.equal(ids[0], ids[1]);
});

test('calculator mode keeps its words and has no form link', { skip }, async () => {
  const { root } = await mount((url) => (url.includes('/config')
    ? answer(200, config('calculator', [JOB, { ...JOB, key: 'maler.fassade', label: 'Fassade' }]))
    : answer(404, {})));
  await tick();
  assert.ok(root.querySelector('.steps') && !root.querySelector('[data-fk="to-cform"]'));
  assert.ok(text(root).includes('Was kostet Ihr Vorhaben?'));
  assert.equal(footer(root), 'Preisrechner · ServiceMarket');
});

/* W3 performance: the read-only GETs may come from the browser cache and
   name the page origin (o=) so a CDN can key by URL; what a visitor sends
   never comes from a cache. */
test('GET /config may be cached and names the page origin; POSTs are no-store', { skip }, async () => {
  const { root, w, calls } = await mount((url, opts) => {
    if (url.includes('/config')) return answer(200, config('contact'));
    if (url.includes('/contact') && opts.method === 'POST') return answer(200, { reference: 'A-1' });
    return answer(404, {});
  });
  await tick();
  const cfg = calls.find((c) => c.url.includes('/config'));
  const u = new URL(cfg.url);
  assert.equal(u.searchParams.get('o'), 'https://kunde.test');
  assert.equal(u.searchParams.get('lang'), 'de');
  assert.equal(cfg.opts.cache, 'default');
  assert.equal(cfg.opts.credentials, 'omit');
  fill(w, root, { 'c-name': 'Eva Muster', 'c-email': 'eva@kunde.test', 'c-message': 'Bitte um Rückruf' });
  submit(w, root);
  await tick();
  const post = calls.find((c) => c.opts.method === 'POST');
  assert.ok(post, 'the contact form was sent');
  assert.equal(post.opts.cache, 'no-store');
  assert.ok(!new URL(post.url).searchParams.has('o'));
});
