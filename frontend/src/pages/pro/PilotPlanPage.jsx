import React from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, FileText, Calculator, FolderKanban, BarChart2 } from 'lucide-react';
import { useLang } from '../../contexts/LangContext';

/**
 * The plan page while there is no billing rail.
 *
 * It replaces BillingPage, which called sixteen /api/billing/* paths that the
 * API does not mount: every button answered 404, and an account created
 * minutes earlier was told its "3-month Explorer phase has ended". This page
 * says only what is true: every feature is on, and pilot businesses are
 * billed by invoice as agreed. No price is shown because none is decided.
 *
 * BillingPage.jsx stays in the tree for when Stripe Checkout and its webhook
 * exist; switch the /billing route back and set PILOT=false in utils/tier.js.
 */
const INCLUDED = [
  { icon: Calculator, key: 'plan_pilot_inc_quotes', to: '/quotes' },
  { icon: FileText, key: 'plan_pilot_inc_invoices', to: '/my-invoices' },
  { icon: FolderKanban, key: 'plan_pilot_inc_projects', to: '/projects' },
  { icon: BarChart2, key: 'plan_pilot_inc_tax', to: '/tax' },
];

export default function PilotPlanPage() {
  const { t } = useLang();
  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12">
      <div className="page-container py-6 max-w-2xl">
        <h1 className="text-3xl font-headings font-bold text-ink">{t('plan_pilot_title')}</h1>

        <div className="card-lg mt-5" data-testid="pilot-plan-card">
          <p className="font-headings font-bold text-ink text-xl">{t('plan_pilot_name')}</p>
          <p className="text-sm text-ink-muted mt-1">{t('plan_pilot_lead')}</p>

          <ul className="mt-5 space-y-2.5">
            {INCLUDED.map(({ icon: Icon, key, to }) => (
              <li key={key}>
                <Link to={to} className="flex items-center gap-3 text-sm text-ink hover:text-teal">
                  <Icon size={18} className="text-teal shrink-0" aria-hidden="true" />
                  <span className="flex-1">{t(key)}</span>
                  <CheckCircle2 size={16} className="text-green-pos shrink-0" aria-label={t('plan_pilot_included')} />
                </Link>
              </li>
            ))}
          </ul>

          <div className="mt-6 pt-4 border-t border-sm-border text-sm text-ink-soft space-y-2">
            <p>{t('plan_pilot_billing')}</p>
            <p>{t('plan_pilot_no_debit')}</p>
          </div>
        </div>
      </div>
    </div>
  );
}
