import React, { useState } from 'react';
import { Pencil, Trash2 } from 'lucide-react';
import api, { formatError } from '../../api/client';
import { moneyLocale } from '../../utils/money';
import { clockOf, hoursLabel } from '../../utils/staff';
import TimeForm from './TimeForm';

/**
 * One person's time entries for the owner to put right: begin, end and note,
 * or the whole entry gone. Any age; the server checks the rest. `openId`
 * opens an entry's form at once (a clock the owner has just stopped).
 * An entry: { id, job_id, started_at, stopped_at, seconds, note, title? }.
 */
export default function HoursEntries({ entries, t, onChanged, openId = null }) {
  return (
    <ul className="m-0 mt-1.5 p-0 list-none rounded-xl border border-sm-border bg-paper divide-y divide-sm-border" data-testid="hours-entries">
      {entries.map((l) => <Row key={`${l.id}${l.id === openId}`} l={l} t={t} onChanged={onChanged} open={l.id === openId} />)}
    </ul>
  );
}

function Row({ l, t, onChanged, open }) {
  const [mode, setMode] = useState(open ? 'edit' : null);      // 'edit' | 'ask'
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const url = `/api/jobs/${l.job_id}/time-logs/${l.id}`;
  const a = new Date(l.started_at);
  const day = a.toLocaleDateString(moneyLocale(), { weekday: 'short', day: 'numeric', month: 'numeric' });
  const icon = 'w-10 h-10 flex-none grid place-items-center text-ink-soft';
  const remove = async () => {
    setBusy(true); setErr('');
    try { await api.delete(url); onChanged(); } catch (e) { setErr(formatError(e)); setBusy(false); }
  };
  return (
    <li className="px-3 py-1.5" data-testid={`hours-entry-${l.id}`}>
      <div className="flex items-center gap-1">
        <span className="min-w-0 flex-1 text-[13px] leading-[18px] text-ink-soft">
          <span className="tabular-nums">{day}, {clockOf(a)} – {l.stopped_at ? clockOf(new Date(l.stopped_at)) : t('b5st_running')}</span>
          {l.stopped_at && <b className="text-ink tabular-nums whitespace-nowrap"> · {hoursLabel(l.seconds)} h</b>}
          {(l.title || l.note) && <span className="block text-ink break-words">{[l.title, l.note].filter(Boolean).join(' · ')}</span>}
        </span>
        {l.stopped_at && mode !== 'edit' && (
          <>
            <button type="button" className={icon} onClick={() => setMode('edit')} aria-label={`${t('b5st_edit')}: ${day}`} data-testid={`hours-entry-edit-${l.id}`}><Pencil size={16} /></button>
            <button type="button" className={icon} onClick={() => setMode('ask')} aria-label={`${t('btn_delete')}: ${day}`} data-testid={`hours-entry-delete-${l.id}`}><Trash2 size={16} /></button>
          </>
        )}
      </div>
      {mode === 'ask' && (
        <div className="flex items-center gap-2 flex-wrap pb-1.5">
          <span className="text-[13px] text-ink mr-auto">{t('b5st_entry_delete')}</span>
          <button type="button" className="btn-primary !min-h-[40px] !bg-red-warn" disabled={busy} onClick={remove} data-testid={`hours-entry-delete-yes-${l.id}`}>{t('btn_delete')}</button>
          <button type="button" className="btn-ghost !min-h-[40px]" onClick={() => setMode(null)}>{t('cancel')}</button>
        </div>
      )}
      {mode === 'edit' && (
        <div className="py-2">
          <TimeForm entry={l} t={t} idPrefix={`hours-${l.id}`} onClose={() => { setMode(null); if (open) onChanged(); }}
                    onSave={async (body) => { await api.patch(url, body); setMode(null); onChanged(); }} />
        </div>
      )}
      {err && <p className="text-[13px] text-red-warn" role="alert">{err}</p>}
    </li>
  );
}
