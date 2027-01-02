import React, { useState } from 'react';
import { Link, useOutletContext, useParams } from 'react-router-dom';
import { ArrowLeft, Check, CloudOff, Loader2, Navigation, Phone, Play, Plus } from 'lucide-react';
import { toast } from 'sonner';
import { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import MyPhotos from '../../components/staff/MyPhotos';
import Person from '../../components/staff/Person';
import Stale from '../../components/staff/Stale';
import TimeForm from '../../components/staff/TimeForm';
import { useMyJob, useMyWork } from '../../offline/useMyWork';
import { jobAddress, routeHref } from '../../utils/maps';
import { fmtDate } from '../../utils/money';
import { placeOf } from '../../utils/staff';
import { telHref } from '../../utils/sms';

const Card = ({ title, children, testid }) => (
  <section className="rounded-[16px] border border-sm-border bg-paper p-4 mt-3" data-testid={testid}>
    {title && <h2 className="text-[17px] font-bold text-ink mb-2">{title}</h2>}
    {children}
  </section>
);
const Waits = ({ t }) => (
  <span className="inline-flex items-center gap-1 text-[13px] font-semibold text-amber-text" data-testid="my-waits">
    <CloudOff size={13} aria-hidden="true" />{t('b5wo_waits')}
  </span>
);

/**
 * /meine-arbeit/:jobId: one job an employee is assigned to. Where, whom to
 * call, what to do, tasks, photos and notes; the clock is at the bottom
 * (components/staff/MyWorkShell). A job that is not assigned is a 404 of the
 * server, and shown as such. No prices: the server does not send any.
 */
export default function MeinAuftragPage() {
  const { jobId } = useParams();
  return <Job key={jobId} jobId={jobId} />;
}

function Job({ jobId }) {
  const { t } = useLang();
  const { plan, actions } = useOutletContext();
  const { entries, user } = useMyWork();
  const res = useMyJob(jobId);
  const job = res.data;
  const running = plan.data?.running;

  const back = (
    <Link to="/meine-arbeit" className="inline-flex items-center gap-1.5 min-h-[48px] pr-3 text-[16px] font-semibold text-teal" data-testid="my-job-back">
      <ArrowLeft size={20} aria-hidden="true" />{t('b5st_my_work')}
    </Link>
  );
  if (!job) {
    return (
      <div className="page-container max-w-2xl py-3">
        {back}
        <Stale res={res} t={t} never={t('b5wo_job_never')} testid="my-job" />
      </div>
    );
  }

  const address = jobAddress(placeOf(job));
  const route = routeHref(placeOf(job));
  const big = 'flex-1 min-w-[130px] inline-flex items-center justify-center gap-2 min-h-[56px] rounded-[14px] border-2 border-teal bg-paper text-teal font-bold text-[16px]';
  return (
    <div className="page-container max-w-2xl py-3" data-testid="my-job">
      {back}
      <h1 className="font-headings font-bold text-ink text-[24px] leading-[30px] break-words">{job.title}</h1>
      <p className="text-[15px] text-ink-soft break-words">{[job.job_number, job.customer_name].filter(Boolean).join(' · ')}</p>
      <Stale res={res} t={t} testid="my-job" />

      <Card testid="my-job-place">
        {address ? <p className="text-[16px] text-ink break-words">{address}</p> : <p className="text-[15px] text-ink-soft">{t('b5st_no_address')}</p>}
        {job.access_note && <p className="text-[15px] text-ink mt-1 whitespace-pre-wrap break-words">{job.access_note}</p>}
        {(route || job.customer_phone) && (
          <div className="flex flex-wrap gap-2 mt-3">
            {route && <a href={route} target="_blank" rel="noreferrer" className={big}><Navigation size={19} aria-hidden="true" />{t('day_route')}</a>}
            {job.customer_phone && (
              <a href={`tel:${telHref(job.customer_phone)}`} className={big} aria-label={`${t('day_call')} ${job.customer_phone}`}>
                <Phone size={19} aria-hidden="true" />{t('day_call')}
              </a>
            )}
          </div>
        )}
        {job.colleagues.length > 0 && (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[15px] mt-3" data-testid="my-colleagues">
            <span className="text-ink-soft">{t('b5st_with')}</span>
            {job.colleagues.map((c) => <Person key={c.id} name={c.name} color={c.color} />)}
          </p>
        )}
      </Card>

      {running && running.job_id !== job.id && <Switch job={job} running={running} actions={actions} t={t} />}

      {(job.description || job.notes) && (
        <Card title={t('b5st_what')}>
          {[job.description, job.notes].filter(Boolean).map((x, i) => (
            <p key={i} className="text-[16px] leading-[23px] text-ink whitespace-pre-wrap break-words mt-2 first:mt-0">{x}</p>
          ))}
        </Card>
      )}
      <Tasks job={job} actions={actions} t={t} />
      <Card title={t('b5st_photos')} testid="my-photos">
        <MyPhotos job={job} entries={entries} actions={actions} t={t} />
      </Card>
      <Notes job={job} author={user?.staff?.name || ''} actions={actions} t={t} />
      <AddTime job={job} actions={actions} t={t} />
    </div>
  );
}

/** The clock runs on another job: starting here ends it there. */
function Switch({ job, running, actions, t }) {
  const [err, setErr] = useState('');
  const [busy, once] = useBusy();
  const start = () => once(async () => {
    setErr('');
    try { await actions.start(job); } catch (e) { setErr(formatError(e)); }
  });
  return (
    <Card testid="my-timer-other">
      <p className="text-[15px] text-ink">{t('b5st_other_clock', { title: running.title })}</p>
      <button type="button" onClick={start} disabled={busy} className="btn-secondary w-full mt-2 !min-h-[56px] !text-[16px] !font-bold" data-testid="my-timer-switch">
        <Play size={18} aria-hidden="true" />{t('b5wo_start_here')}
      </button>
      {err && <p className="text-[14px] text-red-text mt-1.5" role="alert">{err}</p>}
    </Card>
  );
}

function Tasks({ job, actions, t }) {
  const [err, setErr] = useState('');
  if (!job.tasks.length) return null;
  const tick = async (x) => {
    setErr('');
    try { await actions.tick(job, x, !x.done); } catch (e) { setErr(formatError(e)); }
  };
  return (
    <Card title={t('b5st_tasks')} testid="my-tasks">
      <ul className="m-0 p-0 list-none divide-y divide-sm-border">
        {job.tasks.map((x) => (
          <li key={x.id}>
            <button type="button" role="checkbox" aria-checked={x.done} onClick={() => tick(x)}
                    className="w-full flex items-center gap-3.5 min-h-[60px] py-2 text-left" data-testid={`my-task-${x.id}`}>
              <span className={`w-9 h-9 rounded-[10px] border-[2.5px] grid place-items-center flex-none ${x.done ? 'bg-teal border-teal text-paper' : 'border-ink-soft bg-paper'}`} aria-hidden="true">
                {x.done && <Check size={24} strokeWidth={3} />}
              </span>
              <span className="min-w-0">
                <span className={`block text-[16px] leading-[21px] break-words ${x.done ? 'line-through text-ink-soft' : 'text-ink'} ${x.mine ? 'font-bold' : ''}`}>{x.title}</span>
                {x.description && <span className="block text-[14px] text-ink-soft break-words">{x.description}</span>}
                {x.waiting && <Waits t={t} />}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {err && <p className="text-[14px] text-red-text" role="alert">{err}</p>}
    </Card>
  );
}

function Notes({ job, author, actions, t }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  useUnsavedGuard(!!text.trim());
  const add = async (e) => {
    e.preventDefault();
    const note = text.trim();
    if (!note || busy) return;
    setBusy(true); setErr('');
    try {
      const r = await actions.note(job, note, author);
      setText('');
      if (r.queued) toast.info(t('b5wo_kept'));
    } catch (x) { setErr(formatError(x)); } finally { setBusy(false); }
  };
  return (
    <Card title={t('b5st_notes')} testid="my-notes">
      <form onSubmit={add}>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={5000} aria-label={t('b5st_note')}
                  placeholder={t('b5st_note_ph')} className="sm-input w-full !h-auto py-3 !text-[16px]" data-testid="my-note-text" />
        <button type="submit" className="btn-secondary w-full mt-2 !min-h-[56px] !text-[16px] !font-bold" disabled={!text.trim() || busy} data-testid="my-note-save">
          {busy && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}{t('b5st_note_save')}
        </button>
        {err && <p className="text-[14px] text-red-text mt-1" role="alert">{err}</p>}
      </form>
      <ul className="m-0 p-0 list-none mt-3">
        {job.diary.map((d) => (
          <li key={d.id} className="border-t border-sm-border py-2.5" data-testid="my-note">
            <p className="text-[13.5px] text-ink-soft">{[fmtDate(d.entry_date), d.author].filter(Boolean).join(' · ')}</p>
            <p className="text-[16px] text-ink whitespace-pre-wrap break-words">{d.text}</p>
            {d.waiting && <Waits t={t} />}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function AddTime({ job, actions, t }) {
  const [open, setOpen] = useState(false);
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} data-testid="my-time-add"
              className="inline-flex items-center gap-2 min-h-[56px] mt-2 text-[16px] font-semibold text-teal">
        <Plus size={19} aria-hidden="true" />{t('b5st_add_time')}
      </button>
    );
  }
  return (
    <Card title={t('b5st_add_time')}>
      <TimeForm t={t} onClose={() => setOpen(false)}
                onSave={async (body) => {
                  const r = await actions.addTime(job, body);
                  setOpen(false);
                  if (r.queued) toast.info(t('b5wo_kept')); else toast.success(t('b5st_saved'));
                }} />
    </Card>
  );
}
