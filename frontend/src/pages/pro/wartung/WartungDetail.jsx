import React from 'react';
import { Link } from 'react-router-dom';
import { FolderOpen, Receipt, CalendarPlus, Loader2, Pencil, Pause, Play } from 'lucide-react';
import { dayKey } from '../../../utils/schedule';
import { Box, KV, StepRail, Tag, NextStep, Btn, LINE } from '../arbeit/ui';
import ContractPdfButton from './ContractPdfButton';
import PeriodBilling from './PeriodBilling';
import { NO_SCHEDULE, isPeriod, yearValue } from './wartungLogic';
import {
  Legend, dm, dmy, hm, eur, rhythmText, whenText, billHref, headTag, billText, priceText, priceLabel,
} from './WartungUi';

/**
 * The selected contract beside the list (design 14): its state, its visits
 * as a rail, what to bill and the contract in figures, and the one next
 * step. "Akte öffnen" opens the full Wartung-Akte (design 15).
 */
export default function WartungDetail({
  c, s, cust, t, today, locale, weekdays, aktHref, busy, onGenerate, onEdit, onActive,
}) {
  const tag = headTag(c, s, t, today, locale);
  const where = [cust?.address, [cust?.postal_code, cust?.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const since = new Date(`${c.starts_on}T00:00`);
  const auto = !NO_SCHEDULE.has(c.cadence);
  const first = s.toBill[0];

  /* The rail: the last finished visits, what runs now and the next few. */
  const done = s.live.filter((v) => v.state === 'done');
  const rest = s.live.filter((v) => v.state !== 'done');
  const shown = [...done.slice(-3), ...rest.slice(0, 4)];
  const hidden = s.live.length - shown.length;
  const steps = shown.map((v) => {
    const bill = billText(v, t);
    return {
      key: v.id,
      state: v.state,
      title: (
        <Link to={`/projects/${v.id}`} className="hover:underline" data-testid="contract-visit">
          {t('rsw_visit_n', { n: v.n })} · {v.state === 'now' ? whenText(v, c, t, today, locale) : dm(v.day)}
        </Link>
      ),
      sub: [v.job_number, v.state === 'now' && v.status === 'in_progress' ? t('job_tasks_running') : null].filter(Boolean).join(' · ') || null,
      date: v.state === 'now' ? t('ar_today') : '',
      extra: bill ? (
        <small className={`block text-[12.5px] leading-[17px] ${bill.tone === 'warn' ? 'text-[#8a5a10] font-semibold' : 'text-ink-muted'}`}>
          {bill.text}
        </small>
      ) : null,
    };
  });

  const yv = yearValue(c);
  return (
    <div className="grid gap-4 p-5 xl:p-6" data-testid="contract-detail">
      <header className="flex items-start gap-4">
        <div className="min-w-0 flex-1 grid gap-1.5">
          <span><Tag tone={tag.tone} testid="contract-state">{tag.text}</Tag></span>
          <h2 className="font-headings font-bold text-[24px] leading-[30px] text-ink" data-testid="contract-title-head">{c.title}</h2>
          <p className="text-[13.5px] text-ink-muted">
            {[c.customer_name, where].filter(Boolean).join(' · ')}
            {` · ${t('rsw_since', { d: dmy(since) })}`}
          </p>
        </div>
        <div className="flex flex-wrap justify-end gap-2 shrink-0 max-w-[55%]">
          <Btn as={Link} to={aktHref} data-testid="contract-open"><FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}</Btn>
          {first ? (
            <Btn as={Link} primary to={billHref(first)} data-testid="contract-bill">
              <Receipt size={17} aria-hidden="true" />{t('rsw_bill_visit', { n: first.n })}
            </Btn>
          ) : c.active && auto && !s.ended && (
            <Btn primary type="button" onClick={onGenerate} disabled={busy} data-testid="contract-generate">
              {busy ? <Loader2 size={17} className="animate-spin" aria-hidden="true" /> : <CalendarPlus size={17} aria-hidden="true" />}
              {t('generate_visits') || 'Termine erzeugen (90 Tage)'}
            </Btn>
          )}
        </div>
      </header>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] gap-4 items-start">
        <Box title={t('rsw_visits')} right={s.live.length ? <Legend t={t} /> : null} testid="contract-visit-list">
          {steps.length ? <StepRail steps={steps} testid="contract-visit-rail" /> : (
            <p className="text-[13px] text-ink-muted" data-testid="contract-visits-empty">
              {auto ? (t('no_visits_yet') || 'Noch keine Termine erzeugt.')
                : (t('cadence_no_schedule_short') || 'Keine automatischen Termine.')}
            </p>
          )}
          <div className="flex items-center justify-between gap-3 mt-3 pt-3 text-[13px]" style={{ borderTop: `1px solid ${LINE}` }}>
            <span className="text-ink-muted">{hidden > 0 ? t('rsw_more_visits', { n: hidden }) : ''}</span>
            <Link to={aktHref} className="font-semibold text-teal" data-testid="contract-visits">{t('rsw_all_visits')}</Link>
          </div>
        </Box>

        <div className="grid gap-4 min-w-0">
          {first && c.price_per_visit != null && (
            <Box title={t('rsw_bill_visit', { n: first.n })} testid="contract-bill-box">
              <KV k={t(s.toBill.length === 1 ? 'rsw_bill_one' : 'rsw_bill_many', { n: s.toBill.length })} v={eur(c.price_per_visit)} />
              <KV sum k={t('rsw_net')} v={eur(s.toBillNet)} />
              <p className="text-[12.5px] text-ink-muted mt-2">{t('rsw_bill_vat_hint')}</p>
            </Box>
          )}
          <PeriodBilling c={c} t={t} />
          <Box title={t('rsw_contract')} testid="contract-facts">
            <KV k={t('rsw_rhythm')} v={rhythmText(c, t, weekdays, { time: false })} />
            {auto && <KV k={t('rsw_slot')} v={`${hm(c.visit_time || '08:00')} · ${t('recurring_minutes_n', { n: c.visit_minutes || 60 })}`} />}
            <KV k={priceLabel(c, t)} v={priceText(c, t)} />
            {yv != null && <KV k={t('rsw_year_value')} v={`${eur(yv)} ${t('rsw_net_word')}`} />}
            <KV k={t('rsw_billing')} v={t(`billing_${c.billing}`)} />
            {/* By month or quarter the box above says what is billed. */}
            {(!isPeriod(c.billing) || s.billed.length > 0) && <KV k={t('rsw_billed')} v={t('rsw_billed_v', { a: s.billed.length, b: s.total, v: eur(s.billedNet) })} />}
            <div className="flex flex-wrap gap-x-4 gap-y-1 mt-2 pt-3 text-[13px] font-semibold text-teal" style={{ borderTop: `1px solid ${LINE}` }}>
              <button type="button" onClick={onEdit} className="inline-flex items-center gap-1.5" data-testid="contract-edit">
                <Pencil size={14} aria-hidden="true" />{t('rsw_edit')}
              </button>
              <ContractPdfButton id={c.id} t={t} label={t('w3d_contract_pdf_short')} iconSize={14}
                                 className="inline-flex items-center gap-1.5" />
              {c.active ? (
                <button type="button" onClick={() => onActive(false)} disabled={busy} className="inline-flex items-center gap-1.5" data-testid="contract-pause">
                  <Pause size={14} aria-hidden="true" />{t('rsw_pause')}
                </button>
              ) : (
                <button type="button" onClick={() => onActive(true)} disabled={busy} className="inline-flex items-center gap-1.5" data-testid="contract-resume">
                  <Play size={14} aria-hidden="true" />{t('rsw_resume')}
                </button>
              )}
              {first && c.active && auto && !s.ended && (
                <button type="button" onClick={onGenerate} disabled={busy} className="inline-flex items-center gap-1.5" data-testid="contract-generate">
                  <CalendarPlus size={14} aria-hidden="true" />{t('generate_visits')}
                </button>
              )}
            </div>
          </Box>
          <Next c={c} s={s} t={t} today={today} locale={locale} busy={busy} onGenerate={onGenerate} onActive={onActive} />
        </div>
      </div>
    </div>
  );
}

/** The dark "next step" card, shared with the Akte. */
export function Next({ c, s, t, today, locale, busy, onGenerate, onActive }) {
  const first = s.toBill[0];
  const btn = 'h-10 px-4 rounded-[10px] text-[14px] font-semibold inline-flex items-center';
  if (first) {
    return (
      <NextStep kicker={t('ar_next')} title={t('rsw_bill_visit', { n: first.n })} testid="contract-next"
                body={t('rsw_next_bill_b', { d: dm(first.day) })}>
        <Link to={billHref(first)} className={`${btn} bg-cream text-teal-deep`}>{t('rsw_bill_now')}</Link>
        <Link to={`/projects/${first.id}`} className={`${btn} text-cream`}>{t('rsw_open_visit', { n: first.n })}</Link>
      </NextStep>
    );
  }
  if (!c.active) {
    return (
      <NextStep kicker={t('ar_next')} title={t('rsw_next_paused_t')} body={t('rsw_next_paused_b')} testid="contract-next">
        <button type="button" disabled={busy} onClick={() => onActive(true)} className={`${btn} bg-cream text-teal-deep`}>{t('rsw_resume')}</button>
      </NextStep>
    );
  }
  const v = s.next;
  if (v) {
    return (
      <NextStep kicker={t('rsw_next_visit_k', { when: whenText(v, c, t, today, locale) })}
                title={t('rsw_visit_n', { n: v.n })} testid="contract-next"
                body={t('rsw_next_visit_b', { m: c.visit_minutes || 60 })}>
        <Link to={`/projects/${v.id}`} className={`${btn} bg-cream text-teal-deep`}>{t('rsw_open_visit', { n: v.n })}</Link>
        <Link to={`/schedule?date=${dayKey(v.day)}`} className={`${btn} text-cream`} data-testid="contract-move">{t('rsw_move')}</Link>
      </NextStep>
    );
  }
  if (NO_SCHEDULE.has(c.cadence)) {
    return <NextStep kicker={t('ar_next')} title={t('rsw_next_call_t')} body={t('rsw_next_call_b')} testid="contract-next" />;
  }
  if (s.ended) {
    return <NextStep kicker={t('ar_next')} title={t('rsw_next_ended_t')} body={t('rsw_next_ended_b')} testid="contract-next" />;
  }
  return (
    <NextStep kicker={t('ar_next')} title={t('rsw_next_plan_t')} body={t('rsw_next_plan_b')} testid="contract-next">
      <button type="button" disabled={busy} onClick={onGenerate} className={`${btn} bg-cream text-teal-deep`}>{t('generate_visits')}</button>
    </NextStep>
  );
}
