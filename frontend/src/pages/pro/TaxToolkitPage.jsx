import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import api, { apiBase } from '../../api/client';
import NumberField from '../../components/NumberField';
import { useLang } from '../../contexts/LangContext';
import PlanUsage from '../../components/plan/PlanUsage';
import {
  TrendingUp, Banknote, Hourglass, Calculator, FileSpreadsheet, FileDown,
  Receipt, Car, Loader2, AlertCircle, FileText, Upload, Calendar, Coins, Eye, Lock,
} from 'lucide-react';
import ScrollSnapTabStrip, { SwipeableTabPanel } from '../../components/ScrollSnapTabStrip';
import { dayKey } from '../../utils/schedule';
import LoadError from '../../components/LoadError';
import useLoad from '../../hooks/useLoad';
import useBusy from '../../hooks/useBusy';
import useUnsavedGuard from '../../hooks/useUnsavedGuard';
import { showError } from '../../utils/showError';
import { treatmentLabel } from './taxLabels';
import { toast } from 'sonner';
import { fmtEur, fmtEur0, fmtDate, fmtPct, fmtQty } from '../../utils/money';
import { uploadFile, uploadErrorMessage } from '../../utils/upload';
import KleinLimitCard from '../../components/tax/KleinLimitCard';
import DatevExportCard from '../../components/tax/DatevExportCard';
import FibuAtCard from '../../components/tax/FibuAtCard';
import PeriodLocksCard, { usePeriodLocks } from '../../components/tax/PeriodLocksCard';
import AccountantExportCard from '../../components/tax/AccountantExportCard';
import { ExpenseHistoryPanel, DeletedExpensesCard, HistoryToggle } from '../../components/tax/ExpenseHistory';
import { rowLock } from '../../utils/periodLocks';
import { downloadFile } from '../../utils/downloadFile';

const TABS = [
  { key: 'dashboard', icon: TrendingUp, labelKey: 'tax_tab_dashboard' },
  { key: 'ustva', icon: Calculator, labelKey: 'tax_tab_ustva' },
  { key: 'eur', icon: FileSpreadsheet, labelKey: 'tax_tab_eur' },
  { key: 'mileage', icon: Car, labelKey: 'tax_tab_mileage' },
  { key: 'svs', icon: Coins, labelKey: 'tax_tab_svs' },
  { key: 'receipts', icon: Receipt, labelKey: 'tax_tab_receipts' },
  { key: 'reports', icon: FileDown, labelKey: 'tax_tab_reports' },
];

/* A fixed window around the current calendar year — next year (for a return
   filed early), this one, and the seven behind it, which is how long § 132 BAO
   makes you keep the records.

   The list used to be built from the *selected* year: picking 2025 rebuilt the
   options as 2026/2025/2024/2023, so each choice moved the window under the
   pro's feet. Two picks backwards and the current year was no longer offered
   at all, with no way back to it short of reloading the page. */
const YEAR_OPTIONS = (() => {
  const now = new Date().getFullYear();
  return Array.from({ length: 9 }, (_, i) => now + 1 - i);
})();

/** A CSV through the signed-in client: a refusal is said on this page, not as
 *  raw JSON in a new tab. */
function CsvButton({ path, name, children, testid }) {
  const [busy, once] = useBusy();
  const get = () => once(async () => {
    const err = await downloadFile(path, name);
    if (err) showError(err);
  });
  return (
    <button type="button" onClick={get} disabled={busy}
            className="btn-ghost text-xs inline-flex" data-testid={testid}>
      {busy ? <Loader2 size={12} className="animate-spin" /> : <FileDown size={12} />} {children}
    </button>
  );
}

export default function TaxToolkitPage() {
  const { t } = useLang();
  /* Tab and year live in the address, so a reload or the way back from an
     invoice returns to the same place. */
  const [params, setParams] = useSearchParams();
  const wantedTab = params.get('tab');
  const wantedYear = parseInt(params.get('year'), 10);
  const year = YEAR_OPTIONS.includes(wantedYear) ? wantedYear : new Date().getFullYear();
  const put = (k, v) => setParams((p) => { const n = new URLSearchParams(p); n.set(k, v); return n; }, { replace: true });
  const setYear = (y) => put('year', String(y));
  const typing = useRef(false);  // an expense is being typed in the Belege tab
  const setTab = (k) => {
    if (k === tab) return;
    if (typing.current && !window.confirm(t('sh_discard'))) return;
    typing.current = false;
    put('tab', k);
  };
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [needsToolkit, setNeedsToolkit] = useState(false);
  /* Which country's screens apply. A German business was shown the Austrian
     ones — UVA deadlines, an SVS bill, "AT-konform". */
  const [country, setCountry] = useState('AT');
  const isDE = country === 'DE';
  // SVS and the income-tax tariff here are Austrian; Germany has neither.
  const tabs = useMemo(() => TABS.filter((x) => !(isDE && x.key === 'svs')), [isDE]);
  const tab = tabs.some((x) => x.key === wantedTab) ? wantedTab : 'dashboard';

  useEffect(() => {
    api.get('/api/tax/dashboard?year=' + year)
      .then((r) => { setError(null); if (r?.data?.country) setCountry(r.data.country); })
      .catch((e) => {
        if (e?.response?.status === 402) setNeedsToolkit(true);
        else setError(e);
      });
  }, [year, attempt]);

  if (needsToolkit) {
    return (
      <div className="min-h-screen bg-cream pb-24 md:pb-12">
        <div className="page-container py-10 max-w-2xl text-center">
          <Calculator size={48} className="mx-auto text-teal mb-3" />
          <h1 className="text-3xl font-headings font-bold text-ink">{t('tax_needs_toolkit_title')}</h1>
          <p className="text-ink-muted mt-2 mb-6">{t('tax_needs_toolkit_body')}</p>
          <Link to="/billing" className="btn-primary inline-flex">{t('tax_get_toolkit_btn')}</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12">
      <div className="page-container py-8 max-w-5xl">
        <div className="flex items-center justify-between gap-3 mb-6 flex-wrap">
          <div className="flex items-center gap-3">
            <Calculator size={26} className="text-teal" />
            <div>
              <h1 className="text-3xl font-headings font-bold text-ink">{t('tax_title')}</h1>
              <p className="text-ink-muted text-sm">{t(isDE ? 'tax_subtitle_de' : 'tax_subtitle')}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-xs text-ink-muted" htmlFor="tax-year">{t('tax_year')}:</label>
            <select
              id="tax-year"
              value={year}
              onChange={(e) => setYear(parseInt(e.target.value, 10))}
              className="sm-select text-sm"
              data-testid="tax-year-select"
            >
              {YEAR_OPTIONS.map((y) => <option key={y} value={y}>{y}</option>)}
            </select>
          </div>
        </div>

        {/* Tab strip — horizontally scrollable on mobile with scroll-snap */}
        <ScrollSnapTabStrip
          tabs={tabs.map(({ key, labelKey }) => ({
            key, label: t(isDE && key === 'ustva' ? 'tax_tab_ustva_de' : labelKey) }))}
          activeKey={tab}
          onChange={setTab}
          testidPrefix="tax-tab"
          variant="pills"
          className="mb-5"
        />

        <SwipeableTabPanel tabKeys={tabs.map((t2) => t2.key)} activeKey={tab} onChange={setTab}>
          {error ? <LoadError error={error} onRetry={() => setAttempt((a) => a + 1)} /> : (<>
          {tab === 'dashboard' && <DashboardTab year={year} t={t} />}
          {tab === 'ustva' && <UstvaTab year={year} t={t} isDE={isDE} />}
          {tab === 'eur' && <EurTab year={year} t={t} />}
          {tab === 'mileage' && <MileageTab year={year} t={t} />}
          {tab === 'svs' && !isDE && <SvsTab year={year} t={t} />}
          {tab === 'receipts' && <ReceiptsTab year={year} t={t} isDE={isDE} onTyping={(v) => { typing.current = v; }} />}
          {tab === 'reports' && <ReportsTab year={year} t={t} isDE={isDE} />}
          </>)}
        </SwipeableTabPanel>
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────
// Dashboard
// ──────────────────────────────────────────────
function DashboardTab({ year, t }) {
  const { data, error, reload } = useLoad(() => api.get(`/api/tax/dashboard?year=${year}`).then((r) => r.data), [year]);
  if (!data && error) return <LoadError error={error} onRetry={reload} />;
  if (!data) return <div className="flex justify-center py-10"><Loader2 size={24} className="text-teal animate-spin" /></div>;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3" data-testid="tax-dashboard-grid">
        <Tile icon={TrendingUp} colour="text-teal" label={t('tax_gross_suffix', { l: t('tax_tile_revenue') })} value={fmtEur(data.revenue_brutto)} />
        <Tile icon={Banknote} colour="text-amber" label={t('tax_gross_suffix', { l: t('tax_tile_outstanding') })} value={fmtEur(data.outstanding_brutto)} />
        <Tile icon={Hourglass} colour="text-ink" label={t('tax_gross_suffix', { l: t('tax_tile_expenses') })} value={fmtEur(data.expenses_brutto)} />
        <Tile icon={Coins} colour="text-green-text" label={t('tax_net_suffix', { l: t('tax_tile_profit') })} value={fmtEur(data.profit_eur)} />
      </div>
      <div className="card-lg">
        <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('tax_card_ustva_current')}</p>
        <p className="text-3xl font-headings font-bold text-ink">{fmtEur(data.ust_due_this_quarter)}</p>
        <p className="text-sm text-ink-muted mt-1">
          {t('tax_card_ustva_current_help').replace('{q}', data.current_quarter || `Q${Math.ceil((new Date().getMonth() + 1) / 3)}`)}
          {data.is_kleinunternehmer && <span className="ml-2 text-amber-text font-semibold">· {t('tax_kleinunternehmer_pill')}</span>}
        </p>
        <p className="text-xs text-ink-muted mt-1" data-testid="tax-dashboard-basis">{t('w1b_uva_soll')}</p>
      </div>
      {data.is_kleinunternehmer && <KleinLimitCard year={year} t={t} />}
      <div className="card-lg text-sm text-ink-soft">
        <p>{t('tax_disclaimer')}</p>
      </div>
      <div className="flex justify-end">
        <CsvButton path={`/api/tax/exports/datev.csv?year=${year}`} name={`EXTF_Buchungsstapel_${year}.csv`}
                   testid="tax-dashboard-datev-btn">DATEV {year}</CsvButton>
      </div>
    </div>
  );
}

function Tile({ icon: Icon, colour, label, value }) {
  return (
    <div className="card-lg p-4" data-testid={`tax-tile-${label}`}>
      <div className="flex items-center gap-2 mb-1">
        <Icon size={14} className={colour} />
        <p className="text-xs uppercase tracking-wider font-bold text-ink-muted">{label}</p>
      </div>
      <p className="text-xl font-headings font-bold text-ink">{value}</p>
    </div>
  );
}

// ──────────────────────────────────────────────
// USt-VA
// ──────────────────────────────────────────────
function UstvaTab({ year, t, isDE }) {
  const [quarter, setQuarter] = useState(1);
  /* The endpoint takes `quarter` as an int. This sent the string "Q1", which
     FastAPI rejected with a 422 — and the `.catch(() => {})` swallowed it, so
     the statutory filing view showed four buttons and a spinner that never
     stopped, with nothing on screen to say anything had gone wrong. */
  const { data, error, reload } = useLoad(
    () => api.get(`/api/tax/ust-va?year=${year}&quarter=${quarter}`).then((r) => r.data), [year, quarter]);
  return (
    <div className="space-y-4">
      <div className="flex gap-1.5 flex-wrap">
        {[1, 2, 3, 4].map((q) => (
          <button
            key={q}
            onClick={() => setQuarter(q)}
            className={`px-3 py-1.5 rounded-[8px] text-xs font-semibold min-h-[44px]
              ${quarter === q ? 'bg-teal text-paper' : 'bg-cream-soft text-ink-soft'}`}
            data-testid={`tax-ustva-q-Q${q}`}
            aria-pressed={quarter === q}
          >Q{q}</button>
        ))}
      </div>
      {/* The return is computed from invoices by their issue date
          (Soll-Versteuerung). A business taxed on payments received would
          read a wrong Zahllast here, so the basis is stated up front. */}
      <p className="text-sm text-ink-soft" data-testid="tax-ustva-basis">{t('w1b_uva_soll')}</p>
      {error && !data ? <LoadError error={error} onRetry={reload} /> : !data ? <Loader2 size={20} className="text-teal animate-spin" /> : (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {/* output_net / output_vat / payable — the names the endpoint
                returns. `net`, `vat` and `brutto` are not on it, so all three
                tiles read € 0,00 even once the request succeeded. `payable`
                is what the pro actually owes: output VAT less input VAT. */}
            <Tile icon={TrendingUp} colour="text-teal" label={t('tax_net')}
                  value={fmtEur(data.output_net)} />
            <Tile icon={Calculator} colour="text-amber" label={t('tax_vat')}
                  value={fmtEur(data.output_vat)} />
            <Tile icon={Banknote} colour="text-ink" label={t('tax_payable')}
                  value={fmtEur(data.payable)} />
          </div>
          {isDE && <UstvaKennzahlen data={data} t={t} />}
          {/* Austria: computed on the server from § 21 Abs. 1 UStG 1994, like
              the German date inside the Kennzahlen card. */}
          {!isDE && data.deadline && (
            <p className="text-xs text-ink-muted" data-testid="tax-uva-deadline">
              {t('tax_deadline_due_line', { date: fmtDate(data.deadline) })}
            </p>
          )}
          <div className="card-lg">
            <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('tax_ustva_buckets')}</p>
            <div className="overflow-x-auto -mx-1">
            <table className="w-full text-sm md:min-w-[340px] stack-table">
              <thead className="text-xs uppercase text-ink-muted">
                <tr><th className="text-left">{t('tax_rate')}</th><th className="text-right">{t('tax_net')}</th><th className="text-right">{t('tax_vat')}</th><th className="text-right">{t('tax_brutto')}</th></tr>
              </thead>
              <tbody>
                {(data.by_rate || []).map((b, i) => (
                  <tr key={`${b.vat_rate}-${b.treatment}-${i}`} className="border-t border-sm-border">
                    <td className="py-2" data-label={t('tax_rate')}>{treatmentLabel(t, b.treatment, b.vat_rate)}</td>
                    <td className="text-right" data-label={t('tax_net')}>{fmtEur(b.net)}</td>
                    <td className="text-right" data-label={t('tax_vat')}>{fmtEur(b.vat)}</td>
                    <td className="text-right font-semibold" data-label={t('tax_brutto')}>
                      {fmtEur(b.gross)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          </div>
          <CsvButton path={`/api/tax/exports/revenue.csv?year=${year}&quarter=${quarter}`} name={`revenue-${year}.csv`}
                     testid="tax-ustva-export-csv">{t('tax_export_revenue_csv')}</CsvButton>
        </>
      )}
    </div>
  );
}

/* The German return by Kennzahl, as it is typed into ELSTER. The bases go in
   whole euros, the tax with cents — both are shown so neither has to be
   worked out on the form. */
function UstvaKennzahlen({ data, t }) {
  const kz = data.kennzahlen || [];
  return (
    <div className="card-lg" data-testid="tax-ustva-kennzahlen">
      <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('tax_de_kz_title')}</p>
      {data.filing_required === false && (
        <p className="text-sm text-amber-text mb-2">{t('tax_de_klein_no_filing')}</p>
      )}
      <div className="overflow-x-auto -mx-1">
        <table className="w-full text-sm md:min-w-[340px] stack-table">
          <thead className="text-xs uppercase text-ink-muted">
            <tr>
              <th className="text-left">{t('tax_de_kz')}</th>
              <th className="text-left">{t('description')}</th>
              <th className="text-right">{t('tax_de_kz_base')}</th>
              <th className="text-right">{t('tax_vat')}</th>
            </tr>
          </thead>
          <tbody>
            {kz.map((k) => (
              <tr key={k.kz} className="border-t border-sm-border" data-testid={`tax-kz-${k.kz}`}>
                <td className="py-2 font-mono font-bold" data-label={t('tax_de_kz')}>
                  {k.kz}{k.tax_kz ? ` / ${k.tax_kz}` : ''}
                </td>
                <td className="text-ink-soft" data-label={t('description')}>{k.label}</td>
                <td className="text-right" data-label={t('tax_de_kz_base')}>
                  {k.base_whole_eur != null ? `${fmtQty(k.base_whole_eur, '', null, 0)} €` : '—'}
                </td>
                <td className="text-right font-semibold" data-label={t('tax_vat')}>
                  {k.tax != null ? fmtEur(k.tax) : '—'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {Number(data.unassigned_zero_rated_net) !== 0 && (
        <p className="text-xs text-ink-muted mt-2">
          {t('tax_de_kz_unassigned', { amount: fmtEur(data.unassigned_zero_rated_net) })}
        </p>
      )}
      {data.deadline && (
        <p className="text-xs text-ink-muted mt-2">
          {t('tax_de_deadline_line', { date: fmtDate(data.deadline) })}
        </p>
      )}
      <p className="text-xs text-ink-muted mt-2">{t('tax_de_kz_note')}</p>
    </div>
  );
}

// ──────────────────────────────────────────────
// EÜR (annual P&L)
// ──────────────────────────────────────────────
function EurTab({ year, t }) {
  const { data, error, reload } = useLoad(() => api.get(`/api/tax/eur?year=${year}`).then((r) => r.data), [year]);
  if (!data && error) return <LoadError error={error} onRetry={reload} />;
  if (!data) return <div className="flex justify-center py-10"><Loader2 size={20} className="text-teal animate-spin" /></div>;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {/* The names the API actually returns. This read data.revenue.paid_brutto,
            data.expenses.brutto and data.profit_eur — none of which exist on
            /api/tax/eur — so opening the tab threw on the first one and the
            error boundary took the whole Tax Toolkit down with it. */}
        <Tile icon={TrendingUp} colour="text-green-text" label={t('tax_net_suffix', { l: t('tax_revenue') })}
              value={fmtEur(data.income_net)} />
        <Tile icon={Hourglass} colour="text-red-warn" label={t('tax_net_suffix', { l: t('tax_expenses') })}
              value={fmtEur(data.expenses_net)} />
        {/* An EÜR is a net-against-net statement. The dashboard's
            `profit_eur` is now this same figure, so both screens agree. */}
        <Tile icon={Coins} colour="text-teal" label={t('tax_net_suffix', { l: t('tax_profit') })}
              value={fmtEur(data.profit)} />
      </div>
      {/* Money held on cancelled invoices: in the income above, but its VAT
          left the USt-VA with the Storno. Until the repayment is booked the
          two screens disagree by exactly these amounts. */}
      {(data.open_credits || []).length > 0 && (
        <div className="card-lg border border-amber/40 bg-amber/5" data-testid="tax-eur-open-credits">
          <p className="text-xs uppercase font-bold text-amber-text tracking-wider mb-1 flex items-center gap-1">
            <AlertCircle size={12} /> {t('tax_open_credits_title')}
          </p>
          <p className="text-xs text-ink-muted mb-2">{t('tax_open_credits_help')}</p>
          <ul className="space-y-1">
            {data.open_credits.map((c) => (
              <li key={c.invoice_id} className="flex items-center justify-between gap-2 text-sm">
                <Link to={`/my-invoices?q=${encodeURIComponent(c.invoice_number || '')}`}
                      className="tap-44 font-mono text-xs text-teal hover:underline">{c.invoice_number}</Link>
                <span className="text-xs text-ink-muted flex-1 truncate">
                  {c.customer ? `${c.customer} · ` : ''}
                  {t(c.kind === 'payment_on_storno' ? 'tax_open_credit_storno' : 'tax_open_credit_refund')}
                </span>
                <span className="font-bold text-amber-text">{fmtEur(c.amount)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="card-lg">
        <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('tax_expenses_by_kind')}</p>
        <div className="overflow-x-auto -mx-1">
        <table className="w-full text-sm md:min-w-[260px] stack-table" data-testid="tax-eur-kinds">
          <thead className="text-xs uppercase text-ink-muted">
            <tr><th className="text-left">{t('tax_kind')}</th><th className="text-right">{t('tax_net')}</th><th className="text-right">{t('tax_brutto')}</th><th className="text-right">{t('tax_count')}</th></tr>
          </thead>
          <tbody>
            {(data.by_category || []).map((b) => (
              <tr key={b.category} className="border-t border-sm-border">
                <td className="py-2 capitalize" data-label={t('tax_kind')}>{b.category}</td>
                <td className="text-right" data-label={t('tax_net')}>{fmtEur(b.net)}</td>
                <td className="text-right" data-label={t('tax_brutto')}>{fmtEur(b.gross)}</td>
                <td className="text-right text-ink-muted" data-label={t('tax_count')}>{b.count}</td>
              </tr>
            ))}
            {(data.by_category || []).length === 0 && (
              <tr><td colSpan="4" className="text-center text-ink-muted py-4 text-xs">{t('tax_no_expenses')}</td></tr>
            )}
          </tbody>
        </table>
        </div>
      </div>
      <div className="flex gap-2 flex-wrap">
        <CsvButton path={`/api/tax/exports/revenue.csv?year=${year}`} name={`revenue-${year}.csv`}
                   testid="tax-eur-export-revenue">{t('tax_export_revenue_csv')}</CsvButton>
        <CsvButton path={`/api/tax/exports/expenses.csv?year=${year}`} name={`expenses-${year}.csv`}
                   testid="tax-eur-export-expenses">{t('tax_export_expenses_csv')}</CsvButton>
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────
// Mileage book
// ──────────────────────────────────────────────
function MileageTab({ year, t }) {
  const { data, error, reload } = useLoad(() => api.get(`/api/tax/mileage?year=${year}`).then((r) => r.data), [year]);
  if (!data && error) return <LoadError error={error} onRetry={reload} />;
  if (!data) return <div className="flex justify-center py-10"><Loader2 size={20} className="text-teal animate-spin" /></div>;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        <Tile icon={Car} colour="text-teal" label={t('tax_trips')} value={data.trip_count} />
        {/* implied_km / total_net_eur — the names the endpoint returns. The
            tile printed the literal string "undefined km" and a permanent
            € 0,00, because `total_estimated_km` and `total_eur` are not on
            the response and `undefined + ' km'` concatenates rather than
            throwing. */}
        <Tile icon={TrendingUp} colour="text-ink" label={t('tax_estimated_km')}
              value={`${fmtQty(Number(data.implied_km) || 0, '', null, 0)} km`} />
        <Tile icon={Coins} colour="text-green-text" label={t('tax_net_suffix', { l: t('tax_mileage_sum') })}
              value={fmtEur(data.total_net_eur)} />
      </div>
      <div className="card-lg">
        <div className="overflow-x-auto -mx-1">
        <table className="w-full text-sm md:min-w-[360px] stack-table">
          <thead className="text-xs uppercase text-ink-muted">
            <tr><th className="text-left">{t('tax_th_date')}</th><th className="text-left">{t('tax_th_job')}</th><th className="text-left">{t('tax_th_city')}</th><th className="text-right">km</th><th className="text-right">{t('tax_net')}</th></tr>
          </thead>
          <tbody>
            {data.trips.map((trip, i) => (
              <tr key={i} className="border-t border-sm-border">
                <td className="py-2 whitespace-nowrap" data-label={t('tax_th_date')}>{fmtDate(trip.date)}</td>
                <td className="text-ink-soft truncate max-w-[120px]" data-label={t('tax_th_job')}>{trip.job_title}</td>
                <td className="text-ink-soft whitespace-nowrap" data-label={t('tax_th_city')}>{trip.city}</td>
                <td className="text-right" data-label="km">
                  {Math.round(Number(trip.implied_km) || 0)}</td>
                <td className="text-right font-semibold" data-label={t('tax_net')}>
                  {fmtEur(trip.travel_net_eur)}</td>
              </tr>
            ))}
            {data.trips.length === 0 && (
              <tr><td colSpan="5" className="text-center text-ink-muted py-4 text-xs">{t('tax_no_trips')}</td></tr>
            )}
          </tbody>
        </table>
        </div>
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────
// SVS + Einkommensteuer simulator
// ──────────────────────────────────────────────
function SvsTab({ year, t }) {
  const [svs, setSvs] = useState(null);
  const [est, setEst] = useState(null);
  const [profitOverride, setProfitOverride] = useState('');
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  /* One number, two different bases. `profit_eur` is gross profit; the
     income-tax endpoint's `taxable_profit_eur` is profit *after* the SVS
     contribution, which is deductible. Feeding the override straight into
     both taxed the SVS bill as if it were income — on a 60,000 entry that
     overstated the Einkommensteuer by roughly 40 % of a 15,283 contribution.
     The liability endpoint already subtracts one from the other; this screen
     now does the same, in the same order. */
  useEffect(() => {
    let cancelled = false;
    const q = profitOverride ? `&profit_eur=${profitOverride}` : '';
    api.get(`/api/tax/svs?year=${year}${q}`)
      .then((r) => {
        if (cancelled) return;
        setSvs(r.data);
        const gross = profitOverride ? Number(profitOverride) : Number(r.data?.annual_profit_eur);
        const svsDue = Number(r.data?.total_eur ?? 0);
        const taxable = Number.isFinite(gross) ? Math.max(0, gross - svsDue) : null;
        const qe = taxable == null ? '' : `&taxable_profit_eur=${taxable}`;
        return api.get(`/api/tax/income-tax?year=${year}${qe}`)
          .then((r2) => { if (!cancelled) { setEst(r2.data); setError(null); } });
      })
      // The old figures go too: they belong to another year or profit.
      .catch((e) => { if (!cancelled) { setSvs(null); setEst(null); setError(e); } });
    return () => { cancelled = true; };
  }, [year, profitOverride, attempt]);
  return (
    <div className="space-y-4">
      <div className="card-lg flex items-center gap-3 flex-wrap">
        <label className="text-sm text-ink-soft" htmlFor="tax-profit">{t('tax_profit_override')}:</label>
        {/* NumberField: "45000,50" in type="number" arrived as 4500050. */}
        <NumberField
          id="tax-profit"
          money
          min={0}
          value={profitOverride === '' ? null : Number(profitOverride)}
          onChange={(v) => setProfitOverride(v == null ? '' : String(v))}
          className="sm-input w-32 text-sm"
          placeholder={t('tax_profit_auto')}
          data-testid="tax-profit-override"
        />
      </div>
      {error && <LoadError error={error} onRetry={() => setAttempt((a) => a + 1)} />}
      {!svs && !error && <div className="flex justify-center py-10"><Loader2 size={20} className="text-teal animate-spin" /></div>}
      {svs && (
        <div className="card-lg">
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('tax_svs_title')}</p>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-sm">
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_svs_pension')}</p><p className="font-bold text-ink">{fmtEur(svs.pension_eur)}</p></div>
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_svs_health')}</p><p className="font-bold text-ink">{fmtEur(svs.health_eur)}</p></div>
            <div><p className="text-xs uppercase text-ink-muted break-words hyphens-auto">{t('tax_svs_vorsorge')}</p><p className="font-bold text-ink" data-testid="tax-svs-vorsorge">{fmtEur(svs.vorsorge_eur)}</p></div>
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_svs_accident')}</p><p className="font-bold text-ink">{fmtEur(svs.accident_eur)}</p></div>
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_svs_total')}</p><p className="font-bold text-teal">{t('tax_per_year', { v: fmtEur(svs.total_eur) })} · {t('tax_per_month', { v: fmtEur(svs.monthly_eur) })}</p></div>
          </div>
          <ValuesStand data={svs} t={t} />
          {Number(svs.svs_expenses_excluded_eur) > 0 && (
            <p className="text-xs text-ink-muted mt-1">
              {t('tax_svs_booked_excluded', { amount: fmtEur(svs.svs_expenses_excluded_eur) })}
            </p>
          )}
        </div>
      )}
      {est && (
        <div className="card-lg">
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2">{t('tax_est_title')}</p>
          <ValuesStand data={est} t={t} />
          <div className="grid grid-cols-3 gap-3 text-sm mb-3 mt-2">
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_est_profit')}</p><p className="font-bold text-ink">{fmtEur(est.taxable_profit_eur)}</p></div>
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_est_tax')}</p><p className="font-bold text-red-warn">{fmtEur(est.estimated_tax_eur)}</p></div>
            <div><p className="text-xs uppercase text-ink-muted">{t('tax_est_eff_rate')}</p><p className="font-bold text-ink">{fmtPct(est.effective_rate_pct)}</p></div>
          </div>
          <div className="overflow-x-auto"><table className="w-full text-xs [&_th]:px-1.5 [&_td]:px-1.5 [&_td]:whitespace-nowrap">
            <thead className="text-xs uppercase text-ink-muted"><tr><th className="text-left">{t('tax_est_bracket')}</th><th className="text-right">{t('tax_est_rate')}</th><th className="text-right">{t('tax_est_slice')}</th><th className="text-right">{t('tax_est_owed')}</th></tr></thead>
            <tbody>
              {/* `bands`, `up_to_eur`, `amount_eur` — the names the API actually
                  returns. This read `est.brackets.map(...)`, which is undefined,
                  so opening this tab threw and the error boundary swallowed the
                  whole SVS and Einkommensteuer estimator: unreachable, with a
                  message that said the data was safe and to reload. */}
              {(est.bands || []).map((b, i) => (
                <tr key={i} className="border-t border-sm-border">
                  <td className="py-1.5">
                    {b.up_to_eur == null
                      ? `> ${fmtEur0(est.bands[i - 1]?.up_to_eur)}` : `≤ ${fmtEur0(b.up_to_eur)}`}
                  </td>
                  <td className="text-right">{fmtPct(b.rate_pct)}</td>
                  <td className="text-right">{fmtEur(b.amount_eur)}</td>
                  <td className="text-right font-semibold">{fmtEur(b.tax_eur)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </div>
      )}
    </div>
  );
}

/* Which year's official values an estimate was computed with. A year
   without confirmed values (say 2027 before SVS and BMF publish) is computed
   with the latest confirmed ones, and says so instead of passing them off as
   that year's. */
function ValuesStand({ data, t }) {
  if (!data) return null;
  if (data.values_confirmed === false) {
    return (
      <p className="text-xs text-amber-text mt-1" role="note" data-testid="tax-values-stand">
        {t('tax_values_stand', { year: data.values_year, selected: data.year })}
      </p>
    );
  }
  return (
    <p className="text-xs text-ink-muted mt-1" data-testid="tax-values-year">
      {t('tax_values_year', { year: data.values_year ?? data.year })}
    </p>
  );
}

// ──────────────────────────────────────────────
// Belege — the expense ledger the EÜR is computed from
// ──────────────────────────────────────────────
/**
 * Entering an expense.
 *
 * This tab existed and did nothing. It POSTed multipart/form-data at
 * /api/tax/receipts, which is a JSON endpoint taking an ExpenseIn — every
 * upload 422'd. It read `data.receipts`, and the payload key is `expenses` —
 * so the list was empty even when rows existed. It rendered `receipt_date`
 * and `amount_brutto`, and the columns are `expense_date` and `gross_amount`
 * — so a row that did arrive showed a blank date and no figure. Three
 * independent mismatches, all invisible, and between them no expense could
 * ever be recorded from the UI.
 *
 * The consequence was not a broken tab. It was that the EÜR reported income
 * against zero expenses and the USt-VA claimed no input VAT — numbers that
 * are confidently wrong rather than obviously missing, on the screen a
 * tradesperson hands to their accountant.
 *
 * There is no OCR endpoint in this deployment and photo estimation is out of
 * scope, so the form is typed. The receipt image is uploaded separately and
 * attached by `storage_ref`: §132 BAO wants the document kept for seven
 * years, and that is served by storing it, not by reading it.
 */
function ReceiptsTab({ year, t, isDE, onTyping }) {
  const [rows, setRows] = useState([]);
  const [sums, setSums] = useState(null);   // of the whole year, from the server
  const [loadError, setLoadError] = useState(null);
  const [touched, setTouched] = useState(false);
  const leave = useUnsavedGuard(touched);
  const [, once] = useBusy();
  const run = useRef(0);
  const formRef = useRef(null);
  const [categories, setCategories] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState(null);
  const [error, setError] = useState('');
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  /* The rates of the pro's tax country, from the server — the same country
     the invoices are taxed by. This was a fixed [20, 13, 10, 0] with 20 as
     the default, so a German pro could not book 19 % or 7 % at all. Until
     the answer arrives the select offers nothing rather than guessing. */
  const [vat, setVat] = useState({ rates: [], default: '' });
  const [staleRate, setStaleRate] = useState(null);
  // Locked periods: their rows cannot be changed (the server refuses it);
  // the screen says so instead of offering buttons that fail.
  const lockState = usePeriodLocks();
  const [historyId, setHistoryId] = useState(null);
  const [deletedKey, setDeletedKey] = useState(0);

  const blank = () => ({
    expense_date: dayKey(new Date()),
    vendor: '', category: 'Material', description: '',
    gross_amount: '', vat_rate: vat.default, vat_deductible: true,
    payment_method: 'card', job_id: '',
    storage_ref: null, filename: null,
  });
  const [form, setForm] = useState(blank());

  const typed = (v) => { setTouched(v); onTyping(v); };
  /** Closing the form with something typed in it asks first. */
  const closeForm = () => {
    if (touched && !window.confirm(t('sh_discard'))) return false;
    typed(false); setOpen(false); setEditing(null); setStaleRate(null); setForm(blank());
    return true;
  };

  const load = async () => {
    run.current += 1;
    const mine = run.current;
    setLoading(true);
    try {
      const [{ data }, { data: cats }, { data: rates }] = await Promise.all([
        api.get(`/api/tax/expenses?year=${year}&limit=500`),
        api.get('/api/tax/expense-categories').catch(() => ({ data: { categories: [] } })),
        api.get('/api/tax/receipt-vat-rates'),
      ]);
      if (run.current !== mine) return;
      setLoadError(null);
      setSums({ gross: data.sum_gross, vat: data.sum_input_vat, n: data.total });
      setRows(data.expenses || []);
      setCategories(cats.categories || []);
      setVat({ rates: rates.rates || [], default: rates.default ?? '' });
      // A form opened before the rates arrived gets the country's default.
      setForm((f) => (f.vat_rate === '' ? { ...f, vat_rate: rates.default ?? '' } : f));
    } catch (e) {
      if (run.current !== mine) return;
      setRows([]); setSums(null); setLoadError(e);
    } finally { if (run.current === mine) setLoading(false); }
  };

  useEffect(() => {
    load();
    api.get('/api/jobs', { params: { limit: 100 } })
      .then((r) => setJobs(r.data.jobs || [])).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [year]);

  const set = (k, v) => { typed(true); setForm((f) => ({ ...f, [k]: v })); };

  // The image goes through the generic upload route, which is what stores a
  // file in this application. Only the ref is kept — a row holding a signed
  // URL renders a broken image an hour later.
  const attach = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    try {
      const data = await uploadFile(file, { kind: 'receipt' });
      typed(true);
      setForm((f) => ({ ...f, storage_ref: data.storage_ref, filename: data.filename }));
    } catch (ex) {
      setError(showError(uploadErrorMessage(ex, t, t('error_generic'))));
    } finally { e.target.value = ''; }
  };

  const startEdit = (r) => {
    if (touched && !window.confirm(t('sh_discard'))) return;
    typed(false);
    setEditing(r.id);
    /* A row stored at a rate this country does not have (a German receipt
       saved at 20 % by the old form) opens with no rate chosen and says why,
       instead of quietly showing the nearest option. */
    const stored = r.vat_rate == null ? null : Number(r.vat_rate);
    const known = stored != null && vat.rates.map(Number).includes(stored);
    setStaleRate(stored != null && !known ? stored : null);
    setForm({
      expense_date: (r.expense_date || '').slice(0, 10),
      vendor: r.vendor || '', category: r.category || 'Sonstige',
      description: r.description || '',
      gross_amount: r.gross_amount ?? '',
      vat_rate: known ? stored : (stored == null ? vat.default : ''),
      vat_deductible: r.vat_deductible !== false,
      payment_method: r.payment_method || 'card',
      job_id: r.job_id || '',
      storage_ref: r.storage_ref || null, filename: r.filename || null,
    });
    setOpen(true);
    // The form is above the list; the row that was tapped may be far down.
    setTimeout(() => formRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 50);
  };

  const submit = (e) => {
    e.preventDefault();
    once(save);
  };
  const save = async () => {
    if (!form.gross_amount || form.vat_rate === '') return;
    setSaving(true); setError('');
    // gross, not net: a tradesperson reads the Brutto off the paper in their
    // hand. The server derives net and VAT from it.
    const body = {
      expense_date: form.expense_date,
      vendor: form.vendor.trim() || undefined,
      category: form.category,
      description: form.description.trim() || undefined,
      gross_amount: Number(form.gross_amount),
      vat_rate: Number(form.vat_rate),
      vat_deductible: !!form.vat_deductible,
      payment_method: form.payment_method || undefined,
      job_id: form.job_id || undefined,
      storage_ref: form.storage_ref || undefined,
      filename: form.filename || undefined,
    };
    try {
      if (editing) await api.patch(`/api/tax/expenses/${editing}`, body);
      else await api.post('/api/tax/expenses', body);
      leave(); typed(false);
      setOpen(false); setEditing(null); setStaleRate(null); setForm(blank());
      toast.success(t('tax_saved'));
      await load();
    } catch (ex) {
      setError(showError(ex, t('error_generic')));
    } finally { setSaving(false); }
  };

  const remove = (r) => once(async () => {
    const { id } = r;
    const n = r.vendor || r.category || t('tax_unknown_vendor');
    if (!window.confirm(t('tax_expense_delete_q', { n, v: fmtEur(r.gross_amount) }))) return;
    setBusyId(id); setError('');
    try {
      await api.delete(`/api/tax/expenses/${id}`);
      setDeletedKey((k) => k + 1);
      if (editing === id) { leave(); typed(false); setOpen(false); setEditing(null); setForm(blank()); }
      toast.success(t('tax_expense_deleted'));
      await load();
    } catch (ex) {
      setError(showError(ex, t('error_generic')));
    } finally { setBusyId(null); }
  });

  return (
    <div className="space-y-4">
      <div className="card-lg flex items-center justify-between gap-3">
        <div>
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider">
            {t('tax_gross_suffix', { l: `${t('tax_expenses_total')} ${year}` })}
          </p>
          <p className="font-headings font-bold text-ink text-xl" data-testid="tax-expense-total">
            {sums ? fmtEur(sums.gross) : '–'}
          </p>
          <p className="text-xs text-ink-muted">
            {t('tax_expenses_input_vat')}: {sums ? fmtEur(sums.vat) : '–'} ·{' '}
            {sums?.n === 1 ? t('tax_receipt_one') : `${sums ? sums.n : '–'} ${t('tax_tab_receipts')}`}
          </p>
        </div>
        <div className="flex items-center gap-2.5 flex-wrap justify-end">
          <PlanUsage section="ausgaben" />
          <button type="button" className="btn-primary text-sm"
                  onClick={() => { if (closeForm() && !open) setOpen(true); }}
                  data-testid="tax-expense-new">
            {open ? t('cancel') : t('tax_expense_add')}
          </button>
        </div>
      </div>

      {error && (
        <div className="card flex items-start gap-2 text-sm text-red-text" role="alert" data-testid="tax-expense-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
        </div>
      )}

      {open && (
        <form ref={formRef} onSubmit={submit} className="card-lg space-y-3 scroll-mt-20" data-testid="tax-expense-form">
          <div className="grid grid-cols-2 gap-3">
            <label className="block">
              <span className="text-xs text-ink-muted">{t('date')}</span>
              <input type="date" required className="input w-full" value={form.expense_date}
                     onChange={(e) => set('expense_date', e.target.value)}
                     data-testid="tax-expense-date" />
            </label>
            <label className="block">
              <span className="text-xs text-ink-muted">{t('tax_expense_vendor')}</span>
              <input className="input w-full" value={form.vendor}
                     placeholder="Baumarkt" onChange={(e) => set('vendor', e.target.value)}
                     data-testid="tax-expense-vendor" />
            </label>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <label className="block">
              <span className="text-xs text-ink-muted">{t('tax_expense_gross')} *</span>
              <NumberField money min={0} required className="input w-full"
                           value={form.gross_amount}
                           onChange={(v) => set('gross_amount', v ?? '')}
                           data-testid="tax-expense-gross" />
            </label>
            <label className="block">
              <span className="text-xs text-ink-muted">{t('vat')} %</span>
              <select className="input w-full" value={form.vat_rate} required
                      onChange={(e) => set('vat_rate', e.target.value)}
                      data-testid="tax-expense-vat">
                {form.vat_rate === '' && <option value="">{t('tax_expense_rate_choose')}</option>}
                {vat.rates.map((v) => <option key={v} value={v}>{fmtPct(v)}</option>)}
              </select>
            </label>
            <label className="block col-span-2 sm:col-span-1">
              <span className="text-xs text-ink-muted">{t('category')}</span>
              <select className="input w-full" value={form.category}
                      onChange={(e) => set('category', e.target.value)}
                      data-testid="tax-expense-category">
                {categories.map((cx) => <option key={cx} value={cx}>{cx}</option>)}
              </select>
            </label>
          </div>

          {staleRate != null && (
            <p className="text-xs text-amber-text" role="alert" data-testid="tax-expense-rate-invalid">
              {t('tax_expense_rate_invalid', { rate: fmtQty(staleRate, '') })}
            </p>
          )}
          <p className="text-xs text-ink-muted">{t('tax_expense_foreign_vat_hint')}</p>

          <input className="input w-full" placeholder={t('description')} aria-label={t('description')} value={form.description}
                 onChange={(e) => set('description', e.target.value)} />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <select className="input w-full" value={form.payment_method} aria-label={t('myinv_payment_method')}
                    onChange={(e) => set('payment_method', e.target.value)}>
              {['card', 'transfer', 'sepa', 'cash', 'sofort', 'other'].map((m) => (
                <option key={m} value={m}>{t(`pay_${m}`)}</option>
              ))}
            </select>
            <select className="input w-full" value={form.job_id} aria-label={t('tax_th_job')}
                    onChange={(e) => set('job_id', e.target.value)}
                    data-testid="tax-expense-job">
              <option value="">{t('tax_expense_no_job')}</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.job_number ? `${j.job_number} · ` : ''}{j.title}
                </option>
              ))}
            </select>
          </div>

          {/* Input VAT is only reclaimable against a valid supplier invoice —
              a Kassabon without a UID above the small-amount threshold is not
              one, and claiming it is the pro's exposure, not ours. */}
          <label className="flex items-start gap-2 py-3 md:py-0 text-xs text-ink-muted">
            <input type="checkbox" checked={form.vat_deductible} className="mt-0.5"
                   onChange={(e) => set('vat_deductible', e.target.checked)}
                   data-testid="tax-expense-deductible" />
            <span>{t('tax_expense_vat_deductible')}</span>
          </label>

          <label className="block">
            <span className="text-xs text-ink-muted flex items-center gap-1.5">
              <Upload size={12} /> {t('tax_upload_receipt')}
            </span>
            <input type="file" accept="image/jpeg,image/png,image/heic,application/pdf"
                   onChange={attach} className="block w-full text-xs mt-1 max-md:py-2.5"
                   data-testid="tax-receipt-upload" />
            {form.filename && (
              <span className="text-xs text-green-text">✓ {form.filename}</span>
            )}
            <span className="block text-xs text-ink-muted mt-1">{t(isDE ? 'tax_upload_help_de' : 'tax_upload_help')}</span>
          </label>

          <button type="submit" className="btn-primary w-full"
                  disabled={saving || !form.gross_amount || form.vat_rate === ''}
                  data-testid="tax-expense-save">
            {saving ? <Loader2 size={16} className="animate-spin mx-auto" />
                    : (editing ? t('save') : t('tax_expense_add'))}
          </button>
        </form>
      )}

      {loadError ? <LoadError error={loadError} onRetry={load} /> : loading ? (
        <div className="flex justify-center py-8"><Loader2 size={22} className="text-teal animate-spin" /></div>
      ) : (
        <div className="space-y-2">
          {lockState.error && (
            <p className="text-xs text-amber-text" role="status" data-testid="tax-expense-locks-unknown">
              {t('w3b_receipts_locks_unknown')}{' '}
              <button type="button" className="tap-44 underline" onClick={lockState.reload}>
                {t('w3b_retry')}</button>
            </p>
          )}
          {rows.map((r) => {
            const { known, lock, failed } = rowLock(lockState, r.expense_date);
            return (
            <div key={r.id} className="card-lg" data-testid="tax-expense-row">
              <div className="flex items-start justify-between flex-wrap gap-2">
                <div className="min-w-0">
                  <p className="font-semibold text-ink truncate">
                    {r.vendor || t('tax_unknown_vendor')}
                  </p>
                  <p className="text-xs text-ink-muted">
                    {fmtDate(r.expense_date)}
                    {r.category && <span className="ml-2">· {r.category}</span>}
                    {r.vat_rate != null && <span className="ml-2">· {fmtPct(r.vat_rate)}</span>}
                    {r.vat_deductible === false && (
                      <span className="ml-2 text-amber-text">· {t('tax_expense_no_vat')}</span>
                    )}
                    {r.needs_review && (
                      <span className="ml-2 text-amber-text" data-testid="tax-expense-review">
                        · {t('tax_expense_needs_review')}</span>
                    )}
                    {lock && (
                      <span className="ml-2 inline-flex items-center gap-0.5 text-ink-soft"
                            title={t('w3b_row_locked_hint')} data-testid="tax-expense-locked">
                        · <Lock size={10} /> {t('w3b_row_locked', { period: lock.label })}</span>
                    )}
                  </p>
                </div>
                <div className="text-right">
                  <p className="font-bold text-ink">{fmtEur(r.gross_amount)}</p>
                  <p className="text-xs text-ink-muted">{t('net')} {fmtEur(r.net_amount)}</p>
                </div>
              </div>
              <div className="flex gap-2 mt-2 flex-wrap">
                {!lock && (
                  <>
                    {/* Until the locks are known, no edit or delete is offered;
                        if they could not be loaded the server still decides. */}
                    <button type="button" className="btn-ghost text-xs" onClick={() => startEdit(r)}
                            disabled={!known && !failed}
                            data-testid="tax-expense-edit">{t('edit')}</button>
                    <button type="button" className="btn-ghost text-xs text-red-warn"
                            disabled={busyId === r.id || (!known && !failed)} onClick={() => remove(r)}
                            data-testid="tax-expense-delete">{t('delete')}</button>
                  </>
                )}
                <HistoryToggle open={historyId === r.id} t={t}
                               onClick={() => setHistoryId((h) => (h === r.id ? null : r.id))} />
              </div>
              {historyId === r.id && <ExpenseHistoryPanel expenseId={r.id} t={t} />}
            </div>
            );
          })}
          {rows.length === 0 && (
            <p className="text-center text-ink-muted py-6 text-sm" data-testid="tax-expense-empty">
              {t('tax_no_receipts')}
            </p>
          )}
        </div>
      )}

      <DeletedExpensesCard year={year} t={t} refreshKey={deletedKey} />
    </div>
  );
}

// ──────────────────────────────────────────────
// Reports
// ──────────────────────────────────────────────
function ReportsTab({ year, t, isDE }) {
  const [accountantToken, setAccountantToken] = useState(null);
  const [shareYear, setShareYear] = useState(null);
  const [busy, once] = useBusy();
  const [copied, setCopied] = useState(false);
  const BASE = apiBase;
  /* Until the answer is there nothing is offered: "Link erstellen" beside an
     unknown link would end the one the adviser already has. */
  const share = useLoad(() => api.get('/api/tax/accountant-share').then((r) => {
    setAccountantToken(r.data.accountant_token);
    setShareYear(r.data.share?.year || null);
    return r.data;
  }), []);

  const issue = () => once(async () => {
    if (accountantToken && !window.confirm(t('tax_accountant_rotate_q'))) return;
    try {
      // For the year on screen: the link only ever opens that one year.
      const { data } = await api.post(`/api/tax/accountant-share?year=${year}`);
      setAccountantToken(data.accountant_token);
      setShareYear(year);
    } catch (e) { showError(e); }
  });
  const revoke = () => once(async () => {
    if (!window.confirm(t('tax_accountant_revoke_q'))) return;
    try {
      await api.delete('/api/tax/accountant-share');
      setAccountantToken(null);
      toast.success(t('tax_accountant_revoked'));
    } catch (e) { showError(e); }
  });
  const copy = async () => {
    const url = `${window.location.origin}/accountant/${accountantToken}`;
    try { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { showError(t('b5jo_copy_failed')); }
  };

  return (
    <div className="space-y-3">
      {/* Year-end PDF + basic CSVs */}
      <div className="card-lg">
        <p className="text-sm text-ink-soft mb-3">{t('tax_reports_help')}</p>
        <div className="flex flex-wrap gap-2">
          <a
            href={`${BASE}/api/tax/year-end.pdf?year=${year}`}
            target="_blank" rel="noopener noreferrer"
            className="btn-primary inline-flex text-xs"
            data-testid="tax-year-pdf"
          ><FileText size={12} /> {t('tax_year_pdf').replace('{y}', year)}</a>
          <CsvButton path={`/api/tax/exports/revenue.csv?year=${year}`} name={`revenue-${year}.csv`}>{t('tax_export_revenue_csv')}</CsvButton>
          <CsvButton path={`/api/tax/exports/expenses.csv?year=${year}`} name={`expenses-${year}.csv`}>{t('tax_export_expenses_csv')}</CsvButton>
        </div>
      </div>

      <PeriodLocksCard year={year} t={t} />

      <AccountantExportCard year={year} t={t} isDE={isDE} />

      <DatevExportCard year={year} t={t} />

      {!isDE && <FibuAtCard year={year} t={t} />}

      {/* Accountant share */}
      <div className="card-lg" data-testid="tax-accountant-card">
        <div className="flex items-center gap-2 mb-1">
          <FileText size={14} className="text-teal" />
          <p className="text-sm font-headings font-bold text-ink">{t('tax_accountant_title')}</p>
        </div>
        <p className="text-sm text-ink-muted mb-3">{t('tax_accountant_help')}</p>
        {accountantToken && shareYear && (
          <p className="text-xs text-ink-muted mb-2" data-testid="tax-accountant-year">
            {t('tax_accountant_year_only', { year: shareYear })}
          </p>
        )}
        {!share.data ? (share.error
          ? <LoadError compact error={share.error} onRetry={share.reload} />
          : <Loader2 size={16} className="text-teal animate-spin" />
        ) : accountantToken ? (
          <div className="flex items-center gap-2 flex-wrap">
            <code className="text-xs bg-cream-soft px-3 py-2 rounded-[10px] border border-sm-border flex-1 min-w-[240px] break-all" data-testid="tax-accountant-url">
              {window.location.origin}/accountant/{accountantToken}
            </code>
            <button onClick={copy} className="btn-ghost text-xs" data-testid="tax-accountant-copy">{copied ? '✓' : t('tax_accountant_copy')}</button>
            <a href={`/accountant/${accountantToken}`} target="_blank" rel="noopener noreferrer" className="btn-ghost text-xs"><Eye size={12} /> {t('tax_accountant_open')}</a>
            <button onClick={issue} disabled={busy} className="btn-ghost text-xs">{busy ? <Loader2 size={12} className="animate-spin" /> : '↺'} {t('tax_accountant_rotate')}</button>
            <button onClick={revoke} disabled={busy} className="btn-ghost text-xs text-red-warn" data-testid="tax-accountant-revoke">
              {busy ? <Loader2 size={12} className="animate-spin" /> : '✕'} {t('tax_accountant_revoke')}
            </button>
          </div>
        ) : (
          <button onClick={issue} disabled={busy} className="btn-primary text-xs" data-testid="tax-accountant-issue">
            {busy ? <Loader2 size={12} className="animate-spin" /> : '+'} {t('tax_accountant_issue')}
          </button>
        )}
      </div>

      <DeadlinesCard year={year} t={t} isDE={isDE} />
    </div>
  );
}

/* The year's filing dates, computed on the server for the pro's country.
   These were fixed strings — "Q1 → 15. April" for Austria, a month early:
   § 21 Abs. 1 UStG 1994 makes the UVA due on the 15th of the *second* month
   after the period. Germany's dates are moved off weekends there too. */
function DeadlinesCard({ year, t, isDE }) {
  const { data, error, reload } = useLoad(
    () => api.get(`/api/tax/deadlines?year=${year}`).then((r) => r.data), [year]);
  const qLabel = (q) => t(q === 1 && isDE ? 'tax_q1_de' : `tax_q${q}`);
  const row = (label, d, key, testid) => (
    <li key={key} data-testid={testid}>
      · {label} → <b>{fmtDate(d.due)}</b>
      {d.due_extended && (
        <span className="text-ink-muted"> ({t('tax_deadline_with_dfv', { date: fmtDate(d.due_extended) })})</span>
      )}
    </li>
  );
  return (
    <div className="card-lg" data-testid="tax-deadlines">
      <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-2 flex items-center gap-1"><Calendar size={12} /> {t('tax_ustva_deadlines')}</p>
      {error && !data && <LoadError compact error={error} onRetry={reload} />}
      {!data && !error && <Loader2 size={16} className="text-teal animate-spin" />}
      {data && (
        <>
          <ul className="text-sm space-y-1" data-testid={isDE ? 'tax-deadlines-de' : 'tax-deadlines-at'}>
            {data.quarterly.map((d) => row(qLabel(d.quarter), d, `q${d.quarter}`, `tax-deadline-q${d.quarter}`))}
          </ul>
          <details className="mt-2">
            <summary className="max-md:py-3.5 text-xs text-ink-soft cursor-pointer">{t('tax_deadlines_monthly')}</summary>
            <ul className="text-sm space-y-1 mt-1" data-testid="tax-deadlines-monthly">
              {data.monthly.map((d) => row(
                t('tax_deadline_month', { month: `${String(d.month).padStart(2, '0')}/${year}` }),
                d, `m${d.month}`, `tax-deadline-m${d.month}`))}
            </ul>
          </details>
        </>
      )}
      <p className="text-xs text-ink-muted mt-2">{t(isDE ? 'tax_de_deadline_help' : 'tax_at_deadline_help')}</p>
      <p className="text-xs text-ink-muted mt-2">{t('tax_ustva_deadlines_help')}</p>
    </div>
  );
}
