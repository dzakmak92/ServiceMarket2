import React, { useState } from 'react';
import { Loader2 } from 'lucide-react';
import { formatError } from '../../api/client';
import useEscapeKey from '../../hooks/useEscapeKey';
import { clockOf, dayOf, hoursLabel, intervalOf } from '../../utils/staff';

/**
 * Day, from, to and a note for own hours, for a new entry and for changing
 * one. An end before the begin means the next day, and the form says so
 * before anything is saved. `onSave(body)` does the request.
 */
export default function TimeForm({ entry, t, onSave, onClose, idPrefix = 'time' }) {
  /* In the page, not over it: back closes the form, the page stays usable. */
  useEscapeKey(true, onClose, { typed: true, lock: false });
  const [f, setF] = useState(() => {
    if (!entry) return { day: dayOf(new Date()), from: '', to: '', note: '' };
    const a = new Date(entry.started_at);
    return { day: dayOf(a), from: clockOf(a), to: clockOf(new Date(entry.stopped_at)), note: entry.note || '' };
  });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const set = (k) => (e) => { setErr(''); setF((x) => ({ ...x, [k]: e.target.value })); };
  const span = intervalOf(f.day, f.from, f.to);

  const save = async (e) => {
    e.preventDefault();
    if (!span || busy) return;
    /* A timer's seconds are not in the form: untouched times are not sent,
       so correcting the note does not shorten the entry. */
    const was = entry && { from: clockOf(new Date(entry.started_at)), to: clockOf(new Date(entry.stopped_at)), day: dayOf(new Date(entry.started_at)) };
    const same = was && was.day === f.day && was.from === f.from && was.to === f.to;
    setBusy(true); setErr('');
    try {
      await onSave({
        ...(same ? {} : { started_at: span.start.toISOString(), stopped_at: span.end.toISOString() }),
        note: f.note.trim() || null,
      });
    } catch (x) { setErr(formatError(x)); setBusy(false); }
  };

  const label = 'block text-[13.5px] font-semibold text-ink-soft mb-1';
  return (
    <form onSubmit={save} className="grid gap-3" data-testid={`${idPrefix}-form`}>
      <label className="min-w-0"><span className={label}>{t('b5st_day')}</span>
        <input type="date" required value={f.day} max={dayOf(new Date())} onChange={set('day')} className="sm-input w-full !h-14 !text-[16px]" data-testid={`${idPrefix}-day`} /></label>
      <div className="grid grid-cols-2 gap-2">
        <label className="min-w-0"><span className={label}>{t('b5st_from')}</span>
          <input type="time" required value={f.from} onChange={set('from')} className="sm-input w-full !h-14 !text-[16px]" data-testid={`${idPrefix}-from`} /></label>
        <label className="min-w-0"><span className={label}>{t('b5st_to')}</span>
          <input type="time" required value={f.to} onChange={set('to')} className="sm-input w-full !h-14 !text-[16px]" data-testid={`${idPrefix}-to`} /></label>
      </div>
      <label className="min-w-0"><span className={label}>{t('b5st_note_optional')}</span>
        <input value={f.note} maxLength={1000} onChange={set('note')} className="sm-input w-full !h-14 !text-[16px]" data-testid={`${idPrefix}-note`} /></label>
      {span && (
        <p className="text-[13px] text-ink-soft" data-testid={`${idPrefix}-sum`}>
          <b className="tabular-nums">{hoursLabel(span.seconds)} h</b>{span.overnight && ` · ${t('b5st_next_day')}`}
        </p>
      )}
      {err && <p className="text-[13px] text-red-warn" role="alert" data-testid={`${idPrefix}-error`}>{err}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="submit" className="btn-primary flex-1 !min-h-[56px] !text-[16px]" disabled={!span || busy} data-testid={`${idPrefix}-save`}>
          {busy && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('btn_save')}
        </button>
        <button type="button" className="btn-ghost !min-h-[56px] !text-[15px]" onClick={onClose}>{t('cancel')}</button>
      </div>
    </form>
  );
}
