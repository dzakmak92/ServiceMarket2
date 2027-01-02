import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { FolderOpen, FileDown, Share2, Trash2, Loader2 } from 'lucide-react';
import api from '../../../api/client';
import LoadError from '../../../components/LoadError';
import { fmtEur, fmtNum, fmtQty } from '../../../utils/money';
import { Box, KV, StepRail, Tag, Btn, LINE } from '../arbeit/ui';
import { customerOf } from '../arbeit/JobAkte';
import {
  verdictOf, headTagParts, tagOf, quoteSteps, vatPct, counts, rawNet, lineNet, bottomDiscounts, TIER_KEY,
} from './angeboteLogic';
import { Legend, railSteps, QuoteNext, telOf } from './AkteParts';

const VERDICTS = [
  { key: 'open', on: 'bg-[#d9e7eb] text-teal-deep' },
  { key: 'won', on: 'bg-[#e4efe0] text-[#3b6f32]' },
  { key: 'lost', on: 'bg-[#f8e1e4] text-[#ab3c4a]' },
];

/**
 * The Angebot beside the list (design 07): where it stands, what it is
 * worth, the one move that takes it on, and its positions. The lines come
 * from GET /api/quotes/{id}, the address and the job's dates from
 * GET /api/jobs/{job_id}. Every button calls back into QuotesPage, which
 * keeps all the logic it had: send, PDF, verdicts, convert, delete.
 */
export default function QuoteAkte({ q, t, on, busy, shared, reloadKey, now }) {
  const [detail, setDetail] = useState(null);
  const [failed, setFailed] = useState(null);
  const [again, setAgain] = useState(0);
  const [job, setJob] = useState(null);
  useEffect(() => {
    let live = true;
    api.get(`/api/quotes/${q.id}`).then(({ data }) => { if (live) { setDetail(data); setFailed(null); } })
      .catch((e) => { if (live) { setDetail(null); setFailed(e); } });
    if (q.job_id) {
      api.get(`/api/jobs/${q.job_id}`).then(({ data }) => { if (live) setJob(data); }).catch(() => { if (live) setJob(null); });
    } else setJob(null);
    return () => { live = false; };
  }, [q.id, q.job_id, reloadKey, again]);

  const v = verdictOf(q);
  const steps = useMemo(() => railSteps(quoteSteps(q, job, now), t, now), [q, job, t, now]);
  const cust = customerOf(job?.customer);
  const where = [job?.site_address || cust.address,
    [job?.site_postal_code || cust.postal_code, job?.site_city || cust.city].filter(Boolean).join(' ')]
    .filter(Boolean).join(', ');
  const lines = detail?.lines || [];
  const cut = useMemo(() => bottomDiscounts(detail?.lines || []), [detail]);
  const p = vatPct(q);
  const canShare = q.status === 'draft' || !!q.share_token;
  const head = headTagParts(q, now).map(([k, vars]) => t(k, vars)).join(' · ');
  const jobHref = q.job_id ? `/auftraege?job=${q.job_id}` : null;

  return (
    <div className="grid gap-4 p-5 xl:p-6" data-testid="rsq-akte" data-id={q.id}>
      <header className="flex flex-col xl:flex-row items-start gap-3 xl:gap-4">
        <div className="min-w-0 flex-1 grid gap-1.5">
          <span className="flex gap-1.5">
            <Tag tone={tagOf(q, now).tone} testid="rsq-akte-tag">{head}</Tag>
            {q.tier_name && <Tag testid="rsq-akte-tier">{t(TIER_KEY[q.tier])}</Tag>}
          </span>
          <h2 className="font-headings font-bold text-[24px] leading-[30px] text-ink" data-testid="rsq-akte-title">
            {q.title || q.job_title || t('quote')}
          </h2>
          <p className="text-[13.5px] text-ink-muted">
            {[q.customer_name, where, q.quote_number || q.job_number].filter(Boolean).join(' · ')}
          </p>
        </div>
        <div className="flex flex-wrap xl:justify-end gap-2 shrink-0">
          <Btn as={Link} to={`/quotes/${q.id}`} data-testid="rsq-akte-open">
            <FolderOpen size={17} aria-hidden="true" />{t('ar_open_file')}
          </Btn>
          <Btn type="button" onClick={() => on.pdf(q)} disabled={busy} data-testid="rsq-akte-pdf">
            {busy ? <Loader2 size={17} className="animate-spin" aria-hidden="true" /> : <FileDown size={17} aria-hidden="true" />}
            {t('quote_pdf')}
          </Btn>
        </div>
      </header>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] gap-4 items-start">
        <div className="grid gap-4 min-w-0">
          <Box title={t('rsq_flow')} right={<Legend t={t} />} testid="rsq-akte-flow">
            <StepRail steps={steps} testid="rsq-akte-steps" />
          </Box>
          {/* The three verdicts, as on the list rows before: every one
              reachable from every other, the one set is inert, a replaced
              version has none. Next to them what the ••• menu held. */}
          <Box title={t('rsq_state')} testid="rsq-akte-state">
            {v && (
              <div className="grid grid-cols-3 rounded-[10px] p-[3px] gap-[3px]" style={{ background: '#f7ead2' }}
                   role="group" aria-label={t('quote_verdict')} data-testid="quote-verdict">
                {VERDICTS.map((x) => {
                  const cur = x.key === v;
                  return (
                    <button key={x.key} type="button" aria-pressed={cur} disabled={cur || busy}
                            onClick={() => on.verdict(q, x.key)} data-testid={`quote-verdict-${x.key}`}
                            className={`h-9 rounded-lg text-[13px] font-semibold inline-flex items-center justify-center gap-1.5 min-w-0 ${
                              cur ? `${x.on} shadow-sm` : 'text-ink-muted hover:text-ink hover:bg-paper/60'} disabled:cursor-default`}>
                      <span className="truncate">{t(`rsq_v_${x.key}`)}</span>
                    </button>
                  );
                })}
              </div>
            )}
            <div className="flex flex-wrap gap-x-4 gap-y-1 mt-3 text-[13px] font-semibold">
              {canShare && (
                <button type="button" onClick={() => on.share(q)} disabled={busy} data-testid="quote-share"
                        className="inline-flex items-center gap-1.5 text-teal hover:underline disabled:opacity-60">
                  <Share2 size={14} aria-hidden="true" />{q.status === 'draft' ? t('quote_row_send') : t('quote_row_share')}
                </button>
              )}
              {q.status === 'draft' && (
                <button type="button" onClick={() => on.remove(q)} disabled={busy} data-testid="quote-menu-delete"
                        className="inline-flex items-center gap-1.5 text-ink-muted hover:text-red-text disabled:opacity-60">
                  <Trash2 size={14} aria-hidden="true" />{t('delete')}
                </button>
              )}
            </div>
            {shared && (
              <p className="text-[12px] text-teal font-semibold mt-2" role="status" data-testid="quote-shared">{t('quote_row_shared')}</p>
            )}
          </Box>
        </div>

        <div className="grid gap-4 min-w-0">
          <Box title={t('rsq_amount')} testid="rsq-akte-amount">
            {cut.off > 0 && (
              <KV muted k={cut.pct ? t('quote_doc_discount').replace('{pct}', fmtQty(cut.pct)) : t('disc_line')}
                  v={`−${fmtEur(cut.off)}`} />
            )}
            <KV k={t('net')} v={fmtEur(q.net_total)} />
            {Number(q.discount_pct || 0) > 0 && (
              <KV muted k={t('rsq_k_discount', { p: fmtQty(q.discount_pct) })} v={t('rsq_k_included')} />
            )}
            <KV muted k={p == null ? t('rsq_k_vat') : t('rsq_k_vat_p', { p: fmtNum(p, p % 1 ? 1 : 0) })} v={fmtEur(q.vat_total)} />
            <KV sum k={t('rsq_gross')} v={fmtEur(q.gross_total)} testid="rsq-akte-gross" />
          </Box>
          <QuoteNext q={q} t={t} now={now} busy={busy} testid="rsq-next" on={{
            send: () => on.share(q),
            remind: q.share_token ? () => on.share(q) : null,
            call: telOf(q.customer_phone),
            accept: () => on.verdict(q, 'won'),
            plan: () => on.plan(q),
            jobHref,
            copy: () => on.copy(q),
            reopen: () => on.verdict(q, 'open'),
            edit: `/quotes/${q.id}`,
          }} />
          <Box title={<>{t('rsq_lines')}<span className="inline-flex items-center h-5 px-1.5 rounded-md text-[12px] font-semibold bg-[#f7ead2] text-ink-muted">{lines.length}</span></>}
               testid="rsq-akte-lines">
            {failed && !detail ? (
              <LoadError compact error={failed} onRetry={() => setAgain((n) => n + 1)} />
            ) : !detail ? (
              <div className="flex justify-center py-4"><Loader2 size={18} className="text-teal animate-spin" /></div>
            ) : lines.length === 0 ? (
              <p className="text-[13px] text-ink-muted">{t('rsq_no_lines')}</p>
            ) : (
              <ul className="grid">
                {lines.map((l, i) => (
                  <li key={l.id} className="flex items-start justify-between gap-3 py-2.5 first:pt-0 last:pb-0"
                      style={{ borderTop: i ? `1px solid ${LINE}` : undefined }}>
                    <span className="min-w-0">
                      <span className="block text-[14px] leading-5 text-ink">{l.description}</span>
                      <small className="block text-[12px] text-ink-muted">
                        {fmtQty(l.qty, l.unit, t)} × {fmtEur(l.unit_price)}
                      </small>
                    </span>
                    <span className={`text-[14px] tabular-nums whitespace-nowrap ${counts(l) ? 'text-ink' : 'text-ink-muted'}`}>
                      {counts(l) ? fmtEur(cut.of(l) ?? lineNet(l)) : `+ ${fmtEur(rawNet(l))}`}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Box>
        </div>
      </div>
    </div>
  );
}
