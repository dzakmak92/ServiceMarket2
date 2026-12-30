import React from 'react';
import { Link } from 'react-router-dom';
import { Check, Phone, Send, CalendarPlus, Briefcase, Copy, RotateCcw, Pencil, Loader2 } from 'lucide-react';
import { fmtEur, fmtDate } from '../../../utils/money';
import { shortRange } from '../arbeit/arbeitLogic';
import { LINE, TINT, NextStep } from '../arbeit/ui';
import { daysBetween, quietDays, vatPct, nextStepOf } from './angeboteLogic';

/* The small pieces the Angebote list and the Angebot-Akte share (design
   07/08). Built from arbeit/ui where it has the part; what it lacks (the
   four-across figure row, the register strip, the Kontoblatt) is here. */

/** "heute", "gestern" or "18.12." */
export function dayText(v, t, now = new Date()) {
  if (!v) return '';
  const d = daysBetween(v, now);
  if (d === 0) return t('rsq_today');
  if (d === 1) return t('rsq_yesterday');
  return shortRange(new Date(v));
}

/** A step's or cell's words: a translation key with vars, or plain text.
 *  A `d` var holding an ISO date is written as a date. */
const ISO_DAY = /^\d{4}-\d{2}-\d{2}/;
export const say = (t, x) => {
  if (!Array.isArray(x)) return x || '';
  const [k, raw] = x;
  // A value that is itself [key] is a word to translate (a lost reason).
  const vars = raw && Object.fromEntries(Object.entries(raw).map(([n, v]) => [n, Array.isArray(v) ? say(t, v) : v]));
  if (vars && typeof vars.d === 'string' && ISO_DAY.test(vars.d)) return t(k, { ...vars, d: fmtDate(vars.d) });
  return t(k, vars);
};

/** The four figures in one row over the list. */
export function FigRow({ items, testid }) {
  return (
    <div className="grid grid-cols-2 xl:grid-cols-4 bg-paper rounded-xl overflow-hidden"
         style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      {items.map((f, i) => (
        <div key={f.key} data-testid={`${testid}-${f.key}`}
             className="flex flex-col justify-center gap-0.5 px-[18px] py-2.5 min-w-0"
             style={{ borderLeft: i ? `1px solid ${LINE}` : undefined }}>
          <span className="text-[12.5px] font-semibold text-ink-muted truncate">{f.label}</span>
          <span className="flex items-baseline gap-2 min-w-0 whitespace-nowrap">
            <b className={`font-headings font-semibold text-[21px] leading-7 tabular-nums shrink-0 ${
              f.tone === 'ok' ? 'text-[#3b6f32]' : f.tone === 'warn' ? 'text-[#8a5a10]' : 'text-ink'}`}>{f.value}</b>
            {f.sub && <span className="text-[12.5px] text-ink-muted truncate min-w-0">{f.sub}</span>}
          </span>
        </div>
      ))}
    </div>
  );
}

/** erledigt · jetzt · kommt, the key to the rail. */
export function Legend({ t }) {
  return (
    <span className="flex items-center gap-2.5 text-[12px] font-medium text-ink-muted">
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-green-pos" />{t('rsq_lg_done')}</span>
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full bg-amber" />{t('rsq_lg_now')}</span>
      <span className="flex items-center gap-1"><i className="w-2 h-2 rounded-full" style={{ border: '1.5px solid #9c8866' }} />{t('rsq_lg_next')}</span>
    </span>
  );
}

/** A rail step as arbeit/ui StepRail draws it, words translated. */
export const railSteps = (steps, t, now) => steps.map((s) => ({
  key: s.key, state: s.state, title: say(t, s.title), sub: say(t, s.sub),
  date: s.key === 'answer' && s.state === 'now' && s.title[0] === 'rsq_step_follow'
    ? t('rsq_today') : (s.date ? dayText(s.date, t, now) : ''),
}));

const CELL_ST = { done: 'rsq_cell_done', now: 'rsq_cell_now', next: 'rsq_cell_next', info: 'rsq_cell_info' };
const CELL_BAR = { done: '#4a8b3f', now: '#f5a623', next: LINE, info: '#2d6a7f' };

/**
 * The register strip under the Akte head: the job's steps in time order,
 * the Angebot one marked. A cell with somewhere to go is a link.
 */
export function RStrip({ cells, t, hrefOf, testid }) {
  return (
    <nav className="grid grid-flow-col auto-cols-fr bg-paper rounded-2xl overflow-hidden" aria-label={t('rsq_strip_aria')}
         style={{ border: `1px solid ${LINE}` }} data-testid={testid}>
      {cells.map((c, i) => {
        const href = hrefOf?.(c);
        const body = (
          <>
            <i aria-hidden="true" className="absolute left-0 right-0 top-0 h-1" style={{ background: CELL_BAR[c.state] }} />
            <span className={`flex items-center gap-1 text-[11.5px] font-semibold whitespace-nowrap ${c.state === 'now' ? 'text-amber-text' : 'text-ink-muted'}`}>
              {c.state === 'done' && <Check size={12} strokeWidth={3} className="text-green-pos" aria-hidden="true" />}
              {t(CELL_ST[c.state])}
            </span>
            <b className={`text-[14px] leading-[19px] truncate ${c.on ? 'text-teal-deep font-semibold' : c.state === 'next' ? 'text-ink-muted font-medium' : 'text-ink font-semibold'}`}>
              {t(c.title)}
            </b>
            <span className="text-[11.5px] leading-[15px] text-ink-muted truncate">
              {[c.date ? shortRange(new Date(c.date)) : '', say(t, c.sub)].filter(Boolean).join(' · ') || '–'}
            </span>
          </>
        );
        const cls = `relative flex flex-col gap-px min-w-0 px-3 pt-3 pb-2.5 text-left ${c.on ? '' : 'hover:bg-[#fcf6ea]'}`;
        const style = { background: c.on ? TINT : undefined, borderLeft: i ? `1px solid ${LINE}` : undefined };
        return href ? (
          <Link key={c.key} to={href} className={cls} style={style} data-testid={`${testid}-${c.key}`} data-state={c.state}>{body}</Link>
        ) : (
          <div key={c.key} className={cls} style={style} data-testid={`${testid}-${c.key}`} data-state={c.state}
               aria-current={c.on ? 'step' : undefined}>{body}</div>
        );
      })}
    </nav>
  );
}

/**
 * The Kontoblatt: net, discount, VAT, and the worth — in brackets while the
 * customer has not accepted, because nothing is booked yet. `net` may be a
 * preview while lines are being edited; VAT then waits for the server.
 */
export function Konto({ q, t, net, preview, testid }) {
  const p = vatPct(q);
  const won = ['accepted', 'converted'].includes(q.status);
  const disc = Number(q.discount_pct || 0);
  const gross = Number(q.gross_total || 0);
  const rows = [
    { k: t('rsq_k_net'), v: fmtEur(net ?? q.net_total), testid: `${testid}-net` },
    disc > 0 && { k: t('rsq_k_discount', { p: String(Math.round(disc * 10) / 10).replace('.', ',') }), sub: true, v: t('rsq_k_included') },
    { k: p == null ? t('rsq_k_vat') : t('rsq_k_vat_p', { p: String(p).replace('.', ',') }), sub: true,
      v: preview ? t('rsq_k_on_save') : fmtEur(q.vat_total) },
  ].filter(Boolean);
  return (
    <div className="text-[14px]" data-testid={testid}>
      {rows.map((r) => (
        <div key={r.k} data-testid={r.testid}
             className={`flex justify-between gap-3 py-2 ${r.sub ? 'pl-3 text-[13px] text-ink-muted' : 'text-ink'}`}
             style={{ borderBottom: `1px solid ${LINE}` }}>
          <span className="min-w-0 truncate">{r.k}</span><span className="tabular-nums whitespace-nowrap">{r.v}</span>
        </div>
      ))}
      <div className="flex justify-between gap-3 py-2 font-semibold text-[16px] text-ink" style={{ borderBottom: '3px double #1a3a52' }}
           data-testid={`${testid}-gross`}>
        <span>{t('rsq_k_worth')}</span>
        <span className="font-headings font-bold text-[18px] tabular-nums whitespace-nowrap">
          {preview ? '—' : won ? fmtEur(gross) : `(${fmtEur(gross)})`}
        </span>
      </div>
      <p className="text-[12px] leading-4 text-ink-muted mt-2">
        {preview ? t('rsq_k_preview_note') : won ? t('rsq_k_won_note') : t('rsq_k_open_note')}
      </p>
    </div>
  );
}

/* Buttons inside the dark next-step card: light primary, quiet secondary. */
const NX_P = 'inline-flex items-center gap-1.5 h-10 px-4 rounded-[10px] text-[14px] font-semibold bg-[#fdf3e3] text-teal-deep hover:bg-paper disabled:opacity-60';
const NX_Q = 'inline-flex items-center gap-1.5 h-10 px-2 rounded-[10px] text-[14px] font-semibold text-[#fdf3e3] hover:underline disabled:opacity-60';

/**
 * The dark "Nächster Schritt" card, one per status: send a draft, follow up
 * a quiet one, plan an accepted one, open the job of a converted one, copy a
 * lost one. Every button is one the screen already had; `on` holds the
 * handlers: send, remind, call (tel: href), accept, plan, jobHref, copy,
 * reopen, edit (href).
 */
/* `locked`: a reason the actions must wait (e.g. unsaved edits in the
   editor); the buttons are disabled and the reason is shown under the body. */
export function QuoteNext({ q, t, on, busy, locked = '', now = new Date(), testid = 'rsq-next' }) {
  const step = nextStepOf(q, now);
  if (!step) return null;
  const name = q.customer_name || t('rsq_the_customer');
  const quiet = quietDays(q, now);
  const views = Number(q.viewed_count || 0);
  const off = busy || !!locked;
  const spin = busy ? <Loader2 size={15} className="animate-spin" aria-hidden="true" /> : null;
  const kicker = step === 'follow' ? `${t('rsq_next')} · ${t('rsq_quiet_since', { n: quiet })}` : t('rsq_next');
  let title; let body; let buttons;
  if (step === 'send') {
    title = t('rsq_nx_send');
    body = t('rsq_nx_send_body', { name });
    buttons = (
      <>
        <button type="button" className={NX_P} onClick={on.send} disabled={off} data-testid={`${testid}-send`}>
          {spin || <Send size={15} aria-hidden="true" />}{t('rsq_nx_send_btn')}
        </button>
        {on.edit && <Link to={on.edit} className={NX_Q} data-testid={`${testid}-edit`}><Pencil size={15} aria-hidden="true" />{t('rsq_nx_edit')}</Link>}
      </>
    );
  } else if (step === 'follow' || step === 'wait') {
    title = t(step === 'follow' ? 'rsq_nx_follow' : 'rsq_nx_wait');
    body = step === 'follow'
      ? t(views > 0 ? 'rsq_nx_follow_viewed' : 'rsq_nx_follow_unseen', { n: views })
      : q.valid_until ? t('rsq_nx_wait_until', { d: dayText(q.sent_at, t, now), v: fmtDate(q.valid_until) })
        : t('rsq_nx_wait_body', { d: dayText(q.sent_at, t, now) });
    buttons = (
      <>
        {step === 'follow' && on.call && (
          <a href={on.call} className={NX_P} data-testid={`${testid}-call`}><Phone size={15} aria-hidden="true" />{t('rsq_nx_call')}</a>
        )}
        {step === 'wait' && (
          <button type="button" className={NX_P} onClick={on.accept} disabled={off} data-testid={`${testid}-accept`}>
            {spin || <Check size={15} aria-hidden="true" />}{t('conv_cta_accept')}
          </button>
        )}
        {on.remind && (
          <button type="button" className={step === 'follow' && !on.call ? NX_P : NX_Q} onClick={on.remind} disabled={off}
                  data-testid={`${testid}-remind`}>
            <Send size={15} aria-hidden="true" />{t('rsq_nx_remind')}
          </button>
        )}
      </>
    );
  } else if (step === 'plan') {
    title = t('rsq_nx_plan');
    body = t('rsq_nx_plan_body', { d: dayText(q.decided_at, t, now) || '–' });
    buttons = (
      <>
        <button type="button" className={NX_P} onClick={on.plan} disabled={off} data-testid={`${testid}-plan`}>
          <CalendarPlus size={15} aria-hidden="true" />{t('conv_cta_plain')}
        </button>
        {on.jobHref && <Link to={on.jobHref} className={NX_Q} data-testid={`${testid}-job`}><Briefcase size={15} aria-hidden="true" />{t('rsq_nx_to_job')}</Link>}
      </>
    );
  } else if (step === 'job') {
    title = t('rsq_nx_to_job');
    body = t('rsq_nx_job_body', { n: q.job_number || '' });
    buttons = on.jobHref && (
      <Link to={on.jobHref} className={NX_P} data-testid={`${testid}-job`}><Briefcase size={15} aria-hidden="true" />{t('rsq_nx_to_job')}</Link>
    );
  } else {
    title = t('rsq_nx_copy');
    body = q.status === 'expired' ? t('rsq_nx_expired_body') : t('rsq_nx_lost_body');
    buttons = (
      <>
        <button type="button" className={NX_P} onClick={on.copy} disabled={off} data-testid={`${testid}-copy`}>
          {spin || <Copy size={15} aria-hidden="true" />}{t('rsq_nx_copy')}
        </button>
        {on.reopen && (
          <button type="button" className={NX_Q} onClick={on.reopen} disabled={off} data-testid={`${testid}-reopen`}>
            <RotateCcw size={15} aria-hidden="true" />{t('rsq_nx_reopen')}
          </button>
        )}
      </>
    );
  }
  if (locked) body = <>{body}<span className="block mt-1.5 font-semibold" data-testid={`${testid}-locked`}>{locked}</span></>;
  return <NextStep kicker={kicker} title={title} body={body} testid={testid}>{buttons}</NextStep>;
}

/** tel: link from a stored number, or null. */
export const telOf = (phone) => {
  const p = String(phone || '').replace(/[^\d+]/g, '');
  return p.length >= 5 ? `tel:${p}` : null;
};
