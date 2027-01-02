/* node src/utils/planLogic.test.mjs
   planLogic.js is ESM without "type": "module"; imported as a data: URL like
   the other *.test.mjs files. */
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';

const here = dirname(fileURLToPath(import.meta.url));
const src = readFileSync(join(here, 'planLogic.js'), 'utf8');
const m = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);

let n = 0;
const ok = (name, fn) => { fn(); n += 1; console.log(`ok ${n} ${name}`); };

ok('the five plans, the trial among them, count as a plan', () => {
  for (const k of m.PLAN_KEYS) assert.equal(m.isPlanKey(k), true);
  for (const k of ['standard', 'pro', '', null, undefined]) assert.equal(m.isPlanKey(k), false);
});

ok('banner: trial days, the last week urgent, ended, nothing otherwise', () => {
  assert.deepEqual(m.bannerState({ status: 'trial', days_left: 23 }), { kind: 'trial', days: 23, urgent: false });
  assert.deepEqual(m.bannerState({ status: 'trial', days_left: 7 }), { kind: 'trial', days: 7, urgent: true });
  assert.deepEqual(m.bannerState({ status: 'ended' }), { kind: 'ended', planEnded: false });
  assert.deepEqual(m.bannerState({ status: 'ended', ended_kind: 'plan' }), { kind: 'ended', planEnded: true });
  assert.equal(m.bannerState({ status: 'unknown', unlimited: true }), null);
  assert.equal(m.bannerState({ status: 'active' }), null);
  assert.equal(m.bannerState({ status: 'ended', unlimited: true }), null);
  assert.equal(m.bannerState(null), null);
  assert.equal(m.trialBannerKey(1), 'w1t_banner_trial_one');
  assert.equal(m.trialBannerKey(5), 'w1t_banner_trial');
});

ok('usage: 7 of 10, full at 10, nothing without a limit', () => {
  const plan = { usage: { angebote: { used: 7, limit: 10 }, rechnungen: { used: 10, limit: 10 },
    kunden: { used: 3, limit: null } } };
  assert.deepEqual(m.usageFor(plan, 'angebote'), { used: 7, limit: 10, left: 3, full: false });
  assert.equal(m.usageFor(plan, 'rechnungen').full, true);
  assert.equal(m.usageFor(plan, 'kunden'), null);
  assert.equal(m.usageFor(plan, 'ausgaben'), null);
  assert.equal(m.usageFor({ ...plan, unlimited: true }, 'angebote'), null);
  assert.equal(m.usageFor(null, 'angebote'), null);
});

ok('refusals: only a 402 with a plan code', () => {
  const err = { response: { status: 402, data: { code: 'plan_limit', section: 'angebote', limit: 10, used: 10, detail: 'x' } } };
  assert.deepEqual(m.refusalFrom(err), { code: 'plan_limit', section: 'angebote', feature: null, plans: [],
    limit: 10, used: 10, detail: 'x', ended: null });
  const feat = m.refusalFrom({ response: { status: 402, data: { code: 'plan_feature', feature: 'projects', plans: ['team'] } } });
  assert.equal(feat.feature, 'projects');
  assert.deepEqual(feat.plans, ['team']);
  assert.equal(m.refusalFrom({ response: { status: 403, data: { code: 'plan_limit' } } }), null);
  assert.equal(m.refusalFrom({ response: { status: 402, data: { code: 'other' } } }), null);
  assert.equal(m.refusalFrom({}), null);
  assert.equal(m.refusalFrom(null), null);
});

ok('ended wording: a paid plan an admin ended is not a trial that ran out', () => {
  assert.equal(m.endedBannerKey({ kind: 'ended', planEnded: false }), 'w1t_banner_ended');
  assert.equal(m.endedBannerKey({ kind: 'ended', planEnded: true }), 'w1t_banner_plan_ended');
  const req = m.refusalFrom({ response: { status: 402, data: { code: 'plan_required', ended: 'plan' } } });
  assert.equal(req.ended, 'plan');
  assert.equal(m.requiredTitleKey(req, null), 'w1t_pw_plan_ended_title');
  assert.equal(m.requiredTitleKey({ code: 'plan_required', ended: 'trial' }, { ended_kind: 'plan' }), 'w1t_pw_required_title');
  assert.equal(m.requiredTitleKey({ code: 'plan_required' }, { ended_kind: 'plan' }), 'w1t_pw_plan_ended_title');
  assert.equal(m.requiredTitleKey({ code: 'plan_required' }, null), 'w1t_pw_required_title');
});

ok('the paywall stays quiet for a while after it was closed', () => {
  const r = { code: 'plan_limit', section: 'kalkulationen' };
  assert.equal(m.paywallKey(r), 'plan_limit:kalkulationen');
  assert.equal(m.shouldShowPaywall(r, {}, 1000), true);
  const dismissed = { 'plan_limit:kalkulationen': 1000 };
  assert.equal(m.shouldShowPaywall(r, dismissed, 1000 + 60_000), false);
  assert.equal(m.shouldShowPaywall(r, dismissed, 1000 + 11 * 60_000), true);
  assert.equal(m.shouldShowPaywall({ code: 'plan_limit', section: 'angebote' }, dismissed, 2000), true);
  assert.equal(m.shouldShowPaywall(null, {}, 0), false);
});

ok('the plan page lists the four paid plans in order, never the trial', () => {
  const items = [{ key: 'team_plus' }, { key: 'explorer' }, { key: 'solo' }, { key: 'team' }];
  assert.deepEqual(m.paidPlans(items).map((i) => i.key), ['solo', 'team', 'team_plus']);
  assert.deepEqual(m.paidPlans(null), []);
});

ok('euros and names', () => {
  assert.equal(m.eur(39), '€ 39');
  assert.equal(m.eur(1290), '€ 1.290');
  assert.equal(m.eur(9.5), '€ 9,50');
  assert.equal(m.eur(null), '');
  assert.equal(m.joinNames(['A']), 'A');
  assert.equal(m.joinNames(['A', 'B']), 'A oder B');
  assert.equal(m.joinNames(['A', 'B', 'C'], 'or'), 'A, B or C');
  assert.equal(m.joinNames([]), '');
  const plan = { widget_plans: [{ key: 'solo_plus', name: 'Solo Plus' }, { key: 'team_plus', name: 'Team Plus' }] };
  assert.deepEqual(m.planNamesFor(plan, 'widget'), ['Solo Plus', 'Team Plus']);
  assert.deepEqual(m.planNamesFor(plan, 'projects'), []);
});

ok('admin usage summary lists only used sections', () => {
  const usage = { angebote: { used: 7, limit: 10 }, rechnungen: { used: 0, limit: 10 }, ausgaben: { used: 3, limit: null } };
  assert.equal(m.usageSummary(usage, { angebote: 'Angebote', ausgaben: 'Ausgaben' }), 'Angebote 7/10 · Ausgaben 3');
  assert.equal(m.usageSummary(null), '');
});

ok('after it was closed, pressing the button again shows the paywall again', () => {
  const r = { code: 'plan_limit', section: 'anfragen' };
  const closed = { [m.paywallKey(r)]: 100000 };
  assert.equal(m.shouldShowPaywall(r, closed, 103000, undefined, 102000), true);
  // the press that closed the dialog, and a page saving long after a press
  assert.equal(m.shouldShowPaywall(r, closed, 103000, undefined, 99990), false);
  assert.equal(m.shouldShowPaywall(r, closed, 130000, undefined, 102000), false);
});

console.log(`${n} passed`);
