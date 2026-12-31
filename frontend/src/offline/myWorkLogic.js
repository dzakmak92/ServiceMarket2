/* What an employee has recorded but the server does not have yet, laid over
   what the server last said (offline/queue.js, /api/my-work).

   Every screen of "Meine Arbeit" draws its data through these functions, so
   a clock started in a cellar runs on the screen at once, and an entry that
   has just arrived does not flicker: each function gives the same result
   when the data already contains the entry. Pure, for myWorkLogic.test.mjs.

   An entry's `meta`: { op, at, jobId, title, jobNumber, … }. */
import { dayOf } from '../utils/staff.js';

const secondsOf = (a, b) => Math.max(0, Math.round((new Date(b) - new Date(a)) / 1000));
const waitingOf = (entries) => (entries || []).filter((e) => e.meta?.op && !e.rejected);
const stopsIt = (body, l) => l.id === body?.log_id || (!!body?.job_id && l.job_id === body.job_id);

/** The person's running clock after these entries. */
export function runningAfter(running, entries, { waiting = true } = {}) {
  let run = running || null;
  waitingOf(entries).forEach(({ meta: m, body }) => {
    if (m.op === 'start') {
      if (run && run.job_id === m.jobId) return;          // it goes on, as on the server
      run = { id: body.client_id, job_id: m.jobId, title: m.title, job_number: m.jobNumber,
              started_at: m.at, stopped_at: null, editable: false, waiting };
    } else if (m.op === 'stop' && run && stopsIt(body, run)) run = null;
  });
  return run;
}

/** GET /api/my-work with the entries applied. */
export function planAfter(plan, entries, opts) {
  return plan && { ...plan, running: runningAfter(plan.running, entries, opts) };
}

/** GET /api/my-work/jobs/{id}: ticks and notes. */
export function jobAfter(job, entries, { waiting = true, author = '' } = {}) {
  if (!job) return job;
  let { tasks, diary } = job;
  waitingOf(entries).forEach(({ meta: m, body }) => {
    if (m.jobId !== job.id) return;
    if (m.op === 'tick') tasks = tasks.map((x) => (x.id === m.taskId ? { ...x, done: body.done, waiting } : x));
    if (m.op === 'note' && !diary.some((d) => d.id === body.client_id)) {
      diary = [{ id: body.client_id, entry_date: body.entry_date, text: body.text, author, waiting }, ...diary];
    }
  });
  return { ...job, tasks, diary };
}

/** GET /api/my-work/time for the days start to end (both included). */
export function weekAfter(week, entries, { start, end, waiting = true } = {}) {
  if (!week) return week;
  const inside = (at) => { const d = dayOf(new Date(at)); return d >= start && d <= end; };
  let list = week.entries;
  const add = (row) => {
    if (inside(row.started_at) && !list.some((l) => l.id === row.id)) list = [{ editable: false, waiting, note: null, ...row }, ...list];
  };
  const stopAt = (l, at) => ({ ...l, stopped_at: at, seconds: secondsOf(l.started_at, at), waiting });
  waitingOf(entries).forEach(({ meta: m, body }) => {
    const base = { job_id: m.jobId, title: m.title, job_number: m.jobNumber };
    if (m.op === 'start') {
      if (list.some((l) => l.id === body.client_id || (!l.stopped_at && l.job_id === m.jobId))) return;
      list = list.map((l) => (l.stopped_at ? l : stopAt(l, m.at)));
      add({ ...base, id: body.client_id, started_at: m.at, stopped_at: null, seconds: null });
    } else if (m.op === 'stop') {
      list = list.map((l) => (!l.stopped_at && stopsIt(body, l) ? stopAt(l, m.at) : l));
    } else if (m.op === 'time') {
      add({ ...base, id: body.client_id, started_at: body.started_at, stopped_at: body.stopped_at,
            seconds: secondsOf(body.started_at, body.stopped_at), note: body.note });
    } else if (m.op === 'time_edit') {
      list = list.map((l) => {
        if (l.id !== m.logId) return l;
        const row = { ...l, ...body, waiting };
        return { ...row, seconds: secondsOf(row.started_at, row.stopped_at) };
      });
    } else if (m.op === 'time_delete') list = list.filter((l) => l.id !== m.logId);
  });
  list = [...list].sort((a, b) => new Date(b.started_at) - new Date(a.started_at));
  return { ...week, running: runningAfter(week.running, entries, { waiting }), entries: list,
           total_seconds: list.reduce((s, l) => s + (Number(l.seconds) || 0), 0) };
}

/** [{ day, seconds, entries }], the latest day first, each from morning on. */
export function byDay(entries) {
  const days = new Map();
  (entries || []).forEach((l) => {
    const d = dayOf(new Date(l.started_at));
    if (!days.has(d)) days.set(d, { day: d, seconds: 0, entries: [] });
    const x = days.get(d);
    x.seconds += Number(l.seconds) || 0;
    x.entries.push(l);
  });
  return [...days.values()].sort((a, b) => (a.day < b.day ? 1 : -1))
    .map((x) => ({ ...x, entries: x.entries.sort((a, b) => new Date(a.started_at) - new Date(b.started_at)) }));
}

/** Every job the person can pick, once: today's first, then the coming
 *  ones, those without a date, and what the week's hours name. */
export function jobsToPick(plan, week) {
  const seen = new Map();
  const add = (id, title, j) => { if (id && !seen.has(id)) seen.set(id, { id, title, job_number: j.job_number, customer_name: j.customer_name, today: j.day === plan?.today }); };
  (plan?.appointments || []).forEach((a) => add(a.id, a.title, a));
  (plan?.jobs || []).forEach((j) => add(j.id, j.title, j));
  (week?.entries || []).forEach((l) => add(l.job_id, l.title, l));
  return [...seen.values()];
}
