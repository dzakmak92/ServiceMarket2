/* Employees (migration 113) on the client: which area an account belongs to,
   where it starts, and the small sums of the calendar and the hours lists.
   The server decides what an account may do (services/staff_access.py);
   this only keeps screens away that it would refuse.

   Kept free of React so `staff.test.mjs` runs it under plain node. */

export const OFFICE = 'office';
export const WORKER = 'worker';

/** 'tradesperson' | 'admin' | 'office' | 'worker' | null. An employee whose
 *  role is missing or unknown counts as a worker: the smaller area. */
export function areaOf(user) {
  if (!user) return null;
  if (user.role !== 'staff') return user.role || null;
  return user.staff?.role === OFFICE ? OFFICE : WORKER;
}

export const isStaff = (user) => user?.role === 'staff';
/** The business itself: the only one with settings, plan, tax and exports. */
export const isBusinessOwner = (user) => areaOf(user) === 'tradesperson';
/** Whoever does the office work: the owner and office staff. */
export const isOfficeWork = (user) => ['tradesperson', OFFICE].includes(areaOf(user));

/** May this account open a route with these `roles`? Without `roles` a route
 *  is open to every signed-in account except employees: a new page stays
 *  closed to them until it names their area. */
export function mayOpen(user, roles) {
  const area = areaOf(user);
  if (!area) return false;
  if (!roles) return !isStaff(user);
  return roles.includes(area) || (!isStaff(user) && roles.includes('admin') && !!user.is_admin);
}

/** Where an account starts. */
export const homeFor = (user) => (areaOf(user) === WORKER ? '/meine-arbeit' : '/');

/** The pages of an employee's own work and account (MyWorkShell). */
export const isOwnWork = (path) => path === '/meine-arbeit' || path.startsWith('/meine-arbeit/') || path === '/mein-konto';

/** The page to open after signing in: where the person was going, when it
 *  is a page of theirs. */
export function afterSignIn(user, next) {
  if (areaOf(user) !== WORKER) return next || '/';
  const path = String(next || '').split(/[?#]/)[0];
  return isOwnWork(path) ? next : homeFor(user);
}

/* ── days and times ─────────────────────────────────────────────────── */

const two = (n) => String(n).padStart(2, '0');
export const dayOf = (d) => `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
export const clockOf = (d) => `${two(d.getHours())}:${two(d.getMinutes())}`;

/** 'YYYY-MM-DD' + 'HH:MM' as a local moment, or null. */
export function momentOf(day, clock) {
  const a = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day || '');
  const b = /^(\d{1,2}):(\d{2})$/.exec(clock || '');
  if (!a || !b) return null;
  const d = new Date(+a[1], +a[2] - 1, +a[3], +b[1], +b[2]);
  return Number.isNaN(+d) ? null : d;
}

export const parseDay = (day) => momentOf(day, '00:00');

export function addDays(day, n) {
  const d = parseDay(day);
  d.setDate(d.getDate() + n);
  return dayOf(d);
}

/** Monday of the week `day` lies in. */
export function mondayOf(day) {
  const d = parseDay(day);
  return addDays(day, -((d.getDay() + 6) % 7));
}

/** Begin and end of a worked interval. An end before the begin is the next
 *  day (`overnight`): emergency work over midnight. null while incomplete. */
export function intervalOf(day, from, to) {
  const start = momentOf(day, from);
  if (!start || !to) return null;
  let end = momentOf(day, to);
  if (!end || +end === +start) return null;
  const overnight = end < start;
  if (overnight) end = momentOf(addDays(day, 1), to);
  return { start, end, overnight, seconds: Math.round((end - start) / 1000) };
}

/** What POST /api/assignments takes for the form's day, from and to.
 *  `error` names the translation key of what is wrong. */
export function assignmentTimes(day, from, to) {
  if (!day && (from || to)) return { error: 'b5st_err_day' };
  if (!from && to) return { error: 'b5st_err_from' };
  if (!day) return { body: {} };
  if (!from) return { body: { day } };
  const starts = momentOf(day, from);
  if (!starts) return { error: 'b5st_err_from' };
  if (!to) return { body: { starts_at: starts.toISOString() } };
  const ends = momentOf(day, to);
  if (!ends || ends <= starts) return { error: 'b5st_err_order' };
  return { body: { starts_at: starts.toISOString(), ends_at: ends.toISOString() } };
}

/** Seconds as "7:30" hours. Whole minutes, rounded down like the timer. */
export function hoursLabel(seconds) {
  const m = Math.floor(Math.max(0, Number(seconds) || 0) / 60);
  return `${Math.floor(m / 60)}:${two(m % 60)}`;
}

/** /api/my-work names the place `address`, `city`…; utils/maps.js knows it
 *  as the job's site. */
export const placeOf = (job) => ({
  site_address: job.address, site_postal_code: job.postal_code, site_city: job.city,
  site_lat: job.lat, site_lng: job.lng,
});

/* ── the calendar ───────────────────────────────────────────────────── */

/** Is this assignment on that local day? Its own time first, then its own
 *  day, then the day of its phase, then the appointment of the job. */
export function onDay(a, day) {
  const spans = (from, to) => {
    if (!from) return false;
    const first = dayOf(new Date(from));
    let last = first;
    if (to && new Date(to) > new Date(from)) last = dayOf(new Date(+new Date(to) - 1));
    return first <= day && day <= last;
  };
  if (a.starts_at) return spans(a.starts_at, a.ends_at);
  if (a.on_day) return String(a.on_day).slice(0, 10) === day;
  if (a.task_id) return String(a.task_day || '').slice(0, 10) === day;
  return spans(a.scheduled_start, a.scheduled_end);
}

/** The people on a job that day, each once, by name. */
export function crewOf(assignments, jobId, day) {
  const seen = new Map();
  (assignments || []).forEach((a) => {
    if (String(a.job_id) !== String(jobId) || (day && !onDay(a, day))) return;
    if (!seen.has(a.staff_id)) seen.set(a.staff_id, { id: a.staff_id, name: a.staff_name, color: a.color });
  });
  return [...seen.values()].sort((x, y) => String(x.name).localeCompare(String(y.name)));
}

/** Does the appointment belong to `who`: a person's id, 'none' for nobody
 *  assigned that day, or '' for everything. */
export function matchesPerson(appt, assignments, who, day) {
  if (!who) return true;
  const crew = crewOf(assignments, appt.id, day);
  return who === 'none' ? crew.length === 0 : crew.some((p) => p.id === who);
}

/** Assignments of that day, by begin; without a time last. */
export function dayCrew(assignments, day, who) {
  const at = (a) => a.starts_at || (!a.on_day && !a.task_id ? a.scheduled_start : null);
  return (assignments || [])
    .filter((a) => onDay(a, day) && (!who || who === a.staff_id))
    .map((a) => ({ ...a, from: at(a), to: a.starts_at ? a.ends_at : (at(a) ? a.scheduled_end : null) }))
    .sort((x, y) => (x.from ? +new Date(x.from) : Infinity) - (y.from ? +new Date(y.from) : Infinity)
      || String(x.staff_name).localeCompare(String(y.staff_name)));
}

/** Hours of a job per person from its time log rows; the owner's own rows
 *  carry no staff_id. Longest first. */
export function hoursByPerson(logs, ownerName) {
  const m = new Map();
  (logs || []).forEach((l) => {
    const id = l.staff_id || 'owner';
    if (!m.has(id)) m.set(id, { id, name: l.staff_id ? l.staff_name : ownerName, color: l.staff_color || '#334155', seconds: 0, running: null });
    const p = m.get(id);
    p.seconds += Number(l.seconds) || 0;
    if (!l.stopped_at) p.running = l;
  });
  return [...m.values()].sort((a, b) => b.seconds - a.seconds);
}
