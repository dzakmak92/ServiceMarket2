import React, { useCallback, useEffect, useState } from 'react';
import { toast } from 'sonner';
import { Link } from 'react-router-dom';
import { Calculator, Loader2, Plus, Send } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import LoadError from '../../../components/LoadError';
import useBusy from '../../../hooks/useBusy';
import useUnsavedGuard from '../../../hooks/useUnsavedGuard';
import { showError } from '../../../utils/showError';
import { fmtEur, fmtQty, moneyLocale } from '../../../utils/money';
import { parseDecimal } from '../../../utils/number';
import { DiaryVisibilityToggle, DiaryVisibilityCheckbox } from '../../../components/pro/DiaryVisibility';

/**
 * Step 5 — the site diary and the extras that come out of it.
 *
 * The tab it replaces spent 470 px before the first entry: a total, a timer
 * and an always-open form. Then each entry printed "14.8.2026, 00:00:00 ·
 * 4.5 h" and a bin — the date twice over, and *not the note*, which is the
 * only part anybody writes it for. The total said 0.0 h above entries of 4.5
 * and 7.5 because the endpoint never sent one.
 *
 * Now the content comes first and the two buttons sit at the foot, where a
 * thumb already is. A Nachtrag is in the same stream as the notes rather than
 * in a separate tab, because it is written on the day it is agreed and reads
 * as part of the story of the job — it just carries money, so it is tinted
 * and stamped with where it stands.
 */

const CO_TONE = {
  draft: 'bg-cream-deep text-ink-muted',
  sent: 'bg-step-run text-amber-text',
  approved: 'bg-step-done text-green-text',
  rejected: 'bg-red-warn/10 text-red-text',
  invoiced: 'bg-step-now text-teal-deep',
};

export default function NotesStep({ jobId, t, onCount }) {
  const [entries, setEntries] = useState([]);
  const [hours, setHours] = useState(0);
  const [cos, setCos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState(null);       // 'note' | 'co' | null
  // `visible`: shown on the customer page. Off unless the pro ticks it.
  const [note, setNote] = useState({ text: '', hours: '', visible: false });
  const [co, setCo] = useState({ title: '', amount: '' });
  const [busy, once] = useBusy();
  const [err, setErr] = useState('');
  const [failed, setFailed] = useState(null);
  useUnsavedGuard(!!(note.text.trim() || co.title.trim() || String(co.amount).trim()));
  /* Closing a form with something in it asks first. */
  const show = (next) => {
    const typed = form === 'note' ? note.text.trim() || String(note.hours).trim() : form === 'co' ? co.title.trim() || String(co.amount).trim() : '';
    if (typed && !window.confirm(t('sh_discard'))) return;
    setNote({ text: '', hours: '', visible: false }); setCo({ title: '', amount: '' });
    setErr(''); setForm(next);
  };

  const load = useCallback(async () => {
    try {
      const [d, c] = await Promise.all([
        api.get(`/api/jobs/${jobId}/diary`),
        api.get(`/api/jobs/${jobId}/change-orders`)
          .catch((e) => { if ([402, 403, 404].includes(e?.response?.status)) return { data: [] }; throw e; }),
      ]);
      setEntries(d.data.entries || []);
      setHours(d.data.total_hours || 0);
      setCos(Array.isArray(c.data) ? c.data : (c.data?.change_orders || []));
      setFailed(null);
    } catch (e) { setFailed(e); } finally { setLoading(false); }
  }, [jobId]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { onCount?.({ hours, cos: cos.length }); }, [hours, cos.length, onCount]);

  /* The column is `text`. Posting `note` sent a field the model does not
     declare, Pydantic dropped it without complaint, and every entry written
     from here was saved blank — with its hours, which is what made it look
     like it had worked. */
  /* German decimals. These read the field with Number(), which makes "1,5"
     NaN: the hours went to the server as NaN, were dropped, and the entry
     was saved without them. A Nachtrag of "450,50" went as `Number() || 0`
     — saved at € 0,00, with the send button under it. parseDecimal reads
     both conventions and says null when it cannot, and null is refused here
     rather than guessed at. */
  const saveNote = () => once(async () => {
    if (!note.text.trim()) return;
    const raw = String(note.hours).trim();
    const hours = raw === '' ? null : parseDecimal(raw);
    if (raw !== '' && (hours == null || hours < 0)) {
      setErr(t('job_num_bad', { v: raw })); return;
    }
    setErr('');
    try {
      await api.post(`/api/jobs/${jobId}/diary`, {
        text: note.text.trim(),
        ...(hours == null ? {} : { hours }),
        customer_visible: !!note.visible,
      });
      setNote({ text: '', hours: '', visible: false }); setForm(null); await load();
    } catch (e) {
      setErr(formatError(e));
    }
  });

  const saveCo = () => once(async () => {
    if (!co.title.trim()) return;
    const raw = String(co.amount).trim();
    const amount = parseDecimal(raw);
    if (raw !== '' && amount == null) { setErr(t('job_num_bad', { v: raw })); return; }
    /* The server refuses it too (422); saying so here keeps what was typed. */
    if (amount == null || amount <= 0) { setErr(t('job_co_zero')); return; }
    setErr('');
    try {
      // No vat_rate: the server resolves it from the pro's country rules.
      await api.post(`/api/jobs/${jobId}/change-orders`, {
        title: co.title.trim(),
        items: [{ description: co.title.trim(), qty: 1, unit_net: amount }],
      });
      setCo({ title: '', amount: '' }); setForm(null); await load();
    } catch (e) {
      setErr(formatError(e));
    }
  });

  const sendCo = (id) => once(async () => {
    try {
      await api.post(`/api/jobs/${jobId}/change-orders/${id}/send`);
      toast.success(t('cd_co_sent'));
      await load();
    } catch (e) {
      showError(e);
    }
  });

  if (loading) {
    return <div className="flex justify-center py-8"><Loader2 size={18} className="text-teal animate-spin" /></div>;
  }

  /* Notes and Nachträge in one stream, newest first. They are the same story
     told on the same days; splitting them put the reason for an extra in one
     list and the extra itself in another. */
  const stream = [
    ...cos.map((c) => ({ kind: 'co', at: c.created_at, row: c })),
    ...entries.map((e) => ({ kind: 'note', at: e.entry_date || e.created_at, row: e })),
  ].sort((a, b) => new Date(b.at) - new Date(a.at));

  const day = (v) => (v ? new Date(v).toLocaleDateString(moneyLocale(),
    { day: 'numeric', month: 'short' }) : '');

  if (failed && !stream.length) return <LoadError compact error={failed} onRetry={() => { setLoading(true); load(); }} />;

  return (
    <div data-testid="job-notes">
      {stream.length === 0 && (
        <p className="text-[12.5px] text-ink-faint text-center py-2" data-testid="job-notes-empty">
          {t('job_notes_empty')}
        </p>
      )}

      {stream.map((it) => (it.kind === 'co' ? (
        <div key={`co-${it.row.id}`} data-testid={`job-co-${it.row.id}`}
             className="rounded-xl border border-step-run-line bg-step-run-soft px-3 py-2.5 mb-1.5">
          <p className="flex items-baseline gap-2 text-[12px] font-bold text-ink-muted">
            {day(it.at)} · {t('job_notes_co')}
            <span className={`rounded-full px-2 py-[2px] text-[12px] font-extrabold uppercase
                              tracking-[0.04em] ${CO_TONE[it.row.status] || CO_TONE.draft}`}>
              {t(`job_co_${it.row.status}`)}
            </span>
            {/* `net_amount` is what the column is called. Reading net_total /
                gross_total off it — neither of which exists on a change order
                — printed every Nachtrag as € 0,00. */}
            <b className="ml-auto tabular-nums text-amber-text"
               data-testid={`job-co-${it.row.id}-amount`}>
              {fmtEur(it.row.net_amount ?? 0)}
            </b>
          </p>
          <p className="text-[12.5px] mt-1 leading-snug">{it.row.title}</p>
          {/* The send was only reachable from the Abrechnung tab, which never
              listed a Nachtrag (see BillingTab), so every one stayed a draft:
              the portal only shows, and approval only accepts, status 'sent'. */}
          {it.row.status === 'draft' && (
            <button type="button" onClick={() => sendCo(it.row.id)} disabled={busy}
                    data-testid={`job-co-${it.row.id}-send`}
                    className="tap-44 mt-2 min-h-[36px] px-3 rounded-lg bg-amber text-on-amber text-[12px]
                               font-extrabold inline-flex items-center gap-1.5 disabled:opacity-60">
              <Send size={13} /> {t('job_co_send')}
            </button>
          )}
          {it.row.status === 'sent' && (
            <p className="mt-1 text-[12px] text-ink-muted">{t('job_co_sent_hint')}</p>
          )}
        </div>
      ) : (
        <div key={`n-${it.row.id}`} data-testid={`job-note-${it.row.id}`}
             className="rounded-xl border border-sm-border bg-paper px-3 py-2.5 mb-1.5">
          <p className="flex items-baseline gap-2 text-[12px] font-bold text-ink-muted">
            {day(it.at)}
            <DiaryVisibilityToggle
              jobId={jobId} entry={it.row} t={t}
              onChanged={(row) => setEntries((list) => list.map((e) => (e.id === row.id ? { ...e, ...row } : e)))}
            />
            {it.row.hours ? (
              <b className="ml-auto tabular-nums text-ink-soft">
                {fmtQty(it.row.hours, 'h', t)}
              </b>
            ) : null}
          </p>
          {/* The note itself. The row it replaces printed the date and the
              hours and left this out entirely.

              An entry with hours and nothing written is legitimate — a day
              worked with nothing to report — and there are older rows with no
              text at all, from when this form posted the wrong field name.
              Both render as a card with a date and no content unless the
              blank is given words. */}
          <p className={`text-[12.5px] mt-1 leading-snug whitespace-pre-wrap
                         ${it.row.text ? '' : 'text-ink-faint'}`}
             data-testid={`job-note-${it.row.id}-text`}>
            {it.row.text || t('job_notes_blank')}
          </p>
        </div>
      )))}

      {form === 'note' && (
        <div className="rounded-xl border-2 border-teal-deep bg-paper p-3 mt-2" data-testid="job-note-form">
          <textarea value={note.text} onChange={(e) => setNote({ ...note, text: e.target.value })}
                    rows={3} placeholder={t('job_notes_ph')} data-testid="job-note-text"
                    className="w-full bg-transparent text-[13px] outline-none resize-none" />
          <div className="my-1.5">
            <DiaryVisibilityCheckbox checked={note.visible} t={t} testid="job-note-visible"
                                     onChange={(v) => setNote({ ...note, visible: v })} />
          </div>
          <div className="flex items-center gap-2 mt-1">
            <span className="text-[12px] font-bold text-ink-muted">{t('job_notes_hours')}</span>
            <input value={note.hours} inputMode="decimal" data-testid="job-note-hours"
                   onChange={(e) => setNote({ ...note, hours: e.target.value })}
                   className="w-[70px] rounded-lg border border-step-now-line bg-paper px-2 py-1.5
                              text-[13px] font-extrabold tabular-nums outline-none" />
            <Save onCancel={() => show(null)} onSave={saveNote} busy={busy} t={t}
                  testid="job-note-save" />
          </div>
          {err && <p className="text-[12px] text-red-text mt-2" role="alert" data-testid="job-note-error">{err}</p>}
        </div>
      )}

      {form === 'co' && (
        <div className="rounded-xl border-2 border-amber bg-paper p-3 mt-2" data-testid="job-co-form">
          <input value={co.title} onChange={(e) => setCo({ ...co, title: e.target.value })}
                 placeholder={t('job_co_ph')} data-testid="job-co-title"
                 className="w-full bg-transparent text-[13px] outline-none min-h-[36px]" />
          <div className="flex items-center gap-2 mt-1">
            <span className="text-[12px] font-bold text-ink-muted">{t('job_co_amount')}</span>
            <input value={co.amount} inputMode="decimal" data-testid="job-co-amount"
                   onChange={(e) => setCo({ ...co, amount: e.target.value })}
                   className="w-[92px] rounded-lg border border-step-run-line bg-paper px-2 py-1.5
                              text-[13px] font-extrabold tabular-nums outline-none" />
            <Save onCancel={() => show(null)} onSave={saveCo} busy={busy} t={t}
                  testid="job-co-save" />
          </div>
          {err && <p className="text-[12px] text-red-text mt-2" role="alert" data-testid="job-co-error">{err}</p>}
          {/* Wave E P02 (calc_tool-13): or priced from the catalogue. */}
          <Link to={`/estimate?job=${jobId}&nachtrag=1`} data-testid="job-co-estimate"
                className="mt-2 inline-flex items-center gap-1 text-[12px] font-bold text-teal">
            <Calculator size={13} /> {t('pm_co_estimate')}
          </Link>
        </div>
      )}

      {/* The buttons at the foot, after the content — not 470 px before it. */}
      <div className="flex gap-2 mt-3 pt-3 border-t border-sm-border">
        <button type="button" onClick={() => show(form === 'note' ? null : 'note')}
                data-testid="job-notes-new"
                className="flex-1 min-h-[44px] rounded-xl bg-teal-deep text-paper text-[12.5px]
                           font-extrabold flex items-center justify-center gap-1.5">
          <Plus size={16} /> {t('job_notes_new')}
        </button>
        <button type="button" onClick={() => show(form === 'co' ? null : 'co')}
                data-testid="job-co-new"
                className="flex-1 min-h-[44px] rounded-xl bg-amber text-on-amber text-[12.5px]
                           font-extrabold flex items-center justify-center gap-1.5">
          <Plus size={16} /> {t('job_co_new')}
        </button>
      </div>
    </div>
  );
}

function Save({ onCancel, onSave, busy, t, testid }) {
  return (
    <span className="ml-auto flex gap-2">
      <button type="button" onClick={onCancel}
              className="tap-44 min-h-[38px] px-3 rounded-lg text-[12px] font-extrabold text-ink-muted">
        {t('ui_cancel')}
      </button>
      <button type="button" onClick={onSave} disabled={busy} data-testid={testid}
              className="tap-44 min-h-[38px] px-4 rounded-lg bg-teal-deep text-paper text-[12.5px]
                         font-extrabold disabled:opacity-60 flex items-center gap-1.5">
        {busy && <Loader2 size={13} className="animate-spin" />}{t('ui_save')}
      </button>
    </span>
  );
}
