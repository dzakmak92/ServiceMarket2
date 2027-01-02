import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import {
  Loader2, FileText, CalendarClock, Play, Check, Receipt, Link2, ExternalLink,
  ShoppingCart,
} from 'lucide-react';
import api, { apiBase, formatError } from '../../api/client';
import CustomerCard, { fmtWhen, relDay } from '../../components/pro/CustomerCard';
import CustomerPicker from '../../components/pro/CustomerPicker';
import { useLang } from '../../contexts/LangContext';
import StepCard, { Knot, Isle, Segment } from '../../components/pro/StepCard';
import { tradeName } from '../../utils/trade';
import useJobAction from '../../hooks/useJobAction';
import { fmtEur, fmtDate, fmtDateTime, fmtQty, fmtTime } from '../../utils/money';
import { jobWorth } from '../../utils/jobWorth';
import { blocksOf, daysOf, isMultiDay } from '../../utils/board';
import useClashes from '../../hooks/useClashes';
import useBusy from '../../hooks/useBusy';
import ClashNote from '../../components/pro/ClashNote';
import LoadError from '../../components/LoadError';
import { statusLabel } from '../../utils/jobStatus';
import { billsJob, invoiceWordKey } from '../../utils/invoiceState';
import ScheduleStep from './pm/ScheduleStep';
import TasksStep from './pm/TasksStep';
import MaterialsStep from './pm/MaterialsStep';
import MaterialListSheet from './material/MaterialListSheet';
import NotesStep from './pm/NotesStep';
import BillingStep from './pm/BillingStep';
import { stepStates } from '../../utils/jobSteps';
import JobTimer from '../../components/pro/JobTimer';
import JobPeople from '../../components/staff/JobPeople';
import JobHours from '../../components/staff/JobHours';

/**
 * The job, as the chain it is.
 *
 * The page this replaces was a project dashboard wearing a job's name: five
 * KPI cards reading € 0,00 above a red "net profit € 0,00", seven tabs of
 * project machinery, and — on a job whose status was literally `scheduled` —
 * no date, no address and no phone number anywhere on the screen. 267 of the
 * first 820 pixels went by before the first figure, and that figure was 0 %.
 *
 * What is here instead: who the work is for, then the five steps the job
 * actually moves through, hanging off one spine that starts at the customer.
 * Every step is shut until it is asked for, wears its own colour, and holds
 * the one action that moves the job on — the same ladder the server's
 * transition table enforces, so the page can never offer a move that will be
 * refused.
 */

const DURATIONS = [60, 90, 120, 180, 240, 480];

function instantOf(day, time) {
  const [y, m, d] = (day || '').split('-').map(Number);
  const [hh, mm] = (time || '').split(':').map(Number);
  if (!y || !m || !d || Number.isNaN(hh) || Number.isNaN(mm)) return null;
  return new Date(y, m - 1, d, hh, mm, 0, 0);
}
const dayKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
/* What the shut step says: the day, or "4.–6. Jän." for a job over several. */
const whenShort = (job) => {
  const s = new Date(job.scheduled_start);
  const e = job.scheduled_end ? new Date(job.scheduled_end) : null;
  return fmtWhen(s, e && isMultiDay({ start: s, end: e }) ? e : null);
};
const timeKey = (d) => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;

export default function JobChain({ jobId, job: shell, reload, t }) {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(null);
  const [failed, setFailed] = useState(null);
  const [busy, once] = useBusy();
  /* Each project step reports its own headline figure up, so the shut card
     can say "4 / 9" or "3 of 5 bought" without every step being mounted. */
  const [counts, setCounts] = useState({});
  // 'existing' | 'new' while the customer sheet is open, else null.
  const [picking, setPicking] = useState(null);
  const [assigning, setAssigning] = useState(false);
  const { lang } = useLang();
  /* Seeded from the overview payload the chain already loads, so a shut card
     can say "4 / 9" without mounting the task list to find out. The step
     itself overwrites this the moment it is opened, which is also the moment
     it becomes the more current of the two. */
  const seeded = useMemo(() => ({
    tasks: data ? { done: data.tasks_done || 0, total: data.tasks_total || 0 } : null,
    mats: data ? { count: data.materials_count || 0, bought: data.materials_bought || 0,
      planned: data.pl?.materials_planned_eur || 0,
      actual: data.pl?.materials_actual_eur || 0,
      variance: 0, planned_open: 0 } : null,
    /* `data.change_orders` is a money summary, not a list — counting its
       length gave undefined, and reading it as one crashed the billing step.
       The count has its own field. */
    notes: data ? { hours: data.diary_hours || 0, cos: data.change_orders_count || 0 } : null,
  }), [data]);
  const countTasks = useCallback((v) => setCounts((c) => ({ ...c, tasks: v })), []);
  const countMats = useCallback((v) => setCounts((c) => ({ ...c, mats: v })), []);
  const countNotes = useCallback((v) => setCounts((c) => ({ ...c, notes: v })), []);

  const load = useCallback(async () => {
    try {
      const { data: d } = await api.get(`/api/jobs/${jobId}/overview`);
      setData(d);
      setFailed(null);
    } catch (e) { setFailed(e); } finally { setLoading(false); }
  }, [jobId]);

  useEffect(() => { load(); }, [load]);

  const refresh = useCallback(async () => {
    await Promise.all([load(), reload?.()]);
  }, [load, reload]);

  const act = useJobAction({ t, onChanged: () => refresh() });

  const job = useMemo(
    () => ({ ...(data?.job || {}), mode: shell?.mode, title: data?.job?.title || shell?.title }),
    [data, shell?.mode, shell?.title]);
  const customer = data?.customer && Object.keys(data.customer).length ? data.customer : null;
  const quote = data?.quote && data.quote.id ? data.quote : null;
  const invoices = data?.invoices || [];
  const pl = data?.pl || {};
  const states = useMemo(() => stepStates(job, quote), [job, quote]);
  /* The moves the server would actually accept, straight off the job payload.
     Without this the page offered "Arbeit beginnen" on a job booked by phone
     that was still a `lead` — the transition table refuses lead → in_progress,
     so the button made a request, got a 409 and left the job where it was.
     A button that cannot work is worse than none: it says the job started. */
  const allowed = shell?.allowed_transitions || [];

  /* One open at a time. Tapping the open one shuts it, so the resting state
     is always reachable. */
  const toggle = (key) => setOpen((cur) => (cur === key ? null : key));

  if (loading) {
    return (
      <div className="flex justify-center py-12" data-testid="job-chain-loading">
        <Loader2 size={24} className="text-teal animate-spin" />
      </div>
    );
  }

  if (failed && !data) return <LoadError error={failed} onRetry={() => { setLoading(true); load(); }} />;

  /* `stepStates` answers for the five-step chain. The project chain has six,
     and its middle three are not job statuses at all — they are lists that
     fill up. Their state comes from how full they are, which is the only
     honest source: a material list nobody has touched is not "done" because
     the job happens to be in progress. */
  const shown = { ...seeded, ...counts };

  const stateAt = (i) => {
    if (job.mode !== 'project') return states[i];
    if (i === 0) return states[0];
    if (i === 1) return states[1];
    if (i === 2) {
      const c = shown.tasks;
      if (!c || !c.total) return states[2] === 'run' ? 'run' : 'wait';
      if (c.done >= c.total) return 'done';
      return c.done > 0 || states[2] === 'run' ? 'run' : 'wait';
    }
    if (i === 3) {
      const c = shown.mats;
      if (!c || !c.count) return 'wait';
      return c.bought >= c.count ? 'done' : (c.bought > 0 ? 'run' : 'wait');
    }
    if (i === 4) return shown.notes?.hours || shown.notes?.cos ? 'done' : 'wait';
    return states[4];
  };

  const primary = (action) => once(() => act({ id: jobId, status: job.status }, action));

  const STEPS = [
    {
      key: 'quote', title: t('job_step_quote'),
      /* An agreed amount with no quote document behind it is normal — the job
         was taken over the phone. Printing "none" beside a green tick read as
         a contradiction; the figure is what was agreed either way. */
      /* Each figure says which it is. This printed the quote's net total
         here and the gross contract sum on the bill step below, unlabelled,
         so one job showed € 355,16 and € 426,20 for the same order. */
      value: quote ? `${fmtEur(quote.net_total)} ${t('ov_net')}`
        : (job.contract_amount ? `${fmtEur(job.contract_amount)} ${t('ov_gross')}` : t('job_step_quote_none')),
      body: <QuoteBody quote={quote} job={job} t={t} state={states[0]} navigate={navigate} />,
    },
    {
      key: 'sched', title: t('job_step_sched'),
      value: job.scheduled_start
        ? whenShort(job)
        : t('job_step_open'),
      /* A project is placed against the day it lands in — the calendar shows
         what is already booked, which is the thing three blank fields could
         never say. A simple job keeps the three fields: it is usually being
         booked while standing in the customer's hallway, and a month grid is
         a lot of screen to agree on "Thursday morning". */
      body: job.mode === 'project'
        ? <ScheduleStep job={job} t={t} onSaved={refresh} />
        : <ScheduleBody job={job} t={t} onSaved={refresh} />,
    },
    {
      key: 'work', title: t('job_step_work'),
      value: states[2] === 'run' ? t('job_running') : fmtQty(pl.labour_hours || 0, 'h', t),
      body: (
        <WorkBody job={job} pl={pl} data={data} t={t} state={states[2]} busy={busy}
                  can={allowed.includes('in_progress')} status={job.status}
                  onStart={() => primary('start')} onTimer={refresh} />
      ),
    },
    {
      key: 'finish', title: t('job_step_finish'),
      value: states[3] === 'done' ? t('job_step_done') : t('job_step_open'),
      body: (
        <FinishBody job={job} data={data} t={t} state={states[3]} busy={busy}
                    can={allowed.includes('completed')} status={job.status}
                    onFinish={() => primary('complete')} />
      ),
    },
    {
      key: 'bill', title: t('job_step_bill'),
      /* Invoiced revenue is net (pm.py revenue_eur); the contract sum is gross. */
      value: invoices.length ? `${fmtEur(pl.revenue_eur || 0)} ${t('ov_net')}`
        : `${fmtEur(jobWorth(job))} ${t('ov_gross')}`,
      body: <BillBody job={job} invoices={invoices} t={t} jobId={jobId} navigate={navigate} />,
    },
  ];

  /* A project runs over weeks and has parts a two-hour job never has: a task
     list, a material list, a diary and extras agreed on the way. Those are
     three more steps, and they replace the single "work" step rather than
     being added beside it — the work *is* the tasks. Marking the job finished
     moves onto the billing step, which is where `POST /jobs/{id}/complete`
     already puts it: done first, then the paperwork about it. */
  const PROJECT_STEPS = [
    STEPS[0],
    STEPS[1],
    {
      key: 'tasks', title: t('job_step_tasks'),
      value: shown.tasks?.total
        ? `${shown.tasks.done} / ${shown.tasks.total}`
        : t('job_step_open'),
      body: <TasksStep jobId={jobId} t={t} onCount={countTasks} />,
    },
    {
      key: 'mats', title: t('job_step_mats'),
      value: shown.mats?.count
        ? t('job_step_mats_v', { a: shown.mats.bought, b: shown.mats.count })
        : t('job_step_open'),
      body: <MaterialsStep jobId={jobId} t={t} onCount={countMats} />,
    },
    {
      key: 'notes', title: t('job_step_notes'),
      value: shown.notes?.hours
        ? t('job_notes_h', { h: fmtQty(shown.notes.hours) })
        : t('job_step_open'),
      body: <NotesStep jobId={jobId} t={t} onCount={countNotes} />,
    },
    {
      key: 'bill', title: t('job_step_bill'),
      /* Invoiced revenue is net (pm.py revenue_eur); the contract sum is gross. */
      value: invoices.length ? `${fmtEur(pl.revenue_eur || 0)} ${t('ov_net')}`
        : `${fmtEur(jobWorth(job))} ${t('ov_gross')}`,
      body: (
        /* It loads its own Nachträge and material totals rather than taking
           them from the overview: the overview carries sums, and this step
           needs the rows themselves — and it has to be right straight after
           a Nachtrag was written one step above. */
        <BillingStep jobId={jobId} job={job} invoices={invoices} t={t}
                     onOpen={(query = '') => navigate(`/jobs/${jobId}/invoice${query}`)} />
      ),
    },
  ];
  const CHAIN = job.mode === 'project' ? PROJECT_STEPS : STEPS;

  return (
    <div data-testid="job-chain">
      {/* The spine starts at the customer card — the customer is where the job
          starts, and a chain that begins below them says the two are separate
          things. */}
      <div className="relative pl-[34px]" data-testid="job-spine">
        <div className="relative mb-[22px]">
          {/* The start of the chain is only a start once somebody is at it: a
              job with no customer gets a hollow knot and a pale segment, so
              the green does not claim something that has not happened. */}
          <Segment state={customer ? 'done' : 'wait'} />
          <span aria-hidden="true" data-testid="job-start-knot"
                data-state={customer ? 'done' : 'wait'}
                className={`absolute -left-[34px] top-3 w-[25px] h-[25px] rounded-full border-[3px]
                            bg-paper grid place-items-center z-[2]
                            ${customer ? 'border-green-pos' : 'border-cream-deep'}`}>
            <span className={`w-[7px] h-[7px] rounded-full block
                              ${customer ? 'bg-green-pos' : 'bg-cream-deep'}`} />
          </span>
          {/* The job's own name rides under the customer's. It used to be the
              page's h1 and nothing else carried it; here the card is the
              header, so the title belongs in it or nowhere. */}
          <CustomerCard customer={customer} job={job} t={t}
                        subtitle={[job.title, tradeName(job.category, t)].filter(Boolean).join(' · ')}
                        onEdit={() => setPicking('existing')}
                        onPick={(how) => setPicking(how === 'new' ? 'new' : 'existing')}
                        testid="job-customer" />
          {picking && (
            <CustomerPicker t={t} lang={lang} mode={picking} current={customer} busy={assigning}
                            onClose={() => setPicking(null)}
                            onPick={async (c) => {
                              /* Writes the choice to the job. The server
                                 carries it onto the job's draft quotes and
                                 any draft invoice without a recipient. */
                              setAssigning(true);
                              try {
                                await api.patch(`/api/jobs/${jobId}`, { customer_id: c.id });
                                setPicking(null);
                                toast.success(t('cp_assigned', { name: c.company_name || c.name }));
                                await refresh();
                              } catch (e) {
                                toast.error(formatError(e));
                              } finally { setAssigning(false); }
                            }} />
          )}
        </div>

        {CHAIN.map((s, i) => (
          <div key={s.key} className="relative mb-[22px] last:mb-0">
            {i < CHAIN.length - 1 && <Segment state={stateAt(i)} />}
            <Knot state={stateAt(i)} n={i + 1} label={`job-step-${s.key}`} />
            <StepCard state={stateAt(i)} n={i + 1} title={s.title} value={s.value}
                      open={open === s.key} onToggle={() => toggle(s.key)}
                      testid={`job-step-${s.key}`}>
              {s.body}
            </StepCard>
          </div>
        ))}
      </div>

      {/* Not steps, so not on the spine. The line ends visibly above them. */}
      <p className="text-[12px] font-extrabold uppercase tracking-[0.06em] text-ink-muted
                    mt-4 mb-1.5 ml-0.5">{t('job_grp_about')}</p>
      <div className="rounded-[14px] border border-sm-border bg-paper px-3.5 py-3 mb-2" data-testid="job-about-people">
        <p className="text-[13.5px] font-bold text-ink mb-1">{t('b5st_staff')}</p>
        <JobPeople jobId={jobId} t={t} />
        <JobHours jobId={jobId} t={t} onChanged={refresh} />
      </div>
      <div className="mb-2">
        <StepCard state="wait" title={t('job_about_desc')}
                  value={job.description ? '' : '—'} open={open === 'desc'}
                  onToggle={() => toggle('desc')} testid="job-about-desc">
          <p className="text-[13px] leading-relaxed text-ink whitespace-pre-wrap">
            {job.description || t('job_about_desc_none')}
          </p>
        </StepCard>
      </div>
      <StepCard state="wait" title={t('job_about_share')} value={t('job_about_share_v')}
                open={open === 'share'} onToggle={() => toggle('share')} testid="job-about-share">
        <ShareBody job={job} t={t} />
      </StepCard>
    </div>
  );
}


/* ── step bodies ──────────────────────────────────────────────────────── */

function Btn({ children, onClick, href, kind = 'ghost', testid, disabled, external }) {
  const base = 'w-full min-h-[44px] flex items-center justify-center gap-2 rounded-xl font-bold';
  const cls = kind === 'primary'
    ? `${base} bg-teal text-paper text-[14.5px]`
    : kind === 'amber'
      ? `${base} bg-amber text-on-amber text-[14.5px]`
      : `${base} border-[1.5px] border-teal/35 bg-paper text-teal-deep text-[12.5px]`;
  if (href) {
    return (
      <a href={href} data-testid={testid} className={cls}
         {...(external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}>{children}</a>
    );
  }
  return (
    <button type="button" onClick={onClick} disabled={disabled} data-testid={testid}
            className={`${cls} disabled:opacity-60`}>{children}</button>
  );
}

function Money({ label, value, strong }) {
  return (
    <div className={`flex items-baseline gap-2 py-1.5 ${strong ? 'border-t border-ink/25 mt-1 pt-2' : ''}`}>
      <span className={`text-[13px] ${strong ? 'font-extrabold text-ink' : 'text-ink-soft'}`}>{label}</span>
      <span className="flex-1 border-b border-dotted border-ink/30 -translate-y-[3px]" />
      <span className={`tabular-nums font-bold text-ink ${strong ? 'text-[15px]' : 'text-[13px]'}`}>
        {value}
      </span>
    </div>
  );
}

/** The quote, with its lines — fetched when the card is opened and not
 *  before, which is the whole reason the cards start shut. */
function QuoteBody({ quote, job, t, state, navigate }) {
  const [full, setFull] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!quote?.id) return;
    let alive = true;
    api.get(`/api/quotes/${quote.id}`)
      .then(({ data }) => { if (alive) setFull(data); })
      .catch(() => { if (alive) setFailed(true); });
    return () => { alive = false; };
  }, [quote?.id]);

  if (!quote) {
    return (
      <>
        {job?.contract_amount > 0 && (
          <Isle testid="job-quote-agreed">
            <Money label={`${t('job_quote_agreed')} (${t('ov_gross')})`} value={fmtEur(job.contract_amount)} strong />
          </Isle>
        )}
        <p className="text-[13px] text-ink-soft mb-2.5">{t('job_quote_none_help')}</p>
        <Btn kind="primary" testid="job-quote-create" onClick={() => navigate(`/estimate?job=${job.id}`)}>
          <FileText size={16} /> {t('job_quote_create')}
        </Btn>
      </>
    );
  }

  const lines = full?.lines || [];
  return (
    <>
      {state === 'done' && quote.decided_at && (
        <p className="flex items-center gap-2 text-[12px] font-bold text-green-text mb-2.5"
           data-testid="job-quote-stamp">
          <span className="w-[7px] h-[7px] rounded-full bg-green-pos block" />
          {t('job_quote_accepted_on', { d: fmtDate(quote.decided_at) })}
          {quote.quote_number ? ` · ${quote.quote_number}` : ''}
        </p>
      )}
      <Isle testid="job-quote-lines">
        {lines.length === 0 && !failed && (
          <p className="text-[12.5px] text-ink-muted py-1">{t('ui_loading')}</p>
        )}
        {lines.map((l, i) => (
          <Money key={l.id || i} label={l.description || l.title || '—'}
                 value={fmtEur(l.net_amount ?? l.total_net ?? 0)} />
        ))}
        <Money label={t('job_sum_net')} value={fmtEur(quote.net_total)} strong />
      </Isle>
      <div className="flex gap-2">
        <Btn href={`${apiBase || ''}/api/quotes/${quote.id}/pdf`} external testid="job-quote-pdf">
          <FileText size={14} /> {t('job_quote_pdf')}
        </Btn>
        <Btn onClick={() => navigate(`/quotes/${quote.id}`)} testid="job-quote-open">
          <ExternalLink size={14} /> {t('job_quote_open')}
        </Btn>
      </div>
    </>
  );
}

/** The appointment, and how to move it. Quarter-hour steps, because the API
 *  refuses 16:07 and the grid cannot draw it. */
function ScheduleBody({ job, t, onSaved }) {
  const start = job.scheduled_start ? new Date(job.scheduled_start) : null;
  const end = job.scheduled_end ? new Date(job.scheduled_end) : null;
  const [day, setDay] = useState(dayKey(start || new Date()));
  const [time, setTime] = useState(start ? timeKey(start) : '08:00');
  /* A job over several days: the hours are those of one day, and the last
     day moves along when the first one does. */
  const several = !!(start && end && end - start >= 86400000 && isMultiDay({ start, end }));
  const [minutes, setMinutes] = useState(() => {
    if (!start || !end) return 120;
    const e = several ? blocksOf({ start, end })[0].end : end;
    return Math.max(15, Math.round((e - start) / 60000));
  });
  const [extra, setExtra] = useState(several ? daysOf(start, end) - 1 : 0);
  const [busy, once] = useBusy();
  const from = instantOf(day, time);
  const until = from && new Date(from.getFullYear(), from.getMonth(), from.getDate() + extra,
    from.getHours(), from.getMinutes() + minutes);
  const clashes = useClashes(from, until, job.id);
  const setLast = (v) => {
    const l = instantOf(v, time);
    if (l && from) setExtra(Math.max(0, daysOf(from, l) - 1));
  };
  const chips = [...new Set([...DURATIONS, minutes])].sort((a, b) => a - b);
  /* Booking the work on a job nobody has ordered yet: the date alone does
     not say whether this is the job or a site visit, so the pro says it.
     Ticked, the job moves on to "Terminiert" and can be started. */
  const unordered = job.status === 'lead' || job.status === 'quoted';
  const [ordered, setOrdered] = useState(true);

  const save = () => once(async () => {
    if (!from) { toast.error(t('conv_bad_time')); return; }
    try {
      await api.patch(`/api/jobs/${job.id}/schedule`, {
        scheduled_start: from.toISOString(),
        scheduled_end: until.toISOString(),
        order_confirmed: unordered && ordered,
      });
      toast.success(t('job_sched_saved'));
      await onSaved?.();
    } catch (err) { toast.error(formatError(err)); }
  });

  return (
    <>
      {start && (
        <Isle testid="job-sched-now">
          <Money label={t('job_f_when')} value={fmtWhen(start, end, t)} />
          <Money label={t('job_sched_in')} value={relDay(start, t)} />
        </Isle>
      )}
      <div className="flex gap-2">
        <label className="flex-1 min-w-0">
          <span className="block text-[12px] font-extrabold uppercase tracking-wider
                           text-ink-muted mb-1">{t('conv_day')}</span>
          <input type="date" value={day} onChange={(e) => setDay(e.target.value)}
                 className="input" data-testid="job-sched-day" />
        </label>
        <label className="w-[120px] shrink-0">
          <span className="block text-[12px] font-extrabold uppercase tracking-wider
                           text-ink-muted mb-1">{t('conv_time')}</span>
          <input type="time" step={900} value={time} onChange={(e) => setTime(e.target.value)}
                 className="input" data-testid="job-sched-time" />
        </label>
      </div>
      <label className="block mt-2.5">
        <span className="block text-[12px] font-extrabold uppercase tracking-wider
                         text-ink-muted mb-1">{t('job_sched_last')}</span>
        <input type="date" min={day} value={until ? dayKey(new Date(from.getFullYear(), from.getMonth(), from.getDate() + extra)) : day}
               onChange={(e) => setLast(e.target.value)} className="input" data-testid="job-sched-last" />
      </label>
      <span className="block text-[12px] font-extrabold uppercase tracking-wider
                       text-ink-muted mt-2.5 mb-1.5">{t(extra ? 'job_sched_perday' : 'conv_duration')}</span>
      <div className="flex flex-wrap gap-1.5 mb-2.5">
        {chips.map((m) => (
          <button key={m} type="button" onClick={() => setMinutes(m)} aria-pressed={minutes === m}
                  data-testid={`job-sched-dur-${m}`}
                  className={`min-h-[44px] px-3 rounded-xl border text-[13.5px] font-bold
                              ${minutes === m ? 'border-teal bg-teal text-paper'
                                              : 'border-sm-border bg-paper text-ink'}`}>
            {m < 60 ? `${m} min` : fmtQty(m / 60, 'h', t)}
          </button>
        ))}
      </div>
      <ClashNote list={clashes} t={t} dates={extra > 0} className="mb-2.5" />
      {unordered && (
        <label className="flex items-start gap-2 mb-2.5 text-[13px] text-ink"
               data-testid="job-sched-ordered">
          <input type="checkbox" checked={ordered} onChange={(e) => setOrdered(e.target.checked)}
                 className="mt-0.5 w-4 h-4 accent-teal" />
          <span>{t('pa_sched_ordered')}</span>
        </label>
      )}
      <Btn kind={start ? 'ghost' : 'primary'} onClick={save} disabled={busy}
           testid="job-sched-save">
        {busy ? <Loader2 size={15} className="animate-spin" /> : <CalendarClock size={15} />}
        {start ? t('job_sched_move') : t('job_sched_set')}
      </Btn>
    </>
  );
}

/** What has been booked against the job, and the button that starts it. */
function WorkBody({ job, pl, data, t, state, busy, can, status, onStart, onTimer }) {
  const [now, setNow] = useState(Date.now());
  const [mats, setMats] = useState(false);
  const running = state === 'run';
  useEffect(() => {
    if (!running || !job.started_at) return undefined;
    const i = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(i);
  }, [running, job.started_at]);

  const secs = running && job.started_at
    ? Math.max(0, Math.floor((now - new Date(job.started_at).getTime()) / 1000)) : 0;
  const hhmmss = [Math.floor(secs / 3600), Math.floor((secs % 3600) / 60), secs % 60]
    .map((x) => String(x).padStart(2, '0')).join(':');

  return (
    <>
      {running && (
        <Isle testid="job-work-timer">
          <Money label={t('job_running_since')}
                 value={new Date(job.started_at).toDateString() === new Date().toDateString()
                   ? fmtTime(job.started_at) : fmtDateTime(job.started_at)} />
          <Money label={t('job_elapsed')} value={hhmmss} strong />
        </Isle>
      )}
      {/* The job clock above says how long since work began; this one is
          the stopwatch whose hours go into the job's labour cost. */}
      {running && <JobTimer jobId={job.id} t={t} onChange={onTimer} />}
      <Isle testid="job-work-recorded">
        <Money label={t('job_hours')} value={fmtQty(pl.labour_hours || 0, 'h', t)} />
        <Money label={t('job_material')} value={fmtEur(data?.materials?.actual || 0)} />
        <Money label={t('job_costs_so_far')}
               value={fmtEur((pl.labour_cost_eur || 0) + (pl.materials_actual_eur || 0))} strong />
      </Isle>
      {/* A small job has no material step; what it was calculated with is still
          worth reading before the drive to the merchant. */}
      {data?.quote?.id && (
        <Btn onClick={() => setMats(true)} testid="job-work-materials"><ShoppingCart size={16} />{t('mat_open')}</Btn>
      )}
      {mats && <MaterialListSheet t={t} jobId={job.id} onClose={() => setMats(false)} />}
      {state === 'now' && can && (
        <Btn kind="primary" onClick={onStart} disabled={busy} testid="job-work-start">
          {busy ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
          {t('job_work_start')}
        </Btn>
      )}
      {state === 'now' && !can && <Blocked t={t} status={status} testid="job-work-blocked" />}
      {state === 'wait' && (
        <p className="text-[12.5px] text-ink-faint leading-relaxed">{t('job_work_wait')}</p>
      )}
    </>
  );
}

/** What is missing before the job can be called finished — and the button
 *  that finishes it anyway, because none of it is mandatory. */
function FinishBody({ job, data, t, state, busy, can, status, onFinish }) {
  const photos = (data?.job?.photos || []).length;
  const done = state === 'done';
  return (
    <>
      <Isle testid="job-finish-check">
        <Money label={t('job_finish_photos')} value={String(photos)} />
        <Money label={t('job_finish_signoff')}
               value={job.abnahme_at ? fmtDate(job.abnahme_at) : t('job_step_open')} />
        {job.completed_at && (
          <Money label={t('job_finish_at')}
                 value={fmtDateTime(job.completed_at)} strong />
        )}
      </Isle>
      {!done && state !== 'wait' && !can && (
        <Blocked t={t} status={status} testid="job-finish-blocked" />
      )}
      {!done && state !== 'wait' && can && (
        <>
          <Btn kind="amber" onClick={onFinish} disabled={busy} testid="job-finish-do">
            {busy ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} />}
            {t('job_finish_do')}
          </Btn>
          <p className="text-[12px] text-ink-faint leading-relaxed mt-2">{t('job_finish_help')}</p>
        </>
      )}
      {state === 'wait' && (
        <p className="text-[12.5px] text-ink-faint leading-relaxed">{t('job_finish_wait')}</p>
      )}
    </>
  );
}

/** Why the action is not here. The status control in the page header offers
 *  the moves that *are* legal, so this points at it rather than growing a
 *  second one. */
function Blocked({ t, status, testid }) {
  return (
    <p className="text-[12.5px] leading-relaxed text-ink-soft rounded-[11px] bg-amber/10
                  border border-amber-tint px-3 py-2.5" data-testid={testid}>
      {t('job_action_blocked', { s: statusLabel(status, t) })}
    </p>
  );
}

function BillBody({ job, invoices, t, jobId, navigate }) {
  /* Once the job is billed the button opens that invoice. It opened the
     editor, which with no draft left drew up a fresh "Neue Kundenrechnung"
     for the same work — on a job whose invoice was already paid. */
  const billed = invoices.filter(billsJob);
  const last = billed[billed.length - 1];
  return (
    <>
      <Isle testid="job-bill-basis">
        {invoices.length === 0
          ? (
            <>
              {Number(job.changes_gross) > 0 && (
                <>
                  <Money label={`${t('job_quote_agreed')} (${t('ov_gross')})`} value={fmtEur(job.contract_amount || 0)} />
                  <Money label={`${t('job_changes_gross')} (${t('ov_gross')})`} value={fmtEur(job.changes_gross)} />
                </>
              )}
              <Money label={`${t('job_bill_basis')} (${t('ov_gross')})`} value={fmtEur(jobWorth(job))} strong />
            </>
          )
          : invoices.map((inv) => (
            <Money key={inv.id} label={`${inv.invoice_number || t('myinv_no_number_yet')} · ${t(invoiceWordKey(inv))} (${t('ov_gross')})`}
                   value={fmtEur(inv.gross_total)} />
          ))}
      </Isle>
      {last ? (
        <Btn kind="ghost" testid="job-bill-open"
             onClick={() => navigate(`/my-invoices?q=${encodeURIComponent(last.invoice_number || '')}`)}>
          <Receipt size={15} /> {t('job_bill_open')}
        </Btn>
      ) : (
        <Btn kind="ghost" testid="job-bill-open"
             onClick={() => navigate(`/jobs/${jobId}/invoice`)}>
          <Receipt size={15} /> {t('job_bill_create')}
        </Btn>
      )}
    </>
  );
}

function ShareBody({ job, t }) {
  const url = job.share_token ? `${window.location.origin}/p/${job.share_token}` : null;
  const [copied, setCopied] = useState(false);
  if (!url) return <p className="text-[12.5px] text-ink-faint">{t('job_share_none')}</p>;
  return (
    <>
      <p className="rounded-[10px] border border-ink/15 bg-paper px-2.5 py-2 text-[12px]
                    text-ink-soft break-all mb-2.5 font-mono" data-testid="job-share-url">{url}</p>
      <div className="flex gap-2">
        <Btn testid="job-share-copy" onClick={async () => {
          try {
            await navigator.clipboard.writeText(url);
            setCopied(true); setTimeout(() => setCopied(false), 1500);
          } catch { /* a browser that refuses the clipboard is not an error worth shouting about */ }
        }}>
          <Link2 size={14} /> {copied ? '✓' : t('pm_share_copy')}
        </Btn>
        <Btn href={url} external testid="job-share-open">
          <ExternalLink size={14} /> {t('pm_share_open_public')}
        </Btn>
      </div>
    </>
  );
}
