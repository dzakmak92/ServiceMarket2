import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import api from '../api/client';
import LoadError from '../components/LoadError';
import { useLang } from '../contexts/LangContext';
import useBusy from '../hooks/useBusy';
import useUnsavedGuard from '../hooks/useUnsavedGuard';
import { fmtNum } from '../utils/money';
import { showError } from '../utils/showError';
import { tradeOf } from '../utils/trade';
import { Loader2, AlertCircle, Briefcase, Check, ShieldCheck, Plus, BookOpen, ArrowRight } from 'lucide-react';

const COLUMNS = [
  { key: 'todo', labelKey: 'pm_col_todo' },
  { key: 'doing', labelKey: 'pm_col_doing' },
  { key: 'done', labelKey: 'pm_col_done' },
];

export default function SubContractorPage() {
  const { subToken } = useParams();
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  // Older versions of this page stored a name of their own for "no name".
  const [authorName, setAuthorName] = useState(() => (localStorage.getItem('sub_author_name') || '').replace(/^Sub-contractor$/, ''));
  const [diaryDraft, setDiaryDraft] = useState({ note: '', hours: '' });
  const [posting, once] = useBusy();
  const [moving, onceMove] = useBusy();
  const [problem, setProblem] = useState('');
  const [badHours, setBadHours] = useState(false);
  const [saved, setSaved] = useState([]);
  useUnsavedGuard(!!(diaryDraft.note.trim() || diaryDraft.hours));

  const load = async () => {
    try {
      const { data: d } = await api.get(`/api/pm/public/sub/${subToken}`);
      setData(d);
      setError(null);
    } catch (e) {
      setError(e);
    } finally { setLoading(false); }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subToken]);

  const hoursBox = useRef(null);
  const byColumn = useMemo(() => {
    const out = { todo: [], doing: [], done: [] };
    for (const tk of (data?.tasks || [])) (out[tk.column_key] || out.todo).push(tk);
    for (const k of Object.keys(out)) out[k].sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
    return out;
  }, [data]);

  // Move task forward/back through columns (no DnD on public sub view — touch-friendly tap-to-advance is plenty here)
  const moveTask = (taskId, newCol) => onceMove(async () => {
    try {
      await api.patch(`/api/pm/public/sub/${subToken}/tasks/${taskId}`, { column_key: newCol });
      await load();
    } catch (e) { showError(e, t('generic_error')); }
  });

  const submitDiary = () => once(async () => {
    const note = diaryDraft.note.trim();
    if (!note) return;
    const hours = Number(diaryDraft.hours) || 0;
    const wrong = hoursBox.current?.validity?.badInput || hours < 0 || hours > 24;
    setBadHours(wrong);
    if (wrong) { setProblem(t('pm_sub_hours_bad')); hoursBox.current?.focus(); return; }
    setProblem('');
    try {
      const name = authorName.trim();
      localStorage.setItem('sub_author_name', name);
      await api.post(`/api/pm/public/sub/${subToken}/diary`, { note, hours, author_name: name || null });
      setDiaryDraft({ note: '', hours: '' });
      setSaved((s) => [{ note, hours }, ...s]);
    } catch (e) { setProblem(showError(e, t('generic_error'))); }
  });

  if (loading) return <div className="min-h-screen bg-cream flex items-center justify-center"><Loader2 size={28} className="text-teal animate-spin" /></div>;
  // The server answers 404 for a revoked link; any other failure says nothing about it.
  if (!data && error && error.response?.status !== 404) return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4">
      <LoadError error={error} onRetry={load} className="w-full max-w-md" />
    </div>
  );
  if (!data || error?.response?.status === 404) return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4">
      <div className="card-lg max-w-md text-center">
        <AlertCircle size={32} className="text-red-warn mx-auto mb-2" />
        <h1 className="font-headings font-bold text-ink text-xl">{t('pm_sub_revoked_title')}</h1>
        <p className="text-sm text-ink-muted mt-1">{t('pm_sub_revoked_body')}</p>
        <Link to="/" className="btn-ghost text-xs mt-3 inline-flex">{t('ui_home')}</Link>
      </div>
    </div>
  );

  const business = data.business_name || 'ServiceMarket';
  const trade = tradeOf(data.job_category, data.title);
  const move = 'min-h-[44px] px-3 rounded-[10px] border text-[13px] font-semibold inline-flex items-center gap-1 bg-paper disabled:opacity-60';
  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12" data-testid="pm-sub-page">
      <header className="bg-paper border-b border-sm-border py-3">
        <div className="page-container max-w-5xl flex items-center gap-2 flex-wrap">
          <Briefcase size={18} className="text-teal" />
          <p className="text-sm font-headings font-bold text-ink min-w-0 break-words" data-testid="pm-sub-business">{[business, t('pm_sub_title')].join(' · ')}</p>
          <span className="ml-auto inline-flex items-center gap-1 text-[12px] font-bold text-amber-text">
            <ShieldCheck size={11} /> {t('pm_sub_scoped')}
          </span>
        </div>
      </header>

      <main className="page-container py-6 max-w-5xl space-y-4">
        <div>
          {trade && <p className="text-xs uppercase font-bold text-ink-muted tracking-wider" data-testid="pm-sub-trade">{t(`trade_${trade}`)}</p>}
          <h1 className="text-3xl font-headings font-bold text-ink mt-1">{data.title}</h1>
          <p className="text-sm text-ink-muted mt-1">{data.city || ''}</p>
        </div>

        {/* Author name persist */}
        <div className="card-lg">
          <label htmlFor="sub-author" className="text-xs uppercase font-bold text-ink-muted tracking-wider block mb-1">{t('pm_sub_your_name')}</label>
          <input
            id="sub-author"
            type="text"
            maxLength={60}
            autoComplete="name"
            value={authorName}
            onChange={(e) => setAuthorName(e.target.value)}
            placeholder={t('pm_sub_your_name_ph')}
            className="sm-input text-sm w-full md:w-80"
            data-testid="pm-sub-author"
          />
          <p className="text-[12px] text-ink-muted mt-1">{t('pm_sub_your_name_help')}</p>
        </div>

        {/* Kanban (3-col, tap-to-advance — simpler than DnD on potentially small touch devices) */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3" data-testid="pm-sub-kanban">
          {COLUMNS.map(({ key, labelKey }, idx) => (
            <div key={key} className="card-lg">
              <div className="flex items-center justify-between mb-3">
                <p className="text-xs uppercase font-bold tracking-wider text-ink-muted">{t(labelKey)}</p>
                <span className="text-[12px] font-bold rounded-full px-2 py-0.5 bg-cream-deep text-ink-muted">{byColumn[key].length}</span>
              </div>
              <div className="space-y-2">
                {byColumn[key].length === 0 ? (
                  <p className="text-xs text-ink-muted py-4 text-center">{t('pm_task_empty')}</p>
                ) : byColumn[key].map((tk) => {
                  const nextCol = idx < 2 ? COLUMNS[idx + 1].key : null;
                  const prevCol = idx > 0 ? COLUMNS[idx - 1].key : null;
                  return (
                    <div key={tk.id} className="rounded-[10px] border border-sm-border bg-paper p-2.5">
                      <p className="text-sm text-ink mb-2">{tk.title}</p>
                      <div className="flex flex-wrap items-center gap-2">
                        {prevCol && (
                          <button onClick={() => moveTask(tk.id, prevCol)} disabled={moving} className={`${move} border-sm-border text-ink-soft`} data-testid={`pm-sub-back-${tk.id}`}>← {t(`pm_col_${prevCol}`)}</button>
                        )}
                        {nextCol && (
                          <button onClick={() => moveTask(tk.id, nextCol)} disabled={moving} className={`${move} border-teal text-teal ml-auto`} data-testid={`pm-sub-advance-${tk.id}`}>
                            {t(`pm_col_${nextCol}`)} <ArrowRight size={14} aria-hidden="true" />
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>

        {/* Diary entry */}
        <div className="card-lg" data-testid="pm-sub-diary">
          <div className="flex items-center gap-2 mb-2">
            <BookOpen size={14} className="text-teal" />
            <p className="text-xs uppercase font-bold text-ink-muted tracking-wider">{t('pm_sub_log_time')}</p>
          </div>
          <textarea
            rows={3}
            maxLength={900}
            value={diaryDraft.note}
            aria-label={t('pm_diary_note')}
            onChange={(e) => setDiaryDraft((d) => ({ ...d, note: e.target.value }))}
            placeholder={t('pm_diary_note')}
            className="sm-textarea text-sm w-full"
            data-testid="pm-sub-diary-note"
          />
          <div className="mt-2 flex items-center gap-2 flex-wrap">
            <label className="text-sm text-ink-soft flex items-center gap-2">
              {t('pm_diary_hours')}:
              <input
                ref={hoursBox}
                type="number"
                inputMode="decimal"
                step="0.25"
                min="0"
                max="24"
                aria-invalid={badHours || undefined}
                value={diaryDraft.hours}
                onChange={(e) => setDiaryDraft((d) => ({ ...d, hours: e.target.value }))}
                className={`sm-input text-xs w-24 ${badHours ? '!border-red-warn' : ''}`}
                data-testid="pm-sub-diary-hours"
              />
            </label>
            <button onClick={submitDiary} disabled={posting || !diaryDraft.note.trim()} className="btn-primary !min-h-[44px] ml-auto" data-testid="pm-sub-diary-submit">
              {posting ? <Loader2 size={12} className="animate-spin" /> : <Plus size={12} />} {t('btn_save')}
            </button>
          </div>
          {problem && <p className="text-[14px] text-red-text mt-2" role="alert" data-testid="pm-sub-problem">{problem}</p>}
          {saved.length > 0 && !problem && (
            <div className="mt-3 rounded-[10px] bg-cream-deep px-3 py-2" role="status" data-testid="pm-sub-saved">
              <p className="text-[14px] font-semibold text-ink flex items-start gap-1.5"><Check size={16} className="text-teal flex-none mt-0.5" aria-hidden="true" />{t('pm_sub_saved')}</p>
              <ul className="mt-1 space-y-1">
                {saved.map((s, i) => (
                  <li key={saved.length - i} className="text-[13px] text-ink-soft break-words">
                    {s.hours > 0 && <b>{fmtNum(s.hours, 2)} {t('pm_sub_h')} · </b>}{s.note}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p className="text-[12px] text-ink-muted mt-2">{t('pm_sub_diary_help')}</p>
        </div>

        <p className="text-[12px] text-center text-ink-muted">{t('pm_sub_footer')} <b>{business}</b></p>
      </main>
    </div>
  );
}
