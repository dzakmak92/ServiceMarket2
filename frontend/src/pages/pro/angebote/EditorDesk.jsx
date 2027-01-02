import React, { Fragment, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronLeft, FileDown, Save, Loader2, Pencil, Plus, AlertCircle, CalendarPlus, Check, Ban,
  Repeat, Calculator, Copy, Briefcase, BookOpen,
} from 'lucide-react';
import { fmtEur, fmtNum, fmtDate, fmtPct, fmtQty, moneyLocale } from '../../../utils/money';
import { coName } from '../../../utils/changeOrder';
import { oz } from '../../../utils/quoteTitles';
import { Box, StepRail, Tag, Btn, LINE, SUNK } from '../arbeit/ui';
import { customerOf } from '../arbeit/JobAkte';
import {
  verdictOf, headTagParts, tagOf, quoteSteps, stripCells, vatPct, counts, rawNet, lineNet, discountEur, bottomDiscounts, TIER_KEY,
} from './angeboteLogic';
import { RStrip, Konto, Legend, railSteps, QuoteNext, telOf } from './AkteParts';
import LineFields from './LineFields';

const COLS = 'grid grid-cols-[44px_minmax(0,1fr)_88px_96px_104px_44px] gap-x-2 items-start';
const OPEN = ['draft', 'sent', 'viewed', 'negotiating'];

/** 1.746,40 — two places, no sign: the money columns of the document. */
const money2 = (v) => new Intl.NumberFormat(moneyLocale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 })
  .format(Number(v || 0));

const initials = (name) => (name || '').split(/\s+/).filter((w) => /^[A-Za-zÄÖÜäöü]/.test(w))
  .slice(0, 2).map((w) => w[0].toUpperCase()).join('') || '—';

/**
 * One Angebot on a desk (design 08): the Akte head, the register strip, the
 * document as the customer gets it — with the pen on every position while it
 * can still be changed — and beside it the next step, the Kontoblatt, the
 * Verlauf and what else can be done with it.
 *
 * Layout only: QuoteEditorPage keeps the lines, the preview total, saving
 * (in place for a draft, as a new version once sent), the terms and the
 * document panel, and passes them down. Below 1024 px the page renders its
 * phone layout instead.
 */
export default function EditorDesk({
  t, quote, lines, sections, job, profile, editing, setEditing, setLine, addLine, addAlternative,
  removeLine, editable, pending, dirty, previewNet, busy, error, contractOffer, on, terms, docPanel, fromCatalog,
  locked = '', missing = -1,
}) {
  const now = useMemo(() => new Date(), []);
  const cells = useMemo(() => stripCells(quote, job), [quote, job]);
  const verlauf = useMemo(() => railSteps(quoteSteps(quote, null, now).filter((s) => s.key !== 'job'), t, now),
    [quote, t, now]);
  const cust = customerOf(job?.customer);
  const street = job?.site_address || cust.address;
  const town = [job?.site_postal_code || cust.postal_code, job?.site_city || cust.city].filter(Boolean).join(' ');
  const head = headTagParts(quote, now).map(([k, vars]) => t(k, vars)).join(' · ');
  const won = verdictOf(quote) === 'won';
  const net = dirty ? previewNet : Number(quote.net_total);
  const disc = Number(quote.discount_pct || 0);
  const cut = useMemo(() => bottomDiscounts(lines), [lines]);
  const p = vatPct(quote);
  const jobHref = quote.job_id ? `/auftraege?job=${quote.job_id}` : null;
  const cos = job?.change_orders || [];
  const biz = profile?.business_name || '';
  const bizAddr = [profile?.business_address,
    [profile?.business_postal_code, profile?.business_city].filter(Boolean).join(' ')].filter(Boolean).join(', ');

  const hrefOf = (c) => {
    if (!quote.job_id) return null;
    if (c.key === 'request' && job?.lead_captured_at) return `/anfragen/${quote.job_id}`;
    if (['job', 'abnahme', 'invoice'].includes(c.key) && won) return `/projects/${quote.job_id}`;
    if (c.key === 'recurring') return '/recurring';
    return null;
  };

  let pos = 0;
  const chip = 'inline-flex items-center gap-1.5 text-[13.5px] font-semibold disabled:opacity-50';

  return (
    <div className="min-h-screen bg-cream pb-12">
      <div className="px-6 xl:px-8 py-6 max-w-[1500px] mx-auto">
        <Link to={`/quotes?q=${quote.id}`} data-testid="rsq-crumb"
              className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-teal mb-1.5">
          <ChevronLeft size={16} aria-hidden="true" />{t('quotes')}
          <span className="text-ink-muted font-medium">· {t('rsq_akte')}</span>
        </Link>
        <div className="flex items-end justify-between gap-5 mb-3.5">
          <div className="min-w-0 grid gap-1">
            <span className="flex gap-1.5">
              <Tag tone={tagOf(quote, now).tone} testid="rsq-ed-tag">{head}</Tag>
              {quote.has_tiers && TIER_KEY[quote.tier] && <Tag testid="quote-editor-tier">{t(TIER_KEY[quote.tier])}</Tag>}
            </span>
            <h1 className="font-headings font-bold text-[28px] leading-[34px] text-ink mt-1" data-testid="rsq-ed-title">
              {quote.title || quote.job_title || t('quote')}
            </h1>
            <p className="text-[14px] text-ink-muted">
              {[quote.customer_name, [street, town].filter(Boolean).join(', '),
                quote.quote_number, quote.job_number, `v${quote.version || 1}`].filter(Boolean).join(' · ')}
            </p>
          </div>
          <div className="flex gap-2 shrink-0">
            {editable && (
              <Btn type="button" primary={dirty} onClick={on.save} disabled={!!busy || !dirty}
                   data-testid="quote-editor-save" className="disabled:opacity-50">
                {busy === 'save' ? <Loader2 size={17} className="animate-spin" aria-hidden="true" />
                  : quote.status === 'draft' ? <Save size={17} aria-hidden="true" /> : <Pencil size={17} aria-hidden="true" />}
                {quote.status === 'draft' ? t('save') : t('quote_save_revision')}
              </Btn>
            )}
            <Btn type="button" onClick={on.openPdf} disabled={!!busy || !!locked} title={locked || undefined} data-testid="quote-editor-pdf">
              {busy === 'pdf' ? <Loader2 size={17} className="animate-spin" aria-hidden="true" /> : <FileDown size={17} aria-hidden="true" />}
              {t('quote_pdf')}
            </Btn>
          </div>
        </div>

        <RStrip cells={cells} t={t} hrefOf={hrefOf} testid="rsq-strip" />

        <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_336px] gap-5 items-start mt-4">
          <div className="grid gap-4 min-w-0">
            {error && (
              <div className="flex items-start gap-2 rounded-xl bg-paper px-4 py-3 text-[13.5px] text-red-text" role="alert"
                   style={{ border: '1px solid #efc3c9' }} data-testid="quote-editor-error">
                <AlertCircle size={16} className="mt-0.5 shrink-0" aria-hidden="true" /><span>{error}</span>
              </div>
            )}
            <section className="bg-paper rounded-2xl p-6 min-w-0" style={{ border: `1px solid ${LINE}` }} data-testid="rsq-sheet">
              {(editable && quote.status !== 'draft') && (
                <p className="mb-3 text-[13px] text-ink-muted flex items-start gap-1.5" data-testid="quote-revision-note">
                  <AlertCircle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />{t('quote_revision_note')}
                </p>
              )}
              {pending && (
                <p className="mb-3 text-[13px]" data-testid="quote-pending-revision">
                  <Link to={`/quotes/${pending}`} className="text-teal underline font-semibold">
                    {t('quote_pending_revision', { v: (quote.version || 1) + 1 })}
                  </Link>
                </p>
              )}
              {!editable && !pending && (
                <p className="mb-3 text-[13px] text-ink-muted flex items-start gap-1.5" data-testid="quote-frozen-note">
                  <AlertCircle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
                  {t(won ? 'quote_accepted_note' : verdictOf(quote) === 'lost' ? 'qf_frozen_lost' : 'qf_frozen_old')}
                </p>
              )}

              {/* The document as the customer reads it: letterhead, address,
                  facts, number, intro, positions, totals. */}
              <div className="bg-paper rounded-[10px] px-5 xl:px-7 py-6 text-[13px] leading-[19px] text-ink"
                   style={{ border: `1px solid ${LINE}`, boxShadow: `6px 6px 0 -1px #f4e7cf, 6px 6px 0 0 ${LINE}` }}
                   data-testid="rsq-paper">
                <div className="flex justify-between gap-4 pb-3" style={{ borderBottom: '2px solid #1a3a52' }}>
                  <div className="min-w-0">
                    <b className="block font-headings text-[16px] leading-5">{biz || '—'}</b>
                    <small className="block text-[11.5px] leading-4 text-ink-muted">
                      {[bizAddr, profile?.vat_id].filter(Boolean).join(' · ')}
                    </small>
                  </div>
                  <span className="w-9 h-9 rounded-lg grid place-items-center font-headings font-bold text-[13px] shrink-0"
                        style={{ border: '1.5px solid #1a3a52' }} aria-hidden="true">{initials(biz)}</span>
                </div>
                <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-4 my-4">
                  <div className="min-w-0">
                    {(biz || bizAddr) && (
                      <small className="block text-[11.5px] text-ink-muted">{[biz, bizAddr].filter(Boolean).join(' · ')}</small>
                    )}
                    <div className="text-[13.5px] leading-[19px]">
                      {quote.customer_name && <div>{quote.customer_name}</div>}
                      {cust.contact_person && <div>{t('rsq_attn', { n: cust.contact_person })}</div>}
                      {street && <div>{street}</div>}
                      {town && <div>{town}</div>}
                    </div>
                  </div>
                  <div className="text-[12px] leading-[18px] text-right text-ink-muted" data-testid="rsq-facts">
                    <div>{t('rsq_quote_of')} <b className="text-ink font-medium">{fmtDate(quote.sent_at || quote.created_at)}</b></div>
                    {quote.valid_until && <div>{t('valid_until')} <b className="text-ink font-medium">{fmtDate(quote.valid_until)}</b></div>}
                    <div>{t('rsq_version', { v: quote.version || 1 })}</div>
                  </div>
                </div>
                <div className="flex items-baseline gap-2.5 mb-1.5">
                  <h2 className="font-headings font-bold text-[21px] leading-[26px]">{t('quote')}</h2>
                  <span className="font-headings font-semibold text-[21px] leading-[26px] tabular-nums">
                    {quote.quote_number || t('rsq_st_draft')}
                  </span>
                </div>
                {quote.intro && <p className="text-[13px] text-ink-muted mb-2.5 whitespace-pre-line">{quote.intro}</p>}

                <div role="table" aria-label={t('rsq_lines')} data-testid="quote-editor-lines">
                  <div role="row" className={`${COLS} px-1.5 py-2 text-[11.5px] font-semibold text-ink-muted`}
                       style={{ background: SUNK, borderBottom: '1px solid #9c8866' }}>
                    <span role="columnheader">{t('rsq_col_pos')}</span>
                    <span role="columnheader">{t('description')}</span>
                    <span role="columnheader" className="text-right">{t('qty')}</span>
                    <span role="columnheader" className="text-right">{t('unit_price')}</span>
                    <span role="columnheader" className="text-right">{t('rsq_col_sum')}</span>
                    <span />
                  </div>
                  {sections.map((sec) => (
                    <Fragment key={sec.key}>
                      {(sections.length > 1 || sec.trade) && (
                        <div role="row" className="flex items-baseline justify-between px-1.5 pt-3 pb-1.5"
                             style={{ borderBottom: `1px solid ${LINE}` }}>
                          <span className="text-[11px] font-semibold uppercase tracking-[.06em] text-ink-muted"
                                data-testid={sec.trade ? `quote-editor-titel-${sec.trade}` : undefined}>{sec.label}</span>
                          <span className="text-[12.5px] font-semibold tabular-nums"
                                data-testid={`quote-editor-subtotal-${sec.trade || sec.kind}`}>
                            {fmtEur(sec.rows.reduce((s, [l]) => s + (cut.of(l) ?? lineNet(l)), 0))}
                          </span>
                        </div>
                      )}
                      {sec.rows.map(([l, i], row) => {
                        pos += 1;
                        const open = editable && editing === i;
                        return (
                          <div key={l.id || i} role="row" data-testid="quote-editor-line"
                               style={{ borderBottom: `1px solid ${LINE}`, background: open ? '#f4f8f9' : undefined }}>
                            <div className={`${COLS} px-1.5 py-2.5`}>
                              <span className="tabular-nums text-ink-muted pt-px">{sec.n ? oz(sec.n, row + 1) : pos}</span>
                              <span className="min-w-0">
                                <span className="block text-[13.5px] leading-[19px]">{(l.description || '').trim() || t('description')}</span>
                                {(Number(l.waste_factor) > 0 || (Number(l.discount_pct) > 0 && cut.of(l) == null)) && (
                                  <small className="block text-[11.5px] text-ink-muted">
                                    {[Number(l.waste_factor) > 0 && `+${fmtPct(Number(l.waste_factor) * 100)} ${t('waste_short')}`,
                                      Number(l.discount_pct) > 0 && cut.of(l) == null && (discountEur(l, lines) != null
                                        ? `−${fmtEur(discountEur(l, lines))} ${t('est_discount')}` : `−${fmtPct(l.discount_pct)}`)].filter(Boolean).join(' · ')}
                                  </small>
                                )}
                                {l.alt_group && (
                                  <small className="block text-[11.5px] font-semibold text-teal" data-testid={`quote-editor-alt-${i}`}>
                                    {l.is_selected ? t('quote_line_alt_base') : t('quote_line_alt')}
                                  </small>
                                )}
                                {l.contingent && (
                                  <small className="block text-[11.5px] font-semibold text-amber-text" data-testid={`quote-editor-contingent-${i}`}>
                                    {t('quote_line_contingent')} <span className="font-normal text-ink-muted">· {t('quote_line_contingent_hint')}</span>
                                  </small>
                                )}
                                {l.is_optional && (
                                  <small className="block text-[11.5px] font-semibold text-amber-text" data-testid={`quote-editor-optional-${i}`}>
                                    {t('quote_line_optional')} <span className="font-normal text-ink-muted">· {t('quote_line_optional_hint')}</span>
                                  </small>
                                )}
                              </span>
                              <span className="text-right tabular-nums whitespace-nowrap">{fmtQty(l.qty, l.unit, t)}</span>
                              <span className="text-right tabular-nums whitespace-nowrap">{money2(l.unit_price)}</span>
                              <span className={`text-right tabular-nums whitespace-nowrap ${counts(l) ? '' : 'text-ink-muted'}`}>
                                {counts(l) ? money2(cut.of(l) ?? lineNet(l)) : `+ ${money2(rawNet(l))}`}
                              </span>
                              <span className="flex justify-end">
                                {editable && (
                                  <button type="button" onClick={() => setEditing(open ? null : i)} aria-expanded={open}
                                          aria-label={t('quote_line_edit')} title={t('quote_line_edit')}
                                          data-testid={`quote-editor-pen-${i}`}
                                          className={`w-8 h-8 rounded-lg grid place-items-center text-teal ${
                                            open ? 'bg-teal/[.16]' : 'hover:bg-teal/[.08]'}`}>
                                    <Pencil size={14} aria-hidden="true" />
                                  </button>
                                )}
                              </span>
                            </div>
                            {open && (
                              <div className="pl-[52px] pr-1.5">
                                <LineFields l={l} i={i} t={t} setLine={setLine} addAlternative={addAlternative}
                                            removeLine={removeLine} canRemove={lines.length > 1} missing={missing === i}
                                            regie={quote.pricing_mode === 'regie'} />
                              </div>
                            )}
                          </div>
                        );
                      })}
                      {editable && (
                        <button type="button" onClick={() => addLine(sec.kind, sec.trade)}
                                data-testid={`quote-editor-add-${sec.trade || sec.kind}`}
                                className="w-full flex items-center gap-1.5 px-1.5 h-9 text-[12.5px] font-semibold text-teal hover:bg-[#fcf6ea]"
                                style={{ borderBottom: `1px solid ${LINE}` }}>
                          <Plus size={14} aria-hidden="true" />{t('add_line')}
                          {sections.length > 1 && <span className="text-ink-muted font-medium">· {sec.label}</span>}
                        </button>
                      )}
                    </Fragment>
                  ))}
                  {!lines.length && <p className="px-1.5 py-4 text-ink-muted">{t('rsq_no_lines')}</p>}
                  {editable && fromCatalog && (
                    <button type="button" onClick={fromCatalog} data-testid="quote-editor-catalog"
                            className="w-full flex items-center gap-1.5 px-1.5 h-9 text-[12.5px] font-semibold text-teal hover:bg-[#fcf6ea]">
                      <BookOpen size={14} aria-hidden="true" />{t('b5da_from_catalog')}
                    </button>
                  )}
                </div>

                <div className="ml-auto w-[300px] max-w-full mt-3 text-[13.5px]" data-testid="rsq-totals">
                  {cut.off > 0 && (
                    <>
                      <div className="flex justify-between px-2 py-1.5 text-ink-muted">
                        <span>{t('disc_subtotal')}</span>
                        <span className="tabular-nums" data-testid="quote-editor-before">
                          {fmtEur(net / (disc < 100 ? 1 - disc / 100 : 1) + cut.off)}
                        </span>
                      </div>
                      <div className="flex justify-between px-2 py-1.5 text-ink-muted">
                        <span>{cut.pct ? t('quote_doc_discount').replace('{pct}', fmtQty(cut.pct)) : t('disc_line')}</span>
                        <span className="tabular-nums text-amber-text font-semibold" data-testid="quote-editor-cut">−{fmtEur(cut.off)}</span>
                      </div>
                    </>
                  )}
                  {disc > 0 && (
                    <div className="flex justify-between px-2 py-1.5 text-ink-muted">
                      <span>{t('quote_doc_discount').replace('{pct}', fmtQty(disc))}</span>
                      <span className="tabular-nums text-amber-text font-semibold" data-testid="quote-editor-discount">
                        −{fmtEur(net / (1 - disc / 100) - net)}
                      </span>
                    </div>
                  )}
                  <div className="flex justify-between px-2 py-1.5">
                    <span>{dirty ? t('net_preview') : t('rsq_sum_net')}</span>
                    <span className="tabular-nums" data-testid="quote-editor-net">{fmtEur(net)}</span>
                  </div>
                  <div className="flex justify-between px-2 py-1.5">
                    <span>{p == null ? t('rsq_k_vat') : t('rsq_k_vat_p', { p: fmtNum(p, p % 1 ? 1 : 0) })}</span>
                    <span className="tabular-nums">{dirty ? t('rsq_k_on_save') : fmtEur(quote.vat_total)}</span>
                  </div>
                  <div className="flex justify-between px-2 pt-2.5 mt-1 font-headings font-bold text-[17px]" style={{ borderTop: '2px solid #1a3a52' }}>
                    <span>{t('rsq_gross_total')}</span>
                    <span className="tabular-nums">{dirty ? '—' : fmtEur(quote.gross_total)}</span>
                  </div>
                </div>
                <p className="text-[11px] leading-[15px] text-ink-muted pt-2 mt-4" style={{ borderTop: `1px solid ${LINE}` }}>
                  {t('rsq_paper_fine')}
                </p>
              </div>

              {/* Terms and the texts around the lines: validity, site-visit
                  reservation, KVA, then the whole document panel. */}
              <div className="mt-5 pt-4" style={{ borderTop: `1px solid ${LINE}` }} data-testid="rsq-terms">
                <h3 className="text-[15px] font-semibold text-ink">{t('rsq_terms')}</h3>
                {terms}
                {docPanel}
              </div>
            </section>

            {editable && dirty && (
              <div className="sticky bottom-3 z-30 flex items-center justify-between gap-3 rounded-xl bg-paper px-4 py-2.5"
                   style={{ border: `1px solid ${LINE}`, boxShadow: '0 -3px 14px rgba(26,58,82,.09)' }} data-testid="quote-editor-bar">
                <span className="text-[13px] text-ink-muted">
                  {t('rsq_unsaved')} · {t('net_preview')} <b className="text-ink tabular-nums">{fmtEur(previewNet)}</b>
                </span>
                <Btn type="button" primary onClick={on.save} disabled={!!busy} data-testid="rsq-bar-save">
                  {busy === 'save' ? <Loader2 size={16} className="animate-spin" aria-hidden="true" /> : <Save size={16} aria-hidden="true" />}
                  {quote.status === 'draft' ? t('save') : t('quote_save_revision')}
                </Btn>
              </div>
            )}
          </div>

          <aside className="grid grid-cols-2 xl:grid-cols-1 gap-3.5 min-w-0 items-start">
            <QuoteNext q={quote} t={t} now={now} busy={!!busy} locked={locked} testid="rsq-next" on={{
              send: on.send,
              remind: quote.share_token ? on.send : null,
              call: telOf(quote.customer_phone),
              accept: on.convert,
              plan: on.convert,
              jobHref,
              copy: on.duplicate,
              reopen: () => on.act('reopen'),
              edit: null,
            }} />
            <Box title={<>{t('rsq_konto')}<Tag tone="muted">{t('qv_gross')}</Tag></>} testid="rsq-konto-box">
              <Konto q={quote} t={t} net={net} preview={dirty} testid="rsq-konto" />
            </Box>
            <Box title={t('rsq_history')} right={<Legend t={t} />} testid="rsq-verlauf">
              <StepRail steps={verlauf} testid="rsq-verlauf-steps" />
            </Box>
            <Box title={t('rsq_more')} testid="rsq-actions">
              {locked && <p className="mb-2.5 text-[13px] font-semibold text-amber-text" data-testid="quote-editor-locked">{locked}</p>}
              <div className="grid gap-2.5 justify-items-start">
                {[...OPEN, 'accepted'].includes(quote.status) && (
                  <button type="button" className={`${chip} text-teal`} disabled={!!busy || !!locked} onClick={on.convert}
                          data-testid="quote-editor-convert">
                    {quote.status === 'accepted' ? <CalendarPlus size={15} /> : <Check size={15} />}
                    {quote.status === 'accepted' ? t('conv_cta_plain') : t('conv_cta_accept')}
                  </button>
                )}
                {contractOffer && (
                  <button type="button" className={`${chip} text-teal`} onClick={on.contract} data-testid="quote-editor-make-contract">
                    <Repeat size={15} />{t('quote_make_contract')}
                  </button>
                )}
                {quote.status === 'draft' && (
                  <button type="button" className={`${chip} text-ink`} disabled={!!busy || !!locked} onClick={on.append}
                          title={locked ? t('quote_append_save_first') : undefined} data-testid="quote-editor-append">
                    <Calculator size={15} />{t('quote_append')}
                  </button>
                )}
                <button type="button" className={`${chip} text-ink`} disabled={!!busy || !!locked} onClick={on.duplicate}
                        data-testid="quote-editor-duplicate">
                  <Copy size={15} />{t('quote_duplicate')}
                </button>
                {OPEN.includes(quote.status) && (
                  <>
                    <button type="button" className={`${chip} text-ink`} disabled={!!busy || !!locked} onClick={() => on.act('accept')}
                            data-testid="quote-editor-accept">
                      <Check size={15} />{t('mark_accepted')}
                    </button>
                    <button type="button" className={`${chip} text-ink`} disabled={!!busy || !!locked} onClick={() => on.act('reject')}
                            data-testid="quote-editor-reject">
                      <Ban size={15} />{t('mark_rejected')}
                    </button>
                  </>
                )}
              </div>
            </Box>
            {/* Extras after acceptance are Nachträge on the job; shown here so
                the quote says where its follow-ups went. */}
            {won && quote.job_id && (
              <Box title={<>{t('rsq_change_orders')}<Tag tone="muted">{cos.length}</Tag></>} testid="rsq-cos">
                {cos.length ? (
                  <ul className="grid gap-1.5 mb-2.5">
                    {cos.map((c) => (
                      <li key={c.id} className="flex justify-between gap-3 text-[13px]">
                        <span className="min-w-0 truncate">{[coName(c.co_number, t), c.title].filter(Boolean).join(' · ')}</span>
                        <span className="tabular-nums whitespace-nowrap text-ink-muted">{fmtEur(c.net_amount)}</span>
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-[13px] text-ink-muted mb-2.5">{t('rsq_change_orders_none')}</p>}
                <Link to={`/projects/${quote.job_id}`} className={`${chip} text-teal`} data-testid="rsq-cos-open">
                  <Briefcase size={15} />{t('rsq_change_orders_open')}
                </Link>
              </Box>
            )}
          </aside>
        </div>
      </div>
    </div>
  );
}
