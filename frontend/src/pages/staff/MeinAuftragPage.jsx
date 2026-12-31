import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Camera, Check, Loader2, Navigation, Phone, Play, Plus } from 'lucide-react';
import { toast } from 'sonner';
import api, { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { newId, sendOrQueue } from '../../offline/queue';
import RunningClock from '../../components/staff/RunningClock';
import TimeForm from '../../components/staff/TimeForm';
import Person from '../../components/staff/Person';
import { jobAddress, routeHref } from '../../utils/maps';
import { fmtDate } from '../../utils/money';
import { dayOf, placeOf } from '../../utils/staff';
import { telHref } from '../../utils/sms';
import { uploadErrorMessage, uploadFile } from '../../utils/upload';

const Card = ({ title, children, testid }) => (
  <section className="rounded-[14px] border border-sm-border bg-paper p-4 mt-3" data-testid={testid}>
    {title && <h2 className="text-[14px] font-bold text-ink mb-2">{title}</h2>}
    {children}
  </section>
);

/**
 * /meine-arbeit/:jobId: one job an employee is assigned to. Where, whom to
 * call, what to do, own time, tasks, notes and photos. A job that is not
 * assigned is a 404 of the server, and shown as such.
 */
export default function MeinAuftragPage() {
  const { jobId } = useParams();
  const { t } = useLang();
  const [job, setJob] = useState(null);
  const [running, setRunning] = useState(null);
  const [err, setErr] = useState(null);            // { text, gone }
  const [adding, setAdding] = useState(false);
  const [starting, setStarting] = useState(false);
  const [actErr, setActErr] = useState('');

  const load = useCallback(async () => {
    try {
      const [a, b] = await Promise.all([api.get(`/api/my-work/jobs/${jobId}`), api.get('/api/my-work/time')]);
      setJob(a.data);
      setRunning(b.data.running);
      setErr(null);
    } catch (e) { setErr({ text: formatError(e), gone: e?.response?.status === 404 }); }
  }, [jobId]);
  useEffect(() => { setJob(null); load(); }, [load]);

  const start = async () => {
    setStarting(true); setActErr('');
    try {
      const { data } = await api.post(`/api/my-work/jobs/${jobId}/timer/start`);
      setRunning(data);
    } catch (e) { setActErr(formatError(e)); } finally { setStarting(false); }
  };

  const back = (
    <Link to="/meine-arbeit" className="inline-flex items-center gap-1.5 min-h-[44px] text-[14px] font-semibold text-teal" data-testid="my-job-back">
      <ArrowLeft size={16} aria-hidden="true" />{t('b5st_my_work')}
    </Link>
  );
  if (!job) {
    return (
      <div className="page-container max-w-2xl py-4 pb-28">
        {back}
        {err ? (
          <div className="rounded-[12px] border border-sm-border bg-paper p-4 mt-3" role="alert" data-testid="my-job-error">
            <p className="text-[14px] text-ink">{err.gone ? t('b5st_job_gone') : err.text}</p>
            {!err.gone && <button type="button" className="btn-secondary mt-3" onClick={load}>{t('ui_retry')}</button>}
          </div>
        ) : (
          <p className="flex items-center gap-2 text-sm text-ink-muted py-6" data-testid="my-job-loading">
            <Loader2 size={16} className="animate-spin" aria-hidden="true" /> {t('loading')}
          </p>
        )}
      </div>
    );
  }

  const here = running && String(running.job_id) === String(job.id);
  const address = jobAddress(placeOf(job));
  const route = routeHref(placeOf(job));
  const big = 'flex-1 min-w-[130px] inline-flex items-center justify-center gap-2 min-h-[48px] rounded-[12px] border border-sm-border bg-paper text-ink font-semibold text-[14px]';
  return (
    <div className="page-container max-w-2xl py-4 pb-28 md:pb-10" data-testid="my-job">
      {back}
      <h1 className="font-headings font-bold text-ink text-xl break-words">{job.title}</h1>
      <p className="text-[13.5px] text-ink-muted break-words">{[job.job_number, job.customer_name].filter(Boolean).join(' · ')}</p>

      {err && <p className="text-[13px] text-red-warn mt-2" role="alert">{err.text}</p>}
      <div className="mt-3">
        {here ? <RunningClock running={running} t={t} onStopped={load} link={false} /> : (
          <button type="button" onClick={start} disabled={starting} className="btn-primary w-full !min-h-[52px]" data-testid="my-timer-start">
            {starting ? <Loader2 size={17} className="animate-spin" aria-hidden="true" /> : <Play size={17} aria-hidden="true" />}{t('b5st_start')}
          </button>
        )}
        {running && !here && <p className="text-[12.5px] text-ink-muted mt-1.5" data-testid="my-timer-other">{t('b5st_other_clock', { title: running.title })}</p>}
        {actErr && <p className="text-[13px] text-red-warn mt-1.5" role="alert">{actErr}</p>}
        {adding ? (
          <Card title={t('b5st_add_time')}>
            <TimeForm t={t} onClose={() => setAdding(false)}
                      onSave={async (body) => {
                        await api.post(`/api/my-work/jobs/${job.id}/time`, { client_id: newId(), ...body });
                        setAdding(false);
                        toast.success(t('b5st_saved'));
                      }} />
          </Card>
        ) : (
          <button type="button" onClick={() => setAdding(true)} data-testid="my-time-add"
                  className="inline-flex items-center gap-1.5 min-h-[44px] text-[13.5px] font-semibold text-teal">
            <Plus size={15} aria-hidden="true" />{t('b5st_add_time')}
          </button>
        )}
      </div>

      <Card testid="my-job-place">
        {address ? <p className="text-[14.5px] text-ink break-words">{address}</p> : <p className="text-[13.5px] text-ink-muted">{t('b5st_no_address')}</p>}
        {job.access_note && <p className="text-[13.5px] text-ink-soft mt-1 whitespace-pre-wrap break-words">{job.access_note}</p>}
        {(route || job.customer_phone) && (
          <div className="flex flex-wrap gap-2 mt-3">
            {route && <a href={route} target="_blank" rel="noreferrer" className={big}><Navigation size={16} aria-hidden="true" />{t('day_route')}</a>}
            {job.customer_phone && (
              <a href={`tel:${telHref(job.customer_phone)}`} className={big} aria-label={`${t('day_call')} ${job.customer_phone}`}>
                <Phone size={16} aria-hidden="true" />{t('day_call')}
              </a>
            )}
          </div>
        )}
        {job.colleagues.length > 0 && (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] mt-3" data-testid="my-colleagues">
            <span className="text-ink-muted">{t('b5st_with')}</span>
            {job.colleagues.map((c) => <Person key={c.id} name={c.name} color={c.color} />)}
          </p>
        )}
      </Card>

      {(job.description || job.notes) && (
        <Card title={t('b5st_what')}>
          {[job.description, job.notes].filter(Boolean).map((x, i) => (
            <p key={i} className="text-[14px] leading-[20px] text-ink-soft whitespace-pre-wrap break-words mt-1 first:mt-0">{x}</p>
          ))}
        </Card>
      )}
      <Tasks job={job} setJob={setJob} t={t} />
      <Notes job={job} setJob={setJob} t={t} />
      <Photos jobId={job.id} t={t} />
    </div>
  );
}

function Tasks({ job, setJob, t }) {
  const [busy, setBusy] = useState(null);
  const [err, setErr] = useState('');
  if (!job.tasks.length) return null;
  const tick = async (x) => {
    setBusy(x.id); setErr('');
    try {
      const { data } = await api.patch(`/api/my-work/jobs/${job.id}/tasks/${x.id}`, { done: !x.done });
      setJob((j) => ({ ...j, tasks: j.tasks.map((y) => (y.id === x.id ? { ...y, done: data.done } : y)) }));
    } catch (e) { setErr(formatError(e)); } finally { setBusy(null); }
  };
  return (
    <Card title={t('b5st_tasks')} testid="my-tasks">
      <ul className="m-0 p-0 list-none">
        {job.tasks.map((x) => (
          <li key={x.id}>
            <button type="button" role="checkbox" aria-checked={x.done} disabled={busy === x.id} onClick={() => tick(x)}
                    className="w-full flex items-center gap-3 min-h-[48px] text-left" data-testid={`my-task-${x.id}`}>
              <span className={`w-6 h-6 rounded-md border-2 grid place-items-center flex-none ${x.done ? 'bg-teal border-teal text-paper' : 'border-sm-border bg-paper'}`} aria-hidden="true">
                {busy === x.id ? <Loader2 size={13} className="animate-spin" /> : x.done && <Check size={15} />}
              </span>
              <span className="min-w-0">
                <span className={`block text-[14.5px] break-words ${x.done ? 'line-through text-ink-muted' : 'text-ink'} ${x.mine ? 'font-semibold' : ''}`}>{x.title}</span>
                {x.description && <span className="block text-[12.5px] text-ink-muted break-words">{x.description}</span>}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {err && <p className="text-[13px] text-red-warn" role="alert">{err}</p>}
    </Card>
  );
}

function Notes({ job, setJob, t }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const add = async (e) => {
    e.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true); setErr('');
    /* The id is chosen here, so a note sent twice after a dead spot is one. */
    const body = { client_id: newId(), text: text.trim(), entry_date: dayOf(new Date()) };
    try {
      const r = await sendOrQueue(api, { url: `/api/my-work/jobs/${job.id}/diary`, body, label: t('b5st_note') });
      const row = r.data || { id: body.client_id, entry_date: body.entry_date, text: body.text };
      setJob((j) => ({ ...j, diary: [row, ...j.diary] }));
      setText('');
      if (r.queued) toast.info(t('b5st_note_queued'));
    } catch (x) { setErr(formatError(x)); } finally { setBusy(false); }
  };
  return (
    <Card title={t('b5st_notes')} testid="my-notes">
      <form onSubmit={add}>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={5000} aria-label={t('b5st_note')}
                  placeholder={t('b5st_note_ph')} className="sm-input w-full !h-auto py-2" data-testid="my-note-text" />
        <button type="submit" className="btn-secondary mt-2" disabled={!text.trim() || busy} data-testid="my-note-save">
          {busy && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('b5st_note_save')}
        </button>
        {err && <p className="text-[13px] text-red-warn mt-1" role="alert">{err}</p>}
      </form>
      <ul className="m-0 p-0 list-none mt-2">
        {job.diary.map((d) => (
          <li key={d.id} className="border-t border-sm-border py-2">
            <p className="text-[12px] text-ink-muted">{[fmtDate(d.entry_date), d.author].filter(Boolean).join(' · ')}</p>
            <p className="text-[14px] text-ink whitespace-pre-wrap break-words">{d.text}</p>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Photos({ jobId, t }) {
  const [photos, setPhotos] = useState(null);
  const [failed, setFailed] = useState(false);
  const [left, setLeft] = useState(0);
  const [err, setErr] = useState('');
  const input = useRef(null);
  const load = useCallback(() => api.get(`/api/my-work/jobs/${jobId}/photos`)
    .then((r) => { setPhotos(r.data.photos); setFailed(false); }).catch(() => setFailed(true)), [jobId]);
  useEffect(() => { load(); }, [load]);

  const pick = async (e) => {
    const files = [...(e.target.files || [])];
    e.target.value = '';                            // the same photo again must fire again
    setErr('');
    for (let i = 0; i < files.length; i += 1) {
      setLeft(files.length - i);
      try {
        const row = await uploadFile(files[i], { jobId, myWork: true });
        setPhotos((p) => [row, ...(p || [])]);
      } catch (x) { setErr(uploadErrorMessage(x, t, t('b5st_photo_failed'))); break; }
    }
    setLeft(0);
  };
  return (
    <Card title={t('b5st_photos')} testid="my-photos">
      <input ref={input} type="file" accept="image/*" multiple className="hidden" onChange={pick} data-testid="my-photo-input" />
      <button type="button" className="btn-secondary" onClick={() => input.current?.click()} disabled={left > 0} data-testid="my-photo-add">
        {left > 0 ? <Loader2 size={15} className="animate-spin" aria-hidden="true" /> : <Camera size={15} aria-hidden="true" />}
        {left > 0 ? t('b5st_photo_left', { n: left }) : t('b5st_photo_add')}
      </button>
      {err && <p className="text-[13px] text-red-warn mt-2" role="alert" data-testid="my-photo-error">{err}</p>}
      {failed && (
        <p className="text-[13px] text-red-warn mt-2" role="alert">{t('b5st_photos_failed')}{' '}
          <button type="button" className="underline font-semibold min-h-[40px]" onClick={load}>{t('ui_retry')}</button></p>
      )}
      {photos && photos.length === 0 && !failed && <p className="text-[13px] text-ink-muted mt-2">{t('b5st_photos_none')}</p>}
      {photos && photos.length > 0 && (
        <div className="grid grid-cols-3 sm:grid-cols-4 gap-2 mt-3">
          {photos.map((p) => (p.url ? (
            <a key={p.id} href={p.url} target="_blank" rel="noreferrer" title={[p.caption, p.by_name].filter(Boolean).join(' · ')}
               className="block aspect-square rounded-[10px] overflow-hidden bg-cream-soft">
              <img src={p.url} alt={p.caption || p.filename || t('b5st_photos')} loading="lazy" className="w-full h-full object-cover" />
            </a>
          ) : (
            <span key={p.id} className="aspect-square rounded-[10px] bg-cream-soft grid place-items-center text-[11px] text-ink-muted p-1 text-center break-all">{p.filename}</span>
          )))}
        </div>
      )}
    </Card>
  );
}
