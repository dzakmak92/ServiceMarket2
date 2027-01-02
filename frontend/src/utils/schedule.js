/**
 * Day-schedule arithmetic.
 *
 * Kept out of the component on purpose. Resizing an appointment can push the
 * next one, which can push the one after that, and every step has to land on a
 * quarter hour with a drive between it and the job before. That is arithmetic,
 * not rendering, and it is the part worth testing.
 */

export const MIN = 60 * 1000;
export const QUARTER = 15 * MIN;

/**
 * The drive between two jobs. A pushed appointment never starts the instant
 * the previous one ends — the pro is still standing in someone's bathroom
 * packing up. Fifteen minutes is the floor, not an estimate of the actual
 * route; a real travel time can only replace it once addresses are geocoded.
 */
export const TRAVEL_GAP = 15 * MIN;

export const toMs = (v) => (v instanceof Date ? v.getTime() : new Date(v).getTime());

/** Snap to a quarter. 'floor' and 'ceil' matter: a start rounds down so the
 *  appointment never eats into the drive, an end rounds up. */
export function snapQuarter(ms, mode = 'round') {
  const f = mode === 'floor' ? Math.floor : mode === 'ceil' ? Math.ceil : Math.round;
  return f(ms / QUARTER) * QUARTER;
}

/** Two appointments clash when they share any minute at all. Touching ends
 *  (one finishes exactly as the next begins) is not a clash — it is only a
 *  missing drive, which `travelShortfall` reports separately. */
export function overlaps(a, b) {
  return toMs(a.start) < toMs(b.end) && toMs(b.start) < toMs(a.end);
}

/** Minutes of drive missing between `before` and `after`, or 0 if there is
 *  enough. Negative gaps (a real overlap) are reported in full. */
export function travelShortfall(before, after) {
  const gap = toMs(after.start) - toMs(before.end);
  return gap >= TRAVEL_GAP ? 0 : TRAVEL_GAP - gap;
}

/**
 * Resize `target` to a new end and settle everything after it.
 *
 * Returns `{ appointments, moved, blocked }` — the whole day in order, the
 * ids that had to shift with their old and new times, and anything that could
 * not be placed before `dayEnd`. Nothing is mutated.
 *
 * The cascade is deliberate: pushing job B into job C and leaving C alone
 * would trade one visible conflict for a hidden one.
 */
export function resizeAndSettle(appointments, targetId, newEndMs, opts = {}) {
  const dayEnd = opts.dayEnd == null ? Infinity : toMs(opts.dayEnd);
  const gap = opts.travelGap == null ? TRAVEL_GAP : opts.travelGap;

  const list = appointments
    .map((a) => ({ ...a, start: toMs(a.start), end: toMs(a.end) }))
    .sort((a, b) => a.start - b.start);

  const target = list.find((a) => a.id === targetId);
  if (!target) return { appointments: appointments.slice(), moved: [], blocked: [] };

  const end = Math.max(snapQuarter(newEndMs), target.start + QUARTER);
  const before = new Map(list.map((a) => [a.id, { start: a.start, end: a.end }]));
  target.end = end;

  // Walk forward from the target. Each appointment is pushed only as far as
  // the one in front of it requires, so a big gap absorbs the delay and the
  // cascade stops there rather than shunting the rest of the day.
  const moved = [];
  const blocked = [];
  let prev = target;
  for (const a of list) {
    if (a.start <= target.start || a.id === targetId) continue;
    /* One day of a longer job. Its hours are the same on every day, so
       pushing it here would move all of them: it stays, and the caller warns
       about the overlap (`clashesWith`). */
    if (a.multi) continue;
    const earliest = snapQuarter(prev.end + gap, 'ceil');
    if (a.start < earliest) {
      const dur = a.end - a.start;
      a.start = earliest;
      a.end = earliest + dur;
      moved.push({ id: a.id, from: before.get(a.id), to: { start: a.start, end: a.end } });
      if (a.end > dayEnd) blocked.push(a.id);
    }
    prev = a;
  }

  return {
    appointments: list.map((a) => ({ ...a, start: new Date(a.start), end: new Date(a.end) })),
    moved,
    blocked,
  };
}

/** The appointments that still share time with `draft` after everything in
 *  `moved` has made room: what stays double booked. */
export function clashesWith(appointments, draft, moved = []) {
  const gone = new Set(moved.map((m) => m.id));
  return appointments.filter((a) => a.id !== draft.id && !gone.has(a.id) && overlaps(draft, a));
}

/** What a resize would do, without doing it — for the confirmation sheet. */
export function previewResize(appointments, targetId, newEndMs, opts = {}) {
  const target = appointments.find((a) => a.id === targetId);
  if (!target) return null;
  const end = Math.max(snapQuarter(newEndMs), toMs(target.start) + QUARTER);
  const clashes = appointments.filter(
    (a) => a.id !== targetId && overlaps({ start: toMs(target.start), end }, a));
  const { moved, blocked } = resizeAndSettle(appointments, targetId, end, opts);
  const stay = clashesWith(appointments, { id: targetId, start: target.start, end }, moved);
  return { stay, newEnd: new Date(end), clashes, moved, blocked };
}

/** The id the draft appointment carries while it is only being previewed. */
export const DRAFT_ID = '__draft__';

/**
 * What booking `draft` into the day would cost.
 *
 * A new appointment longer than the hole it is going into pushes the same way
 * a resized one does, so this is the resize walk with the draft dropped into
 * the list first — one rule for both, rather than a second implementation of
 * the cascade that can disagree with the first.
 *
 * Returns `{ moved, blocked }`: every existing appointment that has to shift,
 * with where it came from and where it lands, and any that no longer fit
 * before `dayEnd`. An empty `moved` means the draft fits as it is.
 */
export function previewInsert(appointments, draft, opts = {}) {
  const start = toMs(draft.start);
  const end = toMs(draft.end);
  const list = [...appointments.map((a) => ({ ...a })), { id: DRAFT_ID, start, end }];
  const { moved, blocked } = resizeAndSettle(list, DRAFT_ID, end, opts);
  return { moved, blocked, stay: clashesWith(appointments, { start, end }, moved) };
}

/** The raw holes between appointments — not what you can book, see below. */
export function freeRuns(appointments, dayStart, dayEnd) {
  const list = appointments
    .map((a) => ({ start: toMs(a.start), end: toMs(a.end) }))
    .sort((a, b) => a.start - b.start);
  const runs = [];
  let cursor = toMs(dayStart);
  for (const a of list) {
    if (a.start >= toMs(dayEnd)) break;
    if (a.start > cursor) runs.push({ start: new Date(cursor), end: new Date(a.start) });
    cursor = Math.max(cursor, a.end);
  }
  if (cursor < toMs(dayEnd)) runs.push({ start: new Date(cursor), end: new Date(dayEnd) });
  return runs;
}

/** The shortest appointment worth offering a slot for. */
export const MIN_SLOT = 30 * MIN;

/**
 * What can actually be booked, which is not the same as what is empty.
 *
 * A hole between two jobs is not bookable end to end: the drive out of the
 * one before and the drive into the one after both come out of it. So each
 * run is pulled in by the travel gap on any side that has a neighbour —
 * and only on those sides. The first slot of the day has nothing to drive
 * from and the last has nothing to drive to, so those edges stay put.
 *
 * A run that no longer holds MIN_SLOT after the inset is dropped. That is
 * why the arithmetic lives here rather than in the layout: an hour between
 * two jobs is half an hour of work, and a slot drawn as an hour would be
 * offering time that does not exist.
 *
 * Each run comes back with `insetBefore` / `insetAfter` so the caller can
 * say why it starts where it does.
 */
export function bookableRuns(appointments, dayStart, dayEnd, opts = {}) {
  const gap = opts.travelGap == null ? TRAVEL_GAP : opts.travelGap;
  const min = opts.minSlot == null ? MIN_SLOT : opts.minSlot;
  const d0 = toMs(dayStart);
  const d1 = toMs(dayEnd);

  return freeRuns(appointments, d0, d1).map((run) => {
    const rawStart = toMs(run.start);
    const rawEnd = toMs(run.end);
    // A run touching the edge of the day has no neighbour on that side.
    const insetBefore = rawStart > d0;
    const insetAfter = rawEnd < d1;
    const start = snapQuarter(rawStart + (insetBefore ? gap : 0), 'ceil');
    const end = snapQuarter(rawEnd - (insetAfter ? gap : 0), 'floor');
    return { start: new Date(start), end: new Date(end), insetBefore, insetAfter,
             raw: { start: run.start, end: run.end } };
  }).filter((r) => toMs(r.end) - toMs(r.start) >= min);
}

/**
 * A calendar day as YYYY-MM-DD, in the *local* zone.
 *
 * Not `toISOString().slice(0, 10)`. That converts to UTC first, so anywhere
 * east of Greenwich local midnight is the previous day in UTC — in Vienna the
 * day view asked the API for yesterday and then showed nothing the pro had
 * just booked. The bug is invisible from a machine running in UTC, which is
 * why it survived the tests.
 */
export const dayKey = (v) => {
  const d = new Date(toMs(v));
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

/** The BCP-47 locale to format dates in, from the interface language.
 *
 *  The calendar used to write every weekday and month name in de-AT no
 *  matter which of the four languages the pro had chosen, so an English
 *  calendar said "Booked" in the legend and "Mittwoch" in the heading two
 *  lines apart. English maps to en-GB rather than en-US: this is a European
 *  product and 5. August is not August 5.
 */
export const dateLocale = (lang) =>
  ({ de: 'de-AT', en: 'en-GB', tr: 'tr-TR', es: 'es-ES' }[lang] || 'de-AT');

/* Times stay in 24-hour form in every language — a tradesperson's day is
   written 07:30, and en-US would render it 7:30 AM. */
export const hhmm = (v) =>
  new Date(toMs(v)).toLocaleTimeString('de-AT', { hour: '2-digit', minute: '2-digit' });

/** Where a working day is cut in two. Noon, because that is what a
 *  tradesperson means by "vormittag" and "nachmittag" on the phone — not
 *  the midpoint of their own booked hours, which moves every day. */
export const NOON_HOUR = 12;

/** Half a day, in minutes: the value at which one of the month grid's two
 *  bars is full. Four hours of morning is a morning. */
export const HALF_DAY_MIN = 4 * 60;

/**
 * Minutes of an appointment falling before and after noon.
 *
 * Computed here rather than fetched: the month view already has every
 * appointment's start and end, so asking the API for a second, pre-split
 * copy of the same fact would be a new way for the two to disagree.
 *
 * An appointment straddling noon is divided at noon rather than assigned to
 * whichever half holds more of it — a job from 11:00 to 15:00 genuinely
 * occupies an hour of the morning, and rounding it wholly into the
 * afternoon would show a free morning that is not free.
 */
export function splitAtNoon(appt, ref) {
  const start = toMs(appt.start);
  const end = Math.max(start, toMs(appt.end));
  const noon = new Date(toMs(ref ?? appt.start));
  noon.setHours(NOON_HOUR, 0, 0, 0);
  const cut = noon.getTime();
  const am = Math.max(0, Math.min(end, cut) - start) / MIN;
  const pm = Math.max(0, end - Math.max(start, cut)) / MIN;
  return { am, pm };
}

/** The same, summed over a day's appointments. */
export function halvesOf(list = [], ref) {
  return list.reduce((acc, a) => {
    const { am, pm } = splitAtNoon(a, ref);
    return { am: acc.am + am, pm: acc.pm + pm };
  }, { am: 0, pm: 0 });
}

/* The unit words, registered once by LangContext when the language changes.
 *
 * durationLabel is called from about thirty places — day blocks, free-slot
 * labels, duration chips, week and month tiles, the job sheet, the conflict
 * sheet — and threading `t` through all of them to translate two words would
 * be a large change for a small gain. So the module holds the current pair
 * instead. It is mutable module state, which is a smell; it is contained to
 * these two strings, it has a sane default, and the alternative was leaving
 * "8 h 30 min" untranslated in a Turkish UI directly beneath a legend that
 * correctly read "Tam sütun = 8 saat".
 *
 * The default is the English/German pair, so anything importing this module
 * without a running app — the tests, a script — behaves as it always did. */
let UNITS = { h: 'h', min: 'min' };
export const setDurationUnits = (u) => { UNITS = { ...UNITS, ...(u || {}) }; };

export function durationLabel(ms) {
  const m = Math.round(ms / MIN);
  const h = Math.floor(m / 60);
  const r = m % 60;
  if (!h) return `${r} ${UNITS.min}`;
  return r ? `${h} ${UNITS.h} ${r} ${UNITS.min}` : `${h} ${UNITS.h}`;
}
