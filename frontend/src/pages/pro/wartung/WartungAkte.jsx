import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronLeft, ChevronDown, ChevronUp, CalendarPlus, Pencil, Receipt, Loader2, Camera, FileText,
  Pause, Play, ExternalLink,
} from 'lucide-react';
import api from '../../../api/client';
import ContractPdfButton from './ContractPdfButton';
import PeriodBilling from './PeriodBilling';
import StoredImage from '../../../components/StoredImage';
import { fmtNum, fmtDateTime } from '../../../utils/money';
import VisitActions from '../../../components/pro/VisitActions';
import { visitOpen } from '../../../components/pro/followupLogic';
import { Box, KV, Tag, Btn, LINE } from '../arbeit/ui';
import { NO_SCHEDULE, isPeriod, yearValue, parseDay } from './wartungLogic';
import {
  Cells, Dot, Legend, KontoRow, dm, dmy, hm, eur, rhythmText, whenText, billHref, invoiceHref, headTag, billText, priceText, priceLabel,
} from './WartungUi';
import { Next } from './WartungDetail';

const TABS = ['vertrag', 'besuche', 'rechnungen'];
export const aktTab = (v) => (TABS.includes(v) ? v : 'besuche');

/**
 * The Wartung-Akte (design 15): one contract with everything that belongs to
 * it — the contract itself, every visit with its Bautagebuch and its
 * invoice, the invoices together — and, on the right, the next visit, the
 * contract account and the customer.
 *
 * Visits are ordinary jobs; their diary and invoices are read from the job
 * and invoice APIs. Writing a diary entry or an invoice happens where it
 * always did (the visit's page, the invoice editor).
 */
export default function WartungAkte({
  c, s, cust, t, today, locale, weekdays, backHref, tab, onTab, busy, onGenerate, onEdit, onActive, onChanged, form,
}) {
  const tag = headTag(c, s, t, today, locale);
  const where = [cust?.address, [cust?.postal_code, cust?.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const auto = !NO_SCHEDULE.has(c.cadence);
  const first = s.toBill[0];
  const paidN = s.billed.filter((v) => v.bill.paid).length;
  const issuedOpen = s.billed.length - paidN;

  const cells = [
    { key: 'vertrag', state: 'done', kicker: c.active ? t('ar_leg_done') : t('rsw_state_paused'), title: t('rsw_contract'),
      sub: t('rsw_since', { d: dm(parseDay(c.starts_on)) }) },
    { key: 'besuche', state: s.current || s.next ? 'now' : s.done.length ? 'done' : 'next',
      kicker: s.current ? t('ar_leg_now') : s.next ? t('ar_leg_next') : s.done.length ? t('ar_leg_done') : t('rsw_none'),
      title: t('rsw_visits'),
      sub: s.total ? [t('rsw_n_of_m', { a: s.done.length, b: s.total }), s.current ? t('ar_today') : null].filter(Boolean).join(' · ') : t('rsw_none') },
    { key: 'rechnungen', state: s.toBill.length || issuedOpen ? 'next' : s.billed.length ? 'done' : 'next',
      kicker: s.toBill.length ? t('rsw_to_issue_n', { n: s.toBill.length }) : s.billed.length && !issuedOpen ? t('ar_leg_done') : t('ar_leg_next'),
      title: t('ar_tab_bills'),
      sub: t('rsw_bills_sub', { a: paidN, b: s.toBill.length }) },
  ];

  const btnSec = 'inline-flex items-center gap-2 h-10 px-4 rounded-[10px] text-[14px] font-semibold whitespace-nowrap bg-paper text-ink hover:bg-[#fcf6ea]';
  return (
    <div className="grid gap-4" data-testid="contract-akte">
      <div>
        <Link to={backHref} className="inline-flex items-center gap-1 text-[14px] font-semibold text-teal" data-testid="contract-back">
          <ChevronLeft size={16} aria-hidden="true" />{t('side_maintenance')}
          <span className="font-normal text-ink-muted">· {t('rsw_akte')}</span>
        </Link>
        <div className="flex flex-wrap items-end gap-x-5 gap-y-3 mt-1.5">
          <div className="min-w-0 flex-1 grid gap-1.5">
            <span><Tag tone={tag.tone} testid="contract-state">{tag.text}</Tag></span>
            <h1 className="font-headings font-bold text-[26px] lg:text-[28px] leading-[34px] text-ink" data-testid="contract-akte-title">{c.title}</h1>
            <p className="text-[14px] text-ink-muted">
              {[c.customer_name, where, t('rsw_contract_since', { d: dmy(parseDay(c.starts_on)) })].filter(Boolean).join(' · ')}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {c.active && auto && !s.ended && (
              <button type="button" onClick={onGenerate} disabled={busy} className={btnSec} style={{ border: '1px solid #9c8866' }}
                      data-testid="contract-generate">
                {busy ? <Loader2 size={17} className="animate-spin" aria-hidden="true" /> : <CalendarPlus size={17} aria-hidden="true" />}
                {t('generate_visits')}
              </button>
            )}
            <button type="button" onClick={onEdit} className={btnSec} style={{ border: '1px solid #9c8866' }} data-testid="contract-edit">
              <Pencil size={17} aria-hidden="true" />{t('rsw_edit_long')}
            </button>
            <ContractPdfButton id={c.id} t={t} label={t('w3d_contract_pdf')} className={btnSec}
                               style={{ border: '1px solid #9c8866' }} />
            {first && (
              <Btn as={Link} primary to={billHref(first)} data-testid="contract-bill">
                <Receipt size={17} aria-hidden="true" />{t('rsw_bill_visit', { n: first.n })}
              </Btn>
            )}
          </div>
        </div>
      </div>

      <Cells cells={cells} value={tab} onChange={onTab} testid="contract-cell" />

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_336px] gap-4 items-start">
        <div className="min-w-0 grid gap-4">
          {form || (
            <>
              {tab === 'besuche' && <Besuche c={c} s={s} t={t} today={today} locale={locale} onChanged={onChanged} />}
              {tab === 'vertrag' && (
                <Vertrag c={c} s={s} t={t} weekdays={weekdays} busy={busy} onEdit={onEdit} onActive={onActive} />
              )}
              {tab === 'rechnungen' && <><PeriodBilling c={c} t={t} /><Rechnungen s={s} c={c} t={t} /></>}
            </>
          )}
        </div>
        <aside className="grid gap-4 min-w-0">
          <Next c={c} s={s} t={t} today={today} locale={locale} busy={busy} onGenerate={onGenerate} onActive={onActive} />
          <Konto c={c} s={s} t={t} />
          <Box title={t('rsw_customer')} testid="contract-customer-box">
            <b className="block text-[15px] text-ink">{cust?.company_name || cust?.name || c.customer_name}</b>
            {(cust?.contact_person || cust?.phone || cust?.email) && (
              <p className="text-[13px] text-ink-muted">{[cust.contact_person, cust.phone, cust.email].filter(Boolean).join(' · ')}</p>
            )}
            {where && <p className="text-[13px] text-ink-muted">{where}</p>}
            <Link to={`/customers/${c.customer_id}`} className="inline-flex items-center gap-1 mt-2 text-[13px] font-semibold text-teal"
                  data-testid="contract-customer-link">
              {t('rsw_open_customer')}<ExternalLink size={13} aria-hidden="true" />
            </Link>
          </Box>
        </aside>
      </div>
    </div>
  );
}

/* ── Besuche: one card per visit, the finished ones open to their
      Bautagebuch and their invoice ───────────────────────────────── */

function Besuche({ c, s, t, today, locale, onChanged }) {
  const auto = !NO_SCHEDULE.has(c.cadence);
  const [open, setOpen] = useState(() => (s.toBill[0] || s.done[s.done.length - 1] || {}).id || null);
  return (
    <Box title={<span className="font-headings text-[20px] font-semibold">{t('rsw_visits')}</span>}
         right={s.list.length ? <Legend t={t} /> : null} testid="contract-visit-list" className="p-5">
      {s.list.length === 0 && (
        <p className="text-[13.5px] text-ink-muted" data-testid="contract-visits-empty">
          {auto ? t('no_visits_yet') : t('cadence_no_schedule_short')}
        </p>
      )}
      <div className="grid gap-2">
        {s.list.map((v) => (
          <VisitCard key={v.id} v={v} c={c} t={t} today={today} locale={locale}
                     open={open === v.id} onToggle={() => setOpen(open === v.id ? null : v.id)} onChanged={onChanged} />
        ))}
      </div>
    </Box>
  );
}

function VisitCard({ v, c, t, today, locale, open, onToggle, onChanged }) {
  const bill = billText(v, t);
  const inv = v.bill.issued;
  const right = v.state === 'now' ? { text: t('ar_today'), sub: null }
    : inv ? { text: inv.invoice_number || t('ar_draft'),
      sub: v.bill.paid ? `${t('ar_paid')} · ${eur(inv.gross_total)}` : t('ar_open_amount', { v: eur(inv.outstanding) }) }
      : bill ? { text: bill.text, warn: bill.tone === 'warn',
        sub: c.price_per_visit != null && !v.by_period ? `${eur(c.price_per_visit)} ${t('rsw_net_word')}` : null }
        : null;
  const canOpen = v.state !== 'off';
  return (
    <div className={`rounded-xl ${open ? 'bg-[#fffaf2]' : 'bg-paper'}`} data-testid="contract-visit-card" data-state={v.state}
         style={{ border: `1px solid ${open ? '#c9b48e' : LINE}` }}>
      <button type="button" onClick={canOpen ? onToggle : undefined} aria-expanded={canOpen ? open : undefined}
              className={`w-full text-left grid grid-cols-[22px_minmax(0,1fr)_18px] sm:grid-cols-[22px_minmax(0,1fr)_auto_18px] items-center gap-x-3 gap-y-1 px-4 py-3 ${v.state === 'next' || v.state === 'off' ? 'text-ink-muted' : 'text-ink'}`}>
        <Dot state={v.state} />
        <span className="min-w-0">
          <b className={`block text-[14.5px] leading-5 ${v.state === 'next' ? 'font-medium' : 'font-semibold'}`}>
            {t('rsw_visit_n', { n: v.n })} · {v.state === 'now' ? whenText(v, c, t, today, locale) : dm(v.day)}
            {v.state === 'off' && ` · ${t('rsw_cancelled')}`}
          </b>
          <small className="block text-[12.5px] text-ink-muted truncate">
            {[v.job_number, v.status === 'in_progress' ? t('job_tasks_running') : null,
              v.state === 'next' ? `${hm(c.visit_time || '08:00')} · ${t('recurring_minutes_n', { n: c.visit_minutes || 60 })}` : null]
              .filter(Boolean).join(' · ')}
          </small>
        </span>
        <span className="order-last col-span-full pl-[34px] text-left sm:order-none sm:col-span-1 sm:pl-0 sm:text-right min-w-0">
          {right && (
            <>
              <b className={`block text-[13px] font-semibold ${right.warn ? 'text-[#8a5a10]' : 'text-ink'}`}>{right.text}</b>
              {right.sub && <small className="block text-[12px] text-ink-muted">{right.sub}</small>}
            </>
          )}
        </span>
        <span className="text-ink-muted">{canOpen && (open ? <ChevronUp size={16} /> : <ChevronDown size={16} />)}</span>
      </button>
      {/* Before migration 114 the visits carry no such field. */}
      {visitOpen(v) && 'visit_confirmed_at' in v && (
        <div className="px-4 pb-3 sm:pl-[50px] grid gap-2" data-testid="contract-visit-agree">
          <p className="flex flex-wrap items-center gap-2 text-[12.5px] text-ink-muted">
            <Tag tone={v.visit_confirmed_at ? 'ok' : 'warn'}>{t(v.visit_confirmed_at ? 'b5jo_visit_fixed' : 'b5jo_visit_open')}</Tag>
            {v.customer_mailed_at && t('b5jo_visit_mailed', { d: fmtDateTime(v.customer_mailed_at) })}
          </p>
          <VisitActions contractId={c.id} jobId={v.id} confirmed={!!v.visit_confirmed_at} t={t} onChanged={onChanged} />
        </div>
      )}
      {open && <VisitBody v={v} c={c} t={t} />}
    </div>
  );
}

function VisitBody({ v, c, t }) {
  const [rows, setRows] = useState(null);
  useEffect(() => {
    let live = true;
    api.get(`/api/jobs/${v.id}/diary`).then((r) => { if (live) setRows(r.data?.entries || []); })
      .catch(() => { if (live) setRows([]); });
    return () => { live = false; };
  }, [v.id]);
  const inv = v.bill.issued;
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_268px] gap-4 px-4 pb-4 pt-3" style={{ borderTop: `1px solid ${LINE}` }}
         data-testid="contract-visit-body">
      <div className="min-w-0">
        <h4 className="font-headings font-semibold text-[17px] text-ink mb-1">{t('rsw_diary_of', { n: v.n })}</h4>
        {rows === null && <Loader2 size={18} className="text-teal animate-spin" />}
        {rows && rows.length === 0 && <p className="text-[13px] text-ink-muted py-1">{t('job_notes_empty')}</p>}
        {rows && rows.map((e) => (
          <div key={e.id} className="grid grid-cols-[32px_minmax(0,1fr)_auto] gap-3 py-2.5" style={{ borderTop: `1px solid ${LINE}` }}>
            <span className="w-8 h-8 rounded-lg grid place-items-center bg-[#f7ead2] text-ink-muted">
              {(e.photos || []).length ? <Camera size={15} aria-hidden="true" /> : <FileText size={15} aria-hidden="true" />}
            </span>
            <span className="min-w-0">
              <b className="block text-[13.5px] text-ink">
                {[dm(parseDay(e.entry_date)), e.hours ? `${fmtNum(e.hours, 1)} h` : null,
                  (e.photos || []).length ? t('rsw_photos_n', { n: e.photos.length }) : null, e.author].filter(Boolean).join(' · ')}
              </b>
              {e.text && <span className="block text-[13px] text-ink-muted">{e.text}</span>}
              {(e.photos || []).length > 0 && (
                <span className="flex gap-1.5 mt-1.5">
                  {e.photos.slice(0, 4).map((p) => (
                    <StoredImage key={p} storageRef={p} className="w-16 h-12 rounded-md object-cover" />
                  ))}
                </span>
              )}
            </span>
            <span>{e.customer_visible ? <Tag tone="info">{t('rsw_customer_sees')}</Tag> : <Tag tone="muted">{t('rsw_internal')}</Tag>}</span>
          </div>
        ))}
        <Link to={`/projects/${v.id}`} className="inline-flex items-center gap-1 mt-2 text-[13px] font-semibold text-teal" data-testid="contract-visit-open">
          {t('rsw_open_visit', { n: v.n })}<ExternalLink size={13} aria-hidden="true" />
        </Link>
      </div>
      <div className="rounded-xl p-3.5 self-start" style={{ border: '1.5px dashed #c9b48e' }} data-testid="contract-visit-bill">
        <b className="block text-[13.5px] font-semibold text-ink mb-1">{t('rsw_bill_for', { n: v.n })}</b>
        {inv ? (
          <>
            <KV k={inv.invoice_number || t('ar_draft')} v={v.bill.paid ? t('ar_paid') : t('rsw_bill_open')} />
            <KV k={t('rsw_net')} v={eur(inv.net_total)} />
            <KV k={t('rsw_vat')} v={eur(inv.vat_total)} />
            <KV sum k={t('rsw_gross')} v={eur(inv.gross_total)} />
            <Link to={invoiceHref(inv)} className="mt-3 h-10 w-full rounded-[10px] text-[14px] font-semibold text-ink bg-paper inline-flex items-center justify-center gap-2"
                  style={{ border: '1px solid #9c8866' }}>
              <Receipt size={16} aria-hidden="true" />{t('rsw_show_invoice')}
            </Link>
          </>
        ) : v.by_period && !v.bill.draft ? (
          <p className="text-[13px] text-ink-muted" data-testid="contract-visit-period">{t('b4a_with_period_long')}</p>
        ) : (
          <>
            <KV k={t('rsw_contract_price')} v={c.price_per_visit != null ? eur(c.price_per_visit) : '—'} />
            <p className="text-[12.5px] text-ink-muted mt-1">{t('rsw_bill_vat_hint')}</p>
            {v.state === 'done' ? (
              <Link to={billHref(v)} className="mt-3 h-10 w-full rounded-[10px] text-[14px] font-semibold text-ink bg-paper inline-flex items-center justify-center gap-2"
                    style={{ border: '1px solid #9c8866' }} data-testid="contract-visit-bill-btn">
                <Receipt size={16} aria-hidden="true" />{v.bill.draft ? t('rsw_open_draft') : t('rsw_bill_now')}
              </Link>
            ) : <p className="text-[12.5px] text-ink-muted mt-2">{t('rsw_bill_after')}</p>}
          </>
        )}
      </div>
    </div>
  );
}

/* ── Vertrag: the terms, and the moves on them ─────────────────────── */

function Vertrag({ c, s, t, weekdays, busy, onEdit, onActive }) {
  const auto = !NO_SCHEDULE.has(c.cadence);
  const yv = yearValue(c);
  const ends = parseDay(c.ends_on);
  return (
    <Box title={<span className="font-headings text-[20px] font-semibold">{t('rsw_contract')}</span>}
         right={t('rsw_runs', { a: dmy(parseDay(c.starts_on)), b: ends ? dmy(ends) : t('rsw_open_end') })}
         testid="contract-facts" className="p-5">
      <KV k={t('rsw_service')} v={c.title} />
      <KV k={t('rsw_customer')} v={c.customer_name} />
      <KV k={t('rsw_rhythm')} v={rhythmText(c, t, weekdays, { time: false })} />
      {auto && <KV k={t('rsw_slot')} v={`${hm(c.visit_time || '08:00')} · ${t('recurring_minutes_n', { n: c.visit_minutes || 60 })}`} />}
      <KV k={priceLabel(c, t)} v={priceText(c, t)} />
      {yv != null && <KV k={t('rsw_year_value')} v={`${eur(yv)} ${t('rsw_net_word')}`} />}
      <KV k={t('rsw_billing')} v={t(`billing_${c.billing}`)} />
      <KV k={t('w3d_notice_terms')} v={c.notice_terms || '—'} />
      {auto && 'remind_days' in c && (
        <>
          <KV k={t('b5jo_rem_title')} v={c.remind_days > 0 ? t('b5jo_rem_days_v', { n: c.remind_days }) : t('b5jo_off')} />
          <KV k={t('b5jo_rem_customer')} v={c.remind_customer ? t('b5jo_rem_days_v', { n: c.remind_customer_days }) : t('b5jo_off')} />
        </>
      )}
      <KV k={t('rsw_state')} v={c.active ? (s.ended ? t('rsw_state_ended', { d: dmy(ends) }) : t('rsw_state_active')) : t('rsw_state_paused')} />
      <KV k={t('rsw_visits')} v={t('rsw_visits_counts', { a: s.upcoming.length + (s.current ? 1 : 0), b: s.total })} />
      <div className="flex flex-wrap gap-2 mt-3 pt-3" style={{ borderTop: `1px solid ${LINE}` }}>
        <Btn type="button" onClick={onEdit}><Pencil size={16} aria-hidden="true" />{t('rsw_edit_long')}</Btn>
        {c.active ? (
          <Btn type="button" onClick={() => onActive(false)} disabled={busy} data-testid="contract-pause"><Pause size={16} aria-hidden="true" />{t('rsw_pause')}</Btn>
        ) : (
          <Btn type="button" onClick={() => onActive(true)} disabled={busy} data-testid="contract-resume"><Play size={16} aria-hidden="true" />{t('rsw_resume')}</Btn>
        )}
      </div>
      <p className="text-[12.5px] text-ink-muted mt-2">{t(c.active ? 'rsw_pause_hint' : 'rsw_resume_hint')}</p>
    </Box>
  );
}

/* ── Rechnungen: every visit invoice, and what is still to issue ───── */

function Rechnungen({ s, c, t }) {
  const rows = s.list.filter((v) => v.bill.issued || v.bill.draft || (v.state === 'done' && !v.by_period));
  // Only periods so far: the box above says it all.
  if (!rows.length && isPeriod(c.billing)) return null;
  return (
    <Box title={<span className="font-headings text-[20px] font-semibold">{t('rsw_bills_of')}</span>} right={t('rsw_gross_word')}
         testid="contract-bills" className="p-5">
      {rows.length === 0 && <p className="text-[13.5px] text-ink-muted">{t('ar_bills_none')}</p>}
      {rows.map((v) => {
        const inv = v.bill.issued || v.bill.draft;
        return (
          <div key={v.id} className="grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 py-2.5 text-[13.5px]"
               style={{ borderTop: `1px solid ${LINE}` }} data-testid="contract-bill-row">
            <span className="min-w-0 truncate">
              {inv?.invoice_number ? <b className="font-semibold">{inv.invoice_number}</b> : null}
              {inv?.invoice_number ? ' · ' : ''}{t('rsw_visit_n', { n: v.n })} · {dm(v.day)}
            </span>
            <span className={v.bill.issued ? 'text-ink-muted' : 'text-[#8a5a10] font-semibold'}>
              {v.bill.issued ? (v.bill.paid ? t('ar_paid') : t('rsw_bill_open')) : v.bill.draft ? t('rsw_bill_draft') : t('rsw_bill_none')}
            </span>
            <span className="text-right tabular-nums whitespace-nowrap">
              {v.bill.issued ? eur(v.bill.issued.gross_total) : (
                <Link to={billHref(v)} className="font-semibold text-teal">{v.bill.draft ? t('rsw_open_draft') : t('rsw_bill_now')}</Link>
              )}
            </span>
          </div>
        );
      })}
      {c.price_per_visit != null && <p className="text-[12.5px] text-ink-muted mt-2">{t('rsw_bill_vat_hint')}</p>}
    </Box>
  );
}

/* ── Vertragskonto: the contract's money, net, and what came in ────── */

/** "Besuch 1–2", "Besuch 1, 3", "keine" for a list of visits. */
function nums(list, t) {
  const n = list.map((v) => v.n).sort((a, b) => a - b);
  if (!n.length) return t('rsw_none');
  const run = n.every((x, i) => !i || x === n[i - 1] + 1);
  return t('rsw_visit_n', { n: n.length === 1 ? n[0] : run ? `${n[0]}–${n[n.length - 1]}` : n.join(', ') });
}

function Konto({ c, s, t }) {
  // By month or quarter the money is in the period list, not in the visits.
  if (isPeriod(c.billing) && !s.live.some((v) => !v.by_period)) return null;
  if (c.price_per_visit == null) {
    return (
      <Box title={t('rsw_konto')} testid="contract-konto">
        <p className="text-[13px] text-ink-muted">{t('rsw_konto_no_price')}</p>
      </Box>
    );
  }
  return (
    <Box title={<>{t('rsw_konto')} <Tag tone="muted">{t('rsw_net_word')}</Tag></>} testid="contract-konto">
      <KontoRow k={t('rsw_k_planned', { n: s.total })} v={eur(s.plannedNet)} testid="konto-planned" />
      <KontoRow sub k={t('rsw_k_billed', { v: nums(s.billed, t) })} v={eur(s.billedNet)} testid="konto-billed" />
      <KontoRow sub k={t('rsw_k_tobill', { v: nums(s.toBill, t) })} v={eur(s.toBillNet)} testid="konto-tobill" />
      <KontoRow sub k={t('rsw_k_open', { v: nums([...(s.current ? [s.current] : []), ...s.upcoming], t) })} v={eur(s.openNet)} testid="konto-open" />
      <KontoRow tot k={t('rsw_k_paid')} v={eur(s.paidGross)} testid="konto-paid" />
      <p className="text-[12px] text-ink-muted mt-2">{t('rsw_konto_note', { v: eur(c.price_per_visit) })}</p>
    </Box>
  );
}
