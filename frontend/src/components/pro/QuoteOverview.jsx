import React from 'react';
import { Link } from 'react-router-dom';
import {
  FileDown, Share2, Send, Briefcase, ExternalLink, ChevronRight, FileText,
  MoreHorizontal,
} from 'lucide-react';
import { fmtEur, fmtEur0, fmtEurBare, moneyLocale } from '../../utils/money';
import { offerWorth } from '../../utils/moneyFigures';
import { daysSince } from '../../utils/jobSteps';
import { tradeOf } from '../../utils/trade';
import { StatusPills, TileCard, toneFor, SKINS } from './JobOverview';
import { RowMenu, useRowMenu } from './CompactRow';
import { groupQuotes, lostSub, oldestFirst } from '../../pages/pro/angebote/angeboteLogic';
import { say } from '../../pages/pro/angebote/AkteParts';

/**
 * The Angebote overview, built from the same parts as Aufträge: a blue total
 * card, round status pills, and cards whose colour is their section —
 * Offen blue, Gewonnen green, Verloren red. The Liste tab keeps the verdict
 * switches; this view is for reading the pile at a glance.
 */

/* What an open pile is worth: tiers of one offer (Basis/Standard/Premium)
   are alternatives, so a group counts once, at its highest price. Defined in
   utils/moneyFigures, which Werkzeuge reads too, so the two cannot disagree. */
export const openWorth = offerWorth;
const PARTS = [
  { key: 'draft', tab: 'open', stroke: 'rgba(255,255,255,.45)', label: 'quote_status_draft' },
  { key: 'out', tab: 'open', stroke: '#ffffff', label: 'quote_status_sent' },
  { key: 'won', tab: 'won', stroke: '#8fe0a0', label: 'quote_verdict_won' },
  { key: 'lost', tab: 'lost', stroke: '#ff9aa6', label: 'quote_verdict_lost' },
];
const QUOTE_PILLS = {
  open: { circle: null, bg: '#fff', border: '#d3dee8', fg: '#1a3a52' },
  won: { circle: '#3f8a4f', bg: '#eef8ef', border: '#c5e2ca', fg: '#2c6b39', tone: 'green' },
  lost: { circle: '#c14655', bg: '#fdeef0', border: '#efc3c9', fg: '#8e2b38', tone: 'red' },
};
const TABS = [
  { key: 'open', labelKey: 'quote_verdict_open' },
  { key: 'won', labelKey: 'quote_verdict_won' },
  { key: 'lost', labelKey: 'quote_verdict_lost' },
];
const SORT = { open: 'qv_sort_open', won: 'qv_sort_won', lost: 'qv_sort_lost' };

export default function QuoteOverview({
  quotes, byTab, tab, setTab, drafts, draftList, t, share, openPdf, shared, busyId,
  verdictControls, rowMenu,
}) {
  const skin = SKINS.jobs;
  /* From the same list the Offen tab shows. The hero used to sum the raw
     quotes while the tab listed superseded tiers too, so it read "€ 0 offen"
     over a list worth € 3.360. Superseded quotes are in neither now. */
  const openDrafts = byTab.open.filter((q) => q.status === 'draft');
  const openOut = byTab.open.filter((q) => q.status !== 'draft');
  /* Every pile counted the same way: an offer once, at its dearest tier.
     A rejected offer's three tiers were three lost amounts. */
  const amounts = {
    draft: offerWorth(openDrafts), out: offerWorth(openOut),
    won: offerWorth(byTab.won), lost: offerWorth(byTab.lost),
  };
  const n = { draft: openDrafts.length, out: openOut.length };
  /* The headline figure, exactly as Werkzeuge computes it
     (openQuoteFigures): the whole Offen list, each offer once. */
  const openTotal = offerWorth(byTab.open);
  const ringTotal = openTotal + amounts.won + amounts.lost;
  const R = 30; const C = 2 * Math.PI * R;
  let acc = 0;
  const arcs = PARTS.map((p) => {
    const len = ringTotal > 0 ? (amounts[p.key] / ringTotal) * C : 0;
    const a = { ...p, len, off: acc }; acc += len; return a;
  }).filter((a) => a.len > 0);

  // In the order the line above the cards promises (SORT).
  const rows = tab === 'drafts' ? [] : tab === 'open' ? oldestFirst(byTab.open)
    : (groupQuotes(quotes, tab)[0]?.rows || []);
  const leadSum = tab === 'open' ? openTotal : offerWorth(rows);

  return (
    <div className="grid gap-4" data-testid="qv">
      <div className="rounded-[22px] p-[18px] text-paper grid gap-4"
           style={{ background: skin.grad, boxShadow: '0 14px 28px rgba(23,58,94,.26)' }} data-testid="qv-hero">
        <div className="flex items-center gap-4">
          <svg width="76" height="76" viewBox="0 0 76 76" className="shrink-0" aria-hidden="true">
            <circle cx="38" cy="38" r={R} fill="none" stroke="rgba(255,255,255,.18)" strokeWidth="7" />
            {arcs.map((a) => (
              <circle key={a.key} cx="38" cy="38" r={R} fill="none" stroke={a.stroke} strokeWidth="7"
                      strokeDasharray={`${Math.max(a.len - 2, 1)} ${C}`} strokeDashoffset={-a.off}
                      transform="rotate(-90 38 38)" strokeLinecap="round" />
            ))}
          </svg>
          <div className="min-w-0">
            <p className="font-headings font-bold text-[32px] leading-none tabular-nums" data-testid="qv-total">
              {fmtEur0(openTotal)}
            </p>
            <p className="text-[12.5px] mt-1.5 truncate" style={{ color: skin.soft }}>
              {t('qv_sub', { n: n.draft + n.out })}
            </p>
          </div>
        </div>
        <div className="grid grid-cols-4 gap-2">
          {PARTS.map((p) => {
            const on = p.tab === tab;
            return (
              <button key={p.key} type="button" onClick={() => setTab(p.tab)} aria-pressed={on}
                      data-testid={`qv-hero-${p.key}`}
                      className="rounded-xl px-1 min-[400px]:px-2 py-[7px] text-left min-w-0 transition-colors duration-ui"
                      style={on ? { background: '#fff', color: skin.accent }
                        : { background: 'rgba(255,255,255,.10)', border: '1px solid rgba(255,255,255,.14)', color: skin.soft }}>
                <span className="block text-[12px] font-semibold tracking-[-0.02em] truncate">{t(p.label)}</span>
                <span className="block text-[13.5px] min-[400px]:text-[15px] font-bold tabular-nums truncate" style={{ color: on ? skin.accent : '#fff' }}>
                  {fmtEurBare(amounts[p.key])}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Calculations someone started but never turned into a quote. A row,
          not a fourth pill: it is a different kind of thing from a quote. */}
      {drafts.length > 0 && (
        <button type="button" onClick={() => setTab(tab === 'drafts' ? 'open' : 'drafts')}
                data-testid="qv-drafts"
                className="flex items-center gap-3 rounded-2xl px-4 py-3 text-left"
                style={{ background: tab === 'drafts' ? '#fff6e6' : '#fff', border: '1.5px solid #f0d5a6' }}>
          <span className="w-8 h-8 rounded-[10px] grid place-items-center shrink-0"
                style={{ background: '#e0951f', color: '#fff' }}>
            <FileText size={16} aria-hidden="true" />
          </span>
          <span className="flex-1 min-w-0">
            <span className="block text-[13.5px] font-bold text-ink">{t('qv_drafts', { n: drafts.length })}</span>
            <span className="block text-[12px] text-ink-muted truncate">{t('qv_drafts_sub')}</span>
          </span>
          <ChevronRight size={18} className="text-ink-faint shrink-0"
                        style={{ transform: tab === 'drafts' ? 'rotate(90deg)' : 'none' }} aria-hidden="true" />
        </button>
      )}

      {tab === 'drafts' ? draftList : (
        <>
          <StatusPills tabs={TABS} tab={tab} counts={{ open: byTab.open.length, won: byTab.won.length, lost: byTab.lost.length }}
                       onPick={setTab} skin={skin} t={t} styles={QUOTE_PILLS}
                       lead={rows.length ? { text: `${t(`quote_verdict_${tab}`)} · ${t(SORT[tab])}`, amount: fmtEur(leadSum) } : null} />
          {rows.length ? (
            <div className="grid gap-3" data-testid={`qv-list-${tab}`}>
              {rows.map((q) => (
                <QuoteTile key={q.id} q={q} tab={tab} t={t} share={share} openPdf={openPdf}
                           shared={shared === q.id} busy={busyId === q.id} skin={skin}
                           controls={verdictControls?.(q)} menu={rowMenu?.(q)} />
              ))}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-sm-border bg-cream-soft px-4 py-6 text-center"
                 data-testid="qv-empty">
              <p className="text-[13px] text-ink-soft">{t(`quote_empty_${tab}`)}</p>
              {tab === 'open' && (
                <Link to="/estimate" className="inline-block mt-3 min-h-[44px] leading-[44px] px-4 rounded-xl border border-sm-border bg-paper text-[13px] font-bold text-teal">
                  {t('ov_calculate')}
                </Link>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

const Q_STEPS = ['qv_step_created', 'qv_step_sent', 'qv_step_viewed', 'qv_step_answer'];

function quoteStates(q) {
  const decided = ['accepted', 'converted', 'rejected', 'expired'].includes(q.status);
  const done = [
    true,
    q.status !== 'draft' || !!q.sent_at,
    !!q.first_viewed_at || Number(q.viewed_count || 0) > 0 || q.status === 'viewed' || q.status === 'negotiating' || decided,
    decided,
  ];
  const last = done.reduce((a, d, i) => (d ? i : a), -1);
  return done.map((d, i) => (d ? 'done' : i === last + 1 ? 'now' : 'wait'));
}

function QuoteTile({ q, tab, t, share, openPdf, shared, busy, skin, controls, menu }) {
  const { open: menuOpen, setOpen: setMenuOpen, ref } = useRowMenu();
  const why = q.status === 'rejected' ? say(t, lostSub(q)) : '';
  const trade = tradeOf(q.job_category || q.category, q.title || q.job_title);
  const tone = toneFor(tab === 'won' ? 'green' : tab === 'lost' ? 'red' : 'blue', skin);
  const open = `/quotes/${q.id}`;
  const age = daysSince(q.sent_at || q.created_at);
  const decidedOn = q.decided_at ? new Date(q.decided_at) : null;
  const big = tab === 'open'
    ? (age != null ? (age === 1 ? t('ov_day_one') : t('ov_days', { n: age })) : '—')
    : decidedOn ? decidedOn.toLocaleDateString(moneyLocale(), { day: 'numeric', month: 'short' }) : '—';
  const sub = [q.tier_name, q.customer_name, q.quote_number].filter(Boolean).join(' · ') || q.job_number || '';

  const icons = [
    { key: 'pdf', icon: FileDown, label: t('quote_pdf'), onClick: () => openPdf(q.id), disabled: busy },
  ];
  if (tab === 'open' && q.status !== 'draft' && q.share_token) {
    icons.push({ key: 'share', icon: Share2, label: t('quote_row_share'), onClick: () => share(q), disabled: busy });
  }
  let primary;
  if (tab === 'open' && q.status === 'draft') primary = { key: 'send', icon: Send, label: t('qv_send'), onClick: () => share(q), disabled: busy };
  else if (tab === 'open') primary = { key: 'follow', icon: Send, label: t('ov_follow_up'), to: open };
  else if (tab === 'won' && q.job_id) primary = { key: 'job', icon: Briefcase, label: t('nav_jobs_one'), to: `/projects/${q.job_id}` };
  else primary = { key: 'open', icon: ExternalLink, label: t('ov_open'), to: open };

  return (
    <div ref={ref} className="grid gap-1.5">
      <TileCard tone={tone} to={open} trade={trade} testid={`qv-q-${q.id}`} status={q.status}
                title={q.title || q.job_title || t('quote')} sub={sub}
                big={big} small={t(`quote_status_${q.status}`) || q.status}
                states={quoteStates(q)} labels={Q_STEPS.map((k) => t(k))}
                amount={fmtEur(q.gross_total)} note={t('qv_gross')}
                icons={controls ? [] : icons} primary={controls ? null : primary}
                actions={controls && (
                  /* The same three verdicts and ••• as a list row (B1): PDF,
                     sending and the rest moved into the menu. */
                  <span className="flex items-center gap-1.5">
                    {controls}
                    <button type="button" onClick={() => setMenuOpen((v) => !v)} aria-expanded={menuOpen}
                            aria-label={t('quote_row_more')} title={t('quote_row_more')} data-testid="qv-more"
                            className={`tap-44 w-9 min-[380px]:w-10 h-9 rounded-[11px] border border-sm-border grid place-items-center
                                        ${menuOpen ? 'bg-ink text-paper' : 'bg-paper text-ink'}`}>
                      <MoreHorizontal size={16} aria-hidden="true" />
                    </button>
                  </span>
                )}
                below={(
                  <>
                    {why && (
                      <p className="px-[13px] pb-2.5 text-[13px] text-ink-soft [overflow-wrap:anywhere]" data-testid="quote-why">{why}</p>
                    )}
                    {menuOpen && menu && (
                      <RowMenu items={menu} testid="qv-menu" className="mx-[13px] mb-[11px]"
                               onPick={() => setMenuOpen(false)} />
                    )}
                  </>
                )} />
      {shared && (
        <p className="text-[12px] text-teal font-semibold px-1" role="status" data-testid="quote-shared">
          {t('quote_row_shared')}
        </p>
      )}
    </div>
  );
}
