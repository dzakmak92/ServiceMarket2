import React from 'react';
import { Link } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { fmtEur } from '../../utils/money';
import { canRedraft, isoDe, noteKeys, periodHref, redraftNote, redraftReady, spanDe, stateTone } from '../../utils/periodLogic';

/* The billed and due periods of one contract (package B4-ABO): used for a
   Wartungsvertrag and for the owner's Abo. `billing` is the server's answer;
   nothing is computed here. Buttons only make drafts. `links` is off where
   the invoices belong to another account than the one signed in. */

const LINE = '#e6d6b8';
const TONE = {
  info: 'bg-[#d9e7eb] text-[#1a4a5c]', ok: 'bg-[#e3f1e6] text-green-text',
  warn: 'bg-[#fbeee0] text-[#7a4a10]', muted: 'bg-[#f7ead2] text-ink-muted',
};

export default function PeriodList({ billing, t, busy, onDrafts, onRedraft, links = true, btnClass, testid = 'periods' }) {
  const { due = [], periods = [], next, blocked } = billing;
  const row = 'flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-[13.5px] text-ink';
  return (
    <div data-testid={testid}>
      {due.length > 0 && (
        <div className="rounded-lg p-3 mb-2" style={{ border: '1.5px dashed #c9b48e' }} data-testid={`${testid}-due`}>
          <b className="block text-[13.5px] font-semibold">{t('b4a_due_n', { n: due.length })}</b>
          {due.map((p) => (
            <div key={p.start} className="flex justify-between gap-3 text-[13px] text-ink-muted">
              <span>{spanDe(p.service_start, p.service_end)}</span>
              <span className="tabular-nums whitespace-nowrap">{fmtEur(p.amount)}</span>
            </div>
          ))}
          {!blocked && (
            <button type="button" className={`${btnClass} mt-2`} disabled={!!busy} onClick={onDrafts} data-testid={`${testid}-create`}>
              {busy === 'drafts' && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('b4a_create_drafts')}
            </button>
          )}
          <p className="text-[12.5px] text-ink-muted mt-1.5">{t('b4a_drafts_hint')}</p>
        </div>
      )}
      {next && (
        <p className="text-[13px] text-ink-muted py-1" data-testid={`${testid}-next`}>
          {t('b4a_next', { span: spanDe(next.service_start, next.service_end), v: fmtEur(next.amount) })}
        </p>
      )}
      {periods.map((p) => (
        <div key={p.id} className={row} style={{ borderTop: `1px solid ${LINE}` }} data-testid={`${testid}-row`} data-state={p.state}>
          <span className="flex-1 min-w-[150px]">{spanDe(p.service_start, p.service_end)}</span>
          <span className="tabular-nums whitespace-nowrap">{fmtEur(p.amount)}</span>
          <span className={`rounded-full px-2 py-0.5 text-[12px] font-semibold whitespace-nowrap ${TONE[stateTone(p.state)]}`}>
            {t(`b4a_state_${p.state}`)}{p.invoice_number ? ` · ${p.invoice_number}` : ''}
          </span>
          {canRedraft(p) ? (
            <button type="button" className={btnClass} disabled={!!busy || !!blocked || !redraftReady(p)} onClick={() => onRedraft(p)}
                    data-testid={`${testid}-redraft`}>
              {busy === p.id && <Loader2 size={14} className="animate-spin" aria-hidden="true" />}{t('b4a_redraft')}
            </button>
          ) : links && (
            <Link to={periodHref(p)} className="text-[13px] font-semibold text-teal">{t('b4a_open')}</Link>
          )}
          <RedraftNote p={p} t={t} testid={testid} />
        </div>
      ))}
      {periods.some((p) => p.state === 'deleted') && (
        <p className="text-[12.5px] text-[#7a4a10] mt-1" data-testid={`${testid}-deleted-note`}>{t('b4a_deleted_note')}</p>
      )}
      {!due.length && !periods.length && !next && !blocked && (
        <p className="text-[13px] text-ink-muted">{t('b4a_nothing')}</p>
      )}
      {noteKeys(billing).map((k) => (
        <p key={k} className="text-[12.5px] text-ink-muted mt-1" data-testid={`${testid}-${k}`}>{t(k)}</p>
      ))}
    </div>
  );
}

/* What a new draft for this period would bill now, when that is not what the
   row says: the contract went on, was cut, or the period is not over. */
function RedraftNote({ p, t, testid }) {
  const note = redraftNote(p);
  if (!note) return null;
  const r = p.redraft;
  return (
    <span className={`basis-full text-[12.5px] ${note.tone === 'warn' ? 'text-[#7a4a10] font-semibold' : 'text-ink-muted'}`}
          data-testid={`${testid}-redraft-note`}>
      {t(note.key, { d: note.d, span: spanDe(r.service_start, r.service_end), v: fmtEur(r.amount) })}
    </span>
  );
}

/** What was agreed from when: the history, newest last. */
export function TermList({ terms, t, busy, onRemove, btnClass, testid = 'terms' }) {
  return (
    <ul className="grid" data-testid={testid}>
      {terms.map((x) => (
        <li key={x.id || x.valid_from} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-1.5 text-[13px] text-ink"
            style={{ borderTop: `1px solid ${LINE}` }} data-testid={`${testid}-row`}>
          <span className="flex-1 min-w-[180px]">
            <b className="font-semibold">{t('b4a_from', { d: isoDe(x.valid_from) })}</b>
            {': '}
            {[x.plan_name,
              x.paused ? t('b4a_not_billed')
                : x.price_month != null ? t('b4a_per_month_net', { v: fmtEur(x.price_month) }) : null,
              x.paused ? null : t(`billing_${x.billing}`)].filter(Boolean).join(' · ')}
            {x.future && <span className="text-ink-muted"> ({t('b4a_future')})</span>}
          </span>
          {x.future && onRemove && (
            <button type="button" className={btnClass} disabled={!!busy} onClick={() => onRemove(x)} data-testid={`${testid}-remove`}>
              {t('b4a_take_back')}
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
