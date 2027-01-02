import React, { useMemo } from 'react';
import { Link } from 'react-router-dom';
import { Receipt, ClipboardList, FileText, CalendarDays } from 'lucide-react';
import { Tag, StepRail, Btn, LINE } from '../arbeit/ui';
import { fmtEur, moneyLocale } from '../../../utils/money';
import { KindIcon, OutlineTag } from './ui';
import {
  byMonth, inFileTab, nextStep, buildFile, openPoints, BLANK, FILE_TABS,
} from './kundenLogic';

/* How the Kundenakte words and draws its events (built by
   kundenLogic.buildFile). */

const sameDay = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth()
  && a.getDate() === b.getDate();

/** "heute", "21.12." */
export const dayText = (d, t, today = new Date()) => (sameDay(d, today) ? t('rsc_today')
  : d.toLocaleDateString(moneyLocale(), { day: '2-digit', month: '2-digit' }));

/** "21.12.2026" for dates outside this year, else "21.12." */
export const shortDate = (iso) => {
  if (!iso) return '';
  const d = new Date(iso);
  const opts = d.getFullYear() === new Date().getFullYear()
    ? { day: '2-digit', month: '2-digit' } : { day: '2-digit', month: '2-digit', year: 'numeric' };
  return d.toLocaleDateString(moneyLocale(), opts);
};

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

export function tagText(e, t) {
  const [, k] = e.tag;
  if (e.tagKind === 'job') return t(`rsc_j_${k}`);
  if (e.tagKind === 'quote') return t(`rsc_q_${k}`);
  if (e.tagKind === 'inv') return t(`rsc_inv_${k}`);
  return t(`rsc_tag_${k}`);
}

/** The bold line and the grey line of an event. */
export function eventText(e, t) {
  switch (e.kind) {
    case 'anf':
      return { title: t('rsc_ev_lead', { title: e.title || '' }), meta: e.sub };
    case 'ang':
      return { title: e.title || t('rsc_ev_quote_draft'),
        meta: [e.sub, e.views > 0 ? t('rsc_ev_views', { n: e.views }) : null].filter(Boolean).join(' · ') };
    case 'rg':
    case 'rgb':
      return { title: e.draft ? t('rsc_ev_invoice_draft') : t('rsc_ev_invoice', { n: e.title || '' }),
        meta: [e.sub, e.outstanding > 0
          ? (e.due ? t('rsc_ev_owed_due', { a: fmtEur(e.outstanding), d: shortDate(e.due) })
            : t('rsc_ev_owed', { a: fmtEur(e.outstanding) }))
          : null].filter(Boolean).join(' · ') };
    case 'pay':
      return { title: t('rsc_ev_payment', { n: e.title || '' }), meta: e.method ? t(`rsc_m_${e.method}`) : '' };
    case 'war':
      if (e.contract) {
        return { title: t('rsc_ev_contract', { title: e.title || '' }),
          meta: [e.cadence ? t(`cadence_${e.cadence}`) : null,
            e.amount ? t('rsc_ev_per_visit', { a: fmtEur(e.amount) }) : null].filter(Boolean).join(' · ') };
      }
      return { title: e.title, meta: e.sub };
    default:
      return { title: e.title, meta: e.sub };
  }
}

export function EventTag({ e, t }) {
  if (!e.tag) return null;
  const [tone] = e.tag;
  return <Tag tone={tone}>{tagText(e, t)}</Tag>;
}

/** The whole file: month heads, one row per event, newest first. `phone`:
    the date moves into the grey line and the texts wrap. */
export function FileTimeline({ events, tab, t, testid = 'kakte-file', phone = false }) {
  const shown = events.filter((e) => inFileTab(tab, e));
  if (!shown.length) {
    return <p className="text-[13.5px] text-ink-muted py-6" data-testid={`${testid}-empty`}>{t('rsc_file_empty')}</p>;
  }
  const today = new Date();
  return (
    <div data-testid={testid}>
      {byMonth(shown).map((g) => (
        <div key={g.key}>
          <div className="flex items-center gap-2 pt-3 pb-1.5 text-[12px] leading-4 font-semibold text-ink-muted">
            {g.date.toLocaleDateString(moneyLocale(), { month: 'long', year: 'numeric' })}
            <i className="flex-1 h-px" style={{ background: LINE }} />
          </div>
          {g.items.map((e) => {
            const w = eventText(e, t);
            const body = (
              <>
                {!phone && <span className="text-[12.5px] leading-4 font-semibold text-ink-muted tabular-nums">{dayText(e.date, t, today)}</span>}
                <KindIcon kind={e.kind} />
                <span className="min-w-0">
                  <b className={`block text-[14px] leading-[19px] font-semibold text-ink ${phone ? 'break-words' : 'truncate'}`}>{w.title}</b>
                  {(phone || w.meta) && (
                    <span className={`block text-[12.5px] leading-[17px] text-ink-muted ${phone ? 'break-words' : 'truncate'}`}>
                      {[phone ? dayText(e.date, t, today) : null, w.meta].filter(Boolean).join(' · ')}
                    </span>
                  )}
                </span>
                <span className="flex flex-col items-end gap-[3px] text-right">
                  {e.amount != null && e.amount !== 0 && (
                    <span className="text-[13.5px] leading-[18px] font-semibold tabular-nums whitespace-nowrap text-ink">{fmtEur(e.amount)}</span>
                  )}
                  <EventTag e={e} t={t} />
                </span>
              </>
            );
            const cls = `grid ${phone ? 'grid-cols-[32px_minmax(0,1fr)_auto] gap-2.5' : 'grid-cols-[52px_32px_minmax(0,1fr)_auto] gap-3'} items-center py-[7px] ${
              e.hi ? 'rounded-[10px] -mx-2.5 px-2.5 bg-[linear-gradient(90deg,#fff6e3,transparent)]' : ''}`;
            return e.href ? (
              <Link key={e.id} to={e.href} className={`${cls} hover:bg-[#fcf6ea] rounded-[10px]`}
                    data-testid="kakte-ev" data-kind={e.kind}>{body}</Link>
            ) : (
              <div key={e.id} className={cls} data-testid="kakte-ev" data-kind={e.kind}>{body}</div>
            );
          })}
        </div>
      ))}
    </div>
  );
}

/** The last few events as a step rail (the list's preview panel). */
export function RecentRail({ events, t, n = 4 }) {
  const today = new Date();
  const steps = events.slice(0, n).map((e) => {
    const w = eventText(e, t);
    const now = e.date >= new Date(today.getFullYear(), today.getMonth(), today.getDate());
    return { key: e.id, state: now || e.hi ? 'now' : 'done', title: w.title, sub: w.meta, date: dayText(e.date, t, today) };
  });
  return <StepRail steps={steps} testid="kpv-recent" />;
}

const POINT_ICON = { overdue: Receipt, invoice: Receipt, quote: FileText, visit: CalendarDays };

/** What both Kundenakten (desk and phone) read out of useCustomerFile. */
export function useFileView(file, t) {
  const act = file.act;
  const fig = act?.figures || BLANK;
  const year = act?.year || new Date().getFullYear();
  const lists = useMemo(() => ({
    jobs: file.jobs, invoices: file.invoices, quotes: act?.quotes || [],
    payments: act?.payments || [], contracts: act?.contracts || [],
  }), [file.jobs, file.invoices, act]);
  const events = useMemo(() => buildFile(lists), [lists]);
  const points = useMemo(() => openPoints(lists), [lists]);
  const counts = useMemo(() => Object.fromEntries(
    FILE_TABS.map((k) => [k, events.filter((e) => inFileTab(k, e)).length])), [events]);
  const nextDue = fig.invoice?.due_date;
  const run = file.jobs.find((j) => j.status === 'in_progress' && j.mode !== 'recurring');

  const strip = [   // without an answer no cell may read as "nothing"
    { key: 'paid', label: t('rsc_k_paid', { y: year }), value: fig.paid_year ? fmtEur(fig.paid_year) : '–', sub: t('rsc_gross') },
    { key: 'open', label: t('rsc_col_open'), value: fig.open ? fmtEur(fig.open) : '–', tone: fig.overdue > 0 ? 'bad' : undefined,
      sub: fig.open ? [fig.overdue > 0 ? t('rsc_overdue') : null, nextDue ? t('rsc_due', { d: shortDate(nextDue) }) : null].filter(Boolean).join(' · ') : '' },
    { key: 'run', label: t('rsc_col_running'), value: fig.running ? fmtEur(fig.running) : '–',
      sub: [t('rsc_gross'), run?.job_number].filter(Boolean).join(' · ') },
    { key: 'pay', label: t('rsc_pays_in'), value: fig.pay_days != null ? t('rsc_days', { n: fig.pay_days }) : '–',
      sub: fig.pay_n ? t('rsc_pay_n', { n: fig.pay_n }) : t('rsc_no_paid') },
  ].map((c) => (act ? c : { ...c, value: file.loading ? '…' : '–', sub: '' }));
  return { fig, year, events, points, counts, strip };
}

/** Offene Punkte: one row each, with the button that leads to it. */
export function Points({ points, loading, t }) {
  if (!points.length) return <p className="text-[13px] text-ink-muted">{loading ? '…' : t('rsc_points_none')}</p>;
  return points.map((p, i) => {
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
        <Btn as={Link} to={p.href} className="tap-44 !h-[30px] !px-2.5 !text-[12.5px] shrink-0">
          {t(p.kind === 'visit' ? 'rsc_pt_calendar' : p.kind.startsWith('job_') ? 'rsc_pt_akte' : 'rsc_pt_view')}
        </Btn>
      </div>
    );
  });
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

export { OutlineTag };
