import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import api, { formatError } from '../api/client';
import { addDays, clockOf, dayOf, mondayOf } from '../utils/staff';
import { fmtDate } from '../utils/money';
import { MAX_UPLOAD_BYTES, prepareForUpload, UploadTooLargeError } from '../utils/upload';
import { uploadKind } from '../components/photos/photoLogic';
import { newId, QUEUE_EVENT, SENT_EVENT, submit } from './queue';
import { jobAfter, planAfter, weekAfter } from './myWorkLogic';
import seen from './seen';

/* The data of "Meine Arbeit": read from the phone at once, refreshed from the
   server when there is a connection, with the entries that still wait laid
   over it (myWorkLogic.js). components/staff/MyWorkShell provides `entries`. */

export const MyWorkContext = createContext({ entries: [], user: null });
export const useMyWork = () => useContext(MyWorkContext);

const applied = (key, data, entries, opts) => {
  if (key === 'plan') return planAfter(data, entries, opts);
  if (key.startsWith('job:')) return jobAfter(data, entries, opts);
  const start = key.slice(5);
  return weekAfter(data, entries, { ...opts, start, end: addDays(start, 6) });
};

/* An entry that has just arrived becomes part of what is kept; answers that
   were asked for before that are out of date and asked for again. */
let arrivals = 0;
if (typeof window !== 'undefined') {
  window.addEventListener(SENT_EVENT, (e) => {
    arrivals += 1;
    const { entry } = e.detail;
    if (entry.meta?.op) seen.patch((k, d) => applied(k, d, [entry], { waiting: false, author: entry.meta.author }));
  });
}

/** One answer of /api/my-work: { data, at, loading, error, gone, offline, reload }. */
function useKept(key, url, params) {
  const { entries, user } = useMyWork();
  const item = useSyncExternalStore(seen.subscribe, () => seen.get(key));
  const [state, setState] = useState({ key, error: null, loading: true });
  const args = useRef(params);
  args.current = params;

  const reload = useCallback(async () => {
    setState((s) => ({ ...s, key, loading: true }));
    try {
      let data;
      let asked;
      let tries = 0;
      do {
        asked = arrivals;
        // eslint-disable-next-line no-await-in-loop
        ({ data } = await api.get(url, { params: args.current, timeout: 20000 }));
        tries += 1;
      } while (asked !== arrivals && tries < 4);
      seen.set(key, data);
      setState({ key, error: null, loading: false });
    } catch (e) {
      if (e?.response?.status === 404) seen.drop(key);
      setState({ key, error: e, loading: false });
    }
  }, [key, url]);

  useEffect(() => {
    const letGo = seen.hold(key);
    reload();
    const back = () => { if (document.visibilityState === 'visible') reload(); };
    /* Once everything has arrived, the server's own figures. */
    const arrived = (e) => { if (e.detail?.sent) reload(); };
    document.addEventListener('visibilitychange', back);
    window.addEventListener('online', back);
    window.addEventListener(QUEUE_EVENT, arrived);
    return () => {
      letGo();
      document.removeEventListener('visibilitychange', back);
      window.removeEventListener('online', back);
      window.removeEventListener(QUEUE_EVENT, arrived);
    };
  }, [key, reload]);

  const author = user?.staff?.name || '';
  const data = useMemo(() => (item ? applied(key, item.data, entries, { author }) : null), [item, key, entries, author]);
  const error = state.key === key ? state.error : null;
  return {
    data, at: item?.at || null, reload,
    loading: state.key !== key || state.loading,
    gone: error?.response?.status === 404,
    offline: !!error && !error.response,
    error: error ? formatError(error) : '',
  };
}

export const usePlan = () => useKept('plan', '/api/my-work');
export const useMyJob = (id) => useKept(`job:${id}`, `/api/my-work/jobs/${id}`);
export const useMyWeek = (monday) => useKept(`week:${monday}`, '/api/my-work/time', { start: monday, end: addDays(monday, 6) });
export const thisMonday = () => mondayOf(dayOf(new Date()));

/** Loads this week's hours and the details of the next jobs quietly, so they
 *  can be read on site even when nobody opened them before. */
export async function keepAhead(plan, limit = 8) {
  const until = addDays(plan.today, 1);
  const ids = [...new Set((plan.appointments || []).filter((a) => a.day <= until).map((a) => a.id))].slice(0, limit);
  const monday = thisMonday();
  const wanted = [
    [`week:${monday}`, '/api/my-work/time', { start: monday, end: addDays(monday, 6) }],
    ...ids.map((id) => [`job:${id}`, `/api/my-work/jobs/${id}`]),
  ];
  for (const [key, url, params] of wanted) {
    const have = seen.get(key);
    if (have && Date.now() - have.at < 10 * 60 * 1000) continue;
    try {
      const asked = arrivals;
      // One after the other, behind what the person is doing.
      // eslint-disable-next-line no-await-in-loop
      const { data } = await api.get(url, { params, timeout: 20000 });
      if (asked === arrivals) seen.set(key, data);
    } catch { return; }
  }
}

/** What a person can record. Every function resolves to { queued } and
 *  throws only when the server refused it or the phone could not keep it. */
export function useMyWorkActions(t) {
  return useMemo(() => {
    const at = () => new Date().toISOString();
    const send = (entry, opts) => submit(api, entry, opts);
    const who = (j) => ({ jobId: j.id, title: j.title, jobNumber: j.job_number });
    const time = () => clockOf(new Date());
    return {
      start: (j) => {
        const now = at();
        return send({
          url: `/api/my-work/jobs/${j.id}/timer/start`, body: { client_id: newId(), started_at: now }, group: 'time',
          label: t('b5wo_log_start', { time: time(), title: j.title }), meta: { op: 'start', at: now, ...who(j) },
        });
      },
      stop: (run) => {
        const now = at();
        return send({
          url: '/api/my-work/timer/stop', body: { log_id: run.id, job_id: run.job_id, stopped_at: now }, group: 'time',
          label: t('b5wo_log_stop', { time: time(), title: run.title }),
          meta: { op: 'stop', at: now, jobId: run.job_id, title: run.title, jobNumber: run.job_number },
        });
      },
      addTime: (j, body) => send({
        url: `/api/my-work/jobs/${j.id}/time`, body: { client_id: newId(), ...body }, group: 'time',
        label: t('b5wo_log_time', { day: fmtDate(body.started_at), title: j.title }), meta: { op: 'time', at: at(), ...who(j) },
      }),
      editTime: (l, body) => send({
        method: 'patch', url: `/api/my-work/time/${l.id}`, body, group: 'time',
        label: t('b5wo_log_edit', { day: fmtDate(l.started_at), title: l.title }),
        meta: { op: 'time_edit', at: at(), logId: l.id, jobId: l.job_id, title: l.title },
      }),
      deleteTime: (l) => send({
        method: 'delete', url: `/api/my-work/time/${l.id}`, group: 'time', gone_ok: true,
        label: t('b5wo_log_delete', { day: fmtDate(l.started_at), title: l.title }),
        meta: { op: 'time_delete', at: at(), logId: l.id, jobId: l.job_id, title: l.title },
      }),
      tick: (j, task, done) => {
        const now = at();
        return send({
          method: 'patch', url: `/api/my-work/jobs/${j.id}/tasks/${task.id}`, body: { done, at: now }, group: `task:${task.id}`,
          label: t(done ? 'b5wo_log_tick' : 'b5wo_log_untick', { title: task.title }),
          meta: { op: 'tick', at: now, taskId: task.id, ...who(j) },
        });
      },
      note: (j, text, author) => {
        const id = newId();
        return send({
          url: `/api/my-work/jobs/${j.id}/diary`, body: { client_id: id, text, entry_date: dayOf(new Date()) }, group: `note:${id}`,
          label: t('b5wo_log_note', { title: j.title }), meta: { op: 'note', at: at(), author, ...who(j) },
        });
      },
      photo: async (j, file, { phase, onProgress }) => {
        const ready = await prepareForUpload(file);
        if (ready.size > MAX_UPLOAD_BYTES) throw new UploadTooLargeError(file);
        const id = newId();
        /* When it was taken: a photo chosen from the phone's album says so. */
        const taken = file.lastModified && file.lastModified <= Date.now() ? new Date(file.lastModified).toISOString() : at();
        return send({
          url: `/api/my-work/jobs/${j.id}/photos`, file: ready,
          body: { client_id: id, kind: uploadKind(phase), taken_at: taken }, group: `photo:${id}`,
          label: t('b5wo_log_photo', { title: j.title }), meta: { op: 'photo', at: taken, phase, ...who(j) },
        }, { onProgress });
      },
    };
  }, [t]);
}
