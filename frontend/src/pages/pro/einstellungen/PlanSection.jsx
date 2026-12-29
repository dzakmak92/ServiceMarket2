import React from 'react';
import { Link } from 'react-router-dom';
import { AppWindow, ArrowRight, CreditCard } from 'lucide-react';
import { planLabel, PILOT } from '../../../utils/tier';
import { SetBox, LINE } from './ui';

/**
 * Abo & Paket: the package card and the Anfragen-Rechner card, which used
 * to sit in the left column. One honest line, driven by plan_tier and PILOT:
 * it used to read "Explorer Aktiv" here while /billing said "Standard", and a
 * non-premium account was shown a per-contact fee total from the old
 * marketplace. No price: none is decided.
 */
export default function PlanSection({ t, proProfile, showRechner }) {
  const plan = planLabel(proProfile?.plan_tier, t);
  return (
    <div className="space-y-4">
      <SetBox title={t('pro_plan_current')} testid="settings-plan-card">
        <div className="flex flex-wrap items-center gap-4">
          <span className="w-[52px] h-[52px] rounded-xl bg-[#d9e7eb] text-teal-deep grid place-items-center shrink-0" aria-hidden="true">
            <CreditCard size={24} />
          </span>
          <div className="flex-1 min-w-[180px]">
            <p className="font-headings font-semibold text-[19px] leading-6 text-ink">{plan}</p>
            <p className="text-[13px] leading-[18px] text-ink-muted mt-0.5">
              {PILOT ? t('plan_pilot_lead') : `${plan} ${t('billing_active')}`}
            </p>
          </div>
          <Link to="/billing" className="btn-ghost" data-testid="settings-manage-billing">
            {t('pa_plan_view')} <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      </SetBox>

      {/* Anfragen-Rechner: the price calculator for the business's own website. */}
      {showRechner && (
        <SetBox title={t('rch_settings_card_title')} testid="settings-rechner-card">
          <div className="flex flex-wrap items-center gap-4">
            <span className="w-[52px] h-[52px] rounded-xl grid place-items-center shrink-0 text-teal-deep"
                  style={{ background: '#f7ead2', border: `1px solid ${LINE}` }} aria-hidden="true">
              <AppWindow size={24} />
            </span>
            <p className="flex-1 min-w-[180px] text-[14px] leading-5 text-ink">{t('rch_settings_card_text')}</p>
            <Link to="/settings/anfragen-rechner" className="btn-primary" data-testid="settings-open-rechner">
              {t('rch_settings_card_open')} <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </SetBox>
      )}
    </div>
  );
}
