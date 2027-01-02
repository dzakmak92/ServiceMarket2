import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { Camera, Loader2, Sparkles, X } from 'lucide-react';
import api, { formatError } from '../../../api/client';
import { useLang } from '../../../contexts/LangContext';
import useIsBoss from '../../../hooks/useIsBoss';
import useSheetModal from '../../../hooks/useSheetModal';
import { restoreDraft } from '../../../utils/calcDrafts';
import { shrinkPhoto, uploadFile, MAX_UPLOAD_BYTES } from '../../../utils/upload';
import { Btn } from '../../../pages/pro/arbeit/ui';
import { draftPath, formProblem } from './aiQuoteLogic';

/**
 * "KI-Entwurf": a first calculation from a description and up to four
 * photos. The button is there only when the server says the feature is on
 * for this business (GET /api/ai-quote); a failed read shows nothing, like
 * the feature being off.
 *
 * `params` is the calculator's query string (job, customer, into …), kept
 * when the new draft opens.
 */
export default function AiQuoteButton({ jobId = null, customer = null, params = '', className = '' }) {
  const { t } = useLang();
  const [st, setSt] = useState(null);
  const [open, setOpen] = useState(false);
  const boss = useIsBoss();
  useEffect(() => {
    let live = true;
    api.get('/api/ai-quote').then(({ data }) => { if (live) setSt(data); }).catch(() => {});
    return () => { live = false; };
  }, []);
  // Only the owner decides that data may leave; office staff use it after that.
  if (!st?.enabled || (!st.agreed && !boss)) return null;
  return (
    <>
      <Btn type="button" onClick={() => setOpen(true)} className={`justify-center ${className}`} data-testid="ai-quote-open">
        <Sparkles size={16} aria-hidden="true" />{t('b5ai_button')}
      </Btn>
      {open && (
        <AiQuoteDialog st={st} setSt={setSt} jobId={jobId} customer={customer} params={params}
                       onClose={() => setOpen(false)} />
      )}
    </>
  );
}

function AiQuoteDialog({ st, setSt, jobId, customer, params, onClose }) {
  const { t, lang } = useLang();
  const navigate = useNavigate();
  const boss = useIsBoss();
  const [text, setText] = useState('');
  const [photos, setPhotos] = useState([]);          // [{ file, small, url }]
  const [keep, setKeep] = useState(false);
  const [busy, setBusy] = useState('');              // '', 'consent', 'photos', 'draft'
  const [error, setError] = useState('');
  const [none, setNone] = useState(null);            // an answer without a position
  const fileRef = useRef(null);
  /* Closing while the answer is on its way would lose it: the request is
     counted and the draft made, so the window stays until it is in. */
  const done = () => { if (busy !== 'draft') onClose(); };
  const { panel, dialogProps, close } = useSheetModal(true, done, { label: t('b5ai_title'), typed: true });

  const urls = useRef([]);
  useEffect(() => () => urls.current.forEach((u) => URL.revokeObjectURL(u)), []);

  const agree = async () => {
    setBusy('consent'); setError('');
    try {
      await api.post('/api/ai-quote/consent', { version: st.consent_version });
      setSt({ ...st, agreed: true });
    } catch (e) { setError(formatError(e)); } finally { setBusy(''); }
  };
  const withdraw = async () => {
    setBusy('consent'); setError('');
    try {
      await api.delete('/api/ai-quote/consent');
      setSt({ ...st, agreed: false });
      toast(t('b5ai_withdrawn'));
      onClose();
    } catch (e) { setError(formatError(e)); setBusy(''); }
  };

  const addPhotos = async (files) => {
    const list = [...(files || [])];
    if (fileRef.current) fileRef.current.value = '';
    if (!list.length) return;
    setError('');
    if (photos.length + list.length > st.max_photos) { setError(t('b5ai_too_many_photos', { n: st.max_photos })); return; }
    setBusy('photos');
    const out = [];
    for (const file of list) {
      try {
        const small = await shrinkPhoto(file);
        const url = URL.createObjectURL(small);
        urls.current.push(url);
        out.push({ file, small, url });
      } catch { setError(t('b5ai_photo_unreadable')); }
    }
    setPhotos((p) => [...p, ...out]);
    setBusy('');
  };

  const send = async () => {
    const problem = formProblem(text, photos, st);
    if (problem) {
      setError(t(problem, { n: problem === 'b5ai_too_many_photos' ? st.max_photos : st.max_text }));
      return;
    }
    if (photos.reduce((n, p) => n + p.small.size, 0) > MAX_UPLOAD_BYTES) { setError(t('b5ai_photos_too_big')); return; }
    setBusy('draft'); setError(''); setNone(null);
    try {
      const fd = new FormData();
      fd.append('text', text.trim());
      fd.append('lang', lang);
      if (jobId) fd.append('job_id', jobId);
      if (customer?.id) fd.append('customer_id', customer.id);
      photos.forEach((p) => fd.append('photos', p.small));
      const { data } = await api.post('/api/ai-quote/draft', fd, { headers: { 'Content-Type': 'multipart/form-data' } });
      setSt({ ...st, used: data.used });
      if (jobId && keep && photos.length) {
        /* The user's own choice; a photo that does not arrive is said, the
           draft is there either way. */
        const res = await Promise.allSettled(photos.map((p) => uploadFile(p.file, { kind: 'job_photo', jobId })));
        if (res.some((r) => r.status === 'rejected')) toast.error(t('b5ai_photos_not_kept'));
      }
      if (!data.entry) { setNone(data); setBusy(''); return; }
      const c = customer && !customer.fromJob ? { id: customer.id, name: customer.name,
        company_name: customer.company_name, postal_code: customer.postal_code, city: customer.city } : null;
      const entry = { ...data.entry, payload: { ...data.entry.payload, customer: c } };
      restoreDraft(entry);
      onClose();
      navigate(draftPath(entry, params));
    } catch (e) {
      const code = e?.response?.data?.detail?.code;
      if (code === 'consent') setSt({ ...st, agreed: false });
      setError(formatError(e));
      setBusy('');
    }
  };

  const left = Math.max(0, st.limit - st.used);
  return (
    <div className="fixed inset-0 z-[60] bg-ink/40 flex items-end md:items-center justify-center"
         {...dialogProps} onClick={close} data-testid="ai-quote-dialog">
      <div ref={panel} onClick={(e) => e.stopPropagation()}
           className="w-full max-w-lg bg-cream rounded-t-[22px] md:rounded-[22px] p-4
                      pb-[calc(16px+env(safe-area-inset-bottom))] grid gap-3 max-h-[88vh] overflow-y-auto">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="font-headings font-bold text-[17px] text-ink">{t('b5ai_title')}</p>
            <p className="text-[13px] text-ink-muted">{t(st.agreed ? 'b5ai_intro' : 'b5ai_consent_intro')}</p>
          </div>
          <button type="button" onClick={close} disabled={busy === 'draft'} aria-label={t('ui_close')}
                  className="w-11 h-11 -mr-2 -mt-1 shrink-0 rounded-xl grid place-items-center text-ink-muted disabled:opacity-40">
            <X size={18} />
          </button>
        </div>

        {!st.agreed ? (
          <Consent busy={busy === 'consent'} onAgree={agree} onClose={onClose} t={t} />
        ) : (
          <>
            <label className="grid gap-1">
              <span className="text-[12.5px] font-semibold text-ink">{t('b5ai_text_label')}</span>
              <textarea value={text} rows={5} maxLength={st.max_text} disabled={busy === 'draft'}
                        onChange={(e) => setText(e.target.value)} placeholder={t('b5ai_text_ph')}
                        data-testid="ai-quote-text"
                        className="w-full rounded-xl border border-sm-border bg-paper px-3 py-2 text-[16px] text-ink
                                   placeholder:text-ink-muted focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-teal/30" />
              <span className="text-[12px] text-ink-muted">{t('b5ai_text_hint')}</span>
            </label>

            <div className="grid gap-2">
              <div className="flex flex-wrap items-center gap-2">
                {photos.map((p, i) => (
                  <span key={p.url} className="relative">
                    <img src={p.url} alt={t('b5ai_photo_n', { n: i + 1 })}
                         className="w-[72px] h-[72px] rounded-xl object-cover border border-sm-border" />
                    <button type="button" disabled={!!busy} aria-label={t('b5ai_photo_remove', { n: i + 1 })}
                            onClick={() => setPhotos((x) => x.filter((_, j) => j !== i))}
                            className="absolute -right-2 -top-2 w-8 h-8 rounded-full bg-paper border border-sm-border grid place-items-center text-ink">
                      <X size={14} />
                    </button>
                  </span>
                ))}
                {photos.length < st.max_photos && (
                  <button type="button" disabled={!!busy} onClick={() => fileRef.current?.click()} data-testid="ai-quote-photo"
                          className="h-[72px] min-w-[72px] px-3 rounded-xl border border-dashed border-ink-faint bg-paper
                                     grid place-items-center gap-0.5 text-[12px] font-semibold text-ink disabled:opacity-50">
                    {busy === 'photos' ? <Loader2 size={18} className="animate-spin" /> : <Camera size={18} aria-hidden="true" />}
                    {t('b5ai_photo_add')}
                  </button>
                )}
                <input ref={fileRef} type="file" accept="image/*" multiple className="hidden"
                       onChange={(e) => addPhotos(e.target.files)} data-testid="ai-quote-file" />
              </div>
              <p className="text-[12px] text-ink-muted">{t('b5ai_photo_hint', { n: st.max_photos })}</p>
              {jobId && photos.length > 0 && (
                <label className="flex items-start gap-2 text-[13px] text-ink cursor-pointer">
                  <input type="checkbox" checked={keep} disabled={busy === 'draft'} onChange={(e) => setKeep(e.target.checked)}
                         data-testid="ai-quote-keep" className="mt-0.5 h-4 w-4 accent-teal" />
                  {t('b5ai_photo_keep')}
                </label>
              )}
            </div>

            {none && (
              <div className="rounded-xl border border-sm-border bg-paper px-3 py-2.5 text-[13px] text-ink" data-testid="ai-quote-none">
                <p className="font-semibold">{t('b5ai_none')}</p>
                <p className="text-ink-muted">{t('b5ai_none_hint')}</p>
                <AiNotes t={t} questions={none.questions} notes={none.notes} />
              </div>
            )}
            {busy === 'draft' && (
              <p className="flex items-center gap-2 text-[13px] text-ink-muted" role="status" data-testid="ai-quote-busy">
                <Loader2 size={15} className="animate-spin shrink-0" aria-hidden="true" />{t('b5ai_busy')}
              </p>
            )}
            {error && <p className="text-[13px] font-semibold text-red-warn" role="alert" data-testid="ai-quote-error">{error}</p>}
            <button type="button" onClick={send} disabled={!!busy || left === 0} data-testid="ai-quote-send"
                    className="min-h-[46px] rounded-xl bg-teal text-paper font-bold text-[14.5px] disabled:opacity-50">
              {t('b5ai_send')}
            </button>
            <p className="text-[12px] text-ink-muted" data-testid="ai-quote-left">
              {left ? t('b5ai_left', { n: left, max: st.limit }) : t('b5ai_left_none', { max: st.limit })}
              {' · '}
              {boss && (<button type="button" onClick={withdraw} disabled={!!busy} data-testid="ai-quote-withdraw"
                      className="underline min-h-[32px]">{t('b5ai_withdraw')}</button>)}
            </p>
          </>
        )}
        {!st.agreed && error && <p className="text-[13px] font-semibold text-red-warn" role="alert">{error}</p>}
      </div>
    </div>
  );
}

/* What goes to the provider and what does not, before the first use. A
   changed text needs a new CONSENT_VERSION in backend/services/ai_quote.py. */
function Consent({ busy, onAgree, onClose, t }) {
  const list = (title, keys) => (
    <div>
      <p className="text-[13px] font-semibold text-ink">{t(title)}</p>
      <ul className="mt-1 grid gap-1 list-disc pl-5 text-[13px] text-ink">
        {keys.map((k) => <li key={k}>{t(k)}</li>)}
      </ul>
    </div>
  );
  return (
    <div className="grid gap-3" data-testid="ai-quote-consent">
      <div className="rounded-xl border border-sm-border bg-paper p-3 grid gap-3">
        <p className="text-[13px] text-ink">{t('b5ai_consent_who')}</p>
        {list('b5ai_consent_sent', ['b5ai_consent_sent_text', 'b5ai_consent_sent_photos', 'b5ai_consent_sent_catalogue'])}
        {list('b5ai_consent_not', ['b5ai_consent_not_customer', 'b5ai_consent_not_meta', 'b5ai_consent_not_price'])}
        <p className="text-[13px] text-ink">{t('b5ai_consent_filter')}</p>
        <p className="text-[13px] text-ink-muted">{t('b5ai_consent_stored')}</p>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <button type="button" onClick={onClose} className="min-h-[46px] rounded-xl border border-sm-border bg-paper text-[14px] font-bold text-ink">
          {t('b5ai_consent_no')}
        </button>
        <button type="button" onClick={onAgree} disabled={busy} data-testid="ai-quote-agree"
                className="min-h-[46px] rounded-xl bg-teal text-paper text-[14px] font-bold disabled:opacity-50">
          {busy ? <Loader2 size={16} className="animate-spin mx-auto" /> : t('b5ai_consent_yes')}
        </button>
      </div>
    </div>
  );
}

/** What is missing, and the work the catalogue has no position for. */
export function AiNotes({ t, questions = [], notes = [] }) {
  const part = (title, rows, testid) => rows.length > 0 && (
    <div className="mt-2" data-testid={testid}>
      <p className="text-[12.5px] font-semibold text-ink">{t(title)}</p>
      <ul className="mt-0.5 grid gap-0.5 list-disc pl-5 text-[13px] text-ink break-words">
        {rows.map((r) => <li key={r}>{r}</li>)}
      </ul>
    </div>
  );
  return (
    <>
      {part('b5ai_questions', questions, 'ai-questions')}
      {part('b5ai_notes', notes, 'ai-notes')}
    </>
  );
}
