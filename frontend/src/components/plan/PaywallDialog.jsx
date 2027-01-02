import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Lock, X, ArrowRight } from 'lucide-react';
import { useLang } from '../../contexts/LangContext';
import { usePlan } from '../../contexts/PlanContext';
import useIsBoss from '../../hooks/useIsBoss';
import useSheetModal from '../../hooks/useSheetModal';
import { joinNames, paywallKey, planNamesFor, requiredTitleKey, shouldShowPaywall } from '../../utils/planLogic';

/* The dialog for a 402 from the plan gate (api/client.js fires
   'sm:paywall'): the trial's limit for a section, a feature the plan does
   not include, or a read-only account after the trial. It explains, and
   links to the plan page. Closed, the same refusal stays quiet for ten
   minutes so a page saving in the background does not reopen it; the next
   press of a button does. */
export default function PaywallDialog() {
  const { t } = useLang();
  const { plan } = usePlan();
  const boss = useIsBoss();
  const [refusal, setRefusal] = useState(null);
  const dismissed = useRef({});
  const closeRef = useRef(null);

  const tapped = useRef(0);
  useEffect(() => {
    const press = (e) => {
      if (e.target?.closest?.('button, [type="submit"], [role="button"]')) tapped.current = Date.now();
    };
    // `submit` too: Enter in a field presses no button.
    const sent = () => { tapped.current = Date.now(); };
    window.addEventListener('click', press, true);
    window.addEventListener('submit', sent, true);
    return () => {
      window.removeEventListener('click', press, true);
      window.removeEventListener('submit', sent, true);
    };
  }, []);

  useEffect(() => {
    const h = (e) => {
      const r = e.detail;
      if (shouldShowPaywall(r, dismissed.current, Date.now(), undefined, tapped.current)) setRefusal(r);
    };
    window.addEventListener('sm:paywall', h);
    return () => window.removeEventListener('sm:paywall', h);
  }, []);

  const close = useCallback(() => {
    if (refusal) dismissed.current[paywallKey(refusal)] = Date.now();
    setRefusal(null);
  }, [refusal]);

  const { panel } = useSheetModal(!!refusal, close, { initialFocus: closeRef });
  /* It speaks about the page it came up on. */
  const { pathname } = useLocation();
  useEffect(() => { setRefusal(null); }, [pathname]);

  if (!refusal) return null;

  let title;
  let text;
  if (refusal.code === 'plan_limit') {
    const section = t(`w1t_sec_${refusal.section}`);
    title = t('w1t_pw_limit_title');
    text = t('w1t_pw_limit_text', { limit: refusal.limit ?? 10, section });
  } else if (refusal.code === 'plan_feature') {
    const names = planNamesFor(plan, refusal.feature);
    title = t('w1t_pw_feature_title', { feature: t(`w1t_feat_${refusal.feature}`) });
    text = names.length
      ? t('w1t_pw_feature_text', { plans: joinNames(names, t('w1t_or')) })
      : (refusal.detail || t('w1t_pw_feature_text_generic'));
  } else {
    title = t(requiredTitleKey(refusal, plan));
    text = t('w1t_pw_required_text');
  }

  return (
    <div className="fixed inset-0 z-[80] bg-black/40 flex items-end sm:items-center justify-center p-4"
         onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }} data-testid="paywall-dialog">
      <div ref={panel} role="dialog" aria-modal="true" aria-labelledby="paywall-title"
           className="w-full max-w-md rounded-2xl bg-paper shadow-xl border border-sm-border p-5">
        <div className="flex items-start gap-3">
          <span className="w-10 h-10 rounded-xl bg-[#fbeee0] text-[#7a4a10] grid place-items-center shrink-0" aria-hidden="true">
            <Lock size={20} />
          </span>
          <div className="flex-1 min-w-0">
            <h2 id="paywall-title" className="font-headings font-semibold text-[18px] leading-6 text-ink">{title}</h2>
            <p className="text-[14px] leading-5 text-ink-soft mt-1.5" data-testid="paywall-text">{text}</p>
            {!boss && <p className="text-[14px] leading-5 text-ink-soft mt-1.5">{t('b5st_plan_owner')}</p>}
          </div>
          <button type="button" ref={closeRef} onClick={close} className="tap-44 p-1 rounded-lg text-ink-muted hover:text-ink"
                  aria-label={t('btn_close')} data-testid="paywall-close">
            <X size={18} />
          </button>
        </div>
        <div className="mt-5 flex flex-wrap gap-2 justify-end">
          <button type="button" onClick={close} className="btn-ghost">{t('w1t_pw_later')}</button>
          {boss && (
            <Link to="/billing" onClick={close} className="btn-primary" data-testid="paywall-plan-link">
              {t('w1t_choose_plan')} <ArrowRight size={15} aria-hidden="true" />
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
