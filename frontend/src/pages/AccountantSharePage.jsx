import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import api, { apiBase, errorText } from '../api/client';
import { useLang } from '../contexts/LangContext';
import { fmtEur } from '../utils/money';
import { downloadFile } from '../utils/downloadFile';
import {
  Loader2, AlertCircle, FileSpreadsheet, FileText, ShieldCheck, Briefcase, TrendingUp, ArrowDownToLine,
} from 'lucide-react';


export default function AccountantSharePage() {
  const { token } = useParams();
  const { t } = useLang();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [fibuBusy, setFibuBusy] = useState('');
  const [fibuError, setFibuError] = useState('');
  /* A link is minted for one year and the server answers only that one, so
     the page asks for the link's year instead of choosing one itself — a
     calendar-year default turned a 2025 link opened in 2026 into an error. */
  const load = async () => {
    setLoading(true);
    try {
      const { data: d } = await api.get(`/api/tax/public/accountant/${token}`);
      setData(d);
    } catch (e) {
      setError(errorText(e, t('err_not_found')));
    } finally { setLoading(false); }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  /* BMD/RZL files can be refused with a reason (an account still missing);
     fetched here so the reason shows on the page, not as raw JSON. */
  const fibuDownload = async (d) => {
    setFibuBusy(d.href);
    setFibuError('');
    setFibuError(await downloadFile(d.href, `${d.label}.csv`) || '');
    setFibuBusy('');
  };
  const fibu = (data?.downloads || []).filter((d) => d.test_first);

  if (loading) return <div className="min-h-screen bg-cream flex items-center justify-center"><Loader2 size={28} className="text-teal animate-spin" /></div>;
  if (error) return (
    <div className="min-h-screen bg-cream flex items-center justify-center p-4">
      <div className="card-lg max-w-md text-center" data-testid="accountant-revoked">
        <AlertCircle size={32} className="text-red-warn mx-auto mb-2" />
        <h1 className="font-headings font-bold text-ink text-xl">{t('accountant_revoked_title')}</h1>
        <p className="text-sm text-ink-muted mt-1">{t('accountant_revoked_body')}</p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-cream pb-24 md:pb-12" data-testid="accountant-page">
      <header className="bg-paper border-b border-sm-border py-3">
        <div className="page-container max-w-4xl flex items-center gap-2 flex-wrap">
          <Briefcase size={18} className="text-teal" />
          <p className="text-sm font-headings font-bold text-ink">ServiceMarket · {t('accountant_title')}</p>
          <span className="ml-auto inline-flex items-center gap-1 text-[10px] uppercase font-bold tracking-wider text-ink-muted">
            <ShieldCheck size={11} /> {t('accountant_readonly')}
          </span>
        </div>
      </header>

      <main className="page-container py-6 max-w-4xl space-y-4">
        <div className="flex items-end justify-between flex-wrap gap-3">
          <div>
            <p className="text-xs uppercase font-bold text-ink-muted tracking-wider">{t('accountant_subject')}</p>
            {/* `business`, not `pro` — and `vat_id`, not `uid`. The endpoint
                has never returned a `pro` key, so this page threw
                "Cannot read properties of undefined (reading 'business_name')"
                on load: the Steuerberater link a pro generates and sends was
                a crash page for the recipient, every time. */}
            <h1 className="text-2xl font-headings font-bold text-ink">
              {data.business?.business_name || t('accountant_title')}
            </h1>
            <p className="text-sm text-ink-muted">
              {data.business?.vat_id && <>UID: {data.business.vat_id} · </>}
              {data.business?.business_city || ''}
              {data.business?.is_kleinunternehmer && <span className="ml-2 inline-block bg-amber/15 text-amber-text text-[10px] uppercase px-1.5 py-0.5 rounded-full">Kleinunternehmer</span>}
            </p>
          </div>
          <p className="text-sm font-headings font-bold text-ink" data-testid="accountant-year">{data.year}</p>
        </div>

        {/* P&L summary */}
        <div className="grid grid-cols-3 gap-3">
          <div className="card-lg p-4">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">{t('accountant_revenue')}</p>
            <p className="text-2xl font-headings font-bold text-ink">{fmtEur(data.eur?.income_gross)}</p>
            <p className="text-[11px] text-ink-muted">
              {t('accountant_net')}: {fmtEur(data.eur?.income_net)}</p>
          </div>
          <div className="card-lg p-4">
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider">{t('accountant_expenses')}</p>
            <p className="text-2xl font-headings font-bold text-ink">{fmtEur(data.eur?.expenses_net)}</p>
          </div>
          <div className={`card-lg p-4 ${Number(data.eur?.profit || 0) >= 0 ? 'bg-green-pos/5 border-green-pos/30' : 'bg-red-warn/5 border-red-warn/30'}`}>
            <p className="text-[10px] uppercase font-bold text-ink-muted tracking-wider flex items-center gap-1"><TrendingUp size={10} /> {t('accountant_profit')}</p>
            <p className={`text-2xl font-headings font-bold ${Number(data.eur?.profit || 0) >= 0 ? 'text-green-text' : 'text-red-warn'}`}>{fmtEur(data.eur?.profit)}</p>
          </div>
        </div>

        {/* Quarterly USt-VA */}
        <div className="card-lg" data-testid="accountant-quarters">
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-3">{t('accountant_ustva_title')}</p>
          <table className="w-full text-sm stack-table">
            <thead className="text-[10px] uppercase text-ink-muted">
              <tr>
                <th className="text-left p-2">{t('accountant_quarter')}</th>
                <th className="text-right p-2">{t('accountant_net')}</th>
                <th className="text-right p-2">{t('accountant_vat')}</th>
                <th className="text-right p-2">{t('accountant_brutto')}</th>
                <th className="text-right p-2">{t('accountant_invoices')}</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(data.ust_va || {}).map(([q, r]) => (
                <tr key={q} className="border-t border-sm-border">
                  <td className="p-2 font-mono font-bold text-ink" data-label={t('accountant_quarter')}>{q}</td>
                  <td className="p-2 text-right" data-label={t('accountant_net')}>{fmtEur(r.output_net)}</td>
                  <td className="p-2 text-right" data-label={t('accountant_vat')}>{fmtEur(r.output_vat)}</td>
                  <td className="p-2 text-right font-semibold" data-label={t('accountant_brutto')}>
                    {fmtEur(Number(r.output_net || 0) + Number(r.output_vat || 0))}</td>
                  <td className="p-2 text-right text-ink-muted" data-label={t('accountant_invoices')}>
                    {(r.by_rate || []).length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Downloads */}
        <div className="card-lg" data-testid="accountant-downloads">
          <p className="text-xs uppercase font-bold text-ink-muted tracking-wider mb-3 flex items-center gap-1"><ArrowDownToLine size={12} /> {t('accountant_downloads')}</p>
          <div className="flex items-center gap-2 flex-wrap">
            {/* `downloads` is a list of {label, href}, not an object of named
                keys — all three hrefs were "undefined". */}
            {(data.downloads || []).filter((d) => !d.test_first).map((d) => (
              <a key={d.href} href={`${apiBase}${d.href}`} className="btn-ghost text-xs"
                 data-testid={`accountant-dl-${d.href.split('/').pop().split('.')[0]}`}>
                <FileSpreadsheet size={12} /> {d.label}
              </a>
            ))}
          </div>
          {fibu.length > 0 && (
            <div className="mt-3 pt-3 border-t border-sm-border" data-testid="accountant-fibu">
              <p className="text-xs text-ink-soft mb-2">{t('b5bm_share_test_first')}</p>
              <div className="flex items-center gap-2 flex-wrap">
                {fibu.map((d) => (
                  <button key={d.href} type="button" onClick={() => fibuDownload(d)} disabled={!!fibuBusy}
                          className="btn-ghost text-xs" data-testid={`accountant-dl-${d.href.split('/').pop().split('.')[0]}`}>
                    {fibuBusy === d.href ? <Loader2 size={12} className="animate-spin" /> : <FileSpreadsheet size={12} />} {d.label}
                  </button>
                ))}
              </div>
              {fibuError && (
                <p className="mt-2 text-xs text-red-700 flex items-start gap-1" role="alert" data-testid="accountant-fibu-error">
                  <AlertCircle size={12} className="mt-0.5 shrink-0" /> <span className="min-w-0 break-words">{fibuError}</span>
                </p>
              )}
            </div>
          )}
        </div>

        <p className="text-[11px] text-center text-ink-muted">{t('accountant_footer')} <Link to="/" className="text-teal hover:underline">ServiceMarket</Link></p>
      </main>
    </div>
  );
}
