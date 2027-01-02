import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, X, Loader2, Send, Inbox, Star } from 'lucide-react';
import api from '../../api/client';
import LoadError from '../../components/LoadError';
import useBusy from '../../hooks/useBusy';
import { showError } from '../../utils/showError';
import { planText } from '../../utils/planTexts';
import { useLang } from '../../contexts/LangContext';
import { usePlan } from '../../contexts/PlanContext';
import { TermList } from '../../components/billing/PeriodList';
import { fmtEur } from '../../utils/money';
import { isoDe } from '../../utils/periodLogic';
import { eur, paidPlans, SECTION_KEYS, trialBannerKey, usageFor } from '../../utils/planLogic';

/* "Plan wählen" (go-live package P5). The four plans come from the owner
   catalogue (GET /api/plan/catalog: name, price, unit, term, includes and
   excludes as the owner set them; items marked "geplant" never arrive).
   "Plan anfragen" stores a request and tells the platform's admins; an
   admin activates the plan. Nothing is charged here. */

const fmtDate = (v) => (v ? new Date(v).toLocaleDateString('de-AT') : '');

function StatusCard({ plan, t }) {
  let line;
  if (plan.unlimited) line = t('w1t_status_admin');
  else if (plan.status === 'trial') line = t(trialBannerKey(plan.days_left), { days: plan.days_left });
  else if (plan.status === 'ended') line = t('w1t_banner_ended_short');
  else line = t('w1t_status_active', { date: fmtDate(plan.activated_at) });
  const trial = plan.status === 'trial' && !plan.unlimited;
  return (
    <section className="card-lg" data-testid="plan-status">
      <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{t('w1t_current_plan')}</p>
      <p className="font-headings font-bold text-ink text-xl mt-1" data-testid="plan-status-name">{plan.plan_name}</p>
      <p className={`text-sm mt-1 ${plan.status === 'ended' ? 'text-[#7a4a10] font-semibold' : 'text-ink-soft'}`}>{line}</p>
      {plan.status === 'ended' && !plan.unlimited && (
        <p className="text-sm text-ink-soft mt-2">{t('w1t_ended_explain')}</p>
      )}
      {trial && (
        <>
          <p className="text-sm text-ink-soft mt-3">{t('w1t_trial_explain')}</p>
          <ul className="mt-3 grid grid-cols-2 sm:grid-cols-4 gap-2" data-testid="plan-usage-grid">
            {SECTION_KEYS.map((s) => {
              const u = usageFor(plan, s);
              if (!u) return null;
              return (
                <li key={s} className={`rounded-xl border px-3 py-2 ${u.full ? 'border-[#ecd2ad] bg-[#fbeee0]' : 'border-sm-border bg-cream'}`}>
                  <span className="block text-[12px] text-ink-muted">{t(`w1t_sec_${s}`)}</span>
                  <span className="block text-[15px] font-semibold text-ink">{t('w1t_usage_short', { used: u.used, limit: u.limit })}</span>
                </li>
              );
            })}
          </ul>
        </>
      )}
      {plan.held_enquiries > 0 && (
        <p className="mt-4 flex items-start gap-2 text-sm font-semibold text-[#7a4a10]" data-testid="plan-held">
          <Inbox size={16} className="shrink-0 mt-0.5" aria-hidden="true" />
          {t(plan.held_enquiries === 1 ? 'w1t_held_one' : 'w1t_held', { n: plan.held_enquiries })}
        </p>
      )}
    </section>
  );
}

/* The agreed Abo, read-only (package B4-ABO): what the admin recorded for
   this business. Open points are named as open, nothing is assumed. */
export function AboCard({ abo, t }) {
  const line = (k, v, id) => (
    <div className="flex flex-wrap justify-between gap-x-4 py-1.5 text-sm border-t border-sm-border" data-testid={`abo-${id}`}>
      <span className="text-ink-soft">{k}</span><span className="text-ink font-semibold text-right">{v}</span>
    </div>
  );
  const cur = abo.current;
  const over = abo.state === 'ended';
  return (
    <section className="card-lg" data-testid="plan-abo">
      <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{t('b4a_abo_title')}</p>
      <p className="font-headings font-bold text-ink text-xl mt-1" data-testid="abo-state">
        {t(`b4a_abo_${abo.state}`, { a: isoDe(abo.starts_on), b: isoDe(abo.ends_on) })}
      </p>
      <div className="mt-3">
        {cur && line(t('b4a_abo_plan'), cur.plan_name, 'plan')}
        {cur && line(t('b4a_price_month'), `${fmtEur(cur.price_month)} ${t(abo.small_business ? 'b4a_no_vat' : 'b4a_plus_vat')}`, 'price')}
        {cur && line(t('rsw_f_billing'), t(`billing_${cur.billing}`), 'billing')}
        {line(t('b4a_abo_start'), isoDe(abo.starts_on), 'start')}
        {line(t('b4a_abo_min'), abo.min_term_end
          ? t('b4a_abo_min_v', { n: abo.min_term_months, d: isoDe(abo.min_term_end) }) : t('b4a_abo_min_none'), 'min')}
        {line(t('b4a_abo_notice'), abo.notice_months == null ? t('b4a_open_value')
          : t(abo.notice_months === 0 ? 'b4a_abo_monthly' : 'b4a_abo_notice_v', { n: abo.notice_months }), 'notice')}
        {abo.cancelled_on && line(t('b4a_abo_cancelled_on'), isoDe(abo.cancelled_on), 'cancelled')}
        {abo.ends_on ? line(t('b4a_abo_ends_on'), isoDe(abo.ends_on), 'ends')
          : line(t('b4a_abo_earliest'), abo.earliest_end ? isoDe(abo.earliest_end) : t('b4a_open_value'), 'earliest')}
      </div>
      {abo.terms.length > 1 && (
        <div className="mt-3">
          <b className="block text-sm font-semibold text-ink mb-1">{t('b4a_history')}</b>
          <TermList terms={abo.terms} t={t} testid="abo-terms" />
        </div>
      )}
      <p className="text-xs text-ink-muted mt-3">{t(over ? 'b4a_abo_foot_ended' : 'b4a_abo_foot')}</p>
    </section>
  );
}

function PlanCard({ item, current, requested, busy, onRequest, smallBusiness, t, lang }) {
  const price = eur(item.price);
  const tx = (x) => planText(x, lang);
  return (
    <article className={`card-lg flex flex-col ${current ? 'ring-2 ring-teal' : ''}`} data-testid={`plan-card-${item.key}`}>
      <div className="flex items-start justify-between gap-2">
        <h2 className="font-headings font-bold text-ink text-lg">{item.name}</h2>
        {current ? (
          <span className="tag t-ok text-[12px] font-semibold rounded-full px-2 py-0.5 bg-[#e3f1e6] text-green-text"
                data-testid={`plan-current-${item.key}`}>{t('w1t_current_marker')}</span>
        ) : item.recommended ? (
          <span className="inline-flex items-center gap-1 text-[12px] font-semibold text-teal-deep">
            <Star size={12} aria-hidden="true" />{t('w1t_recommended')}
          </span>
        ) : null}
      </div>
      {price && (
        <p className="mt-2" data-testid={`plan-price-${item.key}`}>
          <span className="font-headings font-bold text-2xl text-ink">{price}</span>
          <span className="text-sm text-ink-soft"> {[!smallBusiness && t('w1t_net'), tx(item.unit)].filter(Boolean).join(' · ')}</span>
          <span className="block text-xs text-ink-muted">{t(smallBusiness ? 'b4a_no_vat' : 'w1t_plus_vat')}</span>
        </p>
      )}
      {item.term && <p className="text-sm text-ink-soft mt-1">{tx(item.term)}</p>}
      {item.includes?.length > 0 && (
        <ul className="mt-4 space-y-1.5 text-sm text-ink">
          {item.includes.map((x) => (
            <li key={x} className="flex items-start gap-2">
              <Check size={15} className="text-green-pos shrink-0 mt-0.5" aria-label={t('w1t_included')} />
              <span>{tx(x)}</span>
            </li>
          ))}
        </ul>
      )}
      {item.excludes?.length > 0 && (
        <ul className="mt-3 space-y-1.5 text-sm text-ink-muted">
          {item.excludes.map((x) => (
            <li key={x} className="flex items-start gap-2">
              <X size={15} className="shrink-0 mt-0.5" aria-label={t('w1t_not_included')} />
              <span>{tx(x)}</span>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-auto pt-5">
        {requested ? (
          <p className="text-sm font-semibold text-green-text flex items-center gap-1.5" data-testid={`plan-requested-${item.key}`}>
            <Check size={15} aria-hidden="true" />{t('w1t_request_sent_short')}
          </p>
        ) : !current && (
          <button type="button" className="btn-primary w-full justify-center" disabled={busy}
                  onClick={() => onRequest(item.key)} data-testid={`plan-request-${item.key}`}>
            {busy ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} aria-hidden="true" />}
            {t('w1t_request_plan')}
          </button>
        )}
      </div>
    </article>
  );
}

export default function PlanPage() {
  const { t, lang } = useLang();
  const { plan, loading: planLoading, error: planError, refresh } = usePlan();
  const [items, setItems] = useState(null);
  const [small, setSmall] = useState(false);
  const [abo, setAbo] = useState(null);
  const [error, setError] = useState(null);
  const [, once] = useBusy();
  const [busy, setBusy] = useState(null);
  const [sendError, setSendError] = useState('');

  const load = useCallback(async () => {
    setError(null);
    try {
      const { data } = await api.get('/api/plan/catalog');
      setItems(paidPlans(data.plans));
      setSmall(!!data.small_business);
      const r = await api.get('/api/plan/abo');
      setAbo(r.data.abo);
    } catch (e) {
      setError(e);
    }
  }, []);

  useEffect(() => { load(); refresh(); }, [load, refresh]);

  const request = (key) => once(async () => {
    setBusy(key); setSendError('');
    try {
      await api.post('/api/plan/request', { plan: key });
      await refresh();
    } catch (e) {
      setSendError(showError(e, t('w1t_request_error')));
    } finally { setBusy(null); }
  });

  const open = plan?.open_request;
  const currentKey = plan?.status === 'active' ? plan.plan : null;

  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12" data-testid="plan-page">
      <div className="page-container py-6 max-w-5xl">
        <h1 className="text-3xl font-headings font-bold text-ink">{t('w1t_choose_plan')}</h1>
        <p className="text-sm text-ink-soft mt-1">{t('w1t_page_lead')}</p>

        {(error || (planError && !plan)) && (
          <div className="mt-5" data-testid="plan-error">
            <LoadError error={error || planError} title={t('w1t_load_error')} onRetry={() => { load(); refresh(); }} />
          </div>
        )}

        {plan ? (
          <div className="mt-5"><StatusCard plan={plan} t={t} /></div>
        ) : planLoading && (
          <div className="mt-5 card-lg flex items-center gap-2 text-sm text-ink-muted"><Loader2 size={16} className="animate-spin" />{t('w1t_loading')}</div>
        )}

        {abo && <div className="mt-4"><AboCard abo={abo} t={t} /></div>}

        {open && (
          <div className="mt-4 card-lg text-sm text-ink flex items-start gap-2" role="status" data-testid="plan-request-sent">
            <Send size={16} className="text-teal shrink-0 mt-0.5" aria-hidden="true" />
            <span>{t('w1t_request_sent', { plan: open.plan_name, date: fmtDate(open.created_at) })}</span>
          </div>
        )}
        {sendError && <p className="mt-3 text-sm text-red-warn" role="alert">{sendError}</p>}

        {items === null && !error ? (
          <div className="mt-6 flex items-center gap-2 text-sm text-ink-muted"><Loader2 size={16} className="animate-spin" />{t('w1t_loading')}</div>
        ) : items && items.length > 0 ? (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {items.map((item) => (
              <PlanCard key={item.key} item={item} t={t} lang={lang} smallBusiness={small}
                        current={currentKey === item.key}
                        requested={open?.plan === item.key}
                        busy={busy === item.key}
                        onRequest={request} />
            ))}
          </div>
        ) : items && (
          <p className="mt-6 text-sm text-ink-muted">{t('w1t_no_plans')}</p>
        )}

        <p className="mt-6 text-xs text-ink-muted">
          {t('w1t_page_foot')}{' '}
          <Link to="/settings?tab=privacy" className="underline">{t('w1t_export_link')}</Link>
        </p>
      </div>
    </div>
  );
}
