import React, { useMemo, useRef, useState } from 'react';
import { X } from 'lucide-react';
import { toast } from 'sonner';
import api, { formatError } from '../../../api/client';
import useEscapeKey from '../../../hooks/useEscapeKey';
import { kindOf, keyOf } from '../../../utils/board';

/* Hours a day can be booked for. Quarter-hour values only: the API refuses
   anything else. */
const DURS = [0.5, 1, 1.5, 2, 3, 4, 6, 8, 9];

function parseLocal(day, time) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day || '');
  const h = /^(\d{1,2}):(\d{2})/.exec(time || '');
  if (!m || !h) return null;
  const mins = Math.round((+h[1] * 60 + +h[2]) / 15) * 15;
  return new Date(+m[1], +m[2] - 1, +m[3], Math.floor(mins / 60), mins % 60, 0, 0);
}

/**
 * Give an unscheduled job a date — what dropping it on a day of the board
 * (or tapping it in the list) opens.
 *
 * Not a silent drop: a day says nothing about the hour or how long, and a
 * job booked at a guessed 08:00 for a guessed two hours would sit in the
 * calendar looking decided. The day is filled in, the rest is one glance.
 *
 * Saves through PATCH /api/jobs/{id}/schedule — the same endpoint the day
 * view moves appointments with — so the status rules there apply unchanged:
 * an accepted job becomes scheduled, an enquiry stays an enquiry and shows
 * as a Besichtigung.
 */
export default function PlanDialog({ job, day, onClose, onDone, t, lang }) {
  const kind = kindOf(job);
  const [date, setDate] = useState(() => keyOf(day || new Date()));
  const [time, setTime] = useState(kind === 'bes' ? '16:00' : '07:00');
  const [dur, setDur] = useState(kind === 'bes' ? 0.5 : kind === 'proj' ? 9 : 4);
  const [days, setDays] = useState(1);
  const [busy, setBusy] = useState(false);
  const first = useRef(null);
  useEscapeKey(true, onClose);

  const range = useMemo(() => {
    const s = parseLocal(date, time);
    if (!s) return null;
    const last = new Date(s); last.setDate(s.getDate() + days - 1);
    const e = new Date(+last + dur * 3600000);
    return { s, e };
  }, [date, time, dur, days]);

  const save = async () => {
    if (!range) { toast.error(t('conv_bad_time')); return; }
    setBusy(true);
    try {
      await api.patch(`/api/jobs/${job.id}/schedule`, {
        scheduled_start: range.s.toISOString(), scheduled_end: range.e.toISOString(),
      });
      toast.success(t('k3_plan_done', { t: job.title || job.job_number || '' }));
      onDone?.();
    } catch (err) {
      toast.error(formatError(err));
      setBusy(false);
    }
  };

  const fmtH = (h) => (h % 1 ? `${String(h).replace('.', ',')} h` : `${h} h`);

  return (
    <div className="fixed inset-0 z-[90] grid place-items-center bg-[rgba(26,58,82,.28)] p-4"
         onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-modal="true" aria-labelledby="k3-plan-h" data-testid="k3-plan"
           className="w-full max-w-[380px] rounded-[14px] bg-paper border border-sm-border shadow-xl p-4">
        <div className="flex items-start gap-2 mb-3">
          <div className="min-w-0 flex-1">
            <p className="text-[12px] text-ink-muted">{t('k3_plan_title')}</p>
            <h2 id="k3-plan-h" className="font-headings font-bold text-[17px] leading-snug text-ink">
              {job.title || job.job_number}
            </h2>
            {job.customer_name && <p className="text-[12.5px] text-ink-muted truncate">{job.customer_name}</p>}
          </div>
          <button type="button" onClick={onClose} aria-label={t('k3_close')}
                  className="w-8 h-8 grid place-items-center rounded-lg hover:bg-cream-soft text-ink-muted"><X size={16} /></button>
        </div>
        <div className="grid grid-cols-2 gap-2.5">
          <label className="grid gap-1 text-[12px] font-semibold text-ink-muted col-span-2">
            {t('k3_plan_day')}
            <input ref={first} type="date" value={date} onChange={(e) => setDate(e.target.value)}
                   className="input text-[14px]" data-testid="k3-plan-date" />
          </label>
          <label className="grid gap-1 text-[12px] font-semibold text-ink-muted">
            {t('k3_plan_start')}
            <input type="time" step={900} value={time} onChange={(e) => setTime(e.target.value)}
                   className="input text-[14px]" data-testid="k3-plan-time" />
          </label>
          <label className="grid gap-1 text-[12px] font-semibold text-ink-muted">
            {t('k3_plan_dur')}
            <select value={dur} onChange={(e) => setDur(+e.target.value)}
                    className="input text-[14px]" data-testid="k3-plan-dur">
              {DURS.map((h) => <option key={h} value={h}>{fmtH(h)}</option>)}
            </select>
          </label>
          <label className="grid gap-1 text-[12px] font-semibold text-ink-muted">
            {t('k3_plan_days')}
            <select value={days} onChange={(e) => setDays(+e.target.value)}
                    className="input text-[14px]" data-testid="k3-plan-days">
              {Array.from({ length: 15 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <p className="self-end text-[12px] text-ink-muted pb-2 tabular-nums">
            {range && range.s.toLocaleDateString(lang, { weekday: 'short', day: 'numeric', month: 'short' })}
            {range && days > 1 && ` – ${range.e.toLocaleDateString(lang, { weekday: 'short', day: 'numeric', month: 'short' })}`}
          </p>
        </div>
        {kind === 'bes' && <p className="mt-2 text-[12px] text-ink-muted">{t('k3_plan_visit')}</p>}
        <div className="flex justify-end gap-2 mt-4">
          <button type="button" className="btn-ghost text-sm min-h-[40px] px-3" onClick={onClose}>{t('ui_cancel')}</button>
          <button type="button" className="btn-primary text-sm min-h-[40px] px-4" disabled={busy || !range}
                  onClick={save} data-testid="k3-plan-save">{t('k3_plan_go')}</button>
        </div>
      </div>
    </div>
  );
}
