import { offerWorth, openQuoteFigures, jobPipeline } from './moneyFigures';
import { parseDecimal } from './number';

describe('parseDecimal — what the money fields read', () => {
  test.each([
    ['1200,50', 1200.5],
    ['1.200,50', 1200.5],
    ['1200.50', 1200.5],
    ['1.200', 1200],
    ['0,5', 0.5],
    ['12,', null],
    ['abc', null],
  ])('%s → %s', (raw, want) => {
    expect(parseDecimal(raw)).toBe(want);
  });
});

describe('quotes: one meaning of "offen"', () => {
  const quotes = [
    // one offer in three tiers — at most one can be won
    { id: 'a1', group_id: 'A', status: 'sent', gross_total: 1200 },
    { id: 'a2', group_id: 'A', status: 'sent', gross_total: 14400 },
    { id: 'a3', group_id: 'A', status: 'sent', gross_total: 3000 },
    { id: 'b', group_id: 'B', status: 'draft', gross_total: 720 },
    { id: 'c', group_id: 'C', status: 'viewed', gross_total: 108 },
    { id: 'd', group_id: 'D', status: 'superseded', gross_total: 999 },
    { id: 'e', group_id: 'E', status: 'accepted', gross_total: 500 },
  ];

  test('an offer counts once, at its dearest tier', () => {
    expect(offerWorth(quotes.slice(0, 3))).toBe(14400);
  });

  test('drafts are open, superseded and decided ones are not', () => {
    const f = openQuoteFigures(quotes);
    expect(f.count).toBe(5);
    expect(f.gross).toBe(14400 + 720 + 108);
  });
});

describe('Aufträge / Projekte: gross only, ring = cards', () => {
  const jobs = [
    { id: 'j1', mode: 'simple', status: 'quoted' },
    { id: 'j2', mode: 'simple', status: 'accepted', contract_amount: 426.2 },
    { id: 'j3', mode: 'simple', status: 'in_progress', contract_amount: null },
    { id: 'j4', mode: 'simple', status: 'completed', contract_amount: 1809 },
    { id: 'j5', mode: 'simple', status: 'invoiced', contract_amount: 5000 },
  ];
  const quotes = [
    // net 355.16 / gross 426.20 — only the gross may be used
    { id: 'q1', job_id: 'j1', group_id: 'G', status: 'sent', net_total: 300, gross_total: 360 },
    { id: 'q1b', job_id: 'j1', group_id: 'G', status: 'sent', net_total: 500, gross_total: 600 },
    { id: 'q3', job_id: 'j3', status: 'accepted', net_total: 1000, gross_total: 1200 },
  ];
  const p = jobPipeline(jobs, quotes);

  test('a pipeline job counts at its dearest open tier, gross', () => {
    expect(p.amounts.offered).toBe(600);
  });

  test('a won job without contract_amount falls back to the quote gross, not net', () => {
    expect(p.amounts.running).toBe(1200);
  });

  test('booked and done are the gross contract sums', () => {
    expect(p.amounts.booked).toBe(426.2);
    expect(p.amounts.done).toBe(1809);
  });

  test('invoiced jobs are in neither the money nor the count', () => {
    expect(p.total).toBeCloseTo(600 + 426.2 + 1200 + 1809, 2);
    expect(p.counts).toEqual({ jobs: 4, projects: 0 });
  });

  test('every card amount adds up to the ring', () => {
    const cards = jobs.filter((j) => j.status !== 'invoiced').reduce((s, j) => s + p.amountOf(j), 0);
    expect(cards).toBeCloseTo(p.total, 2);
  });
});
