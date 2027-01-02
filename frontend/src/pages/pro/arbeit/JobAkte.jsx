import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FolderOpen, Play, Check, Receipt, Loader2, CalendarDays, Camera, FileText, ExternalLink,
} from 'lucide-react';
import api from '../../../api/client';
import StoredImage from '../../../components/StoredImage';
import JobPhotos from '../../../components/photos/JobPhotos';
import { isPhoto } from '../../../components/photos/photoLogic';
import ReviewRequestCard from '../../../components/pro/ReviewRequestCard';
import useJobAction from '../../../hooks/useJobAction';
import JobPeople from '../../../components/staff/JobPeople';
import JobHours from '../../../components/staff/JobHours';
import { statusLabel } from '../../../utils/jobStatus';
import { stepStates } from '../../../utils/jobSteps';
import { fmtEur, fmtNum, moneyLocale } from '../../../utils/money';
import { jobWorth } from '../../../utils/jobWorth';
import LoadError from '../../../components/LoadError';
import { showError } from '../../../utils/showError';
import { shortRange, spanOf } from './arbeitLogic';
import {
  Box, KV, StepRail, Tag, NextStep, Btn, Chips, LINE,
} from './ui';

/* Tag colour per status, the same reading as the list rows. */
export const STATUS_TONE = {
  lead: 'muted', quoted: 'info', accepted: 'info', scheduled: 'info', in_progress: 'now',
  completed: 'warn', invoiced: 'ok', closed: 'muted', cancelled: 'muted',
};

/* `GET /api/jobs/{id}` returns the customer as `row_to_json`, which the
   driver hands over as a JSON string. */
export const customerOf = (c) => {
  if (!c) return {};
  if (typeof c === 'object') return c;
  try { return JSON.parse(c) || {}; } catch { return {}; }
};

const d10 = (v) => (v ? shortRange(new Date(v)) : '');
const num = (v) => Number(v || 0);

/**
 * The "Akte" of one job beside the Aufträge list: what it is, where it
 * stands, what it is worth, and the one move that takes it on. Everything is
 * read from the job and its overview; editing stays on the full job page,
 * which "Akte öffnen" opens.
 */
export default function JobAkte({ jobId, t, onChanged }) {
  const [job, setJob] = useState(null);
  const [ov, setOv] = useState(null);
  const [failed, setFailed] = useState(null);
  const shown = useRef(null);
  const [tab, setTab] = useState('overview');
  const [busy, setBusy] = useState(false);
  /* The gallery's own count, once its tab was opened. */
  const [photoN, setPhotoN] = useState(null);

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const [a, b] = await Promise.all([
        api.get(`/api/jobs/${jobId}`),
        api.get(`/api/jobs/${jobId}/overview`).catch(() => null),
      ]);
      setJob(a.data);
      setOv(b?.data || null);
      shown.current = jobId;
    } catch (e) {
      if (shown.current === jobId) showError(e); else setFailed(e);
    }
  }, [jobId]);

  useEffect(() => { setJob(null); setOv(null); setTab('overview'); setPhotoN(null); load(); }, [load]);

  const act = useJobAction({ t, onChanged: () => { load(); onChanged?.(); } });
  const run = async (action) => {
    setBusy(true);
    try { await act({ id: jobId, status: job.status, title: job.title }, action); } finally { setBusy(false); }
  };

  if (failed) {
    return <div className="p-6" data-testid="akte-failed"><LoadError title={t('ar_akte_failed')} error={failed} onRetry={load} /></div>;
  }
  if (!job) {
    return (
      <div className="flex justify-center py-16" data-testid="akte-loading">
        <Loader2 size={22} className="text-teal animate-spin" />
      </div>
    );
  }

  const cust = customerOf(job.customer);
  const where = [job.site_address || cust.address,
    [job.site_postal_code || cust.postal_code, job.site_city || cust.city].filter(Boolean).join(' ')]
    .filter(Boolean).join(', ');
  const allowed = job.allowed_transitions || [];
  const span = spanOf(job);
  const invoices = job.invoices || [];
  const cos = job.change_orders || [];

  /* The one move the server would accept next — the same ladder the job
     page uses, so nothing here can offer a refused transition. */
  const primary = job.status === 'completed'
    ? { key: 'invoice', label: t('ar_write_invoice'), icon: Receipt }
    : job.status === 'in_progress' && allowed.includes('completed')
      ? { key: 'complete', label: t('ar_report_done'), icon: Check }
      : allowed.includes('in_progress')
        ? { key: 'start', label: t('ar_start_work'), icon: Play }
        : null;

  const photoCount = photoN ?? (job.documents || []).filter(isPhoto).length;
  const tabs = [
    { key: 'overview', label: t('ar_tab_overview') },
    { key: 'lines', label: t('ar_tab_lines'), count: (job.quotes || []).length + cos.length || null },
    { key: 'diary', label: t('ar_tab_diary'), count: ov?.diary_entries || null },
    { key: 'photos', label: t('b5jo_photos'), count: photoCount || null },
    { key: 'bills', label: t('ar_tab_bills'), count: invoices.length || null },
  ];

  return (
    <div className="grid gap-4 p-5 xl:p-6" data-testid="job-akte">
      <header className="flex items-start gap-4">
        <div className="min-w-0 flex-1 grid gap-1.5">
          <span className="flex items-center gap-2 flex-wrap">
            <Tag tone={STATUS_TONE[job.status]} testid="akte-status">{statusLabel(job.status, t, job)}</Tag>
            {job.mode === 'project' && <Tag tone="info">{t('nav_projects_one')}</Tag>}
          </span>
          <h2 className="font-headings font-bold text-[24px] leading-[30px] text-ink" data-testid="akte-title">{job.title}</h2>
          <p className="text-[13.5px] text-ink-muted">
            {[cust.name, where, job.job_number].filter(Boolean).join(' · ')}
          </p>
        </div>
        <div className="flex flex-wrap justify-end gap-2 shrink-0">
          <Btn as={Link} to={`/projects/${job.id}`} data-testid="akte-open">
            <FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}
          </Btn>
          {primary && (
            <Btn primary type="button" disabled={busy} onClick={() => run(primary.key)}
                 data-testid={`akte-primary-${primary.key}`}>
              <primary.icon size={17} aria-hidden="true" />{primary.label}
            </Btn>
          )}
        </div>
      </header>

      <Chips options={tabs} value={tab} onChange={setTab} testid="akte-tab" />

      {tab === 'overview' && (
        <>
          <Overview job={job} ov={ov} span={span} t={t} primary={primary} busy={busy} run={run} reload={load} />
          <ReviewRequestCard job={job} t={t} onChanged={load} />
        </>
      )}
      {tab === 'lines' && <Lines job={job} ov={ov} t={t} />}
      {tab === 'diary' && <Diary job={job} t={t} />}
      {tab === 'photos' && (
        <Box title={t('b5jo_photos')} testid="akte-photos">
          <JobPhotos jobId={job.id} status={job.status} t={t} onChange={(l) => setPhotoN(l.length)} />
        </Box>
      )}
      {tab === 'bills' && <Bills job={job} t={t} primary={primary} run={run} />}
    </div>
  );
}

/* ── Überblick: the Ablauf left, money and time right ─────────────── */

function Overview({ job, ov, span, t, primary, busy, run, reload }) {
  const quote = ov?.quote?.id ? ov.quote : null;
  const states = stepStates(job, quote);
  const invoices = job.invoices || [];
  const lastInv = invoices[0];
  const hours = num(ov?.time?.billable_hours);
  const diaryH = num(ov?.diary_hours);

  const steps = [
    { key: 'ask', state: 'done', title: t('ar_step_ask'), sub: job.source ? t(`source_${job.source}`) : null, date: d10(job.created_at) },
    { key: 'order', state: states[0], title: t('ar_step_order'),
      sub: quote ? `${quote.quote_number || t('quote')} · ${fmtEur(quote.net_total)} ${t('ov_net')}`
        : jobWorth(job) ? `${fmtEur(jobWorth(job))} ${t('ov_gross')}` : t('job_step_quote_none'),
      date: d10(quote?.decided_at) },
    { key: 'sched', state: states[1], title: t('ar_step_sched'),
      sub: span ? `${span.start.toLocaleTimeString(moneyLocale(), { hour: '2-digit', minute: '2-digit' })} – ${span.end.toLocaleTimeString(moneyLocale(), { hour: '2-digit', minute: '2-digit' })}` : t('ov_waits_date'),
      date: span ? shortRange(span.start, span.end) : '' },
    { key: 'work', state: states[2] === 'run' ? 'now' : states[2], title: t('ar_step_work'),
      sub: hours || diaryH ? t('ar_hours_logged', { h: fmtNum(hours || diaryH, 1) }) : null,
      date: d10(job.started_at) },
    { key: 'finish', state: states[3], title: t('ar_step_finish'),
      sub: job.abnahme_at ? t('ar_abnahme_signed') : null, date: d10(job.completed_at || job.abnahme_at) },
    { key: 'bill', state: states[4], title: t('ar_step_bill'),
      sub: lastInv ? `${lastInv.invoice_number || t('ar_draft')} · ${fmtEur(lastInv.gross_total)}` : null,
      date: d10(lastInv?.issue_date) },
  ].map((s) => ({ ...s, state: s.state === 'run' ? 'now' : s.state === 'wait' ? 'next' : s.state }));
  /* While the work runs, the work step is "now"; the finish step after it
     waits, or the rail would show two current steps. */
  if (states[2] === 'run') steps[4].state = 'next';

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] gap-4 items-start">
      <Box title={t('ar_flow')} right={<Legend t={t} />} testid="akte-flow">
        <StepRail steps={steps} testid="akte-steps" />
      </Box>
      <div className="grid gap-4">
        <Worth job={job} ov={ov} t={t} />
        <Box title={t('b5st_staff')} testid="akte-people">
          <JobPeople jobId={job.id} t={t} />
        </Box>
        <Box title={t('ar_time')} testid="akte-time">
          <KV k={t('ar_timer_hours')} v={`${fmtNum(hours, 1)} h`} />
          <KV k={t('ar_diary_hours')} v={`${fmtNum(diaryH, 1)} h`} />
          <JobHours jobId={job.id} t={t} onChanged={reload} />
          {num(ov?.pl?.materials_planned_eur) > 0 && (
            <KV k={t('ar_material')} v={`${fmtEur(ov.pl.materials_actual_eur)} / ${fmtEur(ov.pl.materials_planned_eur)}`} />
          )}
        </Box>
        <Next job={job} t={t} primary={primary} busy={busy} run={run} />
      </div>
    </div>
  );
}

function Legend({ t }) {
  return (
    <span className="flex items-center gap-3 text-[12px]">
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-green-pos" />{t('ar_leg_done')}</span>
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-amber" />{t('ar_leg_now')}</span>
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full" style={{ border: '1.5px solid #9c8866' }} />{t('ar_leg_next')}</span>
    </span>
  );
}

/* What the job is worth: the accepted quote and the approved extras, net,
   with the agreed gross beneath. Open extras are shown in brackets, as the
   design does, and are not added in. */
function Worth({ job, ov, t }) {
  const quote = ov?.quote?.id ? ov.quote : null;
  const cos = job.change_orders || [];
  const approved = cos.filter((c) => ['approved', 'invoiced'].includes(c.status));
  const pending = cos.filter((c) => ['sent', 'draft'].includes(c.status));
  const agreed = num(job.contract_amount);
  /* Without a quote the agreed amount is gross, and net extras cannot be
     added to it: then the whole box is gross, with the server's sum. */
  const net = !!quote || (approved.length > 0 && !agreed);
  const netSum = num(quote?.net_total) + approved.reduce((s, c) => s + num(c.net_amount), 0);
  if (!quote && !agreed && !cos.length) {
    return (
      <Box title={t('ar_worth')} testid="akte-worth">
        <p className="text-[13px] text-ink-muted">{t('ar_worth_none')}</p>
      </Box>
    );
  }
  return (
    <Box title={<>{t('ar_worth')} <Tag tone="muted">{net ? t('ov_net') : t('ov_gross')}</Tag></>}
         testid="akte-worth">
      {quote && <KV k={`${t('quote')} ${quote.quote_number || ''}`} v={fmtEur(quote.net_total)} />}
      {!net && approved.length > 0 && <KV k={t('ar_agreed_gross')} v={fmtEur(agreed)} />}
      {!net && approved.length > 0 && <KV k={t('job_changes_gross')} v={`+ ${fmtEur(job.changes_gross)}`} />}
      {net && approved.map((c) => <KV key={c.id} k={`${t('job_co_new')} ${c.co_number || ''} · ${c.title}`} v={`+ ${fmtEur(c.net_amount)}`} />)}
      {pending.map((c) => <KV key={c.id} muted k={`${t('job_co_new')} ${c.co_number || ''} · ${t(`job_co_${c.status}`)}`} v={`(${fmtEur(c.net_amount)})`} />)}
      {net
        ? <KV sum k={t('ar_total_net')} v={fmtEur(netSum)} testid="akte-worth-total" />
        : <KV sum k={approved.length ? `${t('ar_worth')} · ${t('ov_gross')}` : t('ar_agreed_gross')} v={fmtEur(jobWorth(job))} testid="akte-worth-total" />}
      {agreed > 0 && net && (
        <p className="text-[12px] text-ink-muted mt-1">{t('ar_contract_gross', { v: fmtEur(jobWorth(job)) })}</p>
      )}
    </Box>
  );
}

function Next({ job, t, primary, busy, run }) {
  const key = job.status === 'in_progress' ? 'run' : job.status === 'completed' ? 'done'
    : ['accepted', 'scheduled'].includes(job.status) ? (job.scheduled_start ? 'plan' : 'date')
      : ['lead', 'quoted'].includes(job.status) ? 'ask' : 'past';
  return (
    <NextStep kicker={t('ar_next')} title={t(`ar_next_${key}_t`)} body={t(`ar_next_${key}_b`)} testid="akte-next">
      {primary && (
        <button type="button" disabled={busy} onClick={() => run(primary.key)}
                className="h-10 px-4 rounded-[10px] bg-amber text-on-amber text-[14px] font-semibold">
          {primary.label}
        </button>
      )}
      {key === 'date' && (
        <Link to="/schedule" className="h-10 px-4 rounded-[10px] bg-cream text-teal-deep text-[14px] font-semibold inline-flex items-center gap-2">
          <CalendarDays size={16} aria-hidden="true" />{t('ar_plan_in_calendar')}
        </Link>
      )}
      {key === 'ask' && (
        <Link to={`/projects/${job.id}`} className="h-10 px-4 rounded-[10px] bg-cream text-teal-deep text-[14px] font-semibold inline-flex items-center">
          {t('ar_open_file')}
        </Link>
      )}
    </NextStep>
  );
}

/* ── Positionen: the accepted (or latest) quote's lines and the extras ── */

function Lines({ job, ov, t }) {
  const quotes = job.quotes || [];
  const pick = (ov?.quote?.id && quotes.find((q) => q.id === ov.quote.id)) || quotes[0] || null;
  const [lines, setLines] = useState(null);
  useEffect(() => {
    let live = true;
    setLines(null);
    if (!pick) { setLines([]); return undefined; }
    api.get(`/api/quotes/${pick.id}`).then((r) => { if (live) setLines(r.data?.lines || []); })
      .catch(() => { if (live) setLines([]); });
    return () => { live = false; };
  }, [pick?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const cos = job.change_orders || [];

  return (
    <div className="grid gap-4">
      <Box title={pick ? `${t('quote')} ${pick.quote_number || ''}` : t('ar_tab_lines')}
           right={pick ? <Link to={`/quotes/${pick.id}`} className="text-teal font-semibold inline-flex items-center gap-1">{t('ov_open')}<ExternalLink size={13} /></Link> : null}
           testid="akte-lines">
        {!pick && <p className="text-[13px] text-ink-muted">{t('ar_lines_none')}</p>}
        {pick && lines === null && <Loader2 size={18} className="text-teal animate-spin" />}
        {pick && lines && (
          <table className="w-full text-[13px]">
            <thead>
              <tr className="text-left text-[12px] text-ink-muted">
                <th className="font-semibold pb-1.5">{t('ar_col_item')}</th>
                <th className="font-semibold pb-1.5 text-right">{t('ar_col_qty')}</th>
                <th className="font-semibold pb-1.5 text-right">{t('ar_col_price')}</th>
                <th className="font-semibold pb-1.5 text-right">{t('ar_col_sum')}</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => (
                <tr key={l.id} style={{ borderTop: `1px solid ${LINE}` }}>
                  <td className="py-2 pr-3 text-ink">{l.description}</td>
                  <td className="py-2 text-right tabular-nums whitespace-nowrap text-ink-muted">{fmtNum(l.qty, 2)} {l.unit}</td>
                  <td className="py-2 text-right tabular-nums whitespace-nowrap text-ink-muted">{fmtEur(l.unit_price)}</td>
                  <td className="py-2 text-right tabular-nums whitespace-nowrap">{fmtEur(l.net_amount ?? num(l.qty) * num(l.unit_price))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {pick && <KV sum k={t('ar_total_net')} v={fmtEur(pick.net_total)} />}
      </Box>
      <Box title={t('ar_extras')} right={cos.length || null} testid="akte-extras">
        {cos.length === 0 && <p className="text-[13px] text-ink-muted">{t('ar_extras_none')}</p>}
        {cos.map((c) => (
          <div key={c.id} className="flex items-center justify-between gap-3 py-2 text-[13.5px]" style={{ borderTop: `1px solid ${LINE}` }}>
            <span className="min-w-0 truncate">{[c.co_number, c.title].filter(Boolean).join(' · ')}</span>
            <span className="flex items-center gap-2 shrink-0">
              <Tag tone={c.status === 'approved' || c.status === 'invoiced' ? 'ok' : c.status === 'rejected' ? 'bad' : 'muted'}>{t(`job_co_${c.status}`)}</Tag>
              <span className="tabular-nums">{fmtEur(c.net_amount)}</span>
            </span>
          </div>
        ))}
      </Box>
    </div>
  );
}

/* ── Tagebuch & Fotos ─────────────────────────────────────────────── */

function Diary({ job, t }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    let live = true;
    api.get(`/api/jobs/${job.id}/diary`).then((r) => { if (live) setRows(r.data?.entries || []); })
      .catch(() => { if (live) setRows([]); });
    return () => { live = false; };
  }, [job.id]);
  const docs = (job.documents || []).filter((d) => !isPhoto(d));
  return (
    <div className="grid gap-4">
      <Box title={t('ar_diary')} right={<Link to={`/projects/${job.id}`} className="text-teal font-semibold">{t('ar_write_diary')}</Link>}
           testid="akte-diary">
        {rows === null && <Loader2 size={18} className="text-teal animate-spin" />}
        {rows && rows.length === 0 && <p className="text-[13px] text-ink-muted">{t('job_notes_empty')}</p>}
        {rows && rows.map((e) => (
          <div key={e.id} className="grid grid-cols-[32px_minmax(0,1fr)] gap-3 py-2.5" style={{ borderTop: `1px solid ${LINE}` }}>
            <span className="w-8 h-8 rounded-lg grid place-items-center bg-[#f7ead2] text-ink-muted">
              {(e.photos || []).length ? <Camera size={15} aria-hidden="true" /> : <FileText size={15} aria-hidden="true" />}
            </span>
            <span className="min-w-0">
              <b className="block text-[13.5px] text-ink">
                {[d10(e.entry_date), e.hours ? `${fmtNum(e.hours, 1)} h` : null, e.author].filter(Boolean).join(' · ')}
              </b>
              {e.text && <span className="block text-[13px] text-ink-muted">{e.text}</span>}
              {(e.photos || []).length > 0 && (
                <span className="flex gap-1.5 mt-1.5">
                  {e.photos.slice(0, 4).map((p) => (
                    <StoredImage key={p} storageRef={p} className="w-16 h-12 rounded-md object-cover" />
                  ))}
                </span>
              )}
            </span>
          </div>
        ))}
      </Box>
      <Box title={t('ar_docs')} right={docs.length || null} testid="akte-docs">
        {docs.length === 0 && <p className="text-[13px] text-ink-muted">{t('ar_docs_none')}</p>}
        {docs.map((d) => (
          <div key={d.id} className="flex items-center gap-2 py-2 text-[13.5px]" style={{ borderTop: `1px solid ${LINE}` }}>
            <FileText size={15} className="text-ink-muted" aria-hidden="true" />
            <span className="truncate">{d.caption || d.filename || t('ar_doc')}</span>
          </div>
        ))}
      </Box>
    </div>
  );
}

/* ── Rechnungen ───────────────────────────────────────────────────── */

function Bills({ job, t, primary, run }) {
  const invoices = useMemo(() => job.invoices || [], [job.invoices]);
  const sums = useMemo(() => invoices.reduce((s, i) => ({
    gross: s.gross + (i.status !== 'draft' ? num(i.gross_total) : 0),
    open: s.open + (i.status !== 'draft' ? num(i.outstanding) : 0),
  }), { gross: 0, open: 0 }), [invoices]);
  return (
    <Box title={t('ar_tab_bills')}
         right={primary?.key === 'invoice'
           ? <button type="button" onClick={() => run('invoice')} className="text-teal font-semibold">{t('ar_write_invoice')}</button>
           : null}
         testid="akte-bills">
      {invoices.length === 0 && <p className="text-[13px] text-ink-muted">{t('ar_bills_none')}</p>}
      {invoices.map((i) => (
        <Link key={i.id} to={i.status === 'draft' ? `/invoices/${i.id}/edit` : `/my-invoices?q=${encodeURIComponent(i.invoice_number || '')}`}
              className="grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 py-2.5 text-[13.5px] hover:bg-[#fcf6ea] -mx-2 px-2 rounded-md"
              style={{ borderTop: `1px solid ${LINE}` }} data-testid="akte-bill-row">
          <span className="min-w-0">
            <b className="block text-ink">{i.invoice_number || t('ar_draft')}</b>
            <small className="block text-[12px] text-ink-muted">{[t(`ar_inv_${i.type}`), d10(i.issue_date)].filter(Boolean).join(' · ')}</small>
          </span>
          <Tag tone={i.status === 'draft' ? 'muted' : i.payment_state === 'paid' ? 'ok' : num(i.outstanding) > 0 ? 'warn' : 'muted'}>
            {i.status === 'draft' ? t('ar_draft') : i.payment_state === 'paid' ? t('ar_paid') : t('ar_open_amount', { v: fmtEur(i.outstanding) })}
          </Tag>
          <span className="tabular-nums">{fmtEur(i.gross_total)}</span>
        </Link>
      ))}
      {invoices.some((i) => i.status !== 'draft') && (
        <>
          <KV sum k={t('ar_billed_gross')} v={fmtEur(sums.gross)} />
          <KV k={t('ar_still_open')} v={fmtEur(sums.open)} />
        </>
      )}
    </Box>
  );
}
