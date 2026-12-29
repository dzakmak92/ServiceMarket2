import React from 'react';
import { Link } from 'react-router-dom';
import { Tag, StepRail, LINE } from '../arbeit/ui';
import { fmtEur, moneyLocale } from '../../../utils/money';
import { KindIcon, OutlineTag } from './ui';
import { byMonth, inFileTab } from './kundenLogic';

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

/** The whole file: month heads, one row per event, newest first. */
export function FileTimeline({ events, tab, t, testid = 'kakte-file' }) {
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
                <span className="text-[12.5px] leading-4 font-semibold text-ink-muted tabular-nums">{dayText(e.date, t, today)}</span>
                <KindIcon kind={e.kind} />
                <span className="min-w-0">
                  <b className="block text-[14px] leading-[19px] font-semibold text-ink truncate">{w.title}</b>
                  {w.meta && <span className="block text-[12.5px] leading-[17px] text-ink-muted truncate">{w.meta}</span>}
                </span>
                <span className="flex flex-col items-end gap-[3px] text-right">
                  {e.amount != null && e.amount !== 0 && (
                    <span className="text-[13.5px] leading-[18px] font-semibold tabular-nums whitespace-nowrap text-ink">{fmtEur(e.amount)}</span>
                  )}
                  <EventTag e={e} t={t} />
                </span>
              </>
            );
            const cls = `grid grid-cols-[52px_32px_minmax(0,1fr)_auto] gap-3 items-center py-[7px] ${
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

export { OutlineTag };
