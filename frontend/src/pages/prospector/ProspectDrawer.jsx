import React, { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import {
  X, Phone, Mail, Globe, MapPin, Star, ExternalLink, RefreshCw, Ban, ShieldCheck, Send, Check, UserRound,
  StickyNote, PhoneCall, FileText, Users, AtSign, Trash2, LocateFixed, LayoutTemplate, Upload, Sparkles,
  ArrowRight, CalendarClock, Loader2, AlertTriangle, Info, Download, Eraser, Link2, UserPlus,
} from 'lucide-react';
import api, { formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import { STATUS, WEB, WEB_PARTS, WebBadge, fitParts, fmtDate, fmtDateTime, isoDay, mapsUrl } from './lib';

/* The profile of one business. Four tabs instead of one long scroll:
   Overview answers "who is this and what do I do next", the rest is there
   when needed. Every control says in words what it does. */

const KINDS = [
  ['note', 'Note', StickyNote, null], ['letter', 'Letter', FileText, 'letter'], ['call', 'Call', PhoneCall, 'phone'],
  ['email', 'E-mail', AtSign, 'email'], ['meeting', 'Meeting', Users, null],
];
const OUTCOMES = {
  call: ['reached – interested', 'reached – call back', 'reached – not interested', 'no answer', 'voicemail', 'wrong number'],
  letter: ['sent'], email: ['sent', 'replied', 'bounced'], meeting: ['held', 'scheduled', 'cancelled'], note: [],
};
const ACT_ICON = { note: StickyNote, call: PhoneCall, letter: FileText, email: AtSign, meeting: Users, status: Check, consent: ShieldCheck, objection: Ban };
const PRIORITY = ['None', 'Low', 'Medium', 'High'];
const FOLLOW = [['Tomorrow', 1], ['In 3 days', 3], ['In a week', 7], ['In 2 weeks', 14]];
const BUILDING = ['researching', 'building', 'finishing'];
const BUILD_STEPS = [['researching', 'Research'], ['building', 'Design & build'], ['finishing', 'Check & save']];

const Card = ({ title, right, children }) => (
  <section className="rounded-[14px] border border-sm-border bg-paper">
    {(title || right) && (
      <div className="flex items-center justify-between gap-2 px-3.5 pt-3">
        {title && <h3 className="text-[11px] font-bold uppercase tracking-wider text-ink-muted">{title}</h3>}
        {right}
      </div>
    )}
    <div className="px-3.5 pb-3.5 pt-2">{children}</div>
  </section>
);

const Bar = ({ value, max, color = '#2d6a7f' }) => (
  <div className="h-1.5 rounded-full bg-cream-deep overflow-hidden">
    <div className="h-full rounded-full" style={{ width: `${Math.round((value / max) * 100)}%`, background: color }} />
  </div>
);

const Btn = ({ children, onClick, primary, disabled, title, className = '', ...rest }) => (
  <button onClick={onClick} disabled={disabled} title={title} {...rest}
    className={`inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-full text-[12.5px] font-semibold whitespace-nowrap disabled:opacity-45 disabled:cursor-not-allowed ${primary ? 'bg-teal text-paper hover:bg-teal-deep' : 'border border-sm-border bg-paper text-ink hover:border-ink-muted'} ${className}`}>
    {children}
  </button>
);

// Scripts and links work inside a demo; same-origin, top navigation and
// popups that escape the sandbox do not. Matches DEMO_CSP on the server.
const DEMO_SANDBOX = 'allow-scripts allow-popups allow-forms';

/* What to do next, in one sentence. Derived from the stage, the channels the
   law allows, the website rating and whether a demo exists. */
function nextStep(p, ch, demos, build) {
  if (p.do_not_contact) return { tone: 'red', text: 'They objected. Do not contact them on any channel.' };
  if (p.status === 'customer') return { tone: 'green', text: 'Customer. Nothing to chase here.' };
  if (p.status === 'not_interested') return { tone: 'grey', text: 'Not interested. Leave them be unless they come back.' };
  if (p.next_follow_up && p.next_follow_up <= isoDay()) return { tone: 'amber', text: `Follow-up is due (${fmtDate(p.next_follow_up)}). Get in touch, then log it under Activity.` };
  const weak = ['none', 'bad', 'lacking'].includes(p.web_label);
  const allowed = ['letter', 'phone', 'email'].filter((k) => ch[k].allowed).map((k) => ({ letter: 'a letter', phone: 'a call', email: 'an e-mail' }[k]));
  const how = allowed.length ? allowed.join(' or ') : 'a letter';
  if (build && BUILDING.includes(build.status)) return { tone: 'teal', text: 'The demo website is being built. You can close this; it keeps going.' };
  if (weak && demos.length === 0 && ['new', 'researched'].includes(p.status)) return { tone: 'teal', text: `Build a demo website, then send ${how} with it.` };
  if (demos.length > 0 && ['new', 'researched'].includes(p.status)) return { tone: 'teal', text: `The demo is ready. Send ${how} with it, then log it under Activity.` };
  if (p.status === 'contacted') return { tone: 'grey', text: 'Waiting for a reply. Set a follow-up date so it does not slip.' };
  if (p.status === 'replied') return { tone: 'teal', text: 'They replied. Offer a short demo call and log it.' };
  return { tone: 'grey', text: `Research them, then send ${how}.` };
}
const TONE = {
  red: 'bg-red-warn/10 text-red-text border-red-warn/25', amber: 'bg-amber-tint/60 text-amber-text border-amber/30',
  green: 'bg-green-pos/10 text-green-text border-green-pos/25', teal: 'bg-teal-tint/50 text-teal-deep border-teal/20',
  grey: 'bg-cream-soft text-ink-soft border-sm-border',
};

let builderStatus = null; // fetched once per page load

export default function ProspectDrawer({ id, onClose, onChanged, onLocate, catLabel }) {
  const { t } = useLang();
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState('');
  const [tab, setTab] = useState('overview');
  const [act, setAct] = useState({ kind: 'note', outcome: '', body: '', next_follow_up: '', art14_notice: false });
  const [builder, setBuilder] = useState(builderStatus);
  const [build, setBuild] = useState(null);
  const [place, setPlace] = useState(null); // address editor: null = closed
  const [linkEmail, setLinkEmail] = useState('');
  const pollRef = useRef(null);
  const bodyRef = useRef(null);
  const openTab = (k) => { setTab(k); if (bodyRef.current) bodyRef.current.scrollTop = 0; };

  const take = useCallback((data) => { setD(data); setNotes(data.prospect.notes || ''); setBuild(data.build || null); }, []);
  const reload = useCallback(() => api.get(`/api/prospector/${id}`).then(({ data }) => take(data)), [id, take]);

  useEffect(() => {
    setD(null); setTab('overview');
    let live = true;
    api.get(`/api/prospector/${id}`).then(({ data }) => { if (live) take(data); })
      .catch((e) => { toast.error(formatError(e)); onClose(); });
    if (!builderStatus) {
      api.get('/api/prospector/builder/status').then(({ data }) => { builderStatus = data; if (live) setBuilder(data); }).catch(() => {});
    }
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  // While a build runs, ask every 5 s; each ask also moves the job along on the server.
  const buildStatus = build?.status;
  useEffect(() => {
    clearInterval(pollRef.current);
    if (!BUILDING.includes(buildStatus)) return undefined;
    pollRef.current = setInterval(async () => {
      try {
        const { data } = await api.get(`/api/prospector/${id}/build`);
        setBuild(data);
        if (data && data.status === 'done') { toast.success('Demo website is ready'); reload(); onChanged(); }
        if (data && data.status === 'failed') toast.error(data.error || 'The build failed');
      } catch { /* keep polling */ }
    }, build?.mode === 'chat' ? 15000 : 5000);
    return () => clearInterval(pollRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [buildStatus, id, reload, onChanged]);

  const patch = async (body, okMsg) => {
    setBusy(true);
    try {
      const { data } = await api.patch(`/api/prospector/${id}`, body);
      take(data); onChanged(); if (okMsg) toast.success(okMsg);
      return true;
    } catch (e) { toast.error(formatError(e)); return false; } finally { setBusy(false); }
  };
  const post = async (path, body, okMsg) => {
    setBusy(true);
    try {
      const { data } = await api.post(`/api/prospector/${id}/${path}`, body || {});
      take(data); onChanged(); if (okMsg) toast.success(okMsg);
      return true;
    } catch (e) { toast.error(formatError(e)); return false; } finally { setBusy(false); }
  };

  const chatMode = builder?.mode === 'chat';
  const startBuild = async () => {
    const p = d.prospect;
    const how = chatMode
      ? 'A new chat opens in your Claude Code. It reads their Google listing, reviews, website and social pages, builds a private draft and saves it here. It runs on your Claude subscription (no extra bill) and takes about 20–40 minutes. You can keep talking to the chat afterwards to change the page.'
      : `It reads their Google listing, reviews, website and social pages, then designs a private draft. Takes about 10–20 minutes. Uses the paid Claude API: about $${builder?.estimate_usd}, capped at $${builder?.budget_usd}.`;
    if (!window.confirm(`Build a demo website for ${p.name}?\n\n${how}`)) return;
    // Open the tab inside the click so pop-up blockers let it through.
    const tabWin = chatMode ? window.open('', '_blank') : null;
    try {
      const { data } = await api.post(`/api/prospector/${id}/build`);
      setBuild(data);
      if (data?.status === 'failed') { if (tabWin) tabWin.close(); toast.error(data.error || 'Could not start the build'); return; }
      if (tabWin && data?.session_url) tabWin.location.href = data.session_url; else if (tabWin) tabWin.close();
      toast.success(chatMode ? 'Chat started in Claude Code' : 'Build started');
    } catch (e) { if (tabWin) tabWin.close(); toast.error(formatError(e)); }
  };

  // Demo drafts are admin-only: fetch the HTML with the admin's session and
  // show it in a new tab. The tab is opened inside the click so pop-up
  // blockers let it through.
  //
  // The page is never given the app's origin. A demo is written by an LLM
  // from scraped sites, and opened as a blob URL its scripts ran as this app
  // with the admin's cookies. It now renders in an iframe sandboxed without
  // allow-same-origin: an opaque origin, no cookies, no API, no access to
  // this window or the one that opened it.
  const openDemo = async (demo) => {
    const tabWin = window.open('', '_blank');
    try {
      const res = await api.get(`/api/prospector/${id}/demos/${demo.id}`, { responseType: 'text' });
      if (!tabWin) { toast.error('Allow pop-ups for this site to open the draft.'); return; }
      tabWin.opener = null;
      const doc = tabWin.document;
      doc.title = demo.title || 'Demo';
      doc.body.style.margin = '0';
      const frame = doc.createElement('iframe');
      frame.setAttribute('sandbox', DEMO_SANDBOX);
      frame.setAttribute('referrerpolicy', 'no-referrer');
      frame.style.cssText = 'border:0;width:100vw;height:100vh;display:block';
      frame.srcdoc = typeof res.data === 'string' ? res.data : String(res.data || '');
      doc.body.appendChild(frame);
    } catch (e) {
      if (tabWin) tabWin.close();
      toast.error(formatError(e));
    }
  };
  const deleteDemo = async (demo) => {
    if (!window.confirm(`Delete "${demo.title}"? This cannot be undone.`)) return;
    setBusy(true);
    try {
      const { data } = await api.delete(`/api/prospector/${id}/demos/${demo.id}`);
      take(data); onChanged(); toast.success('Demo deleted');
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const uploadDemo = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 4_000_000) { toast.error('File is larger than 4 MB.'); return; }
    const html = await file.text();
    const base = file.name.replace(/\.html?$/i, '');
    const kind = /vorher|nachher|compare|vergleich/i.test(base) ? 'compare' : 'site';
    const title = kind === 'compare' ? 'Vorher / Nachher – heutige Website vs. Entwurf' : `Demo-Website ${d.prospect.name}`;
    await post('demos', { kind, title, html }, 'Demo uploaded');
  };
  const logActivity = async () => {
    if (!act.body.trim() && !act.outcome) { toast.error('Add a note or pick a result.'); return; }
    const firstContact = ['letter', 'call', 'email', 'meeting'].includes(act.kind) && !d.prospect.art14_notified_at;
    if (firstContact && !act.art14_notice) { toast.error(t('pr_art14_required')); return; }
    const ok = await post('activities', { ...act, outcome: act.outcome || null, next_follow_up: act.next_follow_up || null }, 'Saved to history');
    if (ok) setAct({ kind: act.kind, outcome: '', body: '', next_follow_up: '', art14_notice: false });
  };
  // Links go to the clipboard; the prompt is the fallback where it is blocked.
  const copyLink = async (url, okMsg) => {
    try { await navigator.clipboard.writeText(url); toast.success(okMsg); } catch { window.prompt(okMsg, url); }
  };
  const makeInvite = async () => {
    try {
      const { data } = await api.post(`/api/prospector/${id}/invite`);
      await copyLink(data.url, t('pr_invite_copied')); reload(); onChanged();
    } catch (e) { toast.error(formatError(e)); }
  };
  const linkAccount = async () => {
    if (!linkEmail.trim()) return;
    if (await post('account', { email: linkEmail.trim() }, t('pr_account_linked'))) setLinkEmail('');
  };
  const unlinkAccount = async () => {
    if (!window.confirm(t('pr_unlink_confirm'))) return;
    setBusy(true);
    try { const { data } = await api.delete(`/api/prospector/${id}/account`); take(data); onChanged(); } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const shareDemo = async (demo) => {
    try {
      const { data } = await api.post(`/api/prospector/${id}/demos/${demo.id}/share`);
      await copyLink(data.url, t('pr_share_copied').replace('{date}', fmtDate(data.expires_at))); reload();
    } catch (e) { toast.error(formatError(e)); }
  };
  // Art. 15: everything held about this business, as one file.
  const exportData = async () => {
    try {
      const { data } = await api.get(`/api/prospector/${id}/export`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `prospect-${(data.prospect.ref_code || id).replace(/\//g, '-')}.json`; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { toast.error(formatError(e)); }
  };
  // Art. 17: the row goes; its identifiers stay only as hashes on the block list.
  const erase = async () => {
    const reason = window.prompt(t('pr_erase_reason_prompt'));
    if (!reason || reason.trim().length < 3) return;
    if (!window.confirm(t('pr_erase_confirm').replace('{name}', d.prospect.name))) return;
    setBusy(true);
    try {
      await api.delete(`/api/prospector/${id}`, { data: { reason: reason.trim() } });
      toast.success(t('pr_erased')); onChanged(); onClose();
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };

  if (!d) {
    return (
      <aside className="fixed inset-y-0 right-0 w-full sm:w-[480px] bg-cream shadow-2xl z-[1100] flex items-center justify-center border-l border-sm-border">
        <div className="w-8 h-8 border-2 border-teal/30 border-t-teal rounded-full animate-spin" />
      </aside>
    );
  }
  const p = d.prospect;
  const ch = d.channels;
  const demos = d.demos || [];
  const checks = p.web_checks || {};
  const parts = checks.parts || {};
  const rated = ['bad', 'lacking', 'good'].includes(p.web_label);
  const flags = [
    [checks.parked, 'Placeholder / parked page'], [rated && !checks.https, 'No HTTPS'], [rated && !checks.viewport, 'Not mobile-ready'],
    [checks.table_layout || checks.frames || checks.font_tags, '2000s-era markup'], [checks.flash, 'Uses Flash'],
    [checks.tls_invalid, 'Invalid certificate'], [checks.copyright_year && checks.copyright_year < new Date().getFullYear() - 3, `Copyright ${checks.copyright_year}`],
    [rated && !checks.impressum, 'No imprint found'], [rated && !checks.datenschutz, 'No privacy page found'],
    [rated && !checks.form && !checks.booking, 'No enquiry form or booking'], [checks.blocked, 'Site blocked the check'],
    [checks.error, `Did not load (${checks.error})`], [checks.http_status >= 400, `HTTP ${checks.http_status}`],
    [checks.social_only, 'Only a social / directory page'],
  ].filter(([on]) => on).map(([, l]) => l);
  const pluses = [
    [checks.booking, 'Online booking / quote tool'], [checks.messenger, 'Chat or WhatsApp'], [checks.analytics, 'Analytics installed'],
    [checks.reviews_widget, 'Reviews widget'], [checks.builder, `Built with ${checks.builder}`], [checks.js_shell, 'JavaScript app'],
  ].filter(([on]) => on).map(([, l]) => l);
  const step = nextStep(p, ch, demos, build);
  const address = [p.street, [p.postal_code, p.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const building = build && BUILDING.includes(build.status);
  const canBuild = builder?.configured && !building && !p.do_not_contact;
  const needsArt14 = ['letter', 'call', 'email', 'meeting'].includes(act.kind) && !p.art14_notified_at;
  const TABS = [['overview', 'Overview'], ['activity', `Activity${d.activities.length ? ` (${d.activities.length})` : ''}`], ['website', 'Website check'], ['details', 'Details']];

  return (
    <aside className="fixed inset-y-0 right-0 w-full sm:w-[480px] bg-cream shadow-2xl z-[1100] flex flex-col border-l border-sm-border" data-testid="prospect-drawer"
      role="dialog" aria-label={p.name}>
      <header className="px-4 pt-3 bg-paper border-b border-sm-border">
        <div className="flex items-start gap-2">
          <div className="flex-1 min-w-0">
            <div className="text-[12px] text-ink-muted font-semibold truncate">{p.ref_code && <span className="font-mono text-[10.5px] text-ink-muted bg-cream-soft border border-sm-border rounded px-1 py-px mr-1 whitespace-nowrap" data-testid="ref-code">{p.ref_code}</span>}{d.category.label} · {p.city || '–'} · {p.country}</div>
            <h2 className="font-headings font-bold text-ink text-[19px] leading-tight break-words mt-0.5">{p.name}</h2>
          </div>
          <button onClick={onClose} className="w-9 h-9 -mr-1 rounded-full hover:bg-cream-deep flex items-center justify-center text-ink-soft shrink-0" aria-label="Close" data-testid="drawer-close"><X size={19} /></button>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 mt-2">
          <StatusPill status={p.status} />
          <span className="text-[11px] font-bold rounded-full px-2 py-0.5 bg-teal-tint/70 text-teal-deep" title="How well this business fits ServiceMarket, 0–100 (see Details)">Fit {p.fit}</span>
          <WebBadge label={p.web_label} score={p.web_score} />
          {p.rating ? <span className="text-[11px] text-ink-soft inline-flex items-center gap-0.5 font-semibold"><Star size={11} className="text-amber-deep" fill="currentColor" />{p.rating.toFixed(1)} · {p.review_count} reviews</span> : null}
          {p.sole_proprietor && <span className="text-[11px] text-amber-text bg-amber-tint/60 rounded-full px-2 py-0.5 inline-flex items-center gap-1" title="A sole proprietor's business data is personal data under GDPR"><UserRound size={11} />sole trader</span>}
        </div>
        <nav className="flex gap-1 mt-3 -mb-px overflow-x-auto scrollbar-hide" role="tablist">
          {TABS.map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => openTab(k)} data-testid={`drawer-tab-${k}`}
              className={`px-2.5 pb-2 pt-1 text-[13px] font-semibold whitespace-nowrap border-b-2 ${tab === k ? 'border-teal text-ink' : 'border-transparent text-ink-muted hover:text-ink'}`}>{l}</button>
          ))}
        </nav>
      </header>

      <div ref={bodyRef} className="flex-1 overflow-y-auto overscroll-contain px-3.5 py-3.5 space-y-3" data-testid="prospect-drawer-body">
        {tab === 'overview' && (
          <>
            <div className={`rounded-[14px] border px-3.5 py-3 flex gap-2.5 ${TONE[step.tone]}`} data-testid="next-step">
              {step.tone === 'red' ? <Ban size={17} className="shrink-0 mt-0.5" /> : <ArrowRight size={17} className="shrink-0 mt-0.5" />}
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider opacity-80">Next step</div>
                <div className="text-[13.5px] font-semibold leading-snug">{step.text}</div>
              </div>
            </div>

            <Card title="Demo website" right={<span className="text-[11px] text-ink-muted">private · only you can open it</span>}>
              {demos.length === 0 && !building && (
                <p className="text-[12.5px] text-ink-soft mb-2.5">
                  {['none', 'bad', 'lacking'].includes(p.web_label)
                    ? 'No draft yet. A draft of a better website is the strongest thing to send with a letter.'
                    : 'No draft yet.'}
                </p>
              )}
              {demos.length > 0 && (
                <ul className="space-y-1.5 mb-2.5" data-testid="prospect-demos">
                  {demos.map((m) => (
                    <li key={m.id} className="flex items-center gap-2.5 rounded-[10px] bg-cream-soft border border-sm-border px-3 py-2">
                      <LayoutTemplate size={16} className="text-teal shrink-0" />
                      <div className="flex-1 min-w-0">
                        <div className="text-[13px] font-semibold text-ink truncate">{m.kind === 'compare' ? 'Before / after comparison' : 'Website draft'}</div>
                        <div className="text-[11px] text-ink-muted">Made {fmtDate(m.created_at)} · deleted on {fmtDate(m.delete_after)}</div>
                        {m.shared && <div className="text-[11px] text-teal-deep">{t('pr_share_active').replace('{date}', fmtDate(m.share_expires_at))}{m.share_viewed_at ? ` · ${t('pr_share_viewed').replace('{date}', fmtDate(m.share_viewed_at))}` : ''}</div>}
                      </div>
                      <button onClick={() => shareDemo(m)} disabled={busy || p.do_not_contact} data-testid="share-demo"
                        className="w-8 h-8 rounded-full text-ink-muted hover:text-teal hover:bg-teal-tint/40 flex items-center justify-center disabled:opacity-40" aria-label={t('pr_share_demo')} title={t('pr_share_demo_hint')}><Link2 size={14} /></button>
                      <Btn onClick={() => openDemo(m)} data-testid="open-demo" className="h-8 px-2.5"><ExternalLink size={13} />Open</Btn>
                      <button onClick={() => deleteDemo(m)} disabled={busy} className="w-8 h-8 rounded-full text-ink-muted hover:text-red-warn hover:bg-red-warn/5 flex items-center justify-center" aria-label={`Delete ${m.title}`} title="Delete this draft"><Trash2 size={14} /></button>
                    </li>
                  ))}
                </ul>
              )}
              {build && <BuildStatus build={build} />}
              {build?.status === 'done' && build.session_url && (
                <a href={build.session_url} target="_blank" rel="noreferrer" data-testid="build-chat-link"
                  className="mb-2.5 -mt-1 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-teal hover:text-teal-deep">
                  <ExternalLink size={13} />Change the latest draft in its Claude chat</a>
              )}
              <div className="flex flex-wrap gap-2">
                <Btn primary onClick={startBuild} disabled={!canBuild} data-testid="build-website"
                  title={!builder ? 'Checking…' : !builder.configured ? 'Not set up yet – see the note below' : ''}>
                  {building ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}
                  {building ? 'Building…' : demos.some((m) => m.kind === 'site') ? 'Build a new draft' : chatMode ? 'Build website in Claude' : 'Build website with AI'}
                </Btn>
                <label className={`inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-full text-[12.5px] font-semibold border border-sm-border bg-paper text-ink hover:border-ink-muted cursor-pointer ${busy || p.do_not_contact ? 'opacity-45 pointer-events-none' : ''}`}>
                  <Upload size={14} />Upload a file
                  <input type="file" accept=".html,.htm,text/html" className="hidden" onChange={uploadDemo} data-testid="upload-demo" />
                </label>
              </div>
              {builder && !builder.configured && (
                <p className="mt-2 text-[11.5px] text-ink-muted flex gap-1.5"><Info size={13} className="shrink-0 mt-px" />
                  <span>Not set up yet. To build in a Claude Code chat (your subscription), add CLAUDE_ROUTINE_URL and CLAUDE_ROUTINE_TOKEN in the Vercel settings. The paid-API version needs {builder.missing.join(' and ')}.</span></p>
              )}
              {builder?.configured && !chatMode && !builder.has_treg && (
                <p className="mt-2 text-[11.5px] text-ink-muted flex gap-1.5"><Info size={13} className="shrink-0 mt-px" />
                  Without TREG_TOKEN the build can't read Google reviews or find social pages; it uses the listing and website only.</p>
              )}
            </Card>

            <Card title="Contact">
              <dl className="space-y-2.5 text-[13px]">
                <Row icon={MapPin} label="Address">
                  {place ? (
                    <div className="space-y-2" data-testid="address-editor">
                      <input value={place.street} onChange={(e) => setPlace({ ...place, street: e.target.value })} placeholder={t('pr_addr_street')} aria-label={t('pr_addr_street')}
                        className="w-full h-9 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]" data-testid="edit-street" />
                      <div className="grid grid-cols-[90px_1fr_80px] gap-2">
                        <input value={place.postal_code} onChange={(e) => setPlace({ ...place, postal_code: e.target.value })} placeholder={t('pr_addr_postal')} aria-label={t('pr_addr_postal')}
                          className="h-9 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]" data-testid="edit-postal" />
                        <input value={place.city} onChange={(e) => setPlace({ ...place, city: e.target.value })} placeholder={t('pr_addr_city')} aria-label={t('pr_addr_city')}
                          className="h-9 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]" data-testid="edit-city" />
                        <select value={place.country} onChange={(e) => setPlace({ ...place, country: e.target.value })} aria-label={t('pr_add_country')}
                          className="h-9 px-1 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]" data-testid="edit-country">
                          <option value="AT">AT</option><option value="DE">DE</option>
                        </select>
                      </div>
                      {place.country !== p.country && <div className="text-[11.5px] text-amber-text">{t('pr_country_change_hint')}</div>}
                      <div className="flex gap-1.5">
                        <Btn primary disabled={busy} data-testid="edit-address-save" className="h-8 px-3"
                          onClick={async () => { if (await patch(place, t('pr_address_saved'))) setPlace(null); }}>{t('pr_save')}</Btn>
                        <Btn onClick={() => setPlace(null)} className="h-8 px-3">{t('pr_cancel')}</Btn>
                      </div>
                    </div>
                  ) : (
                    <div className="text-ink">{address || '–'} <span className="text-ink-muted">· {p.country}{p.region ? ` · ${p.region}` : ''}</span></div>
                  )}
                  <div className="flex flex-wrap gap-1.5 mt-1.5">
                    {!place && <Btn onClick={() => setPlace({ street: p.street || '', postal_code: p.postal_code || '', city: p.city || '', country: p.country })} className="h-8 px-2.5" data-testid="edit-address">{t('pr_edit_address')}</Btn>}
                    {p.lat && <Btn onClick={() => onLocate(p)} className="h-8 px-2.5"><LocateFixed size={13} />Show on map</Btn>}
                    <a href={mapsUrl(p)} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 h-8 px-2.5 rounded-full border border-sm-border text-[12.5px] font-semibold text-ink hover:border-ink-muted"><ExternalLink size={13} />Google Maps</a>
                  </div>
                </Row>
                <Row icon={Phone} label="Phone">
                  {p.phone ? <a className="text-teal font-semibold" href={`tel:${p.phone.replace(/\s/g, '')}`}>{p.phone}</a> : <span className="text-ink-muted">not listed</span>}
                  {p.phone && !ch.phone.allowed && <div className="text-[11.5px] text-red-warn mt-0.5">No sales calls: {ch.phone.why}</div>}
                </Row>
                <Row icon={Mail} label="E-mail">
                  {p.email ? <span className="text-ink break-all">{p.email}</span> : <span className="text-ink-muted">none published</span>}
                  {(p.emails || []).length > 1 && <div className="text-[11.5px] text-ink-muted">also {p.emails.filter((e) => e !== p.email).join(', ')}</div>}
                  {p.email && !ch.email.allowed && <div className="text-[11.5px] text-red-warn mt-0.5">No sales e-mails: {ch.email.why}</div>}
                </Row>
                <Row icon={Globe} label="Website">
                  {p.website ? <a className="text-teal font-semibold break-all" href={p.website} target="_blank" rel="noreferrer">{p.domain || p.website}</a> : <span className="text-ink-muted">none</span>}
                </Row>
              </dl>
            </Card>

            <Card title="Pipeline">
              <div className="grid grid-cols-2 gap-2.5 text-[12px] text-ink-soft">
                <label className="block">Stage
                  <select value={p.status} disabled={busy || p.do_not_contact} title={p.do_not_contact ? t('pr_stage_locked') : ''} onChange={(e) => patch({ status: e.target.value })} data-testid="drawer-status"
                    className="mt-1 w-full h-10 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13.5px] font-semibold">
                    {Object.entries(STATUS).map(([k, s]) => <option key={k} value={k}>{s.label}</option>)}
                  </select>
                </label>
                <label className="block">Follow up on
                  <input type="date" value={p.next_follow_up || ''} disabled={busy}
                    onChange={(e) => patch(e.target.value ? { next_follow_up: e.target.value } : { clear_follow_up: true })}
                    className="mt-1 w-full h-10 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13.5px]" />
                </label>
              </div>
              <div className="mt-2.5">
                <div className="text-[12px] text-ink-soft mb-1">Set follow-up</div>
                <div className="flex flex-wrap gap-1.5">
                  {FOLLOW.map(([l, n]) => (
                    <button key={l} onClick={() => patch({ next_follow_up: isoDay(n) }, `Follow-up set: ${l.toLowerCase()}`)} disabled={busy}
                      className="h-8 px-2.5 rounded-full border border-sm-border text-[12px] font-medium text-ink hover:border-ink-muted inline-flex items-center gap-1"><CalendarClock size={12} />{l}</button>
                  ))}
                  {p.next_follow_up && <button onClick={() => patch({ clear_follow_up: true })} disabled={busy} className="h-8 px-2.5 rounded-full text-[12px] text-ink-muted hover:text-ink">Clear</button>}
                </div>
              </div>
              <div className="mt-2.5 flex items-center gap-2 text-[12px] text-ink-soft">
                <span>Priority</span>
                <div className="flex" role="radiogroup" aria-label="Priority">
                  {[1, 2, 3].map((n) => (
                    <button key={n} role="radio" aria-checked={p.priority === n} onClick={() => patch({ priority: p.priority === n ? 0 : n })} aria-label={`Priority ${PRIORITY[n]}`}
                      className={`w-8 h-8 flex items-center justify-center ${p.priority >= n ? 'text-amber-deep' : 'text-ink-muted/30 hover:text-amber'}`}><Star size={18} fill="currentColor" /></button>
                  ))}
                </div>
                <span className="font-semibold text-ink">{PRIORITY[p.priority || 0]}</span>
              </div>
              <label className="block mt-2.5 text-[12px] text-ink-soft">Notes
                <textarea value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={() => { if (notes !== (p.notes || '')) patch({ notes }, 'Notes saved'); }}
                  placeholder="Who decides, what they use today, what to pitch…" rows={4} data-testid="drawer-notes"
                  className="mt-1 w-full rounded-[10px] border border-sm-border px-2.5 py-2 text-[13px] text-ink placeholder:text-ink-muted focus:outline-none focus:border-teal" />
              </label>
              <div className="text-[11px] text-ink-muted">Saved when you tap outside the box.</div>
            </Card>

            <Card title={t('pr_account_title')}>
              {d.account ? (
                <div className="text-[12.5px]" data-testid="prospect-account">
                  <div className="text-ink"><b>{d.account.business_name || d.account.name}</b> · {d.account.email}</div>
                  <div className="text-ink-muted text-[11.5px]">{t('pr_account_since').replace('{date}', fmtDate(d.account.created_at))}
                    {' · '}{d.account.onboarding_complete ? t('pr_account_onboarded') : t('pr_account_not_onboarded')}</div>
                  <button onClick={unlinkAccount} disabled={busy} className="mt-1.5 text-[11.5px] text-ink-muted hover:text-ink underline">{t('pr_unlink')}</button>
                </div>
              ) : (
                <>
                  <p className="text-[12px] text-ink-soft mb-2">{t('pr_account_hint')}</p>
                  <Btn onClick={makeInvite} disabled={busy || p.do_not_contact} data-testid="make-invite"><UserPlus size={14} />{t('pr_make_invite')}</Btn>
                  {p.invite_expires_at && <div className="text-[11px] text-ink-muted mt-1">{t('pr_invite_open').replace('{date}', fmtDate(p.invite_expires_at))}</div>}
                  <div className="flex gap-1.5 mt-2.5">
                    <input value={linkEmail} onChange={(e) => setLinkEmail(e.target.value)} placeholder={t('pr_link_email')} type="email" data-testid="link-email"
                      className="flex-1 min-w-0 h-9 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]" />
                    <Btn onClick={linkAccount} disabled={busy || !linkEmail.trim()}>{t('pr_link')}</Btn>
                  </div>
                </>
              )}
            </Card>
          </>
        )}

        {tab === 'activity' && (
          <>
            <Card title="Log a contact">
              <div className="text-[12px] text-ink-soft mb-1.5">What did you do?</div>
              <div className="flex flex-wrap gap-1.5">
                {KINDS.map(([k, l, Icon, gate]) => {
                  const blocked = gate && !ch[gate].allowed;
                  return (
                    <button key={k} disabled={blocked} title={blocked ? ch[gate].why : ''} onClick={() => setAct({ ...act, kind: k, outcome: '' })}
                      className={`inline-flex items-center gap-1 px-3 h-9 rounded-full text-[12.5px] font-semibold border ${act.kind === k ? 'bg-ink text-paper border-ink' : 'bg-paper text-ink border-sm-border'} disabled:opacity-35 disabled:cursor-not-allowed`}>
                      <Icon size={13} />{l}
                    </button>
                  );
                })}
              </div>
              {KINDS.some(([, , , gate]) => gate && !ch[gate].allowed) && (
                <div className="text-[11.5px] text-ink-muted mt-1.5">Greyed out: not allowed without their consent (see Details).</div>
              )}
              {OUTCOMES[act.kind].length > 0 && (
                <select value={act.outcome} onChange={(e) => setAct({ ...act, outcome: e.target.value })}
                  className="mt-2.5 w-full h-10 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]">
                  <option value="">Result…</option>
                  {OUTCOMES[act.kind].map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              )}
              <textarea value={act.body} onChange={(e) => setAct({ ...act, body: e.target.value })} rows={3} placeholder="What happened?" data-testid="activity-body"
                className="mt-2.5 w-full rounded-[10px] border border-sm-border px-2.5 py-2 text-[13px] text-ink placeholder:text-ink-muted focus:outline-none focus:border-teal" />
              <div className="flex flex-wrap items-end gap-2 mt-2">
                <label className="text-[12px] text-ink-soft flex-1 min-w-[150px]">Follow up on (optional)
                  <input type="date" value={act.next_follow_up} onChange={(e) => setAct({ ...act, next_follow_up: e.target.value })}
                    className="mt-1 w-full h-10 px-2 rounded-[10px] border border-sm-border bg-paper text-ink text-[13px]" />
                </label>
                <Btn primary onClick={logActivity} disabled={busy} data-testid="activity-save" className="h-10 px-4"><Send size={14} />Save to history</Btn>
              </div>
              {needsArt14 && (
                <label className="mt-2.5 flex items-start gap-2 rounded-[10px] bg-amber-tint/50 border border-amber/30 px-2.5 py-2 text-[12.5px] text-ink cursor-pointer" data-testid="activity-art14">
                  <input type="checkbox" className="accent-[#2d6a7f] mt-0.5 w-4 h-4 shrink-0" checked={act.art14_notice}
                    onChange={(e) => setAct({ ...act, art14_notice: e.target.checked })} />
                  <span><b>{t('pr_art14_first_contact')}</b> {t('pr_art14_first_contact_hint')}</span>
                </label>
              )}
              {['letter', 'call', 'email', 'meeting'].includes(act.kind) && ['new', 'researched'].includes(p.status) && (
                <div className="text-[11.5px] text-ink-muted mt-1.5">Saving moves the stage to Contacted.</div>
              )}
            </Card>
            <Card title="History">
              <ol className="space-y-3">
                {d.activities.length === 0 && <li className="text-[12.5px] text-ink-muted">Nothing logged yet.</li>}
                {d.activities.map((a) => {
                  const Icon = ACT_ICON[a.kind] || StickyNote;
                  return (
                    <li key={a.id} className="flex gap-2.5 text-[12.5px]">
                      <span className="w-7 h-7 rounded-full bg-cream-deep text-ink-soft flex items-center justify-center shrink-0"><Icon size={13} /></span>
                      <div className="flex-1 min-w-0">
                        <div className="text-ink"><b className="capitalize">{a.kind}</b>{a.outcome ? ` · ${STATUS[a.outcome]?.label || a.outcome.replace(/_/g, ' ')}` : ''}
                          <span className="text-ink-muted text-[11px]"> · {fmtDateTime(a.created_at)}{a.by_name ? ` · ${a.by_name}` : ''}</span></div>
                        {a.body && <div className="text-ink-soft whitespace-pre-wrap break-words mt-0.5">{a.body}</div>}
                      </div>
                      {['note', 'call', 'letter', 'email', 'meeting'].includes(a.kind) && (
                        <button onClick={async () => { if (!window.confirm('Delete this entry?')) return; const { data } = await api.delete(`/api/prospector/${id}/activities/${a.id}`); take(data); }}
                          className="w-7 h-7 rounded-full text-ink-muted/60 hover:text-red-warn flex items-center justify-center shrink-0" aria-label="Delete entry" title="Delete entry"><Trash2 size={13} /></button>
                      )}
                    </li>
                  );
                })}
              </ol>
            </Card>
          </>
        )}

        {tab === 'website' && (
          <Card title="Their current website" right={p.website && (
            <Btn onClick={() => post('rescore', null, 'Website checked again')} disabled={busy} className="h-8 px-2.5"><RefreshCw size={12} className={busy ? 'animate-spin' : ''} />Check again</Btn>
          )}>
            <div className="flex items-center gap-2 mb-1 min-w-0"><WebBadge label={p.web_label} score={p.web_score} />
              {p.website && <a className="text-teal text-[12.5px] font-semibold truncate" href={p.website} target="_blank" rel="noreferrer">{p.domain || p.website}</a>}</div>
            <div className="text-[12.5px] text-ink-soft mb-3">{WEB[p.web_label]?.hint}{p.web_checked_at ? ` · checked ${fmtDate(p.web_checked_at)}` : ''}</div>
            {rated && Object.keys(parts).length > 0 && (
              <div className="space-y-2">
                {WEB_PARTS.map(([k, l, max]) => (
                  <div key={k} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_38px] items-center gap-2 text-[12.5px]">
                    <span className="text-ink-soft">{l}</span><Bar value={parts[k] || 0} max={max} color={WEB[p.web_label].color} />
                    <span className="text-right tabular-nums text-ink-muted">{parts[k] || 0}/{max}</span>
                  </div>
                ))}
              </div>
            )}
            {flags.length > 0 && (
              <>
                <div className="text-[12px] font-semibold text-ink mt-3.5 mb-1.5">What's wrong</div>
                <div className="flex flex-wrap gap-1.5">{flags.map((f) => <span key={f} className="text-[11.5px] rounded-full px-2 py-0.5 bg-red-warn/10 text-red-text font-medium">{f}</span>)}</div>
              </>
            )}
            {pluses.length > 0 && (
              <>
                <div className="text-[12px] font-semibold text-ink mt-3 mb-1.5">What they already have</div>
                <div className="flex flex-wrap gap-1.5">{pluses.map((f) => <span key={f} className="text-[11.5px] rounded-full px-2 py-0.5 bg-cream-deep text-ink-soft font-medium">{f}</span>)}</div>
              </>
            )}
          </Card>
        )}

        {tab === 'details' && (
          <>
            <Card title="How you may contact them">
              <div className="space-y-2">
                {[['letter', 'Letter', FileText], ['phone', 'Phone call', PhoneCall], ['email', 'E-mail', AtSign]].map(([k, l, Icon]) => {
                  const c = ch[k];
                  const tone = !c.allowed ? 'bg-red-warn/10 text-red-text' : c.caution ? 'bg-amber-tint/60 text-amber-text' : 'bg-green-pos/10 text-green-text';
                  return (
                    <div key={k} className="flex items-start gap-2 text-[12.5px]">
                      <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold shrink-0 w-[100px] ${tone}`}><Icon size={12} />{l}</span>
                      <span className="text-ink-soft"><b className="text-ink">{!c.allowed ? 'Not allowed.' : c.caution ? 'With care.' : 'Allowed.'}</b> {c.why}</span>
                    </div>
                  );
                })}
              </div>
              <div className="text-[12px] font-semibold text-ink mt-3.5 mb-1">Record what they agreed to</div>
              <div className="space-y-1.5 text-[12.5px]">
                <Check2 checked={!!p.consent_phone_at} disabled={busy || p.do_not_contact} onChange={(v) => patch({ consent_phone: v })}
                  label="They agreed to phone calls" date={p.consent_phone_at} />
                <Check2 checked={!!p.consent_email_at} disabled={busy || p.do_not_contact} onChange={(v) => patch({ consent_email: v })}
                  label="They agreed to e-mails" date={p.consent_email_at} />
                <Check2 checked={!!p.art14_notified_at} disabled={busy} onChange={(v) => patch({ art14_notified: v })}
                  label="Told them where their data came from (GDPR Art. 14, due with the first contact)" date={p.art14_notified_at} />
              </div>
            </Card>

            <Card title={`Fit ${p.fit} of 100`}>
              <p className="text-[12px] text-ink-soft mb-2.5">How likely they are to need ServiceMarket. Higher is better.</p>
              <div className="space-y-2">
                {fitParts(p).map(([l, v, max, why]) => (
                  <div key={l} className="grid grid-cols-[88px_minmax(0,1fr)_minmax(0,110px)] items-center gap-2 text-[12.5px]">
                    <span className="text-ink-soft">{l}</span><Bar value={v} max={max} />
                    <span className="text-right text-ink-muted truncate">{why}</span>
                  </div>
                ))}
              </div>
            </Card>

            <Card title="Where this data comes from">
              <div className="text-[12.5px] text-ink-soft space-y-0.5">
                <div>Source: <b className="text-ink">{{ google_maps: 'Google Maps (public listing)', osm: 'OpenStreetMap', manual: 'Added by hand' }[p.source]}</b></div>
                {p.source_query && <div>Search: {p.source_query}</div>}
                <div>Collected: {fmtDate(p.collected_at)}</div>
                {p.legal_form && <div>Legal form: {p.legal_form}</div>}
                {(p.category_keys || []).length > 1 && <div>Also listed as: {p.category_keys.filter((k) => k !== p.category_key).map(catLabel).join(', ')}</div>}
              </div>
            </Card>

            <Card title="Objection">
              {!p.do_not_contact ? (
                <>
                  <p className="text-[12px] text-ink-soft mb-2">If they said they don't want to hear from you, record it. They're then blocked on every channel, even after a new import.</p>
                  <button disabled={busy} data-testid="drawer-dnc"
                    onClick={() => { if (window.confirm(`Record an objection for ${p.name}? It will be blocked on every channel and stay blocked if the data is imported again.`)) patch({ do_not_contact: true }, 'Objection recorded'); }}
                    className="w-full h-10 rounded-full border border-red-warn/40 text-red-warn text-[12.5px] font-semibold inline-flex items-center justify-center gap-1.5 hover:bg-red-warn/5"><Ban size={14} />They objected – block all contact</button>
                </>
              ) : (
                <button disabled={busy} onClick={() => { if (window.confirm(t('pr_lift_confirm'))) patch({ do_not_contact: false }, 'Block lifted'); }}
                  className="w-full h-10 rounded-full border border-sm-border text-ink-soft text-[12.5px] font-semibold">Recorded by mistake – lift the block</button>
              )}
            </Card>

            <Card title={t('pr_gdpr_title')}>
              <p className="text-[12px] text-ink-soft mb-2">{t('pr_gdpr_hint')}</p>
              <div className="flex flex-wrap gap-2">
                <Btn onClick={exportData} disabled={busy} data-testid="drawer-export"><Download size={14} />{t('pr_export_data')}</Btn>
                <Btn onClick={erase} disabled={busy} data-testid="drawer-erase" className="!border-red-warn/40 !text-red-warn"><Eraser size={14} />{t('pr_erase')}</Btn>
              </div>
            </Card>
          </>
        )}
      </div>
    </aside>
  );
}

function StatusPill({ status }) {
  const s = STATUS[status] || STATUS.new;
  return (
    <span className="inline-flex items-center gap-1 rounded-full text-[11px] font-bold px-2 py-0.5 whitespace-nowrap"
      style={{ background: `${s.color}1f`, color: s.color === '#94a3b8' ? '#566c7e' : s.color }} title="Stage in your pipeline">
      <span className="w-1.5 h-1.5 rounded-full" style={{ background: s.color }} />{s.label}
    </span>
  );
}

function Row({ icon: Icon, label, children }) {
  return (
    <div className="flex gap-2.5">
      <Icon size={15} className="text-ink-muted shrink-0 mt-0.5" />
      <div className="flex-1 min-w-0">
        <dt className="sr-only">{label}</dt>
        <dd>{children}</dd>
      </div>
    </div>
  );
}

function Check2({ checked, disabled, onChange, label, date }) {
  return (
    <label className="flex items-start gap-2 text-ink cursor-pointer">
      <input type="checkbox" className="accent-[#2d6a7f] mt-0.5 w-4 h-4 shrink-0" disabled={disabled} checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}{date ? <span className="text-ink-muted"> · {fmtDate(date)}</span> : ''}</span>
    </label>
  );
}

function BuildStatus({ build }) {
  if (build.status === 'failed') {
    return (
      <div className="mb-2.5 rounded-[10px] bg-red-warn/10 text-red-text px-3 py-2 text-[12.5px] flex gap-2">
        <AlertTriangle size={15} className="shrink-0 mt-px" />
        <div><b>The last build failed.</b> {build.error || ''}
          {build.session_url && <> <a href={build.session_url} target="_blank" rel="noreferrer" className="underline font-semibold">Open the chat</a></>}</div>
      </div>
    );
  }
  if (build.status === 'done') return null;
  if (build.mode === 'chat') {
    return (
      <div className="mb-2.5 rounded-[10px] bg-teal-tint/40 border border-teal/20 px-3 py-2.5" data-testid="build-progress">
        <div className="flex items-center gap-2 text-[12.5px] font-semibold text-teal-deep">
          <Loader2 size={14} className="animate-spin" />{build.stage || 'Chat is working…'}
        </div>
        <div className="text-[11.5px] text-ink-soft mt-1">
          Building in a Claude Code chat since {fmtDateTime(build.started_at)}. The draft appears here when it is saved.
          {build.stale && <b className="text-amber-text"> No result after 6 hours – open the chat to see where it stopped.</b>}
        </div>
        {build.session_url && (
          <a href={build.session_url} target="_blank" rel="noreferrer" data-testid="build-chat-link"
            className="mt-2 inline-flex items-center gap-1.5 h-8 px-3 rounded-full bg-paper border border-sm-border text-[12.5px] font-semibold text-ink hover:border-ink-muted">
            <ExternalLink size={13} />Open the chat</a>
        )}
      </div>
    );
  }
  const at = BUILD_STEPS.findIndex(([k]) => k === build.status);
  return (
    <div className="mb-2.5 rounded-[10px] bg-teal-tint/40 border border-teal/20 px-3 py-2.5" data-testid="build-progress">
      <div className="flex items-center gap-2 text-[12.5px] font-semibold text-teal-deep">
        <Loader2 size={14} className="animate-spin" />{build.stage || 'Working…'}
      </div>
      <ol className="flex gap-1 mt-2">
        {BUILD_STEPS.map(([k, l], i) => (
          <li key={k} className="flex-1">
            <div className={`h-1 rounded-full ${i < at ? 'bg-teal' : i === at ? 'bg-teal/60 animate-pulse' : 'bg-cream-deep'}`} />
            <div className={`text-[10.5px] mt-1 ${i <= at ? 'text-teal-deep font-semibold' : 'text-ink-muted'}`}>{l}</div>
          </li>
        ))}
      </ol>
      <div className="text-[11px] text-ink-muted mt-1.5">Started {fmtDateTime(build.started_at)}. You can close this panel; the build keeps going.</div>
    </div>
  );
}
