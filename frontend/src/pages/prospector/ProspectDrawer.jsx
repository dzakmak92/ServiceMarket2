import React, { useCallback, useEffect, useRef, useState } from 'react';
import { toast } from 'sonner';
import {
  X, Star, ExternalLink, RefreshCw, Ban, ShieldCheck, Send, Check, UserRound,
  StickyNote, PhoneCall, FileText, Users, AtSign, Trash2, LocateFixed, LayoutTemplate, Upload, Sparkles,
  ArrowRight, CalendarClock, Loader2, AlertTriangle, Info, Download, Eraser, Link2, UserPlus, Monitor, Plus,
} from 'lucide-react';
import api, { apiBase, formatError } from '../../api/client';
import { useLang } from '../../contexts/LangContext';
import LoadError from '../../components/LoadError';
import { STATUS, WEB, WEB_PARTS, fitParts, fmtDate, fmtDateTime, isoDay, mapsUrl } from './lib';
import { webFindings, shortDay } from './prospectorLogic';
import { StageTag, WebChip, Ref, Sec } from './ui';

/* One business. On a desk it is the right column of the page (screen 22:
   stage, name, the website's grade with its findings, contact, history,
   and the actions at the bottom); on a phone it slides in over the page.
   Four tabs instead of one long scroll: Overview answers "who is this and
   what do I do next", the rest is there when needed. */

const KINDS = [
  ['note', StickyNote, null], ['letter', FileText, 'letter'], ['call', PhoneCall, 'phone'],
  ['email', AtSign, 'email'], ['meeting', Users, null],
];
const OUTCOMES = {
  call: ['reached – interested', 'reached – call back', 'reached – not interested', 'no answer', 'voicemail', 'wrong number'],
  letter: ['sent'], email: ['sent', 'replied', 'bounced'], meeting: ['held', 'scheduled', 'cancelled'], note: [],
};
const ACT_ICON = { note: StickyNote, call: PhoneCall, letter: FileText, email: AtSign, meeting: Users, status: Check, consent: ShieldCheck, objection: Ban };
const FOLLOW = [1, 3, 7, 14];
const BUILDING = ['researching', 'building', 'finishing'];
const BUILD_STEPS = ['researching', 'building', 'finishing'];

/* An activity outcome as words: a stage key reads as the stage, the call
   results have their own keys, anything else is shown as stored. */
function outcomeText(t, o) {
  if (!o) return '';
  if (STATUS[o]) return t(`rsp_st_${o}`);
  const k = `rsp_out_${o.replace(/[^a-z]+/g, '_')}`;
  const s = t(k);
  return s === k ? o.replace(/_/g, ' ') : s;
}

/* A change of stage is stored as "contacted → replied". */
function bodyText(t, a) {
  const m = a.kind === 'status' && /^(\w+) → (\w+)$/.exec(a.body || '');
  return m && STATUS[m[1]] && STATUS[m[2]] ? `${t(`rsp_st_${m[1]}`)} → ${t(`rsp_st_${m[2]}`)}` : a.body;
}

/* What to do next, in one sentence. Derived from the stage, the channels the
   law allows, the website rating and whether a demo exists. */
function nextStep(p, ch, demos, build, t) {
  if (p.do_not_contact) return { tone: 'red', text: t('rsp_ns_objected') };
  if (p.status === 'customer') return { tone: 'green', text: t('rsp_ns_customer') };
  if (p.status === 'not_interested') return { tone: 'grey', text: t('rsp_ns_not_interested') };
  if (p.next_follow_up && p.next_follow_up <= isoDay()) return { tone: 'amber', text: t('rsp_ns_due', { date: fmtDate(p.next_follow_up) }) };
  const weak = ['none', 'bad', 'lacking'].includes(p.web_label);
  const allowed = ['letter', 'phone', 'email'].filter((k) => ch[k].allowed).map((k) => t(`rsp_how_${k}`));
  const how = allowed.length ? allowed.join(t('rsp_or')) : t('rsp_how_letter');
  if (build && BUILDING.includes(build.status)) return { tone: 'teal', text: t('rsp_ns_building') };
  if (weak && demos.length === 0 && ['new', 'researched'].includes(p.status)) return { tone: 'teal', text: t('rsp_ns_build', { how }) };
  if (demos.length > 0 && ['new', 'researched'].includes(p.status)) return { tone: 'teal', text: t('rsp_ns_demo_ready', { how }) };
  if (p.status === 'contacted') return { tone: 'grey', text: t('rsp_ns_waiting') };
  if (p.status === 'replied') return { tone: 'teal', text: t('rsp_ns_replied') };
  return { tone: 'grey', text: t('rsp_ns_research', { how }) };
}
const TONE = {
  red: 'bg-[#f8e1e4] text-[#ab3c4a]', amber: 'bg-[#fbebcb] text-[#8a5a10]',
  green: 'bg-[#e4efe0] text-[#3b6f32]', teal: 'bg-[#d9e7eb] text-[#1f4d5e]',
  grey: 'bg-[#f7ead2] text-[#4f6478]',
};

const Bar = ({ value, max, color = '#2d6a7f' }) => (
  <div className="h-1.5 rounded-full bg-[#f7ead2] overflow-hidden">
    <div className="h-full rounded-full" style={{ width: `${Math.round((value / max) * 100)}%`, background: color }} />
  </div>
);

let builderStatus = null; // fetched once per page load

export default function ProspectDrawer({ id, onClose, onGone = onClose, onUnsaved, onChanged, onLocate, catLabel, inline, picked, onTogglePick, flash }) {
  const { t } = useLang();
  // The server names each contact rule with a code; show it in the user's language.
  const known = (k) => (t(k) !== k ? t(k) : null);
  const whyOf = (c) => (c?.code && (known(`rsp_why_${c.code}`) || known(`w1k_why_${c.code}`) || known(`w2o_why_${c.code}`))) || c?.why;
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
  const asideRef = useRef(null);
  const openTab = (k) => { setTab(k); if (bodyRef.current) bodyRef.current.scrollTop = 0; };

  const take = useCallback((data) => { setD(data); setNotes(data.prospect.notes || ''); setBuild(data.build || null); }, []);
  const [failed, setFailed] = useState(null);
  const reload = useCallback(() => api.get(`/api/prospector/${id}`).then(({ data }) => take(data)), [id, take]);

  const [tries, setTries] = useState(0);
  useEffect(() => {
    setD(null); setTab('overview'); setPlace(null); setFailed(null); setLinkEmail('');
    // Text typed for one business must not end up in the history of the next.
    setAct({ kind: 'note', outcome: '', body: '', next_follow_up: '', art14_notice: false });
    let live = true;
    api.get(`/api/prospector/${id}`).then(({ data }) => { if (live) take(data); })
      .catch((e) => { if (live) setFailed(e); });
    if (!builderStatus) {
      api.get('/api/prospector/builder/status').then(({ data }) => { builderStatus = data; if (live) setBuilder(data); }).catch(() => {});
    }
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, tries]);

  const unsaved = !!d && (!!act.body.trim() || !!place || notes !== (d.prospect.notes || ''));
  useEffect(() => { onUnsaved?.(unsaved); return () => onUnsaved?.(false); }, [unsaved, onUnsaved]);

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  /* "Details" in a map bubble: the panel is already showing this business,
     so it flashes and scrolls to its top. */
  useEffect(() => {
    if (!flash || !asideRef.current) return;
    const el = asideRef.current;
    el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
    if (bodyRef.current) bodyRef.current.scrollTop = 0;
    setTab('overview');
  }, [flash]);

  // While a build runs, ask every 5 s; each ask also moves the job along on the server.
  const buildStatus = build?.status;
  useEffect(() => {
    clearInterval(pollRef.current);
    if (!BUILDING.includes(buildStatus)) return undefined;
    pollRef.current = setInterval(async () => {
      try {
        const { data } = await api.get(`/api/prospector/${id}/build`);
        setBuild(data);
        if (data && data.status === 'done') { toast.success(t('rsp_build_done')); reload(); onChanged(); }
        if (data && data.status === 'failed') toast.error(data.error || t('rsp_build_failed_toast'));
      } catch { /* keep polling */ }
    }, build?.mode === 'chat' ? 15000 : 5000);
    return () => clearInterval(pollRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [buildStatus, id, reload, onChanged]);

  /* One at a time: a second tap while the first is under way does nothing. */
  const single = (fn) => async (...a) => {
    if (busy) return;
    setBusy(true);
    try { await fn(...a); } finally { setBusy(false); }
  };
  const patch = async (body, okMsg) => {
    setBusy(true);
    try {
      const { data } = await api.patch(`/api/prospector/${id}`, body);
      take(data); onChanged(); if (okMsg) toast.success(okMsg);
      // A consent recorded here waits for its confirmation link (migration 105).
      if (data.optin_mail === 'sent') toast.success(t('w2o_optin_sent', { a: data.prospect.email_consent_address }));
      else if (body.consent_email && data.optin_mail) toast.message(t('w2o_optin_not_sent'));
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
  const startBuild = single(async () => {
    const p = d.prospect;
    const how = chatMode
      ? t('rsp_build_how_chat')
      : t('rsp_build_how_api', { est: builder?.estimate_usd, cap: builder?.budget_usd });
    if (!window.confirm(`${t('rsp_build_confirm', { name: p.name })}\n\n${how}`)) return;
    // Open the tab inside the click so pop-up blockers let it through.
    const tabWin = chatMode ? window.open('', '_blank') : null;
    try {
      const { data } = await api.post(`/api/prospector/${id}/build`);
      setBuild(data);
      if (data?.status === 'failed') { if (tabWin) tabWin.close(); toast.error(data.error || t('rsp_build_not_started')); return; }
      if (tabWin && data?.session_url) tabWin.location.href = data.session_url; else if (tabWin) tabWin.close();
      toast.success(chatMode ? t('rsp_build_chat_started') : t('rsp_build_started'));
    } catch (e) { if (tabWin) tabWin.close(); toast.error(formatError(e)); }
  });

  // Demo drafts are admin-only. The tab navigates straight to the API, which
  // serves the page with `Content-Security-Policy: sandbox` (no
  // allow-same-origin): an opaque origin, so its scripts — written by an LLM
  // from scraped sites — get no cookies, no API and no access to this window.
  // Writing it into a blank tab instead made it inherit this app's own CSP,
  // which (rightly) blocks the demo's inline scripts and foreign images.
  const openDemo = (demo) => {
    const url = `${apiBase}/api/prospector/${id}/demos/${demo.id}`;
    // Not 'noopener' in the features: that makes window.open return null,
    // which is indistinguishable from a blocked pop-up.
    const tabWin = window.open(url, '_blank');
    if (tabWin) tabWin.opener = null;
    else toast.error(t('rsp_allow_popups'));
  };
  const deleteDemo = async (demo) => {
    if (!window.confirm(t('rsp_demo_delete_confirm', { title: demo.title }))) return;
    setBusy(true);
    try {
      const { data } = await api.delete(`/api/prospector/${id}/demos/${demo.id}`);
      take(data); onChanged(); toast.success(t('rsp_demo_deleted'));
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const uploadDemo = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 4_000_000) { toast.error(t('rsp_file_too_big')); return; }
    const html = await file.text();
    const base = file.name.replace(/\.html?$/i, '');
    const kind = /vorher|nachher|compare|vergleich/i.test(base) ? 'compare' : 'site';
    const title = kind === 'compare' ? 'Vorher / Nachher – heutige Website vs. Entwurf' : `Demo-Website ${d.prospect.name}`;
    await post('demos', { kind, title, html }, t('rsp_demo_uploaded'));
  };
  const logActivity = async () => {
    if (!act.body.trim() && !act.outcome) { toast.error(t('rsp_act_empty')); return; }
    const firstContact = ['letter', 'call', 'email', 'meeting'].includes(act.kind) && !d.prospect.art14_notified_at;
    if (firstContact && !act.art14_notice) { toast.error(t('pr_art14_required')); return; }
    const ok = await post('activities', { ...act, outcome: act.outcome || null, next_follow_up: act.next_follow_up || null }, t('rsp_act_saved'));
    if (ok) setAct({ kind: act.kind, outcome: '', body: '', next_follow_up: '', art14_notice: false });
  };
  // Links go to the clipboard; the prompt is the fallback where it is blocked.
  const copyLink = async (url, okMsg) => {
    try { await navigator.clipboard.writeText(url); toast.success(okMsg); } catch { window.prompt(okMsg, url); }
  };
  // An open invite is replaced only after a question (w2h_): the link the
  // business already has, e.g. from the invite e-mail, stops working.
  const makeInvite = single(async () => {
    const ask = (until) => window.confirm(t('w2h_invite_replace', { date: fmtDate(until) }));
    const open = d.prospect.invite_expires_at;
    let replace = false;
    if (open && new Date(open) > new Date()) {
      if (!ask(open)) return;
      replace = true;
    }
    try {
      let res;
      try {
        res = await api.post(`/api/prospector/${id}/invite`, null, { params: replace ? { replace: true } : {} });
      } catch (e) {
        const det = e?.response?.data?.detail;
        if (replace || det?.code !== 'invite_open' || !ask(det.expires_at)) throw e;
        res = await api.post(`/api/prospector/${id}/invite`, null, { params: { replace: true } });
      }
      await copyLink(res.data.url, t('pr_invite_copied')); reload(); onChanged();
    } catch (e) { toast.error(formatError(e)); }
  });
  const undoReturned = single(async () => {
    if (!window.confirm(t('w2h_returned_undo_ask'))) return;
    try {
      await api.delete(`/api/prospector/${id}/letter-returned`);
      toast.success(t('w2h_returned_undone')); reload(); onChanged();
    } catch (e) { toast.error(formatError(e)); }
  });
  const linkAccount = async () => {
    if (!linkEmail.trim()) return;
    if (await post('account', { email: linkEmail.trim() }, t('pr_account_linked'))) setLinkEmail('');
  };
  const unlinkAccount = async () => {
    if (!window.confirm(t('pr_unlink_confirm'))) return;
    setBusy(true);
    try { const { data } = await api.delete(`/api/prospector/${id}/account`); take(data); onChanged(); } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const shareDemo = single(async (demo) => {
    try {
      const { data } = await api.post(`/api/prospector/${id}/demos/${demo.id}/share`);
      await copyLink(data.url, t('pr_share_copied').replace('{date}', fmtDate(data.expires_at))); reload();
    } catch (e) { toast.error(formatError(e)); }
  });
  // Art. 15: everything held about this business, as one file.
  const exportData = single(async () => {
    try {
      const { data } = await api.get(`/api/prospector/${id}/export`);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = `prospect-${(data.prospect.ref_code || id).replace(/\//g, '-')}.json`; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { toast.error(formatError(e)); }
  });
  const deleteEntry = single(async (a) => {
    if (!window.confirm(t('rsp_entry_delete_confirm'))) return;
    try { const { data } = await api.delete(`/api/prospector/${id}/activities/${a.id}`); take(data); } catch (e) { toast.error(formatError(e)); }
  });
  // Art. 17: the row goes; its identifiers stay only as hashes on the block list.
  const erase = async () => {
    const reason = window.prompt(t('pr_erase_reason_prompt'));
    if (!reason || reason.trim().length < 3) return;
    if (!window.confirm(t('pr_erase_confirm').replace('{name}', d.prospect.name))) return;
    setBusy(true);
    try {
      const { data } = await api.delete(`/api/prospector/${id}`, { data: { reason: reason.trim() } });
      // Duplicate rows of the same business go with it (Art. 17 covers them too).
      const twins = (data?.erased || []).filter((r) => r && r !== data.ref_code);
      toast.success(twins.length ? t('pr_erased_twins', { n: twins.length, refs: twins.join(', ') }) : t('pr_erased'));
      onChanged(); onGone();
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  const block = () => {
    if (window.confirm(t('rsp_block_confirm', { name: d.prospect.name }))) patch({ do_not_contact: true }, t('rsp_block_done'));
  };
  const unblock = () => { if (window.confirm(t('pr_lift_confirm'))) patch({ do_not_contact: false }, t('rsp_unblock_done')); };
  // Double opt-in: send the confirmation link (again) to the consented address.
  const sendOptin = async () => {
    if (!window.confirm(t('w2o_optin_send_confirm', { a: d.prospect.email_consent_address }))) return;
    setBusy(true);
    try {
      const { data } = await api.post(`/api/outreach/prospects/${id}/optin-mail`);
      if (data.ok) toast.success(t('w2o_optin_sent', { a: data.to })); else toast.warning(t('w2o_optin_unclear'));
      reload();
    } catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };
  // An objection from a customer or account holder is flagged, not erased.
  const reviewed = async () => {
    if (!window.confirm(t('w2o_review_confirm'))) return;
    setBusy(true);
    try { await api.post(`/api/outreach/prospects/${id}/objection-review`); toast.success(t('w2o_review_done')); reload(); onChanged(); }
    catch (e) { toast.error(formatError(e)); } finally { setBusy(false); }
  };

  const frame = inline
    ? 'rsp-det'
    : 'fixed inset-y-0 right-0 w-full sm:w-[440px] bg-paper shadow-2xl z-[1100] flex flex-col border-l border-[#e6d6b8]';

  if (!d) {
    return (
      <aside ref={asideRef} className={`${frame} ${inline ? 'min-h-[320px] items-center justify-center' : 'items-center justify-center'}`} data-testid="prospect-drawer-loading">
        {failed
          ? <div className="p-4 m-auto w-full"><LoadError error={failed} onRetry={() => setTries((n) => n + 1)} /><button type="button" className="rsp-btn w-full mt-2" onClick={onClose}>{t('rsp_close')}</button></div>
          : <Loader2 size={24} className="text-teal animate-spin m-auto" />}
      </aside>
    );
  }
  const p = d.prospect;
  const ch = d.channels;
  const demos = d.demos || [];
  const checks = p.web_checks || {};
  const parts = checks.parts || {};
  const rated = ['bad', 'lacking', 'good'].includes(p.web_label);
  const found = webFindings(p.web_label, checks);
  const reasons = [...found.no, ...found.yes];
  const step = nextStep(p, ch, demos, build, t);
  const address = [p.street, [p.postal_code, p.city].filter(Boolean).join(' ')].filter(Boolean).join(', ');
  const building = build && BUILDING.includes(build.status);
  const canBuild = builder?.configured && !building && !p.do_not_contact;
  const needsArt14 = ['letter', 'call', 'email', 'meeting'].includes(act.kind) && !p.art14_notified_at;
  const TABS = [['overview', t('rsp_tab_overview')], ['activity', `${t('rsp_tab_activity')}${d.activities.length ? ` (${d.activities.length})` : ''}`], ['website', t('rsp_tab_website')], ['details', t('rsp_tab_details')]];
  const sourceText = { google_maps: t('rsp_src_google'), osm: 'OpenStreetMap', manual: t('rsp_src_manual') }[p.source] || p.source;
  const recent = d.activities.slice(0, 4);
  const buildLabel = building ? t('rsp_building') : demos.some((m) => m.kind === 'site') ? t('rsp_build_again') : chatMode ? t('rsp_build_chat') : t('rsp_build');

  return (
    <aside ref={asideRef} className={frame} data-testid="prospect-drawer" role={inline ? 'region' : 'dialog'} aria-label={p.name}>
      <header className="rsp-dh">
        <div className="flex items-center gap-2">
          <StageTag status={p.status} dnc={p.do_not_contact} t={t} testid="det-stage" />
          <Ref code={p.ref_code} />
          <button type="button" onClick={onClose} className="tap-44 ml-auto w-8 h-8 -mr-2 rounded-full hover:bg-[#f7ead2] flex items-center justify-center text-ink-soft shrink-0"
            aria-label={t('rsp_close')} data-testid="drawer-close"><X size={17} /></button>
        </div>
        <h2>{p.name}</h2>
        <p className="meta">{[d.category.label, p.city || '–', p.country, p.legal_form].filter(Boolean).join(' · ')}</p>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1.5 text-[12.5px] text-ink-soft">
          <span title={t('rsp_fit_hint')}>{t('rsp_fit')} <b className="text-ink tabular-nums">{p.fit}</b></span>
          {p.rating ? <span className="inline-flex items-center gap-1"><span className="rsp-star">★</span><b className="text-ink">{p.rating.toFixed(1).replace('.', ',')}</b> ({p.review_count})</span> : null}
          {p.priority > 0 && <span className="rsp-star" title={t('rsp_priority')}>{'★'.repeat(p.priority)}</span>}
          {p.sole_proprietor && <span className="inline-flex items-center gap-1 text-[#8a5a10]" title={t('rsp_sole_hint')}><UserRound size={12} />{t('rsp_sole_short')}</span>}
        </div>
        <nav className="rsp-dtabs -mx-4" role="tablist">
          {TABS.map(([k, l]) => (
            <button type="button" key={k} role="tab" aria-selected={tab === k} onClick={() => openTab(k)} data-testid={`drawer-tab-${k}`}>{l}</button>
          ))}
        </nav>
      </header>

      <div ref={bodyRef} className="rsp-det-body" data-testid="prospect-drawer-body">
        {tab === 'overview' && (
          <>
            <Sec testid="det-score">
              <div className="rsp-score">
                <span className={`big ${p.web_label || 'pending'}`} title={t('rsp_web_score')}>{rated && p.web_score != null ? p.web_score : '–'}</span>
                <div className="min-w-0">
                  <b>{t('rsp_web_short')}: {t(`rsp_web_${p.web_label || 'pending'}`)}</b>
                  <div className="dom">{p.website
                    ? <a href={p.website} target="_blank" rel="noreferrer" className="hover:underline">{p.domain || p.website}</a>
                    : t('rsp_no_own_site')}</div>
                </div>
              </div>
              {reasons.length > 0 && (
                <ul className="rsp-reasons">
                  {reasons.slice(0, 6).map(([kind, key, vars]) => (
                    <li key={key} className={kind}>{kind === 'no' ? <X /> : <Check />}{t(key, vars)}</li>
                  ))}
                </ul>
              )}
              {!reasons.length && <p className="text-[12.5px] text-ink-muted mt-2">{t(`rsp_web_hint_${p.web_label || 'pending'}`)}</p>}
              <button type="button" onClick={() => openTab('website')} className="rsp-link text-[12.5px] mt-1.5">{t('rsp_web_check_open')}</button>
            </Sec>

            <Sec>
              <div className={`rounded-[10px] px-3 py-2.5 flex gap-2 ${TONE[step.tone]}`} data-testid="next-step">
                {step.tone === 'red' ? <Ban size={16} className="shrink-0 mt-0.5" /> : <ArrowRight size={16} className="shrink-0 mt-0.5" />}
                <div>
                  <div className="text-[12px] lg:text-[11.5px] font-semibold uppercase tracking-[0.05em] opacity-80">{t('rsp_next_step')}</div>
                  <div className="text-[13px] font-semibold leading-[18px]">{step.text}</div>
                </div>
              </div>
            </Sec>

            <Sec title={t('rsp_contact')}>
              <dl className="rsp-kv">
                <dt>{t('rsp_col_phone')}</dt>
                <dd>
                  {p.phone ? <a className="text-teal font-semibold tabular-nums" href={`tel:${p.phone.replace(/\s/g, '')}`}>{p.phone}</a> : <span className="text-ink-muted">{t('rsp_not_listed')}</span>}
                  {p.phone && !ch.phone.allowed && <div className="text-[12px] lg:text-[11.5px] text-red-warn">{t('rsp_no_calls', { why: whyOf(ch.phone) })}</div>}
                </dd>
                <dt>{t('rsp_email')}</dt>
                <dd>
                  {p.email ? <span className="break-all">{p.email}</span> : <span className="text-ink-muted">{t('rsp_none_published')}</span>}
                  {(p.emails || []).length > 1 && <div className="text-[12px] lg:text-[11.5px] text-ink-muted">{t('rsp_also', { list: p.emails.filter((e) => e !== p.email).join(', ') })}</div>}
                  {p.email && !ch.email.allowed && <div className="text-[12px] lg:text-[11.5px] text-red-warn">{t('rsp_no_emails', { why: whyOf(ch.email) })}</div>}
                </dd>
                <dt>{t('rsp_address')}</dt>
                <dd>
                  {place ? (
                    <div className="space-y-1.5" data-testid="address-editor">
                      <input value={place.street} onChange={(e) => setPlace({ ...place, street: e.target.value })} placeholder={t('pr_addr_street')} aria-label={t('pr_addr_street')}
                        className="rsp-in" data-testid="edit-street" />
                      <div className="grid grid-cols-[76px_minmax(0,1fr)] gap-1.5">
                        <input value={place.postal_code} onChange={(e) => setPlace({ ...place, postal_code: e.target.value })} placeholder={t('pr_addr_postal')} aria-label={t('pr_addr_postal')}
                          className="rsp-in" data-testid="edit-postal" />
                        <input value={place.city} onChange={(e) => setPlace({ ...place, city: e.target.value })} placeholder={t('pr_addr_city')} aria-label={t('pr_addr_city')}
                          className="rsp-in" data-testid="edit-city" />
                      </div>
                      <select value={place.country} onChange={(e) => setPlace({ ...place, country: e.target.value })} aria-label={t('pr_add_country')}
                        className="rsp-in" data-testid="edit-country">
                        <option value="AT">{t('pr_country_at')} (AT)</option><option value="DE">{t('pr_country_de')} (DE)</option>
                      </select>
                      {place.country !== p.country && <div className="text-[12px] lg:text-[11.5px] text-[#8a5a10]">{t('pr_country_change_hint')}</div>}
                      <div className="flex gap-1.5">
                        <button type="button" className="rsp-mini primary" disabled={busy} data-testid="edit-address-save"
                          onClick={async () => { if (await patch(place, t('pr_address_saved'))) setPlace(null); }}>{t('pr_save')}</button>
                        <button type="button" className="rsp-mini" onClick={() => setPlace(null)}>{t('pr_cancel')}</button>
                      </div>
                    </div>
                  ) : (
                    <span>{address || '–'} <span className="text-ink-muted">· {p.country}{p.region ? ` · ${p.region}` : ''}</span></span>
                  )}
                  {p.letter_returned_at && (
                    <div className="text-[12px] lg:text-[11px] text-[#8a2a1a] mt-1" data-testid="letter-returned">
                      {t('w2h_returned_notice', { date: fmtDate(p.letter_returned_at) })}
                      {p.letter_returned_note ? ` · ${p.letter_returned_note}` : ''}
                      {' · '}<button type="button" className="underline font-semibold" onClick={undoReturned}
                        data-testid="letter-returned-undo">{t('w2h_returned_undo')}</button>
                    </div>
                  )}
                </dd>
                <dt>{t('rsp_col_web')}</dt>
                <dd>{p.website ? <a className="text-teal font-semibold break-all" href={p.website} target="_blank" rel="noreferrer">{p.domain || p.website}</a> : <span className="text-ink-muted">{t('rsp_none')}</span>}</dd>
                <dt>{t('rsp_source_short')}</dt>
                <dd>{sourceText}</dd>
              </dl>
              <div className="flex flex-wrap gap-1.5 mt-2">
                {!place && <button type="button" className="rsp-mini" data-testid="edit-address"
                  onClick={() => setPlace({ street: p.street || '', postal_code: p.postal_code || '', city: p.city || '', country: p.country })}>{t('pr_edit_address')}</button>}
                {p.lat && <button type="button" className="rsp-mini" onClick={() => onLocate(p)} data-testid="show-on-map"><LocateFixed size={13} />{t('rsp_show_on_map')}</button>}
                <a href={mapsUrl(p)} target="_blank" rel="noreferrer" className="rsp-mini"><ExternalLink size={13} />Google Maps</a>
              </div>
            </Sec>

            <Sec title={t('rsp_pipeline')}>
              <div className="grid grid-cols-2 gap-2 text-[12px] text-ink-soft">
                <label className="block">{t('rsp_col_status')}
                  <select value={p.status} disabled={busy || p.do_not_contact} title={p.do_not_contact ? t('pr_stage_locked') : ''} onChange={(e) => patch({ status: e.target.value })} data-testid="drawer-status"
                    className="rsp-in mt-0.5 font-semibold">
                    {Object.keys(STATUS).map((k) => <option key={k} value={k}>{t(`rsp_st_${k}`)}</option>)}
                  </select>
                </label>
                <label className="block">{t('rsp_follow_up_date')}
                  <input type="date" value={p.next_follow_up || ''} disabled={busy}
                    onChange={(e) => patch(e.target.value ? { next_follow_up: e.target.value } : { clear_follow_up: true })}
                    className="rsp-in mt-0.5" data-testid="drawer-follow-up" />
                </label>
              </div>
              <div className="flex flex-wrap gap-1.5 mt-2">
                {FOLLOW.map((n) => (
                  <button type="button" key={n} onClick={() => patch({ next_follow_up: isoDay(n) }, t('rsp_fu_set', { when: t(`rsp_fu_${n}`) }))} disabled={busy}
                    className="rsp-mini"><CalendarClock size={12} />{t(`rsp_fu_${n}`)}</button>
                ))}
                {p.next_follow_up && <button type="button" onClick={() => patch({ clear_follow_up: true })} disabled={busy} className="rsp-mini !border-transparent !bg-transparent text-ink-muted">{t('rsp_clear')}</button>}
              </div>
              <div className="mt-2 flex items-center gap-2 text-[12px] text-ink-soft">
                <span>{t('rsp_priority')}</span>
                <div className="flex" role="radiogroup" aria-label={t('rsp_priority')}>
                  {[1, 2, 3].map((n) => (
                    <button type="button" key={n} role="radio" aria-checked={p.priority === n} onClick={() => patch({ priority: p.priority === n ? 0 : n })} aria-label={t(`rsp_prio_${n}`)}
                      className={`w-11 h-11 lg:w-7 lg:h-7 flex items-center justify-center ${p.priority >= n ? 'rsp-star' : 'text-ink-muted/30 hover:text-amber'}`}><Star size={17} fill="currentColor" /></button>
                  ))}
                </div>
                <span className="font-semibold text-ink">{t(`rsp_prio_${p.priority || 0}`)}</span>
              </div>
              <label className="block mt-2 text-[12px] text-ink-soft">{t('rsp_notes')}
                <textarea value={notes} onChange={(e) => setNotes(e.target.value)} onBlur={() => { if (notes !== (p.notes || '')) patch({ notes }, t('rsp_notes_saved')); }}
                  placeholder={t('rsp_notes_ph')} rows={3} data-testid="drawer-notes" className="rsp-in mt-0.5" />
              </label>
              <div className="text-[12px] lg:text-[11.5px] text-ink-muted">{t('rsp_notes_hint')}</div>
            </Sec>

            <Sec title={t('rsp_demo_title')} right={<small>{t('rsp_demo_private')}</small>}>
              {demos.length === 0 && !building && (
                <p className="text-[12.5px] text-ink-soft mb-2">{['none', 'bad', 'lacking'].includes(p.web_label) ? t('rsp_demo_none_weak') : t('rsp_demo_none')}</p>
              )}
              {demos.length > 0 && (
                <ul className="space-y-1.5 mb-2" data-testid="prospect-demos">
                  {demos.map((m) => (
                    <li key={m.id} className="flex items-center gap-2 rounded-[10px] bg-[#fdf8ef] border border-[#e6d6b8] px-2.5 py-2">
                      <LayoutTemplate size={15} className="text-teal shrink-0" />
                      <div className="flex-1 min-w-0">
                        <div className="text-[13px] font-semibold text-ink truncate">{m.kind === 'compare' ? t('rsp_demo_compare') : t('rsp_demo_site')}</div>
                        <div className="text-[12px] lg:text-[11px] text-ink-muted">{m.kept ? t(m.kept_reason === 'site' ? 'w2s_demo_kept_site' : 'w1b_demo_kept', { made: fmtDate(m.created_at) }) : t('rsp_demo_dates', { made: fmtDate(m.created_at), del: fmtDate(m.delete_after) })}</div>
                        {m.shared && <div className="text-[12px] lg:text-[11px] text-teal-deep">{t('pr_share_active').replace('{date}', fmtDate(m.share_expires_at))}{m.share_viewed_at ? ` · ${t('pr_share_viewed').replace('{date}', fmtDate(m.share_viewed_at))}` : ''}</div>}
                      </div>
                      <button type="button" onClick={() => shareDemo(m)} disabled={busy || p.do_not_contact} data-testid="share-demo"
                        className="tap-44 w-7 h-7 rounded-full text-ink-muted hover:text-teal hover:bg-[#d9e7eb] flex items-center justify-center disabled:opacity-40" aria-label={t('pr_share_demo')} title={t('pr_share_demo_hint')}><Link2 size={14} /></button>
                      <button type="button" onClick={() => openDemo(m)} data-testid="open-demo" className="rsp-mini lg:!h-7 !px-2"><ExternalLink size={12} />{t('rsp_open')}</button>
                      <button type="button" onClick={() => deleteDemo(m)} disabled={busy} className="tap-44 w-7 h-7 rounded-full text-ink-muted hover:text-red-warn flex items-center justify-center" aria-label={t('rsp_demo_delete', { title: m.title })} title={t('rsp_demo_delete_hint')}><Trash2 size={13} /></button>
                    </li>
                  ))}
                </ul>
              )}
              {build && <BuildStatus build={build} t={t} />}
              {build?.status === 'done' && build.session_url && (
                <a href={build.session_url} target="_blank" rel="noreferrer" data-testid="build-chat-link"
                  className="mb-2 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-teal hover:text-teal-deep">
                  <ExternalLink size={13} />{t('rsp_build_change_chat')}</a>
              )}
              <div className="flex flex-wrap gap-1.5">
                <label className={`rsp-mini cursor-pointer ${busy || p.do_not_contact ? 'opacity-45 pointer-events-none' : ''}`}>
                  <Upload size={13} />{t('rsp_upload')}
                  <input type="file" accept=".html,.htm,text/html" className="hidden" onChange={uploadDemo} data-testid="upload-demo" />
                </label>
              </div>
              {builder && !builder.configured && (
                <p className="mt-2 text-[12px] lg:text-[11.5px] text-ink-muted flex gap-1.5"><Info size={13} className="shrink-0 mt-px" />
                  <span>{t('rsp_builder_off', { missing: (builder.missing || []).join(' / ') })}</span></p>
              )}
              {builder?.configured && !chatMode && !builder.has_treg && (
                <p className="mt-2 text-[12px] lg:text-[11.5px] text-ink-muted flex gap-1.5"><Info size={13} className="shrink-0 mt-px" />{t('rsp_builder_no_treg')}</p>
              )}
            </Sec>

            <Sec title={t('pr_account_title')}>
              {d.account ? (
                <div className="text-[12.5px]" data-testid="prospect-account">
                  <div className="text-ink"><b>{d.account.business_name || d.account.name}</b> · {d.account.email}</div>
                  <div className="text-ink-muted text-[12px] lg:text-[11.5px]">{t('pr_account_since').replace('{date}', fmtDate(d.account.created_at))}
                    {' · '}{d.account.onboarding_complete ? t('pr_account_onboarded') : t('pr_account_not_onboarded')}</div>
                  <button type="button" onClick={unlinkAccount} disabled={busy} className="mt-1.5 text-[12px] lg:text-[11.5px] text-ink-muted hover:text-ink underline">{t('pr_unlink')}</button>
                </div>
              ) : (
                <>
                  <p className="text-[12px] text-ink-soft mb-2">{t('pr_account_hint')}</p>
                  <button type="button" className="rsp-mini" onClick={makeInvite} disabled={busy || p.do_not_contact} data-testid="make-invite"><UserPlus size={13} />{t('pr_make_invite')}</button>
                  {p.invite_expires_at && <div className="text-[12px] lg:text-[11px] text-ink-muted mt-1">{t('pr_invite_open').replace('{date}', fmtDate(p.invite_expires_at))}</div>}
                  <div className="flex gap-1.5 mt-2">
                    <input value={linkEmail} onChange={(e) => setLinkEmail(e.target.value)} placeholder={t('pr_link_email')} type="email" data-testid="link-email"
                      className="rsp-in flex-1 min-w-0 lg:!h-[30px]" />
                    <button type="button" className="rsp-mini" onClick={linkAccount} disabled={busy || !linkEmail.trim()}>{t('pr_link')}</button>
                  </div>
                </>
              )}
            </Sec>

            <Sec title={t('rsp_history')} right={<button type="button" className="rsp-link text-[12px]" onClick={() => openTab('activity')} data-testid="det-log">{t('rsp_log_contact')}</button>}>
              <ul className="rsp-hist" data-testid="det-history">
                {recent.map((a) => (
                  <li key={a.id}><span>{shortDay(a.created_at)}</span>
                    <span className="!text-ink truncate">{t(`rsp_kind_${a.kind}`)}{a.outcome ? ` · ${outcomeText(t, a.outcome)}` : ''}{a.body ? ` · ${bodyText(t, a)}` : ''}</span></li>
                ))}
                {['new', 'researched'].includes(p.status) && !p.do_not_contact && !d.activities.some((a) => ['letter', 'call', 'email', 'meeting'].includes(a.kind)) && (
                  <li className="todo"><span>–</span>{t('rsp_not_contacted')}</li>
                )}
                <li className="todo"><span>{shortDay(p.collected_at)}</span>{t('rsp_collected', { src: sourceText })}</li>
              </ul>
              {d.activities.length > recent.length && (
                <button type="button" className="rsp-link text-[12px] mt-1" onClick={() => openTab('activity')}>{t('rsp_all_entries', { n: d.activities.length })}</button>
              )}
            </Sec>
          </>
        )}

        {tab === 'activity' && (
          <>
            <Sec title={t('rsp_log_contact')}>
              <div className="text-[12px] text-ink-soft mb-1.5">{t('rsp_what_did_you_do')}</div>
              <div className="flex flex-wrap gap-1.5">
                {KINDS.map(([k, Icon, gate]) => {
                  const blocked = gate && !ch[gate].allowed;
                  return (
                    <button type="button" key={k} disabled={blocked} title={blocked ? whyOf(ch[gate]) : ''} onClick={() => setAct({ ...act, kind: k, outcome: '' })}
                      className={`rsp-mini ${act.kind === k ? 'on' : ''} disabled:opacity-35`} data-testid={`act-kind-${k}`}>
                      <Icon size={13} />{t(`rsp_kind_${k}`)}
                    </button>
                  );
                })}
              </div>
              {KINDS.some(([, , gate]) => gate && !ch[gate].allowed) && (
                <div className="text-[12px] lg:text-[11.5px] text-ink-muted mt-1.5">{t('rsp_greyed')}</div>
              )}
              {OUTCOMES[act.kind].length > 0 && (
                <select value={act.outcome} onChange={(e) => setAct({ ...act, outcome: e.target.value })} className="rsp-in mt-2" data-testid="activity-outcome">
                  <option value="">{t('rsp_result')}</option>
                  {OUTCOMES[act.kind].map((o) => <option key={o} value={o}>{outcomeText(t, o)}</option>)}
                </select>
              )}
              <textarea value={act.body} onChange={(e) => setAct({ ...act, body: e.target.value })} rows={3} placeholder={t('rsp_what_happened')} data-testid="activity-body"
                className="rsp-in mt-2" />
              {act.kind === 'call' && ch.phone.presumed && (
                <div className="text-[12px] lg:text-[11.5px] text-[#8a5a10] mt-1" data-testid="activity-presumed">{t('w1k_presumed_reason')}</div>
              )}
              <label className="block text-[12px] text-ink-soft mt-2">{t('rsp_follow_up_opt')}
                <input type="date" value={act.next_follow_up} onChange={(e) => setAct({ ...act, next_follow_up: e.target.value })} className="rsp-in mt-0.5" />
              </label>
              {needsArt14 && (
                <label className="mt-2 flex items-start gap-2 rounded-[10px] bg-[#fbebcb] px-2.5 py-2 text-[12.5px] text-ink cursor-pointer" data-testid="activity-art14">
                  <input type="checkbox" className="rsp-chk !w-4 !h-4 mt-0.5 shrink-0" checked={act.art14_notice}
                    onChange={(e) => setAct({ ...act, art14_notice: e.target.checked })} />
                  <span><b>{t('pr_art14_first_contact')}</b> {t('pr_art14_first_contact_hint')}</span>
                </label>
              )}
              <button type="button" className="rsp-btn primary sm w-full mt-2" onClick={logActivity} disabled={busy} data-testid="activity-save"><Send size={14} />{t('rsp_save_history')}</button>
              {['letter', 'call', 'email', 'meeting'].includes(act.kind) && ['new', 'researched'].includes(p.status) && (
                <div className="text-[12px] lg:text-[11.5px] text-ink-muted mt-1.5">{t('rsp_moves_contacted')}</div>
              )}
            </Sec>
            <Sec title={t('rsp_history')}>
              <ol className="space-y-3">
                {d.activities.length === 0 && <li className="text-[12.5px] text-ink-muted">{t('rsp_nothing_logged')}</li>}
                {d.activities.map((a) => {
                  const Icon = ACT_ICON[a.kind] || StickyNote;
                  return (
                    <li key={a.id} className="flex gap-2.5 text-[12.5px]">
                      <span className="tap-44 w-7 h-7 rounded-full bg-[#f7ead2] text-ink-soft flex items-center justify-center shrink-0"><Icon size={13} /></span>
                      <div className="flex-1 min-w-0">
                        <div className="text-ink"><b>{t(`rsp_kind_${a.kind}`)}</b>{a.outcome ? ` · ${outcomeText(t, a.outcome)}` : ''}
                          <span className="text-ink-muted text-[12px] lg:text-[11px]"> · {fmtDateTime(a.created_at)}{a.by_name ? ` · ${a.by_name}` : ''}</span></div>
                        {a.body && <div className="text-ink-soft whitespace-pre-wrap break-words mt-0.5">{bodyText(t, a)}</div>}
                      </div>
                      {['note', 'call', 'letter', 'email', 'meeting'].includes(a.kind) && (
                        <button type="button" onClick={() => deleteEntry(a)} disabled={busy}
                          className="tap-44 w-7 h-7 rounded-full text-ink-muted/60 hover:text-red-warn flex items-center justify-center shrink-0" aria-label={t('rsp_entry_delete')} title={t('rsp_entry_delete')}><Trash2 size={13} /></button>
                      )}
                    </li>
                  );
                })}
              </ol>
            </Sec>
          </>
        )}

        {tab === 'website' && (
          <Sec title={t('rsp_their_site')} right={p.website && (
            <button type="button" className="rsp-mini" onClick={() => post('rescore', null, t('rsp_checked_again'))} disabled={busy} data-testid="rescore"><RefreshCw size={12} className={busy ? 'animate-spin' : ''} />{t('rsp_check_again')}</button>
          )}>
            <div className="flex items-center gap-2 mb-1 min-w-0"><WebChip label={p.web_label} score={p.web_score} t={t} />
              {p.website && <a className="text-teal text-[12.5px] font-semibold truncate" href={p.website} target="_blank" rel="noreferrer">{p.domain || p.website}</a>}</div>
            <div className="text-[12.5px] text-ink-soft mb-3">{t(`rsp_web_hint_${p.web_label || 'pending'}`)}{p.web_checked_at ? ` · ${t('rsp_checked_on', { date: fmtDate(p.web_checked_at) })}` : ''}</div>
            {rated && Object.keys(parts).length > 0 && (
              <div className="space-y-2">
                {WEB_PARTS.map(([k, , max]) => (
                  <div key={k} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_38px] items-center gap-2 text-[12.5px]">
                    <span className="text-ink-soft truncate">{t(`rsp_part_${k}`)}</span><Bar value={parts[k] || 0} max={max} color={WEB[p.web_label].color} />
                    <span className="text-right tabular-nums text-ink-muted">{parts[k] || 0}/{max}</span>
                  </div>
                ))}
              </div>
            )}
            {found.no.length > 0 && (
              <>
                <div className="text-[12px] font-semibold text-ink mt-3.5 mb-1.5">{t('rsp_whats_wrong')}</div>
                <div className="flex flex-wrap gap-1.5">{found.no.map(([, key, vars]) => <span key={key} className="text-[12px] lg:text-[11.5px] rounded-md px-2 py-0.5 bg-[#f8e1e4] text-[#ab3c4a] font-medium">{t(key, vars)}</span>)}</div>
              </>
            )}
            {found.yes.length > 0 && (
              <>
                <div className="text-[12px] font-semibold text-ink mt-3 mb-1.5">{t('rsp_what_they_have')}</div>
                <div className="flex flex-wrap gap-1.5">{found.yes.map(([, key, vars]) => <span key={key} className="text-[12px] lg:text-[11.5px] rounded-md px-2 py-0.5 bg-[#f7ead2] text-ink-soft font-medium">{t(key, vars)}</span>)}</div>
              </>
            )}
            <p className="text-[12px] lg:text-[11.5px] text-ink-muted mt-3">{t('rsp_web_check_note')}</p>
          </Sec>
        )}

        {tab === 'details' && (
          <>
            <Sec title={t('rsp_may_contact')}>
              <div className="space-y-2">
                {[['letter', FileText], ['phone', PhoneCall], ['email', AtSign]].map(([k, Icon]) => {
                  const c = ch[k];
                  const tone = !c.allowed ? 'bg-[#f8e1e4] text-[#ab3c4a]' : c.caution ? 'bg-[#fbebcb] text-[#8a5a10]' : 'bg-[#e4efe0] text-[#3b6f32]';
                  return (
                    <div key={k} className="flex items-start gap-2 text-[12.5px]">
                      <span className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 font-semibold shrink-0 w-[92px] ${tone}`}><Icon size={12} />{t(`rsp_ch_${k}`)}</span>
                      <span className="text-ink-soft"><b className="text-ink">{!c.allowed ? t('rsp_not_allowed') : c.caution ? t('rsp_with_care') : t('rsp_allowed')}</b> {whyOf(c)}</span>
                    </div>
                  );
                })}
              </div>
              <div className="text-[12px] font-semibold text-ink mt-3 mb-1">{t('rsp_record_consent')}</div>
              <div className="space-y-1.5 text-[12.5px]">
                <Check2 checked={!!p.consent_phone_at} disabled={busy || p.do_not_contact} onChange={(v) => patch({ consent_phone: v })}
                  label={t('rsp_consent_phone')} date={p.consent_phone_at} testid="consent-phone" />
                <Check2 checked={!!p.consent_email_at} disabled={busy || p.do_not_contact || (!p.consent_email_at && !p.email)}
                  onChange={(v) => patch({ consent_email: v })} testid="consent-email" date={p.consent_email_at}
                  label={<>{t('rsp_consent_email')}{p.consent_email_at && (p.email_consent_address
                    ? <span className="text-ink-muted"> · {t('w1k_consent_for', { a: p.email_consent_address })}</span>
                    : <span className="text-[#8a5a10]"> · {t('w1k_consent_no_address')}</span>)}
                  {!p.consent_email_at && !p.email && <span className="text-ink-muted"> · {t('w1k_consent_needs_email')}</span>}</>} />
                {p.consent_email_at && p.email_consent_address && (
                  <div className="pl-6 text-[12px] lg:text-[11.5px]" data-testid="drawer-optin">
                    {p.email_optin_confirmed_at
                      ? <span className="text-[#3b6f32]">{t('w2o_optin_confirmed', { date: fmtDate(p.email_optin_confirmed_at) })}</span>
                      : <span className="text-[#8a5a10]">{d.optin?.mail_sent_at && !d.optin?.superseded_at && !d.optin?.confirmed_at
                        ? t('w2o_optin_pending', { date: fmtDate(d.optin.mail_sent_at), until: fmtDateTime(d.optin.expires_at) })
                        : t('w2o_optin_unsent')}
                        {!p.do_not_contact && <>{' · '}<button type="button" className="underline" onClick={sendOptin} disabled={busy}
                          data-testid="drawer-optin-send">{t('w2o_optin_send')}</button></>}</span>}
                  </div>
                )}
                <Check2 checked={!!p.art14_notified_at} disabled={busy} onChange={(v) => patch({ art14_notified: v })}
                  label={t('rsp_art14_told')} date={p.art14_notified_at} testid="art14-told" />
              </div>
            </Sec>

            <Sec title={t('rsp_fit_of', { n: p.fit })}>
              <p className="text-[12px] text-ink-soft mb-2">{t('rsp_fit_explain')}</p>
              <div className="space-y-2">
                {fitParts(p).map(([l, v, max], i) => {
                  const why = [
                    t(`rsp_wave_${p.wave}`), t(`rsp_web_${p.web_label || 'pending'}`), p.phone ? t('rsp_listed') : t('rsp_none'),
                    p.email ? t('rsp_published') : t('rsp_none'),
                    p.review_count == null ? t('rsp_no_reviews') : t('rsp_n_reviews', { n: p.review_count }),
                    p.rating ? `${String(p.rating).replace('.', ',')} ★` : t('rsp_unrated'),
                  ][i];
                  return (
                  <div key={l} className="grid grid-cols-[82px_minmax(0,1fr)_minmax(0,96px)] items-center gap-2 text-[12.5px]">
                    <span className="text-ink-soft">{t(`rsp_fitp_${i}`)}</span><Bar value={v} max={max} />
                    <span className="text-right text-ink-muted truncate" title={why}>{why}</span>
                  </div>
                  );
                })}
              </div>
            </Sec>

            <Sec title={t('rsp_data_source')}>
              <div className="text-[12.5px] text-ink-soft space-y-0.5">
                <div>{t('rsp_source')}: <b className="text-ink">{sourceText}</b></div>
                {p.source_query && <div>{t('rsp_search_term')}: {p.source_query}</div>}
                <div>{t('rsp_collected_on')}: {fmtDate(p.collected_at)}</div>
                {p.legal_form && <div>{t('rsp_legal_form')}: {p.legal_form}</div>}
                {(p.category_keys || []).length > 1 && <div>{t('rsp_also_listed')}: {p.category_keys.filter((k) => k !== p.category_key).map(catLabel).join(', ')}</div>}
              </div>
            </Sec>

            <Sec title={t('rsp_objection')}>
              {p.objection_review_at && (
                <div className="mb-2 rounded-lg bg-[#fbebcb] text-[#8a5a10] px-3 py-2 text-[12px]" data-testid="drawer-objection-review">
                  <b>{t('w2o_review_title')}</b> · {fmtDateTime(p.objection_review_at)}<br />{p.objection_review_note}
                  <div className="mt-1.5"><button type="button" className="rsp-mini" onClick={reviewed} disabled={busy} data-testid="drawer-objection-reviewed">
                    {t('w2o_review_btn')}</button></div>
                </div>
              )}
              {p.do_not_contact && p.objection_kept_stage === 'customer' && (
                <p className="text-[12px] text-ink-soft mb-2" data-testid="drawer-objection-kept">{t('w2o_kept_customer')}</p>
              )}
              {p.do_not_contact && p.objection_erase_after && (
                <p className="text-[12px] text-ink-soft mb-2" data-testid="drawer-objection-erase">{t('w2o_erase_on', { date: fmtDate(p.objection_erase_after) })}</p>
              )}
              {!p.do_not_contact ? (
                <>
                  <p className="text-[12px] text-ink-soft mb-2">{t('rsp_objection_hint')}</p>
                  <button type="button" disabled={busy} data-testid="drawer-dnc" onClick={block}
                    className="rsp-btn sm w-full !text-[#ab3c4a] !border-[#ab3c4a]/40"><Ban size={14} />{t('rsp_objection_btn')}</button>
                </>
              ) : (
                <button type="button" disabled={busy} onClick={unblock} className="rsp-btn sm w-full text-ink-soft" data-testid="drawer-lift">{t('rsp_lift_btn')}</button>
              )}
            </Sec>

            <Sec title={t('pr_gdpr_title')}>
              <p className="text-[12px] text-ink-soft mb-2">{t('pr_gdpr_hint')}</p>
              <div className="flex flex-wrap gap-1.5">
                <button type="button" className="rsp-mini" onClick={exportData} disabled={busy} data-testid="drawer-export"><Download size={13} />{t('pr_export_data')}</button>
                <button type="button" className="rsp-mini bad" onClick={erase} disabled={busy} data-testid="drawer-erase"><Eraser size={13} />{t('pr_erase')}</button>
              </div>
            </Sec>
          </>
        )}
      </div>

      <div className="rsp-acts2" data-testid="det-actions">
        <button type="button" className="rsp-btn primary" onClick={startBuild} disabled={!canBuild} data-testid="build-website"
          title={!builder ? t('rsp_checking') : !builder.configured ? t('rsp_builder_off_short') : p.do_not_contact ? t('rsp_objected') : ''}>
          {building ? <Loader2 size={15} className="animate-spin" /> : demos.length ? <Sparkles size={15} /> : <Monitor size={15} />}
          <span className="truncate">{buildLabel}</span>
        </button>
        {onTogglePick && (
          <button type="button" className="rsp-btn" onClick={() => onTogglePick(p.id, p.name)} data-testid="det-pick" aria-pressed={!!picked}>
            {picked ? <Check size={15} /> : <Plus size={15} />}<span className="truncate">{picked ? t('rsp_in_pick') : t('rsp_to_pick')}</span>
          </button>
        )}
        {p.do_not_contact
          ? <button type="button" className="rsp-btn" onClick={unblock} disabled={busy} data-testid="det-unblock"><ShieldCheck size={15} /><span className="truncate">{t('rsp_unblock')}</span></button>
          : <button type="button" className="rsp-btn" onClick={block} disabled={busy} data-testid="det-block"><Ban size={15} /><span className="truncate">{t('rsp_block')}</span></button>}
      </div>
    </aside>
  );
}

function Check2({ checked, disabled, onChange, label, date, testid }) {
  return (
    <label className="flex items-start gap-2 text-ink cursor-pointer" data-testid={testid}>
      <input type="checkbox" className="rsp-chk !w-4 !h-4 mt-0.5 shrink-0" disabled={disabled} checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{label}{date ? <span className="text-ink-muted"> · {fmtDate(date)}</span> : ''}</span>
    </label>
  );
}

function BuildStatus({ build, t }) {
  if (build.status === 'failed') {
    return (
      <div className="mb-2 rounded-[10px] bg-[#f8e1e4] text-[#ab3c4a] px-3 py-2 text-[12.5px] flex gap-2">
        <AlertTriangle size={15} className="shrink-0 mt-px" />
        <div><b>{t('rsp_build_failed')}</b> {build.error || ''}
          {build.session_url && <> <a href={build.session_url} target="_blank" rel="noreferrer" className="underline font-semibold">{t('rsp_open_chat')}</a></>}</div>
      </div>
    );
  }
  if (build.status === 'done') return null;
  if (build.mode === 'chat') {
    return (
      <div className="mb-2 rounded-[10px] bg-[#d9e7eb] px-3 py-2.5" data-testid="build-progress">
        <div className="flex items-center gap-2 text-[12.5px] font-semibold text-teal-deep">
          <Loader2 size={14} className="animate-spin" />{build.stage || t('rsp_chat_working')}
        </div>
        <div className="text-[12px] lg:text-[11.5px] text-ink-soft mt-1">
          {t('rsp_chat_since', { date: fmtDateTime(build.started_at) })}
          {build.stale && <b className="text-[#8a5a10]"> {t('rsp_chat_stale')}</b>}
        </div>
        {build.session_url && (
          <a href={build.session_url} target="_blank" rel="noreferrer" data-testid="build-chat-link" className="rsp-mini mt-2">
            <ExternalLink size={13} />{t('rsp_open_chat')}</a>
        )}
      </div>
    );
  }
  const at = BUILD_STEPS.indexOf(build.status);
  return (
    <div className="mb-2 rounded-[10px] bg-[#d9e7eb] px-3 py-2.5" data-testid="build-progress">
      <div className="flex items-center gap-2 text-[12.5px] font-semibold text-teal-deep">
        <Loader2 size={14} className="animate-spin" />{build.stage || t('rsp_working')}
      </div>
      <ol className="flex gap-1 mt-2">
        {BUILD_STEPS.map((k, i) => (
          <li key={k} className="flex-1">
            <div className={`h-1 rounded-full ${i < at ? 'bg-teal' : i === at ? 'bg-teal/60 animate-pulse' : 'bg-[#f7ead2]'}`} />
            <div className={`text-[12px] lg:text-[10.5px] mt-1 ${i <= at ? 'text-teal-deep font-semibold' : 'text-ink-muted'}`}>{t(`rsp_bstep_${k}`)}</div>
          </li>
        ))}
      </ol>
      <div className="text-[12px] lg:text-[11px] text-ink-muted mt-1.5">{t('rsp_build_started_at', { date: fmtDateTime(build.started_at) })}</div>
    </div>
  );
}

