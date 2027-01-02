import React, { useEffect, useMemo, useRef, useState } from 'react';
import { CalendarDays, Check, Plus, X, Trash2, Loader2, ArrowUp, ArrowDown } from 'lucide-react';
import api, { formatError } from '../../../../api/client';
import { toast } from 'sonner';
import useEscapeKey from '../../../../hooks/useEscapeKey';
import useSheetModal from '../../../../hooks/useSheetModal';
import useBusy from '../../../../hooks/useBusy';
import { LINE, SUNK } from '../ui';
import { dayKeyOf, parseDay, shortRange, spanOf } from '../arbeitLogic';
import {
  planRows, planWindow, barIn, workDays, splitTeam, joinTeam, teamOf, initials, moveOrder,
} from './phasenLogic';

/**
 * Bauzeitplan with phase editing (design 13): one row per phase, a bar
 * across the weeks, a click opens the phase in a card over the plan —
 * name, end date, team, state, note, order, delete — and "Phase
 * hinzufügen" adds one.
 *
 * Phases are the project's job tasks, read and written through the same
 * endpoints the Kanban and Gantt tabs of the project page use
 * (GET/POST/PATCH/DELETE /api/jobs/{id}/tasks). A phase has one date, its
 * end; the bar starts the day after the phase before it ends, which the
 * legend says.
 */

const ROW = 54;
const LABEL = 216;
const pct = (v) => `${(v * 100).toFixed(3)}%`;
const STATES = [['todo', 'rsw_ph_todo'], ['doing', 'rsw_ph_doing'], ['done', 'rsw_ph_done']];

export default function PhasenPlan({ job, tasks, names, t, onReload }) {
  const today = useMemo(() => new Date(), []);
  const span = spanOf(job);
  const rows = useMemo(() => planRows(tasks || [], span?.start || null), [tasks, span?.start]);
  const win = useMemo(() => planWindow(rows, today), [rows, today]);
  const [edit, setEdit] = useState(null);      // task id | 'new' | null
  const sel = edit && edit !== 'new' ? rows.find((r) => r.task.id === edit) : null;
  /* The card opens a little above its row, so most of it is in view. */
  const top = Math.max(0, (edit === 'new' ? rows.length * ROW : sel ? (sel.n - 1) * ROW : 0) - 3 * ROW);

  /* Weekend shading: one band per Saturday + Sunday in the window. */
  const weekends = win.ticks.map((k) => ({ key: k.kw, at: (((k.monday - win.start) / 86400000) + 5) / win.days }));

  return (
    <section className="bg-paper rounded-xl p-5 min-w-0" style={{ border: `1px solid ${LINE}` }} data-testid="ph-plan">
      <header className="flex items-baseline justify-between gap-4 mb-4 flex-wrap">
        <h3 className="font-headings font-semibold text-[20px] text-ink">{t('rsw_ph_plan')}</h3>
        <span className="text-[13px] text-ink-muted">{t('rsw_ph_plan_hint')}</span>
      </header>

      <div className="relative" style={{ minHeight: edit ? top + 600 : undefined }}>
        {/* week heads */}
        <div className="grid text-[12px]" style={{ gridTemplateColumns: `${LABEL}px minmax(0,1fr)` }}>
          <span className="self-end pb-2 text-[12px] font-semibold text-ink-muted">{t('rsw_ph_col')}</span>
          <span className="relative h-10" style={{ borderBottom: '1px solid #c9b48e' }}>
            {win.ticks.map((k) => (
              <span key={k.kw} className="absolute top-0 h-10 pl-1.5 pt-0.5 leading-[14px] whitespace-nowrap"
                    style={{ left: pct(k.at), borderLeft: `1px solid ${LINE}` }}>
                <b className="block text-[11.5px] font-semibold text-ink">{t('ar_kw', { kw: k.kw })}</b>
                <small className="block text-[10.5px] text-ink-muted">{shortRange(k.monday)}</small>
              </span>
            ))}
          </span>
        </div>

        {/* rows */}
        <div className="relative">
          {rows.map((r) => {
            const bar = barIn(r, win);
            const st = r.task.column_key;
            const team = splitTeam(r.task.assignee);
            const on = edit === r.task.id;
            return (
              <div key={r.task.id} className="grid" style={{ gridTemplateColumns: `${LABEL}px minmax(0,1fr)`, height: ROW, borderBottom: `1px solid ${LINE}` }}
                   data-testid="ph-row" data-id={r.task.id} data-state={st}>
                <button type="button" onClick={() => setEdit(r.task.id)} aria-expanded={on}
                        className={`text-left pr-3 min-w-0 flex flex-col justify-center rounded-l-md ${on ? 'bg-[#d9e7eb]' : 'hover:bg-[#fcf6ea]'}`}
                        data-testid="ph-row-open">
                  <b className="block text-[13px] leading-[17px] font-semibold text-ink truncate">{r.n}. {r.task.title}</b>
                  <span className="block text-[11.5px] leading-[15px] text-ink-muted truncate">
                    {[r.to ? (r.from && r.from < r.to ? shortRange(r.from, r.to) : shortRange(r.to)) : t('rsw_ph_nodate'),
                      team.join(', ') || null].filter(Boolean).join(' · ')}
                  </span>
                </button>
                <span className="relative">
                  {weekends.map((w) => (
                    <i key={w.key} className="absolute top-0 bottom-0" style={{ left: pct(w.at), width: pct(2 / win.days), background: 'rgba(230,214,184,.35)' }} />
                  ))}
                  {bar ? (
                    <button type="button" onClick={() => setEdit(r.task.id)} data-testid="ph-bar"
                            aria-label={`${r.task.title} · ${t(`rsw_ph_${st}`)}`}
                            className={`absolute top-[14px] h-[26px] rounded-[7px] flex items-center gap-1 px-1.5 text-[11.5px] font-semibold whitespace-nowrap overflow-hidden z-[2] ${
                              st === 'done' ? 'bg-[#e4efe0] text-[#3b6f32]' : st === 'doing' ? 'bg-amber text-on-amber' : 'bg-[#d9e7eb] text-teal-deep'}`}
                            style={{ left: pct(bar.left), width: pct(bar.width), minWidth: 22,
                              border: `1.5px solid ${st === 'done' ? '#B9D3B1' : st === 'doing' ? 'transparent' : '#B4CDD4'}`,
                              boxShadow: on ? '0 0 0 2px #2d6a7f, 0 6px 16px -6px rgba(26,58,82,.45)' : undefined }}>
                      {st === 'done' ? <Check size={13} strokeWidth={3} aria-hidden="true" /> : team.map(initials).join(' · ')}
                    </button>
                  ) : (
                    <span className="absolute inset-y-0 left-2 flex items-center text-[12px] text-ink-muted">
                      {r.to ? t('ar_bau_outside') : t('rsw_ph_nodate')}
                    </span>
                  )}
                </span>
              </div>
            );
          })}
          {rows.length === 0 && (
            <p className="py-6 text-[13.5px] text-ink-muted" data-testid="ph-empty">{t('rsw_ph_empty')}</p>
          )}
          {/* today */}
          {win.todayAt >= 0 && win.todayAt <= 1 && rows.length > 0 && (
            <span className="absolute top-0 bottom-0 pointer-events-none z-[3]"
                  style={{ left: `calc(${LABEL}px + (100% - ${LABEL}px) * ${win.todayAt + 0.5 / win.days})` }}>
              <i className="absolute top-0 bottom-0 w-[2px] bg-amber" />
              <span className="absolute -bottom-5 -left-4 rounded px-1.5 text-[10px] font-bold leading-[14px] bg-amber text-on-amber">{t('ar_today')}</span>
            </span>
          )}
        </div>

        <div className="flex items-center justify-between gap-3 flex-wrap mt-6">
          <button type="button" onClick={() => setEdit('new')} data-testid="ph-add"
                  className="inline-flex items-center gap-2 h-10 px-1 text-[13.5px] font-semibold text-teal">
            <Plus size={16} aria-hidden="true" />{t('rsw_ph_add')}
          </button>
          <span className="flex items-center gap-3 text-[12px] text-ink-muted flex-wrap">
            <span className="flex items-center gap-1"><i className="w-3 h-2 rounded-sm bg-[#e4efe0]" style={{ border: '1px solid #B9D3B1' }} />{t('rsw_ph_done_l')}</span>
            <span className="flex items-center gap-1"><i className="w-3 h-2 rounded-sm bg-amber" />{t('rsw_ph_doing_l')}</span>
            <span className="flex items-center gap-1"><i className="w-3 h-2 rounded-sm bg-[#d9e7eb]" style={{ border: '1px solid #B4CDD4' }} />{t('rsw_ph_todo_l')}</span>
            <span>{t('rsw_ph_bar_rule')}</span>
          </span>
        </div>

        {edit && (
          <PhaseCard key={edit} jobId={job.id} row={sel} isNew={edit === 'new'} total={rows.length}
                     tasks={tasks || []} names={names} t={t} top={Math.max(0, top + 44)}
                     onClose={() => setEdit(null)}
                     onSaved={async (keep) => { await onReload(); setEdit(keep || null); }} />
        )}
      </div>
    </section>
  );
}

/* ── the card over the plan: one phase, all its fields ────────────── */

function PhaseCard({ jobId, row, isNew, total, tasks, names, t, top, onClose, onSaved, sheet = false }) {
  const task = row?.task || {};
  const [title, setTitle] = useState(task.title || '');
  const [due, setDue] = useState(task.due_date ? String(task.due_date).slice(0, 10) : '');
  const [team, setTeam] = useState(splitTeam(task.assignee));
  const [extra, setExtra] = useState('');
  const [state, setState] = useState(task.column_key || 'todo');
  const [note, setNote] = useState(task.description || '');
  const [busy, once] = useBusy();
  const [sure, setSure] = useState(false);
  const [err, setErr] = useState('');
  const first = useRef(null);
  const head = isNew ? t('rsw_ph_add') : (task.title || t('pm_task_edit'));
  const modal = useSheetModal(sheet, onClose, { label: head, typed: true });
  const closeCard = useEscapeKey(!sheet, onClose, { typed: true });
  const close = sheet ? modal.close : closeCard;
  /* Not on the phone: the keyboard would cover half the sheet at once. */
  useEffect(() => { if (!sheet) first.current?.focus(); }, [sheet]);

  const pool = useMemo(() => {
    const seen = new Set(team.map((n) => n.toLowerCase()));
    return [...team, ...names.filter((n) => !seen.has(n.toLowerCase()))];
  }, [names, team]);
  const toggle = (n) => setTeam((cur) => (cur.some((x) => x.toLowerCase() === n.toLowerCase())
    ? cur.filter((x) => x.toLowerCase() !== n.toLowerCase()) : [...cur, n]));
  const addName = () => {
    const n = extra.trim();
    if (!n) return;
    if (!team.some((x) => x.toLowerCase() === n.toLowerCase())) setTeam((cur) => [...cur, n]);
    setExtra('');
  };

  const to = due ? new Date(`${due}T00:00`) : null;
  const after = row?.after;
  let from = null;
  if (to) {
    if (isNew) {
      const last = tasks.map((x) => x.due_date).filter(Boolean).sort().pop();
      from = last ? new Date(`${String(last).slice(0, 10)}T00:00`) : to;
      from = new Date(from.getFullYear(), from.getMonth(), from.getDate() + (last ? 1 : 0));
    } else {
      from = row?.from && row.to && dayKeyOf(row.to) === due ? row.from : null;
    }
    if (from && from > to) from = to;
  }
  const days = from && to ? workDays(from, to) : null;
  const up = !isNew && moveOrder(tasks, task.id, -1);
  const down = !isNew && moveOrder(tasks, task.id, 1);
  const hadDate = !!task.due_date;

  const save = (e) => { e?.preventDefault(); return once(async () => {
    if (!title.trim()) return;
    setErr('');
    try {
      const body = { title: title.trim(), column_key: state, assignee: joinTeam(team), description: note.trim() };
      if (due) body.due_date = due;
      else if (!isNew && hadDate) body.due_date = null;   // the date was removed
      if (isNew) {
        if (!body.assignee) delete body.assignee;
        if (!body.description) delete body.description;
        await api.post(`/api/jobs/${jobId}/tasks`, body);
      } else {
        const { data } = await api.patch(`/api/jobs/${jobId}/tasks/${task.id}`, body);
        tellMoved(data, t);
      }
      await onSaved();
    } catch (x) { setErr(formatError(x)); }
  }); };
  const remove = () => once(async () => {
    if (!sure) { setSure(true); return; }
    setErr('');
    try {
      await api.delete(`/api/jobs/${jobId}/tasks/${task.id}`);
      await onSaved();
    } catch (x) { setErr(formatError(x)); }
  });
  const move = (dir) => once(async () => {
    const ops = moveOrder(tasks, task.id, dir);
    if (!ops) return;
    setErr('');
    try {
      for (const o of ops) await api.patch(`/api/jobs/${jobId}/tasks/${o.id}`, { sort_order: o.sort_order });
      await onSaved(task.id);
    } catch (x) { setErr(formatError(x)); }
  });

  const lab = 'block text-[12.5px] font-semibold text-ink-muted mb-1';
  const inp = `w-full ${sheet ? 'h-11' : 'h-9'} px-3 rounded-[10px] text-[14px] bg-paper text-ink outline-none focus:shadow-[0_0_0_2px_#d9e7eb]`;
  const btnH = sheet ? 'h-11' : 'h-9';
  const box = { border: '1px solid #9c8866' };
  const stateWord = t(`rsw_ph_${task.column_key || 'todo'}_l`);
  const card = (
    <form onSubmit={save} ref={sheet ? modal.panel : undefined} {...(sheet ? {} : { role: 'dialog', 'aria-label': head })}
          className={sheet
            ? 'w-full max-w-[480px] max-h-[92dvh] overflow-y-auto bg-paper rounded-t-[18px] sm:rounded-[18px] p-4 pb-[calc(16px+env(safe-area-inset-bottom))] grid gap-3'
            : 'absolute z-20 w-[352px] max-w-[calc(100%-8px)] bg-paper rounded-[14px] p-4 grid gap-3'}
          style={sheet ? undefined
            : { top, left: `min(${LABEL + 40}px, calc(100% - 360px))`, border: `1px solid ${LINE}`, boxShadow: '0 18px 40px -16px rgba(26,58,82,.45)' }}
          data-testid="ph-card" data-sheet={sheet || undefined}>
      <div className="flex items-start justify-between gap-2">
        <span className="text-[12.5px] font-medium text-ink-muted">
          {isNew ? t('rsw_ph_new_head', { n: total + 1 }) : t('rsw_ph_head', { n: row.n, m: total, s: stateWord })}
        </span>
        <button type="button" onClick={close} aria-label={t('close')} data-testid="ph-close"
                className="tap-44 -mt-1 -mr-1 w-8 h-8 grid place-items-center rounded-lg text-ink-muted hover:bg-[#fcf6ea]">
          <X size={18} aria-hidden="true" />
        </button>
      </div>

      <label>
        <span className={lab}>{t('rsw_ph_name')}</span>
        <input ref={first} required value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200}
               className={inp} style={box} data-testid="ph-name" />
      </label>

      <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-2.5 items-end">
        <label>
          <span className={lab}>{t('rsw_ph_until')}</span>
          <input type="date" value={due} required={hadDate} onChange={(e) => setDue(e.target.value)}
                 className={inp} style={box} data-testid="ph-due" />
        </label>
        <span className={`${btnH} px-3 rounded-[10px] grid place-items-center text-[13px] text-ink tabular-nums`} style={{ background: SUNK }}
              title={t('rsw_ph_days_title')} data-testid="ph-days">
          {days != null ? t('rsw_ph_days', { n: days }) : '—'}
        </span>
      </div>
      <p className="-mt-1.5 text-[12px] text-ink-muted" data-testid="ph-after">
        {!to ? t('rsw_ph_nodate_hint')
          : isNew ? t('rsw_ph_starts_after_last')
            : after ? t('rsw_ph_starts_after', { p: after.title, d: from ? shortRange(from) : '—' })
              : t('rsw_ph_starts_first', { d: from ? shortRange(from) : '—' })}
      </p>

      <div>
        <span className={lab}>{t('rsw_ph_team')}</span>
        <div className="flex flex-wrap gap-1.5">
          {pool.map((n) => {
            const on = team.some((x) => x.toLowerCase() === n.toLowerCase());
            return (
              <button key={n} type="button" onClick={() => toggle(n)} aria-pressed={on} data-testid="ph-team-chip"
                      className={`tap-44 inline-flex items-center gap-1.5 h-8 pl-1 pr-2.5 rounded-full text-[13px] font-semibold ${on ? 'bg-[#d9e7eb] text-teal-deep' : 'bg-paper text-ink'}`}
                      style={{ border: `1px solid ${on ? '#2d6a7f' : '#c9b48e'}` }}>
                <i className="not-italic w-6 h-6 rounded-full grid place-items-center text-[10px] font-bold" style={{ background: on ? '#fff' : SUNK }}>{initials(n)}</i>
                {n}
              </button>
            );
          })}
          <span className="inline-flex items-center h-8 rounded-full pl-2.5 pr-1" style={{ border: '1px dashed #c9b48e' }}>
            <input value={extra} onChange={(e) => setExtra(e.target.value)} placeholder={t('rsw_ph_add_name')}
                   onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addName(); } }}
                   className="w-24 bg-transparent outline-none text-[13px]" data-testid="ph-team-new" />
            <button type="button" onClick={addName} aria-label={t('rsw_ph_add_name')} className="tap-44 w-6 h-6 grid place-items-center text-teal">
              <Plus size={14} aria-hidden="true" />
            </button>
          </span>
        </div>
      </div>

      <div>
        <span className={lab}>{t('rsw_ph_state')}</span>
        <div className="grid grid-cols-3 rounded-[10px] p-[3px] gap-[3px]" style={{ background: SUNK }} role="radiogroup">
          {STATES.map(([k, l]) => (
            <button key={k} type="button" role="radio" aria-checked={state === k} onClick={() => setState(k)} data-testid={`ph-state-${k}`}
                    className={`${sheet ? 'h-11' : 'h-8'} rounded-lg text-[13px] font-semibold ${state === k ? 'bg-paper text-ink shadow-sm' : 'text-ink-muted hover:text-ink'}`}>
              {t(l)}
            </button>
          ))}
        </div>
      </div>

      <label>
        <span className={lab}>{t('rsw_ph_note')}</span>
        <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)}
                  className="w-full px-3 py-2 rounded-[10px] text-[13.5px] bg-paper text-ink outline-none resize-y" style={box}
                  data-testid="ph-note" />
      </label>

      {!isNew && (
        <div className="flex items-center gap-2 text-[12.5px] text-ink-muted">
          <span className="font-semibold">{t('rsw_ph_order')}</span>
          <button type="button" disabled={!up || busy} onClick={() => move(-1)} data-testid="ph-up" aria-label={t('rsw_ph_up')}
                  title={up ? t('rsw_ph_up') : t('rsw_ph_order_hint')}
                  className="w-8 h-8 grid place-items-center rounded-lg disabled:opacity-40" style={{ border: `1px solid ${LINE}` }}>
            <ArrowUp size={15} aria-hidden="true" />
          </button>
          <button type="button" disabled={!down || busy} onClick={() => move(1)} data-testid="ph-down" aria-label={t('rsw_ph_down')}
                  title={down ? t('rsw_ph_down') : t('rsw_ph_order_hint')}
                  className="w-8 h-8 grid place-items-center rounded-lg disabled:opacity-40" style={{ border: `1px solid ${LINE}` }}>
            <ArrowDown size={15} aria-hidden="true" />
          </button>
          {!up && !down && <span className="text-[11.5px]">{t('rsw_ph_order_hint')}</span>}
        </div>
      )}

      {err && <p className="text-[12.5px] text-red-warn" role="alert">{err}</p>}

      <div className="flex items-center justify-between gap-2 pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        {!isNew ? (
          <button type="button" onClick={remove} disabled={busy} data-testid="ph-delete"
                  className={`inline-flex items-center gap-1.5 ${btnH} px-2 rounded-lg text-[13.5px] font-semibold text-red-warn hover:bg-[#f8e1e4]`}>
            <Trash2 size={15} aria-hidden="true" />{sure ? t('rsw_ph_delete_sure') : t('ui_delete')}
          </button>
        ) : <span />}
        <span className="flex gap-2">
          <button type="button" onClick={close} className={`${btnH} px-3.5 rounded-[10px] text-[13.5px] font-semibold text-ink bg-paper`} style={box}>
            {t('cancel')}
          </button>
          <button type="submit" disabled={busy || !title.trim()} data-testid="ph-save"
                  className={`${btnH} px-3.5 rounded-[10px] text-[13.5px] font-semibold bg-teal text-paper hover:bg-teal-deep disabled:opacity-60 inline-flex items-center gap-1.5`}>
            {busy && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('ui_save')}
          </button>
        </span>
      </div>
    </form>
  );
  if (!sheet) return card;
  return (
    <div className="fixed inset-0 z-[70] bg-ink/40 flex items-end sm:items-center justify-center" {...modal.dialogProps}
         onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }} data-testid="task-sheet">
      {card}
    </div>
  );
}

/** Says when a new date took the tasks that wait on this one along. */
export function tellMoved(row, t) {
  if (row?.moved) toast.info(t(row.moved === 1 ? 'pm_deps_moved_one' : 'pm_deps_moved', { n: row.moved }));
}

/** The phase card as a sheet, for the task lists of the project page. */
export function TaskSheet({ jobId, taskId, tasks, t, onClose, onReload }) {
  const rows = useMemo(() => planRows(tasks, null), [tasks]);
  const names = useMemo(() => teamOf(tasks).map((m) => m.name).slice(0, 12), [tasks]);
  const row = rows.find((r) => r.task.id === taskId);
  if (!row) return null;
  return (
    <PhaseCard key={taskId} sheet jobId={jobId} row={row} total={rows.length} tasks={tasks} names={names} t={t}
               onClose={onClose} onSaved={async (keep) => { await onReload(); if (!keep) onClose(); }} />
  );
}

/** When a task is due and who does it, as one small line; empty without both. */
export function TaskWhen({ task, className = '' }) {
  const due = parseDay(task.due_date);
  const text = [due && shortRange(due), task.assignee].filter(Boolean).join(' · ');
  if (!text) return null;
  return (
    <span className={`flex items-center gap-1 text-[12px] text-ink-muted tabular-nums ${className}`} data-testid={`task-when-${task.id}`}>
      <CalendarDays size={12} aria-hidden="true" className="shrink-0" /><span className="truncate">{text}</span>
    </span>
  );
}

/* ── who works on this project, from the phases ───────────────────── */

export function TeamBox({ tasks, t }) {
  const team = teamOf(tasks || []);
  return (
    <section className="bg-paper rounded-xl p-4" style={{ border: `1px solid ${LINE}` }} data-testid="ph-team">
      <h4 className="text-[14px] font-semibold text-ink mb-2">{t('rsw_ph_team_box')}</h4>
      {team.length === 0 && <p className="text-[13px] text-ink-muted">{t('rsw_ph_team_none')}</p>}
      {team.map((m) => (
        <div key={m.name} className="flex items-center gap-3 py-2" style={{ borderTop: `1px solid ${LINE}` }}>
          <span className="w-8 h-8 rounded-full grid place-items-center text-[11px] font-bold text-teal-deep" style={{ background: SUNK }}>{initials(m.name)}</span>
          <span className="flex-1 min-w-0 truncate text-[14px] text-ink">{m.name}</span>
          <span className="text-[12.5px] text-ink-muted">{t(m.phases === 1 ? 'rsw_ph_n_one' : 'rsw_ph_n', { n: m.phases })}</span>
        </div>
      ))}
    </section>
  );
}

