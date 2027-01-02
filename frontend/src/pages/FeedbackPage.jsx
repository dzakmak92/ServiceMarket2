import React, { useState, useEffect, useCallback, useRef } from 'react';
import api from '../api/client';
import LoadError from '../components/LoadError';
import useBusy from '../hooks/useBusy';
import useUnsavedGuard from '../hooks/useUnsavedGuard';
import { focusFirstError, showError } from '../utils/showError';
import { fmtDate, fmtDateTime } from '../utils/money';
import { useAuth } from '../contexts/AuthContext';
import { useLang } from '../contexts/LangContext';
import { useNavigate } from 'react-router-dom';
import { MessageSquare, Lightbulb, AlertOctagon, AlertTriangle, CheckCircle, Loader2, ChevronDown, ChevronUp } from 'lucide-react';
import ScrollSnapTabStrip, { SwipeableTabPanel } from '../components/ScrollSnapTabStrip';

// Labels are translation keys: this page went live with the Postgres port of
// /api/feedback, and it is a German-first product.
const KINDS = [
  { v: 'feedback', label: 'ops_fb_kind_feedback', icon: MessageSquare, accent: '#2d6a7f', hint: 'ops_fb_hint_feedback' },
  { v: 'feature', label: 'ops_fb_kind_feature', icon: Lightbulb, accent: '#f5a623', hint: 'ops_fb_hint_feature' },
  { v: 'issue', label: 'ops_fb_kind_issue', icon: AlertOctagon, accent: '#c0392b', hint: 'ops_fb_hint_issue' },
];

const STATUS_META = {
  open:         { label: 'ops_fb_status_open', color: 'bg-amber/15 text-amber-deep' },
  in_progress:  { label: 'ops_fb_status_in_progress', color: 'bg-teal/15 text-teal' },
  resolved:     { label: 'ops_fb_status_resolved', color: 'bg-green-pos/15 text-green-text' },
  closed:       { label: 'ops_fb_status_closed', color: 'bg-cream-deep text-ink-muted' },
};

function StatusPill({ status }) {
  const { t } = useLang();
  const m = STATUS_META[status] || STATUS_META.open;
  return <span className={`text-[12px] uppercase tracking-wider font-bold px-2 py-0.5 rounded-full ${m.color}`}>{t(m.label)}</span>;
}

export default function FeedbackPage() {
  const { user } = useAuth();
  const { t } = useLang();
  const navigate = useNavigate();
  const [tab, setTab] = useState('submit');
  const [kind, setKind] = useState('feedback');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [rating, setRating] = useState(0);
  const [busy, once] = useBusy();
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [tried, setTried] = useState(false);
  const [failed, setFailed] = useState(null);
  const form = useRef(null);
  useUnsavedGuard(!!(subject.trim() || message.trim()));
  // Trimmed, as the API checks them: three spaces are not a subject.
  const badSubject = subject.trim().length < 3;
  const badMessage = message.trim().length < 5;
  const [submissions, setSubmissions] = useState([]);
  const [loadingMine, setLoadingMine] = useState(false);
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    if (!user) navigate('/auth?next=/feedback');
  }, [user, navigate]);

  const loadMine = useCallback(() => {
    setLoadingMine(true);
    setFailed(null);
    api.get('/api/feedback/mine')
      .then((r) => setSubmissions(r.data.items || []))
      .catch(setFailed)
      .finally(() => setLoadingMine(false));
  }, []);

  useEffect(() => {
    if (tab === 'mine') loadMine();
  }, [tab, loadMine]);

  const submit = (e) => {
    e?.preventDefault();
    setNotice('');
    setTried(true);
    if (badSubject || badMessage) {
      setError(t('ops_fb_too_short'));
      focusFirstError(form);
      return;
    }
    once(send);
  };
  const send = async () => {
    setError('');
    try {
      await api.post('/api/feedback', {
        kind, subject, message,
        ...(kind === 'feedback' && rating > 0 ? { rating } : {}),
      });
      setNotice(t('feedback_thanks'));
      setSubject('');
      setMessage('');
      setRating(0);
      setTried(false);
      setTab('mine');
      window.scrollTo(0, 0);
    } catch (err) {
      setError(showError(err, err?.response && t('err_submit_failed')));
    }
  };

  if (!user) return null;
  const activeMeta = KINDS.find(k => k.v === kind);
  const ActiveIcon = activeMeta?.icon || MessageSquare;

  return (
    <div className="min-h-screen bg-cream pt-8 pb-24 px-4">
      <div className="max-w-3xl mx-auto">
        <div className="mb-6">
          <h1 className="font-headings font-bold text-4xl text-ink mb-1">{t('fb_title')}</h1>
          <p className="text-ink-muted">{t('fb_subtitle')}</p>
        </div>

        {/* Tabs */}
        <ScrollSnapTabStrip
          tabs={[
            { key: 'submit', label: t('ops_fb_tab_submit') },
            { key: 'mine', label: t('ops_fb_tab_mine') },
          ]}
          activeKey={tab}
          onChange={(k) => { setTab(k); setNotice(''); }}
          testidPrefix="feedback-tab"
          variant="underline"
          className="mb-5"
        />

        {notice && (
          <div className="mb-4 px-4 py-2.5 bg-green-pos/15 text-green-text text-sm font-semibold rounded-lg" role="status" data-testid="feedback-notice">{notice}</div>
        )}

        <SwipeableTabPanel tabKeys={['submit', 'mine']} activeKey={tab} onChange={setTab}>

        {tab === 'submit' ? (
          <form ref={form} noValidate onSubmit={submit} className="bg-paper border border-sm-border rounded-2xl p-6 space-y-5" data-testid="feedback-submit-form">
            {/* Kind selector */}
            <div>
              <p className="text-[12px] font-bold uppercase tracking-wider text-ink-muted mb-2">{t('fb_about')}</p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                {KINDS.map(({ v, label, icon: Icon, accent }) => (
                  <button
                    type="button"
                    key={v}
                    onClick={() => setKind(v)}
                    className={`flex items-center gap-2 px-3 py-2.5 rounded-lg border transition-all text-left
                      ${kind === v ? 'border-teal bg-teal/5' : 'border-sm-border hover:bg-cream-soft'}`}
                    data-testid={`feedback-kind-${v}`}
                  >
                    <span className="w-8 h-8 rounded-lg flex items-center justify-center text-paper flex-shrink-0" style={{ background: accent }}>
                      <Icon size={14} />
                    </span>
                    <span className="text-sm font-bold text-ink">{t(label)}</span>
                  </button>
                ))}
              </div>
              <p className="text-xs text-ink-muted mt-2 flex items-start gap-2">
                <ActiveIcon size={12} className="mt-0.5 flex-shrink-0" /> {activeMeta && t(activeMeta.hint)}
              </p>
            </div>

            {/* Rating (only for general feedback) */}
            {kind === 'feedback' && (
              <div>
                <p className="text-[12px] font-bold uppercase tracking-wider text-ink-muted mb-1">{t('fb_rating')} <span className="text-ink-muted">{t('fb_optional')}</span></p>
                <div className="flex gap-1">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button
                      key={n}
                      type="button"
                      onClick={() => setRating(n === rating ? 0 : n)}
                      aria-label={`${n}/5`} aria-pressed={n <= rating}
                      className={`w-11 h-11 text-2xl transition-all ${n <= rating ? 'text-amber' : 'text-cream-deep hover:text-amber/50'}`}
                      data-testid={`feedback-rate-${n}`}
                    >★</button>
                  ))}
                </div>
              </div>
            )}

            {/* Subject */}
            <div>
              <label className="text-[12px] font-bold uppercase tracking-wider text-ink-muted block mb-1" htmlFor="fb-subject">{t('fb_subject')}</label>
              <input
                id="fb-subject" aria-invalid={tried && badSubject}
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder={t('fb_subject_ph')}
                maxLength={140}
                required
                className="w-full px-3 py-2 rounded-lg border border-sm-border focus:outline-none focus:ring-2 focus:ring-teal text-sm aria-[invalid=true]:border-red-warn"
                data-testid="feedback-subject"
              />
            </div>

            {/* Message */}
            <div>
              <label className="text-[12px] font-bold uppercase tracking-wider text-ink-muted block mb-1" htmlFor="fb-message">{t('fb_message')}</label>
              <textarea
                id="fb-message" aria-invalid={tried && badMessage}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                rows={6}
                placeholder={t('fb_message_ph')}
                maxLength={4000}
                required
                className="w-full px-3 py-2 rounded-lg border border-sm-border focus:outline-none focus:ring-2 focus:ring-teal text-sm aria-[invalid=true]:border-red-warn"
                data-testid="feedback-message"
              />
              <p className="text-xs text-ink-muted mt-1 text-right">{message.length}/4000</p>
            </div>

            {/* Beside the button that was pressed, and until the next try. */}
            {error && (
              <p className="text-sm text-red-warn flex items-start gap-2" role="alert" data-testid="feedback-error">
                <AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden="true" /> {error}
              </p>
            )}
            <button
              type="submit"
              disabled={busy}
              className="w-full px-4 py-2.5 rounded-lg bg-teal text-paper font-bold disabled:opacity-50 hover:bg-teal/90 transition-colors"
              data-testid="feedback-submit-btn"
            >
              {busy ? t('ops_fb_sending') : t('ops_fb_send')}
            </button>
          </form>
        ) : (
          <div className="bg-paper border border-sm-border rounded-2xl p-4" data-testid="feedback-mine-list">
            {loadingMine ? (
              <div className="flex items-center justify-center py-12"><Loader2 size={20} className="text-teal animate-spin" /></div>
            ) : failed ? (
              <LoadError error={failed} onRetry={loadMine} />
            ) : submissions.length === 0 ? (
              <div className="text-center py-12 text-ink-muted">
                <MessageSquare size={32} className="mx-auto mb-2 opacity-50" />
                {t('feedback_none_yet')}
              </div>
            ) : (
              <ul className="divide-y divide-sm-border">
                {submissions.map((i) => {
                  const isSupport = i.entry_kind === 'support';
                  const Icon = isSupport ? AlertTriangle : (KINDS.find(k => k.v === i.kind)?.icon || MessageSquare);
                  const accent = isSupport ? '#c0392b' : (KINDS.find(k => k.v === i.kind)?.accent || '#2d6a7f');
                  const isExpanded = expandedId === i.id;
                  return (
                    <li key={i.id} className="py-3 flex items-start gap-3" data-testid={`mine-row-${i.id}`}>
                      <span className="w-8 h-8 rounded-lg flex items-center justify-center text-paper flex-shrink-0" style={{ background: accent }}>
                        <Icon size={14} />
                      </span>
                      <button
                        type="button"
                        onClick={() => setExpandedId(isExpanded ? null : i.id)}
                        className="min-w-0 flex-1 text-left hover:bg-cream-soft/50 -mx-2 px-2 py-1 rounded-md transition-colors"
                        data-testid={`mine-row-toggle-${i.id}`}
                      >
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-ink text-sm">{i.subject}</span>
                          <StatusPill status={i.status} />
                          <span className="text-[12px] uppercase tracking-wider font-bold text-ink-muted">
                            {t((KINDS.find(k => k.v === i.kind) || KINDS[0]).label)}
                          </span>
                          <span className="ml-auto text-ink-muted">
                            {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                          </span>
                        </div>
                        <p className="text-xs text-ink-muted mt-0.5">
                          {fmtDateTime(i.created_at)}
                          {i.job_title && ` · Job: ${i.job_title}`}
                        </p>
                        {!isExpanded && (
                          <p className="text-sm text-ink-soft mt-1 line-clamp-1">{i.message}</p>
                        )}
                        {isExpanded && (
                          <div className="mt-3 space-y-3" data-testid={`mine-row-expanded-${i.id}`}>
                            <div>
                              <p className="text-[12px] uppercase tracking-wider font-bold text-ink-muted mb-1">{t('fb_your_message')}</p>
                              <p className="text-sm text-ink whitespace-pre-wrap">{i.message}</p>
                            </div>
                            {isSupport && (
                              <div className="grid grid-cols-2 gap-3 text-xs">
                                <div>
                                  <p className="text-[12px] uppercase tracking-wider font-bold text-ink-muted">{t('fb_category')}</p>
                                  <p className="text-ink capitalize">{(i.category || '').replace('_', ' ')}</p>
                                </div>
                                <div>
                                  <p className="text-[12px] uppercase tracking-wider font-bold text-ink-muted">{t('fb_submitted')}</p>
                                  <p className="text-ink">{fmtDateTime(i.created_at)}</p>
                                </div>
                                {i.resolved_at && (
                                  <div>
                                    <p className="text-[12px] uppercase tracking-wider font-bold text-ink-muted">{t('fb_resolved_at')}</p>
                                    <p className="text-ink">{fmtDate(i.resolved_at)}</p>
                                  </div>
                                )}
                                {i.job_title && (
                                  <div>
                                    <p className="text-[12px] uppercase tracking-wider font-bold text-ink-muted">{t('fb_related_job')}</p>
                                    <p className="text-ink truncate">{i.job_title}</p>
                                  </div>
                                )}
                              </div>
                            )}
                            {!isSupport && i.rating && (
                              <div>
                                <p className="text-[12px] uppercase tracking-wider font-bold text-ink-muted">{t('fb_your_rating')}</p>
                                <p className="text-amber text-base">{'★'.repeat(i.rating)}{'☆'.repeat(5 - i.rating)}</p>
                              </div>
                            )}
                            {i.admin_response && (
                              <div className="bg-teal/5 border-l-2 border-teal pl-3 py-2 text-sm text-ink rounded-r-lg">
                                <p className="text-[12px] uppercase tracking-wider font-bold text-teal mb-0.5">{t('fb_response')}</p>
                                {i.admin_response}
                              </div>
                            )}
                          </div>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        )}
        </SwipeableTabPanel>
      </div>
    </div>
  );
}
