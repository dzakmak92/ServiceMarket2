import React, { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronLeft, Phone, Mail, MapPin, Plus, Pencil, Building2, User, Repeat, Loader2, AlertCircle,
  Receipt, ClipboardList, FileText, CalendarDays, MessageCircle,
} from 'lucide-react';
import { Tag, Btn, LINE } from '../arbeit/ui';
import { fmtEur } from '../../../utils/money';
import { VStrip, Seg, OutlineTag, IconTag } from './ui';
import { FileTimeline, shortDate } from './FileView';
import {
  nameOf, initials, taxOf, yearOf, buildFile, openPoints, yearBars, BLANK, FILE_TABS, inFileTab,
} from './kundenLogic';
import { addressLine, mapsHref } from './contact';

const POINT_ICON = { overdue: Receipt, invoice: Receipt, quote: FileText, visit: CalendarDays };

/**
 * One customer on the desk (design screen 19, "Kundenakte"): who they are
 * and how to reach them, four figures, everything that happened with them
 * newest first, and on the right what is still open, the contact, money by
 * year and the internal note. Editing the record opens the form in a dialog.
 */
export default function KundeAkteDesk({ customer: c, file, t, onEdit, onEstimate, error }) {
  const [tab, setTab] = useState('all');
  const act = file.act;
  const fig = act?.figures || BLANK;
  const year = act?.year || new Date().getFullYear();
  const lists = useMemo(() => ({
    jobs: file.jobs, invoices: file.invoices, quotes: act?.quotes || [],
    payments: act?.payments || [], contracts: act?.contracts || [],
  }), [file.jobs, file.invoices, act]);
  const events = useMemo(() => buildFile(lists), [lists]);
  const points = useMemo(() => openPoints(lists), [lists]);
  const bars = useMemo(() => yearBars(act?.paid_by_year || [], year), [act, year]);
  const counts = useMemo(() => Object.fromEntries(FILE_TABS.map((k) => [k, events.filter((e) => inFileTab(k, e)).length])), [events]);
  const activeContract = (act?.contracts || []).some((k) => k.active);
  const tax = taxOf(c);
  const business = c.type === 'business';
  const maps = mapsHref(c);
  const maxBar = Math.max(1, ...bars.map((b) => b.paid));
  const nextDue = fig.invoice?.due_date;
  const run = file.jobs.find((j) => j.status === 'in_progress' && j.mode !== 'recurring');

  const strip = [
    { key: 'paid', label: t('rsc_k_paid', { y: year }), value: fig.paid_year ? fmtEur(fig.paid_year) : '–', sub: t('rsc_gross') },
    { key: 'open', label: t('rsc_col_open'), value: fig.open ? fmtEur(fig.open) : '–', tone: fig.overdue > 0 ? 'bad' : undefined,
      sub: fig.open ? [fig.overdue > 0 ? t('rsc_overdue') : null, nextDue ? t('rsc_due', { d: shortDate(nextDue) }) : null].filter(Boolean).join(' · ') : '' },
    { key: 'run', label: t('rsc_col_running'), value: fig.running ? fmtEur(fig.running) : '–',
      sub: [t('rsc_gross'), run?.job_number].filter(Boolean).join(' · ') },
    { key: 'pay', label: t('rsc_pays_in'), value: fig.pay_days != null ? t('rsc_days', { n: fig.pay_days }) : '–',
      sub: fig.pay_n ? t('rsc_pay_n', { n: fig.pay_n }) : t('rsc_no_paid') },
  ];

  return (
    <div className="px-6 xl:px-8 py-5 max-w-[1500px] mx-auto" data-testid="kakte">
      <Link to="/customers" className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-teal mb-1"
            data-testid="kakte-back">
        <ChevronLeft size={16} aria-hidden="true" />{t('customers')}
        <span className="text-ink-muted font-medium">· {t('rsc_file')}</span>
      </Link>

      <div className="flex items-end justify-between gap-5 mb-3.5 flex-wrap">
        <div className="min-w-0">
          <span className="inline-flex flex-wrap gap-1.5">
            <IconTag I={business ? Building2 : User} testid="kakte-type">
              {business ? [t('rsc_business'), c.company_name && c.name !== c.company_name ? c.name : null].filter(Boolean).join(' · ') : t('rsc_private')}
            </IconTag>
            {c.created_at && <OutlineTag>{t('rsc_since', { y: yearOf(c.created_at) })}</OutlineTag>}
            {activeContract && <IconTag I={Repeat} tone="info" testid="kakte-contract">{t('rsc_contract')}</IconTag>}
            <Tag tone={tax.warn ? 'warn' : 'ok'} testid="kakte-tax">{tax.label}</Tag>
          </span>
          <h1 className="font-headings font-bold text-[28px] leading-[34px] text-ink mt-2 break-words" data-testid="kakte-name">
            {nameOf(c)}
          </h1>
          <p className="text-[14px] leading-5 text-ink-muted mt-1">
            {[addressLine(c), c.contact_person, c.phone].filter(Boolean).join(' · ') || t('rsc_no_contact')}
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <Btn as="a" href={c.phone ? `tel:${c.phone}` : undefined} aria-disabled={!c.phone} data-testid="kakte-call"
               className={c.phone ? '' : 'pointer-events-none opacity-40'}>
            <Phone size={17} aria-hidden="true" />{t('rsc_call')}
          </Btn>
          <Btn as="a" href={c.email ? `mailto:${c.email}` : undefined} aria-disabled={!c.email} data-testid="kakte-mail"
               className={c.email ? '' : 'pointer-events-none opacity-40'}>
            <Mail size={17} aria-hidden="true" />{t('email')}
          </Btn>
          <Btn type="button" onClick={onEdit} data-testid="kakte-edit">
            <Pencil size={16} aria-hidden="true" />{t('rsc_edit')}
          </Btn>
          <Btn type="button" primary onClick={onEstimate} data-testid={`customer-to-estimate-${c.id}`}>
            <Plus size={17} aria-hidden="true" />{t('rsc_new_estimate')}
          </Btn>
        </div>
      </div>

      <VStrip items={strip} testid="kakte-strip" />

      {error && (
        <div className="mb-3 flex items-start gap-2 rounded-xl bg-paper px-4 py-2.5 text-[13.5px] text-red-warn"
             style={{ border: `1px solid ${LINE}` }} data-testid="customer-detail-error">
          <AlertCircle size={16} className="mt-0.5 shrink-0" /><span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-[minmax(0,1fr)_340px] gap-5 items-start">
        <section className="bg-paper rounded-2xl overflow-hidden min-w-0" style={{ border: `1px solid ${LINE}` }}>
          <div className="flex items-center gap-2.5 px-3.5 py-2.5 flex-wrap" style={{ borderBottom: `1px solid ${LINE}` }}>
            <b className="text-[15px] leading-5 font-semibold text-ink">{t('rsc_file')}</b>
            <span className="text-[13px] text-ink-muted">{t('rsc_file_sub')}</span>
            <span className="ml-auto">
              <Seg small value={tab} onChange={setTab} testid="kakte-tab" options={FILE_TABS.map((k) => ({
                key: k, label: t(`rsc_ft_${k}`), count: k === 'all' ? null : counts[k] || null,
              }))} />
            </span>
          </div>
          <div className="px-[18px] pb-3.5">
            {file.loading ? (
              <div className="flex justify-center py-12"><Loader2 size={22} className="text-teal animate-spin" /></div>
            ) : file.failed ? (
              <p className="py-8 text-center text-[13.5px] text-ink-muted" data-testid="kakte-failed">
                {t('rsc_load_failed')}{' '}
                <button type="button" onClick={file.reload} className="underline text-teal">{t('rsc_retry')}</button>
              </p>
            ) : <FileTimeline events={events} tab={tab} t={t} />}
          </div>
        </section>

        <aside className="grid gap-4 sticky top-[80px] min-w-0">
          <Box title={t('rsc_points')} right={points.length || null} testid="kakte-points">
            {points.length ? points.map((p, i) => {
              const I = POINT_ICON[p.kind] || ClipboardList;
              return (
                <div key={p.id} className="flex gap-2.5 items-start py-2 text-[13.5px] leading-[18px]"
                     style={{ borderTop: i ? `1px solid ${LINE}` : undefined, paddingTop: i ? undefined : 0 }}
                     data-testid="kakte-point">
                  <I size={16} className={`mt-0.5 shrink-0 ${p.kind === 'overdue' ? 'text-[#ab3c4a]' : 'text-ink-muted'}`} aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <b className="block font-semibold text-ink">{pointTitle(p, t)}</b>
                    <span className="block text-[12.5px] text-ink-muted">{pointMeta(p, t)}</span>
                  </div>
                  <Btn as={Link} to={p.href} className="!h-[30px] !px-2.5 !text-[12.5px] shrink-0">
                    {t(p.kind === 'visit' ? 'rsc_pt_calendar' : p.kind.startsWith('job_') ? 'rsc_pt_akte' : 'rsc_pt_view')}
                  </Btn>
                </div>
              );
            }) : <p className="text-[13px] text-ink-muted">{file.loading ? '…' : t('rsc_points_none')}</p>}
          </Box>

          <Box title={t('rsc_contact')} testid="kakte-contact">
            <div className="flex gap-2.5 items-center pb-2">
              <span className="w-9 h-9 rounded-full grid place-items-center bg-[#d9e7eb] text-teal-deep text-[13px] font-bold shrink-0">
                {initials(c.contact_person ? { name: c.contact_person } : c)}
              </span>
              <div className="min-w-0">
                <b className="block text-[14px] font-semibold text-ink truncate">{c.contact_person || c.name}</b>
                <span className="block text-[12.5px] text-ink-muted">{t('rsc_main_contact')}</span>
              </div>
            </div>
            <div className="grid text-[13.5px] leading-[18px]" style={{ borderTop: `1px solid ${LINE}` }}>
              <ContactLine I={Phone} href={c.phone ? `tel:${c.phone}` : undefined} text={c.phone} t={t} />
              <ContactLine I={MessageCircle} href={c.phone ? `sms:${c.phone}` : undefined} text={c.phone ? t('contacts_message') : null} t={t} />
              <ContactLine I={Mail} href={c.email ? `mailto:${c.email}` : undefined} text={c.email} t={t} />
              <ContactLine I={MapPin} href={maps} text={addressLine(c)} t={t} blank />
            </div>
            {c.vat_id && (
              <p className="mt-2 pt-2 text-[12.5px] text-ink-muted" style={{ borderTop: `1px solid ${LINE}` }}>
                {t('rsc_vat')}: <span className="text-ink font-medium">{c.vat_id}</span>
                {' · '}{c.vat_id_validated_at ? t('rsc_vat_ok') : t('rsc_vat_unchecked')}
              </p>
            )}
          </Box>

          {bars.some((b) => b.paid > 0) && (
            <Box title={t('rsc_by_year')} right={t('rsc_by_year_sub')} testid="kakte-years">
              <div className="flex items-end gap-2.5 h-[78px]">
                {bars.map((b, i) => (
                  <div key={b.year} className="flex-1 flex flex-col items-center gap-1 text-[11.5px] leading-[14px] text-ink-muted">
                    <b className="font-semibold text-ink tabular-nums">{b.paid ? Math.round(b.paid).toLocaleString('de-AT') : '–'}</b>
                    <i className="block w-full rounded-t" style={{
                      height: Math.max(2, Math.round((b.paid / maxBar) * 44)),
                      background: i === bars.length - 1 ? '#2d6a7f' : '#c9d9df' }} />
                    {b.year}
                  </div>
                ))}
              </div>
            </Box>
          )}

          {c.notes && (
            <Box title={t('rsc_note')} right={t('rsc_internal')} testid="kakte-note">
              <p className="text-[13.5px] leading-[19px] text-ink whitespace-pre-line">{c.notes}</p>
            </Box>
          )}
        </aside>
      </div>
    </div>
  );
}

function Box({ title, right, children, testid }) {
  return (
    <section className="bg-paper rounded-2xl px-[18px] py-4 min-w-0" style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      <h4 className="flex items-center justify-between gap-2 mb-2.5 text-[13px] font-semibold text-ink-muted">
        <span>{title}</span>
        {right != null && <span className="font-medium">{right}</span>}
      </h4>
      {children}
    </section>
  );
}

function ContactLine({ I, href, text, t, blank }) {
  if (!text) return null;
  return (
    <a href={href} target={blank ? '_blank' : undefined} rel={blank ? 'noreferrer' : undefined}
       className="flex gap-2.5 items-center py-1.5 text-ink hover:text-teal min-w-0" title={t('rsc_contact')}>
      <I size={16} className="text-ink-muted shrink-0" aria-hidden="true" /><span className="truncate">{text}</span>
    </a>
  );
}

function pointTitle(p, t) {
  switch (p.kind) {
    case 'overdue':
    case 'invoice': return t('rsc_pt_owed', { n: p.number || '', a: fmtEur(p.amount) });
    case 'quote': return t('rsc_pt_quote', { n: p.number || p.title || '' });
    case 'visit': return p.title;
    default: return p.title || p.number;
  }
}

function pointMeta(p, t) {
  switch (p.kind) {
    case 'overdue': return t('rsc_pt_overdue', { d: shortDate(p.due) });
    case 'invoice': return p.due ? t('rsc_due', { d: shortDate(p.due) }) : '';
    case 'quote': return [p.at ? t('rsc_sub_sent', { d: shortDate(p.at) }) : null,
      p.views ? t('rsc_ev_views', { n: p.views }) : null].filter(Boolean).join(' · ');
    case 'visit': return t('rsc_pt_next_visit', { d: shortDate(p.at) });
    default: return [p.number, t(`rsc_pt_${p.kind}`), p.start ? shortDate(p.start) : null].filter(Boolean).join(' · ');
  }
}
