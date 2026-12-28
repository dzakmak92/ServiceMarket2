/**
 * node src/utils/board.test.mjs
 *
 * The three-week board: kinds, worked days across a weekend, runs clamped to
 * the window, hours per day and the two double-booking rules.
 */
import {
  kindOf, buildDays, workDays, runsIn, hoursOn, findClashes, isoWeek, dayRange, isMultiDay,
} from './board.js';

let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log('  ok  ', m); } else { fail++; console.log('  FAIL', m); } };
const eq = (g, w, m) => ok(JSON.stringify(g) === JSON.stringify(w), `${m} (got ${JSON.stringify(g)}, want ${JSON.stringify(w)})`);
const at = (d, h = 8, m = 0) => new Date(`${d}T${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00`);
const ap = (id, s, e, extra = {}) => ({ id, start: s, end: e, ...extra });

eq(kindOf({ mode: 'recurring', status: 'scheduled' }), 'war', 'a contract visit is Wartung');
eq(kindOf({ mode: 'simple', status: 'lead' }), 'bes', 'a dated enquiry is a Besichtigung');
eq(kindOf({ mode: 'project', status: 'quoted' }), 'bes', 'a dated quote is a Besichtigung too');
eq(kindOf({ mode: 'project', status: 'scheduled' }), 'proj', 'a project stage');
eq(kindOf({ mode: 'simple', status: 'accepted' }), 'job', 'an Auftrag');

eq(isoWeek(at('2026-12-21')), 52, 'KW 52');
eq(isoWeek(at('2026-12-28')), 53, '2026 has a KW 53');
eq(isoWeek(at('2027-01-04')), 1, 'KW 1 of 2027');

const days = buildDays(at('2026-12-21', 0), 21, at('2026-12-23', 10));
eq(days.length, 21, 'three weeks');
eq(days.filter((d) => d.we).length, 6, 'six weekend days');
eq(days.find((d) => d.today).key, '2026-12-23', 'today marked');

// Thursday to Tuesday: the weekend in the middle is not worked.
const thuTue = ap('a', at('2026-12-24', 7), at('2026-12-29', 16));
eq(workDays(thuTue), ['2026-12-24', '2026-12-25', '2026-12-28', '2026-12-29'], 'weekend dropped');
const runs = runsIn(thuTue, days);
eq(runs.map((r) => [r.a, r.b, r.from, r.to]), [[3, 5, 1, 2], [7, 9, 3, 4]], 'two runs, numbered by worked day');

// Starts before the window, ends after it.
const long = ap('b', at('2026-12-14', 7), at('2027-01-15', 16));
const lr = runsIn(long, days);
ok(lr[0].before && lr[0].a === 0, 'clamped at the left edge, flagged as begun before');
ok(lr[lr.length - 1].more, 'flagged as going on past the right edge');
eq(lr[0].from, 6, 'day numbers count from the real first day');

// Midnight end belongs to the day before.
ok(!isMultiDay(ap('c', at('2026-12-22', 8), at('2026-12-23', 0))), 'ending at midnight is one day');

// Weekend-only job keeps its days.
eq(workDays(ap('d', at('2026-12-26', 8), at('2026-12-27', 12))), ['2026-12-26', '2026-12-27'], 'a weekend job keeps its weekend');

eq(hoursOn(ap('e', at('2026-12-22', 13, 30), at('2026-12-22', 15)), '2026-12-22'), 1.5, 'single visit hours');
eq(hoursOn(thuTue, '2026-12-28'), 9, 'Baustelle daily window');
eq(hoursOn(thuTue, '2026-12-26'), 0, 'not on the dropped Saturday');

// Clashes
const v1 = ap('v1', at('2026-12-29', 15), at('2026-12-29', 17));
const v2 = ap('v2', at('2026-12-29', 16), at('2026-12-29', 16, 30));
const v3 = ap('v3', at('2026-12-29', 17), at('2026-12-29', 18));
const m1 = ap('m1', at('2027-01-07', 7), at('2027-01-08', 16));
const m2 = ap('m2', at('2027-01-07', 7), at('2027-01-15', 16));
const c = findClashes([v1, v2, v3, m1, m2, thuTue], '2026-12-27');
eq(c.map((x) => [x.a.id, x.b.id, x.days]), [['v1', 'v2', ['2026-12-29']], ['m1', 'm2', ['2027-01-07', '2027-01-08']]],
  'overlapping visits and overlapping Baustellen; touching ends and visits inside a Baustelle are not clashes');
eq(findClashes([v1, v2], '2026-12-30').length, 0, 'past clashes are not reported');

eq(dayRange(['2027-01-07', '2027-01-08']), '07.–08.01.', 'range in one month');
eq(dayRange(['2026-12-31', '2027-01-01']), '31.12.–01.01.', 'range over the year');
eq(dayRange(['2026-12-29']), '29.12.', 'one day');

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
