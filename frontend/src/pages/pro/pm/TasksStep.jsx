import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Check, Loader2, Play, Plus } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import useBusy from '../../../hooks/useBusy';
import { showError } from '../../../utils/showError';
import { TaskSheet, TaskWhen } from '../arbeit/phasen/PhasenPlan';

/**
 * Step 3 — the work, as one list you tick off.
 *
 * What it replaces called itself a board and, at 390 px, was not one: the
 * three columns stacked, so you never saw two of them at once, which is the
 * only thing a board is for. Nine tasks cost 1666 px. Each card gave a whole
 * row to "‹ Zu erledigen · In Arbeit ›", each column carried its own "new
 * task" field — three copies of the same control — and nothing anywhere said
 * four of nine were done.
 *
 * Now: one list, 44 px a row, sorted by state, with the count in the step
 * header and a bar under it. The board is still there for anyone who wants
 * it, on its own tab; this is the view for somebody standing in the room.
 *
 * The one thing the chosen design did not specify is how a task reaches
 * "doing" at all, since the box only says done or not. Tapping the box marks
 * done, the word on the right starts and pauses, and the name opens the task
 * (date, team, note, order).
 */

const COLS = ['todo', 'doing', 'done'];

export default function TasksStep({ jobId, t, onCount }) {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(null);
  const [adding, once] = useBusy();
  const [failed, setFailed] = useState(null);
  const [edit, setEdit] = useState(null);
  const [title, setTitle] = useState('');

  const load = useCallback(async () => {
    try {
      const { data } = await api.get(`/api/jobs/${jobId}/tasks`);
      setTasks(data.tasks || []);
      setFailed(null);
    } catch (e) { setFailed(e); } finally { setLoading(false); }
  }, [jobId]);
  useEffect(() => { load(); }, [load]);

  const groups = useMemo(() => {
    const g = { todo: [], doing: [], done: [] };
    for (const tk of tasks) (g[tk.column_key] || g.todo).push(tk);
    for (const k of COLS) g[k].sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
    return g;
  }, [tasks]);

  const total = tasks.length;
  const done = groups.done.length;
  useEffect(() => { onCount?.({ done, total }); }, [done, total, onCount]);

  /* Optimistic, because the alternative on a phone with one bar of signal is
     a checkbox that does nothing for two seconds and then does. After a
     failure the task goes back where it was and says so. */
  const move = async (task, column_key) => {
    if (busy) return;
    setBusy(task.id);
    setTasks((prev) => prev.map((x) => (x.id === task.id ? { ...x, column_key } : x)));
    try { await api.patch(`/api/jobs/${jobId}/tasks/${task.id}`, { column_key }); }
    catch (e) {
      setTasks((prev) => prev.map((x) => (x.id === task.id ? { ...x, column_key: task.column_key } : x)));
      showError(e);
    } finally { setBusy(null); }
  };

  const add = () => once(async () => {
    const v = title.trim();
    if (!v) return;
    try {
      await api.post(`/api/jobs/${jobId}/tasks`, { title: v, column_key: 'todo' });
      setTitle('');
      await load();
    } catch (e) { showError(e); }
  });

  if (loading) {
    return <div className="flex justify-center py-8"><Loader2 size={18} className="text-teal animate-spin" /></div>;
  }

  if (failed && !total) return <LoadError compact error={failed} onRetry={load} />;

  const pct = total ? Math.round((done / total) * 100) : 0;

  return (
    <div data-testid="job-tasks">
      {edit && <TaskSheet jobId={jobId} taskId={edit} tasks={tasks} t={t} onClose={() => setEdit(null)} onReload={load} />}
      {total > 0 && (
        <div className="h-1.5 rounded-full bg-cream-deep overflow-hidden mb-3" aria-hidden="true">
          <i className="block h-full bg-green-pos" style={{ width: `${pct}%` }} />
        </div>
      )}

      {[...groups.doing, ...groups.todo].map((tk) => (
        <Row key={tk.id} task={tk} t={t} busy={busy === tk.id} onEdit={() => setEdit(tk.id)}
             onDone={() => move(tk, 'done')}
             onToggleRun={() => move(tk, tk.column_key === 'doing' ? 'todo' : 'doing')} />
      ))}

      {groups.done.length > 0 && (
        <>
          <p className="flex items-baseline mt-3 mb-1.5 text-[12px] font-extrabold uppercase
                        tracking-[0.06em] text-ink-muted">
            {t('job_tasks_done')}
            <b className="ml-auto tabular-nums text-ink-soft">{groups.done.length}</b>
          </p>
          {groups.done.map((tk) => (
            <Row key={tk.id} task={tk} t={t} busy={busy === tk.id} done onEdit={() => setEdit(tk.id)}
                 onDone={() => move(tk, 'todo')} />
          ))}
        </>
      )}

      {total === 0 && (
        <p className="text-[12.5px] text-ink-faint text-center py-2" data-testid="job-tasks-empty">
          {t('job_tasks_empty')}
        </p>
      )}

      <div className="flex items-center gap-2 mt-2 rounded-xl border-[1.5px] border-dashed
                      border-step-now-line px-2.5 min-h-[46px]">
        <Plus size={16} className="text-teal shrink-0" aria-hidden="true" />
        <input value={title} onChange={(e) => setTitle(e.target.value)}
               onKeyDown={(e) => e.key === 'Enter' && add()}
               placeholder={t('job_tasks_add')} data-testid="job-tasks-input"
               className="flex-1 bg-transparent text-[13px] outline-none min-w-0" />
        <button type="button" onClick={add} disabled={!title.trim() || adding}
                data-testid="job-tasks-add"
                className="tap-44 text-[12.5px] font-extrabold text-teal-deep disabled:opacity-40 px-1">
          {adding ? <Loader2 size={14} className="animate-spin" /> : t('job_tasks_save')}
        </button>
      </div>
    </div>
  );
}

function Row({ task, t, busy, done, onDone, onToggleRun, onEdit }) {
  const running = task.column_key === 'doing';
  return (
    <div data-testid={`job-task-${task.id}`} data-col={task.column_key}
         className="flex items-center gap-2.5 rounded-xl border border-sm-border bg-paper
                    px-3 mb-1.5 min-h-[46px]">
      <button type="button" onClick={onDone} disabled={busy}
              data-testid={`job-task-${task.id}-box`}
              aria-label={done ? t('job_tasks_undo') : t('job_tasks_done_do')}
              className={`tap-44 w-[22px] h-[22px] rounded-md border-2 shrink-0 grid place-items-center
                          ${done ? 'bg-green-pos border-green-pos text-paper'
                    : running ? 'border-amber bg-step-run text-amber-text' : 'border-step-now-line'}`}>
        {busy ? <Loader2 size={12} className="animate-spin" />
          : done ? <Check size={14} strokeWidth={3} />
            : running ? <Play size={10} fill="currentColor" strokeWidth={0} /> : null}
      </button>

      <button type="button" onClick={onEdit} data-testid={`job-task-${task.id}-edit`}
              className="flex-1 min-w-0 min-h-[44px] text-left py-1.5 pl-1">
        <span className={`block text-[13px] font-semibold truncate
                          ${done ? 'text-ink-faint line-through' : 'text-ink'}`}>
          {task.title}
        </span>
        <TaskWhen task={task} />
      </button>

      {!done && (
        <button type="button" onClick={onToggleRun} disabled={busy} aria-pressed={running}
                data-testid={`job-task-${task.id}-run`}
                className={`tap-44 shrink-0 text-[12px] font-extrabold text-amber-text ${running
                  ? 'rounded-full bg-step-run px-2 py-[3px]' : 'py-2'}`}>
          {t(running ? 'job_tasks_running' : 'job_tasks_start')}
        </button>
      )}
    </div>
  );
}
