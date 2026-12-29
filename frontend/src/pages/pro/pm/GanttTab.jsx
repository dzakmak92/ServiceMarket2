import React, { useEffect, useRef, useState } from 'react';
import api from '../../../api/client';
import { dayKey } from '../../../utils/schedule';
import { planRows } from '../arbeit/phasen/phasenLogic';
import { Loader2, CalendarDays, AlertCircle, Users } from 'lucide-react';
import Gantt from 'frappe-gantt';
import { useLang } from '../../../contexts/LangContext';
import '../../../vendor/frappe-gantt.css';

/* Local, not UTC. `toISOString()` shifts a task starting at local
   midnight back to the previous day everywhere east of Greenwich, so every
   bar on the timeline was drawn a day early. */
const isoDay = (d) => dayKey(d);

const escapeHtml = (v) => String(v ?? '').replace(/[&<>"']/g,
  (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// frappe-gantt's mode names are API values; only the labels are translated.
const VIEW_LABEL = {
  'Quarter Day': 'pa_gantt_quarter_day', 'Half Day': 'pa_gantt_half_day',
  Day: 'pa_gantt_day', Week: 'pa_gantt_week', Month: 'pa_gantt_month',
};

export default function GanttTab({ projectId, t }) {
  const { lang } = useLang();
  const containerRef = useRef(null);
  const ganttRef = useRef(null);
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState('Week');

  const load = async () => {
    setLoading(true);
    try {
      const { data } = await api.get(`/api/jobs/${projectId}/tasks`);
      setTasks(data.tasks || []);
    } finally { setLoading(false); }
  };
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);
  /* After a drag: the stored tasks again, without the loading state (the
     chart stays on screen and is redrawn from them). Read through a ref so
     the chart effect does not depend on a function made anew each render. */
  const refreshRef = useRef(null);
  refreshRef.current = async () => {
    try {
      const { data } = await api.get(`/api/jobs/${projectId}/tasks`);
      setTasks(data.tasks || []);
    } catch { /* the drag itself is saved; the old bars stay */ }
  };

  // Map our tasks → frappe-gantt format. Fall back to spreading any
  // un-dated tasks across the next 30 days so the timeline isn't empty.
  useEffect(() => {
    if (loading || !containerRef.current) return;
    // Clear previous Gantt
    containerRef.current.innerHTML = '';
    ganttRef.current = null;

    if (tasks.length === 0) return;

    /* A task stores only its end day (`due_date`). The bar of a dated task
       runs from the day after the previous task ends, the same rule as the
       Bauzeitplan in Projekte; an undated task gets a short placeholder bar. */
    const today = new Date();
    const rows = planRows(tasks, null);
    const gTasks = rows.map(({ task: tk, from, to }, i) => {
      const start = from || (() => { const d = new Date(today); d.setDate(today.getDate() + i * 2); return d; })();
      const end = to || (() => { const d = new Date(start); d.setDate(start.getDate() + 2); return d; })();
      return {
        id: tk.id,
        name: tk.title,
        start: isoDay(start),
        end: isoDay(end),
        progress: tk.column_key === 'done' ? 100 : tk.column_key === 'doing' ? 50 : 0,
        custom_class: tk.column_key === 'done' ? 'bar-done' : tk.column_key === 'doing' ? 'bar-doing' : 'bar-todo',
      };
    });

    try {
      ganttRef.current = new Gantt(containerRef.current, gTasks, {
        view_mode: viewMode,
        bar_height: 22,
        bar_corner_radius: 4,
        padding: 16,
        date_format: 'YYYY-MM-DD',
        /* frappe-gantt 1.x reads `language` for month names and `popup` for
           the card; `custom_popup_html` is the 0.x name and was ignored, so
           the library's English "days … Progress" card showed instead. */
        language: lang,
        popup: (p) => {
          // set_title writes innerHTML; a task title is text, not markup.
          p.set_title(escapeHtml(p.task.name));
          p.set_subtitle('');
          const fmt = (d) => new Date(d).toLocaleDateString(lang, { day: 'numeric', month: 'short' });
          p.set_details(t('pa_gantt_popup', {
            from: fmt(p.task._start),
            to: fmt(new Date(p.task._end.getTime() - 1000)),
            pct: Math.round(p.task.progress),
          }));
        },
        on_date_change: async (task, start, end) => {
          // Persist the new dates
          try {
            // Only the end day is stored; the start follows the task before.
            await api.patch(`/api/jobs/${projectId}/tasks/${task.id}`, {
              due_date: isoDay(new Date(new Date(end).getTime() - 1000)),
            });
          } catch (e) { console.error('failed to save date', e); }
          /* Draw what is stored: a phase has no start of its own (it starts
             when the one before ends), so a moved start snaps back now,
             not on the next visit. */
          await refreshRef.current?.();
        },
      });
      // The library hard-codes its "Today" button text.
      const today = ganttRef.current?.$today_button;
      if (today) today.textContent = t('pa_gantt_today');
    } catch (e) {
      console.error('Gantt render failed', e);
    }
  }, [tasks, loading, viewMode, projectId, lang, t]);

  if (loading) return <div className="flex justify-center py-10"><Loader2 size={20} className="text-teal animate-spin" /></div>;

  return (
    <div className="space-y-4" data-testid="pm-gantt-tab">
      <div className="card-lg flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <CalendarDays size={18} className="text-teal" />
          <p className="text-sm font-headings font-bold text-ink">{t('pm_gantt_title')}</p>
        </div>
        <div className="flex items-center gap-1">
          {Object.keys(VIEW_LABEL).map((v) => (
            <button
              key={v}
              onClick={() => setViewMode(v)}
              className={`text-[11px] px-2 py-1 rounded-[8px] transition-colors ${viewMode === v ? 'bg-teal text-paper' : 'text-ink-muted hover:bg-cream-deep'}`}
              data-testid={`pm-gantt-view-${v.replace(/\s/g, '').toLowerCase()}`}
            >
              {t(VIEW_LABEL[v])}
            </button>
          ))}
        </div>
      </div>

      {tasks.length === 0 ? (
        <div className="card-lg flex items-center gap-3" data-testid="pm-gantt-empty">
          <AlertCircle size={18} className="text-amber-deep" />
          <p className="text-sm text-ink-muted">{t('pm_gantt_empty')}</p>
        </div>
      ) : (
        <div className="card-lg overflow-x-auto">
          <p className="text-[11px] text-ink-muted italic mb-2">{t('pm_gantt_hint')}</p>
          <div ref={containerRef} className="gantt-target" />
        </div>
      )}

      {tasks.length > 0 && (
        <CrewDependencyEditor projectId={projectId} tasks={tasks} reload={load} t={t} />
      )}

      {/* Inline overrides for frappe-gantt colors so it matches our design system */}
      <style>{`
        .gantt .bar-todo .bar  { fill: #cbd5d3; }
        .gantt .bar-doing .bar { fill: #f5b942; }
        .gantt .bar-done .bar  { fill: #18a999; }
        .gantt .bar-progress  { fill: rgba(255,255,255,0.6); }
        .gantt-popup {
          background: #1f2937;
          color: #fff;
          padding: 10px 12px;
          border-radius: 8px;
          font-family: inherit;
          font-size: 12px;
          line-height: 1.4;
        }
        .gantt-popup strong { font-weight: 700; display: block; margin-bottom: 4px; }
        .gantt-popup p { margin: 2px 0; }
        .gantt .grid-header  { fill: #faf8f4; }
        .gantt .lower-text, .gantt .upper-text { fill: #5a5a5a; font-size: 11px; }
        .gantt .row-line, .gantt .tick { stroke: #e5e0d6; }
      `}</style>
    </div>
  );
}

/* ── Crew assignment + task dependencies (drives smart auto-shift) ───────── */
function CrewDependencyEditor({ projectId, tasks, reload, t }) {
  const [savingId, setSavingId] = useState(null);
  const patch = async (id, body) => {
    setSavingId(id);
    try {
      await api.patch(`/api/jobs/${projectId}/tasks/${id}`, body);
      await reload();
    } finally { setSavingId(null); }
  };
  return (
    <div className="card-lg" data-testid="pm-crew-editor">
      <p className="text-sm font-headings font-bold text-ink flex items-center gap-2 mb-1">
        <Users size={16} className="text-teal" /> {t('pm_crew_title')}
      </p>
      <p className="text-[11px] text-ink-muted mb-3">{t('pm_crew_help')}</p>
      <div className="space-y-2">
        {tasks.map((tk) => (
          <div key={tk.id} className="grid grid-cols-12 gap-2 items-center" data-testid={`pm-crew-row-${tk.id}`}>
            <p className="col-span-12 sm:col-span-5 text-sm text-ink truncate flex items-center gap-1">
              {savingId === tk.id && <Loader2 size={11} className="animate-spin text-teal" />}{tk.title}
            </p>
            <input
              className="sm-input text-xs col-span-6 sm:col-span-3"
              placeholder={t('pm_crew_assignee')}
              defaultValue={tk.assignee || ''}
              onBlur={(e) => { if ((e.target.value || '') !== (tk.assignee || '')) patch(tk.id, { assignee: e.target.value }); }}
              data-testid={`pm-crew-assignee-${tk.id}`}
            />
            <select
              className="sm-input text-xs col-span-6 sm:col-span-4"
              value={tk.depends_on || ''}
              onChange={(e) => patch(tk.id, { depends_on: e.target.value })}
              data-testid={`pm-crew-depends-${tk.id}`}
            >
              <option value="">{t('pm_crew_no_dep')}</option>
              {tasks.filter((o) => o.id !== tk.id).map((o) => (
                <option key={o.id} value={o.id}>{t('pm_crew_after')}: {o.title}</option>
              ))}
            </select>
          </div>
        ))}
      </div>
    </div>
  );
}
