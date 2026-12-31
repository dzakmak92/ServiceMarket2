import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Search, Plus, Phone, MessageCircle, Mail, MapPin, FolderOpen, Calculator, Users, AlertCircle, Loader2, RefreshCw,
} from 'lucide-react';
import { Tag, KV, Btn, LINE, SUNK } from '../arbeit/ui';
import { fmtEur, fmtEurBare, moneyLocale } from '../../../utils/money';
import { VStrip, Seg, OutlineTag } from './ui';
import {
  AZ, nameOf, firstLetter, taxOf, figOf, nextStep, sums, yearOf, buildFile,
} from './kundenLogic';
import { RecentRail, shortDate } from './FileView';
import { addressLine, mapsHref } from './contact';
import { toLetter } from './PhoneList';
import useCustomerFile from './useCustomerFile';

/* Amount cells: "7.712,00" with the sign once in the toolbar ("Beträge in €"). */
/* The currency formatter with the sign taken off, as utils/money fmtEurBare
   does: the plain decimal formatter groups de-AT with a space ("2 796,00"),
   the currency one with a full stop ("2.796,00"), as the strip above. */
const cents = (v) => new Intl.NumberFormat(moneyLocale(), { style: 'currency', currency: 'EUR' })
  .formatToParts(Number(v) || 0).filter((x) => x.type !== 'currency').map((x) => x.value).join('').trim();
const money = (v) => (Number(v) ? cents(v) : '–');

/** The words of a row's next step: `{ tone, label, sub }`. */
export function nextText(fig, t) {
  const s = nextStep(fig);
  if (!s) return null;
  const it = s.item || {};
  let sub = '';
  switch (s.kind) {
    case 'overdue':
    case 'invoice':
      sub = it.due_date ? t('rsc_sub_due', { n: it.number || '', d: shortDate(it.due_date) }) : it.number || '';
      break;
    case 'plan':
      sub = [it.title, it.scheduled_start ? t('rsc_sub_from', { d: shortDate(it.scheduled_start) }) : null]
        .filter(Boolean).join(' · ');
      break;
    case 'quote':
      sub = [it.number, it.at ? t('rsc_sub_sent', { d: shortDate(it.at) }) : null].filter(Boolean).join(' · ');
      break;
    case 'quote_draft':
      sub = [it.number, it.title].filter(Boolean).join(' · ') || t('rsc_sub_send_quote');
      break;
    case 'recurring':
      sub = t('rsc_sub_contracts', { n: fig.recurring_n });
      break;
    default:
      sub = [it.number, it.title].filter(Boolean).join(' · ');
  }
  return { tone: s.tone, label: t(`rsc_next_${s.kind}`), sub };
}

function NextCell({ fig, t }) {
  const n = nextText(fig, t);
  if (!n) return <span className="text-ink-muted">–</span>;
  return (
    <span className="block min-w-0">
      {n.tone === 'outline' ? <OutlineTag>{n.label}</OutlineTag> : <Tag tone={n.tone}>{n.label}</Tag>}
      {n.sub && <small className="block text-[12px] leading-4 text-ink-muted truncate">{n.sub}</small>}
    </span>
  );
}

/**
 * Kunden on the desk: the four figures, the table (search, tabs, PLZ and
 * A–Z, one row per customer with money and next step) and the selected
 * customer's preview on the right.
 */
export default function KundenDesk({
  t, year, rows, figs, head, counts, tab, setTab, q, setQ, plz, setPlz, plzOpts, letters,
  selected, setSelected, loading, failed, onRetry, onNew, onEstimate, notice, error, total, actions,
}) {
  const foot = useMemo(() => sums(rows, figs), [rows, figs]);
  const sel = rows.find((c) => c.id === selected) || null;

  const strip = [
    { key: 'n', label: t('rsc_k_customers'), value: String(head.total),
      sub: t('rsc_k_customers_sub', { n: head.newYear, y: year, b: head.business, p: head.private }) },
    { key: 'open', label: t('rsc_k_open'), value: String(head.openN), tone: head.overdueN ? 'bad' : undefined,
      sub: head.openN ? t(head.overdueN ? 'rsc_k_open_sub_late' : 'rsc_k_open_sub', { a: fmtEur(head.open), n: head.overdueN }) : t('rsc_none') },
    { key: 'run', label: t('rsc_k_running'), value: String(head.runningN),
      sub: head.runningN ? t('rsc_k_gross', { a: fmtEur(head.running) }) : t('rsc_none') },
    { key: 'paid', label: t('rsc_k_paid', { y: year }), value: fmtEur(head.paid),
      sub: t('rsc_k_paid_sub', { n: head.paidN }) },
  ];

  return (
    <div className="px-6 xl:px-8 py-6 max-w-[1500px] mx-auto" data-testid="kunden-desk">
      <div className="flex items-end justify-between gap-4 mb-3.5 flex-wrap">
        <div>
          <p className="text-[13px] leading-[18px] text-ink-muted mb-1">{t('rsc_intro', { y: year })}</p>
          <h1 className="font-headings font-bold text-[28px] leading-[34px] text-ink" data-testid="kunden-title">
            {t('customers') || 'Kunden'}
          </h1>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {actions}
          <Btn type="button" onClick={onNew} data-testid="customer-new-btn">
            <Plus size={17} aria-hidden="true" />{t('new_customer') || 'Neuer Kunde'}
          </Btn>
        </div>
      </div>

      <VStrip items={strip} testid="kunden-strip" />

      {notice && (
        <div className="mb-3 rounded-xl bg-paper px-4 py-2.5 text-[13.5px] text-ink" style={{ border: `1px solid ${LINE}` }}
             data-testid="customer-notice">{notice}</div>
      )}
      {error && (
        <div className="mb-3 flex items-start gap-2 rounded-xl bg-paper px-4 py-2.5 text-[13.5px] text-red-warn"
             style={{ border: `1px solid ${LINE}` }} data-testid="customer-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-[minmax(0,1fr)_340px] gap-4 items-start">
        <section className="bg-paper rounded-2xl overflow-hidden min-w-0" style={{ border: `1px solid ${LINE}` }}
                 data-testid="customer-list">
          <div className="flex items-center gap-2.5 px-3 py-2.5 flex-wrap" style={{ borderBottom: `1px solid ${LINE}` }}>
            <label className="flex items-center gap-2 h-9 w-[240px] shrink-0 rounded-[10px] bg-paper px-3"
                   style={{ border: '1px solid #9c8866' }}>
              <Search size={16} className="text-ink-muted shrink-0" aria-hidden="true" />
              <input value={q} onChange={(e) => setQ(e.target.value)} aria-label={t('rsc_search')}
                     placeholder={t('rsc_search')} data-testid="customer-search"
                     className="min-w-0 flex-1 bg-transparent text-[14px] text-ink outline-none" />
            </label>
            <Seg small value={tab} onChange={setTab} testid="kunden-tab" options={[
              { key: 'all', label: t('rsc_tab_all'), count: counts.all },
              { key: 'open', label: t('rsc_tab_open'), count: counts.open },
              { key: 'running', label: t('rsc_tab_running'), count: counts.running },
              { key: 'recurring', label: t('rsc_tab_recurring'), count: counts.recurring },
              { key: 'new', label: t('rsc_tab_new', { y: year }), count: counts.new },
            ]} />
          </div>
          <div className="flex items-center gap-3 px-3 py-2 flex-wrap" style={{ borderBottom: `1px solid ${LINE}` }}>
            <select value={plz} onChange={(e) => setPlz(e.target.value)} data-testid="customer-plz-filter"
                    aria-label={t('rsc_plz')}
                    className="h-8 rounded-lg bg-paper px-2 text-[12.5px] font-semibold text-ink"
                    style={{ border: `1px solid ${LINE}` }}>
              <option value="">{t('contacts_plz_all')}</option>
              {plzOpts.map(([p, n]) => <option key={p} value={p}>{p} · {n}</option>)}
            </select>
            <nav className="flex flex-wrap items-center gap-px" aria-label={t('rsc_az')} data-testid="contacts-rail">
              {AZ.map((l) => (
                <button key={l} type="button" onClick={() => toLetter(l)} disabled={!letters.has(l)}
                        className={`w-[19px] h-6 rounded text-[11.5px] font-semibold ${
                          letters.has(l) ? 'text-teal hover:bg-[#d9e7eb]' : 'text-ink-faint/40'}`}>
                  {l}
                </button>
              ))}
            </nav>
            <span className="ml-auto text-[12.5px] text-ink-muted whitespace-nowrap" data-testid="kunden-count">
              {t('rsc_shown', { n: rows.length, m: total })} · {t('rsc_amounts')}
            </span>
          </div>

          {failed && !loading ? (
            <div className="px-4 py-10 text-center" data-testid="kunden-failed">
              <p className="text-[13.5px] text-ink-muted">{t('rsc_load_failed')}</p>
              <Btn type="button" onClick={onRetry} className="mt-3"><RefreshCw size={15} />{t('rsc_retry')}</Btn>
            </div>
          ) : loading ? (
            <div className="flex justify-center py-14"><Loader2 size={22} className="text-teal animate-spin" /></div>
          ) : rows.length === 0 ? (
            <div className="px-4 py-12 text-center" data-testid="customer-empty">
              <Users size={28} className="mx-auto mb-2 text-ink-muted opacity-60" aria-hidden="true" />
              <p className="font-headings font-bold text-ink">
                {q || plz || tab !== 'all' ? (t('no_results') || 'Keine Treffer') : (t('no_customers_yet') || 'Noch keine Kunden')}
              </p>
              <p className="text-[13px] text-ink-muted mt-1">
                {q || plz || tab !== 'all' ? (t('try_another_search') || 'Andere Suche versuchen')
                  : (t('add_first_customer') || 'Legen Sie Ihren ersten Kunden an.')}
              </p>
            </div>
          ) : (
            <table className="w-full table-fixed border-separate border-spacing-0 text-[13.5px] leading-[18px]">
              <colgroup>
                <col /><col style={{ width: 132 }} /><col style={{ width: 92 }} /><col style={{ width: 88 }} />
                <col style={{ width: 92 }} /><col style={{ width: 164 }} />
              </colgroup>
              <thead>
                <tr className="text-left text-[12px] leading-4 font-semibold text-ink-muted">
                  {[['name', ''], ['phone', ''], ['paid', 'r'], ['open', 'r'], ['running', 'r'], ['next', '']].map(([k, r], i) => (
                    <th key={k} className={`py-[9px] px-2 whitespace-nowrap ${i === 0 ? 'pl-3.5' : ''} ${i === 5 ? 'pr-3.5' : ''} ${r ? 'text-right' : ''}`}
                        style={{ background: SUNK, borderBottom: '1px solid #9c8866' }}
                        title={k === 'paid' ? t('rsc_col_paid_hint', { y: year }) : k === 'running' ? t('rsc_col_running_hint') : undefined}>
                      {t(`rsc_col_${k}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((c, i) => {
                  const f = figOf(figs, c.id);
                  const letter = firstLetter(c);
                  const heads = i === 0 || firstLetter(rows[i - 1]) !== letter;
                  const on = c.id === selected;
                  const tax = taxOf(c);
                  const cell = `px-2 h-[52px] align-middle ${on ? 'bg-[#d9e7eb]' : 'group-hover:bg-[#fbf3e4]'}`;
                  const line = { borderBottom: `1px solid ${LINE}` };
                  return (
                    <React.Fragment key={c.id}>
                      {heads && (
                        <tr data-letter={letter} aria-hidden="true">
                          <td colSpan={6} className="pl-3.5 h-[26px] text-[11.5px] font-semibold tracking-[.06em] text-teal"
                              style={{ background: '#fffcf6', ...line }}>{letter}</td>
                        </tr>
                      )}
                      <tr className="group cursor-pointer" tabIndex={0} data-testid="customer-row" data-id={c.id}
                          aria-selected={on}
                          onClick={() => setSelected(c.id)}
                          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSelected(c.id); } }}>
                        <td className={`${cell} pl-3.5`} style={{ ...line, boxShadow: on ? 'inset 3px 0 0 #2d6a7f' : undefined }}>
                          <span className="flex items-center gap-1.5 min-w-0">
                            <Link to={`/customers/${c.id}`} data-testid="customer-open" onClick={(e) => e.stopPropagation()}
                                  className="font-semibold text-ink truncate hover:text-teal hover:underline">{nameOf(c)}</Link>
                            {tax.warn && <Tag tone="warn" className="!h-[18px] !px-1.5 !text-[11px] shrink-0">{tax.label}</Tag>}
                          </span>
                          <small className="block text-[12px] leading-4 text-ink-muted truncate">
                            {[c.city, t(c.type === 'business' ? 'rsc_business' : 'rsc_private'),
                              c.created_at ? t('rsc_since', { y: yearOf(c.created_at) }) : null,
                              f.recurring_n ? t('rsc_tab_recurring') : null].filter(Boolean).join(' · ')}
                          </small>
                        </td>
                        <td className={`${cell} whitespace-nowrap truncate`} style={line}>
                          {c.phone
                            ? <a href={`tel:${c.phone}`} onClick={(e) => e.stopPropagation()} className="text-ink hover:text-teal">{c.phone}</a>
                            : <span className="text-ink-muted">–</span>}
                        </td>
                        <td className={`${cell} text-right tabular-nums`} style={line}>{money(f.paid_year)}</td>
                        <td className={`${cell} text-right tabular-nums ${f.overdue > 0 ? 'text-[#ab3c4a] font-semibold' : ''}`} style={line}>
                          {money(f.open)}
                          {f.overdue > 0 && <small className="block text-[12px] leading-4 font-medium">{t('rsc_overdue')}</small>}
                        </td>
                        <td className={`${cell} text-right tabular-nums`} style={line}>{money(f.running)}</td>
                        <td className={`${cell} pr-3.5`} style={line}><NextCell fig={f} t={t} /></td>
                      </tr>
                    </React.Fragment>
                  );
                })}
              </tbody>
              <tfoot>
                <tr className="font-semibold text-ink" data-testid="kunden-sum">
                  <td colSpan={2} className="pl-3.5 px-2 h-[46px]" style={{ background: SUNK }}>
                    {t('rsc_sum', { n: rows.length })}
                  </td>
                  <td className="px-2 text-right tabular-nums" style={{ background: SUNK }}>{cents(foot.paid)}</td>
                  <td className="px-2 text-right tabular-nums" style={{ background: SUNK }}>{cents(foot.open)}</td>
                  <td className="px-2 text-right tabular-nums" style={{ background: SUNK }}>{cents(foot.running)}</td>
                  <td style={{ background: SUNK }} />
                </tr>
              </tfoot>
            </table>
          )}
        </section>

        <aside className="sticky top-[80px] min-w-0">
          {sel ? <Preview key={sel.id} c={sel} fig={figOf(figs, sel.id)} year={year} t={t} onEstimate={onEstimate} />
            : !loading && (
              <div className="bg-paper rounded-2xl p-8 text-center text-[13.5px] text-ink-muted" style={{ border: `1px solid ${LINE}` }}
                   data-testid="kunden-pick">{t('rsc_pick')}</div>
            )}
        </aside>
      </div>
    </div>
  );
}

/* ── the preview on the right ─────────────────────────────────────── */

function Preview({ c, fig, year, t, onEstimate }) {
  const file = useCustomerFile(c.id);
  const events = useMemo(() => buildFile({
    jobs: file.jobs, invoices: file.invoices, quotes: file.act?.quotes, payments: file.act?.payments,
    contracts: file.act?.contracts,
  }), [file.jobs, file.invoices, file.act]);
  const tax = taxOf(c);
  const maps = mapsHref(c);
  const icon = 'grid h-9 w-9 place-items-center rounded-full';
  return (
    <section className="bg-paper rounded-2xl p-[18px] grid gap-3.5 min-w-0" style={{ border: `1px solid ${LINE}` }}
             data-testid="kunden-preview">
      <div>
        <div className="flex items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 min-w-0">
            <Tag tone="muted" className="!bg-[#f7ead2] !text-ink">
              {[t(c.type === 'business' ? 'rsc_business' : 'rsc_private'), c.city].filter(Boolean).join(' · ')}
            </Tag>
            <Tag tone={tax.warn ? 'warn' : 'ok'} testid="kpv-tax">{tax.label}</Tag>
          </span>
          {c.created_at && <span className="text-[13px] text-ink-muted whitespace-nowrap">{t('rsc_since', { y: yearOf(c.created_at) })}</span>}
        </div>
        <h2 className="font-headings font-bold text-[21px] leading-[26px] text-ink mt-2 break-words" data-testid="kpv-name">{nameOf(c)}</h2>
        <p className="text-[13px] leading-[18px] text-ink-muted mt-0.5">
          {[c.contact_person, c.company_name && c.name !== c.company_name ? c.name : null, addressLine(c)].filter(Boolean).join(' · ')}
        </p>
      </div>

      <div className="pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        <div className="flex items-center justify-between mb-1 text-[13px] font-semibold text-ink-muted">
          {t('rsc_numbers')}<span>€</span>
        </div>
        <KV k={t('rsc_k_paid', { y: year })} v={money(fig.paid_year)} testid="kpv-paid" />
        <KV k={t('rsc_col_open')} v={<span className={fig.overdue > 0 ? 'text-[#ab3c4a] font-semibold' : ''}>{money(fig.open)}</span>} testid="kpv-openamt" />
        <KV k={t('rsc_running_gross')} v={money(fig.running)} />
        <KV k={t('rsc_pays_in')} v={fig.pay_days != null ? t('rsc_days', { n: fig.pay_days }) : '–'} />
        <KV k={t('rsc_jobs_ltv')} v={`${c.jobs_count ?? 0} · ${fmtEurBare(c.lifetime_value)}`} testid="kpv-ltv" muted />
      </div>

      <div className="pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        <div className="flex items-center justify-between mb-2 text-[13px] font-semibold text-ink-muted">
          {t('rsc_recent')}
          <Link to={`/customers/${c.id}`} className="text-teal hover:underline" data-testid="kpv-file">{t('rsc_whole_file')}</Link>
        </div>
        {file.loading ? <Loader2 size={18} className="text-teal animate-spin" />
          : events.length ? <RecentRail events={events} t={t} />
            : <p className="text-[13px] text-ink-muted">{t('rsc_file_empty')}</p>}
      </div>

      <div className="pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        <div className="mb-2 text-[13px] font-semibold text-ink-muted">{t('rsc_contact')}</div>
        <div className="grid gap-1 text-[13.5px] leading-[18px] text-ink">
          {c.phone && <span className="truncate">{c.phone}</span>}
          {c.email && <span className="truncate">{c.email}</span>}
          {!c.phone && !c.email && <span className="text-ink-muted">{t('rsc_no_contact')}</span>}
        </div>
        <div className="flex items-center gap-1.5 mt-2.5">
          <a href={c.phone ? `sms:${c.phone}` : undefined} aria-disabled={!c.phone} aria-label={t('contacts_message')}
             title={t('contacts_message')} data-testid="kpv-sms"
             className={`${icon} bg-teal/[.14] text-teal-deep ${c.phone ? '' : 'pointer-events-none opacity-40'}`}>
            <MessageCircle size={15} />
          </a>
          <a href={c.email ? `mailto:${c.email}` : undefined} aria-disabled={!c.email} aria-label={t('email')}
             title={t('email')} data-testid="kpv-mail"
             className={`${icon} bg-navy/[.14] text-navy ${c.email ? '' : 'pointer-events-none opacity-40'}`}>
            <Mail size={15} />
          </a>
          <a href={maps} target="_blank" rel="noreferrer" aria-label={t('contacts_route')} title={t('contacts_route')}
             data-testid="kpv-route"
             className={`${icon} bg-red-warn/[.14] text-[#8f2f3b] ${c.city || c.address ? '' : 'pointer-events-none opacity-40'}`}>
            <MapPin size={15} />
          </a>
          <button type="button" onClick={() => onEstimate(c)} data-testid={`customer-to-estimate-${c.id}`}
                  className="ml-auto inline-flex h-9 items-center gap-1.5 rounded-[10px] px-3 text-[13px] font-semibold text-teal bg-paper"
                  style={{ border: '1px solid #9c8866' }}>
            <Calculator size={15} />{t('contacts_to_estimate')}
          </button>
        </div>
      </div>

      <div className="flex gap-2">
        <Btn as={Link} to={`/customers/${c.id}`} primary className="flex-1 justify-center" data-testid="kpv-open">
          <FolderOpen size={17} aria-hidden="true" />{t('rsc_open_file')}
        </Btn>
        <Btn as="a" href={c.phone ? `tel:${c.phone}` : undefined} aria-label={t('phone')} title={t('phone')}
             aria-disabled={!c.phone} data-testid="kpv-call"
             className={`!px-3 ${c.phone ? '' : 'pointer-events-none opacity-40'}`}>
          <Phone size={17} />
        </Btn>
      </div>
    </section>
  );
}
